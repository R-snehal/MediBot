from flask import Flask, render_template, request, jsonify
from src.helper import get_embeddings
from src.prompt import system_prompt
from langchain_qdrant import QdrantVectorStore
from langchain_groq import ChatGroq
from dotenv import load_dotenv
import os
import re
import time
import logging
import traceback

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# ---------- Config ----------
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
if not GROQ_API_KEY:
    raise RuntimeError("Missing required env var: GROQ_API_KEY")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "qdrant_data")   # same folder store_index.py builds
COLLECTION_NAME = "MedicBot"

TOP_K = 4          # how many chunks to retrieve
MIN_SCORE = 0.30   # below this the question is treated as out of scope (tune using the logs)
MAX_QUESTION_CHARS = 1000

CREATOR = "Rishika Snehal"   # shown when someone asks who built the bot; edit freely

# ---------- Load once at startup ----------
docsearch = QdrantVectorStore.from_existing_collection(
    embedding=get_embeddings(),
    path=DB_PATH,
    collection_name=COLLECTION_NAME,
)

llm = ChatGroq(
    model="openai/gpt-oss-20b",
    temperature=0.3,
    max_tokens=1500,
    api_key=GROQ_API_KEY,
)

NOT_FOUND_MESSAGE = (
    "I don't know based on the provided medical information. "
    "Try asking about a specific condition, symptom, or treatment."
)

# ---------- Small talk and "who are you" (answered without search or LLM) ----------
IDENTITY_REPLY = (
    "I'm **MedicBot**, an AI assistant for general health information.\n\n"
    "I answer from about 1,000 health topics published by MedlinePlus "
    "(U.S. National Library of Medicine), and I show which topics I used for each answer. "
    f"I was built by {CREATOR} as an educational project.\n\n"
    "I can explain conditions, symptoms and treatments in plain language. "
    "I can't diagnose you or replace a doctor, and I may not cover every topic.\n\n"
    "Try asking: *What causes migraines?* or *Symptoms of dehydration*."
)
GREETING_REPLY = (
    "Hello! I'm MedicBot. Ask me about a condition, symptom or treatment, "
    "for example *What causes migraines?*"
)
THANKS_REPLY = (
    "You're welcome! Ask me anything else about a health topic. "
    "If something is worrying you, a doctor is the best person to check it."
)
BYE_REPLY = "Take care! Come back any time you have a health question."

# Each pattern must match the WHOLE message, so real questions such as
# "what can you do for back pain" still go to the knowledge base.
_END = r"[\s!.?]*$"
IDENTITY_RE = re.compile(
    r"^\s*(?:(?:hi+|hello+|hey+)[,!\s]*)?(?:so[,\s]+)?"
    r"(?:who\s+are\s+you|what\s+are\s+you|what(?:'s|\s+is)\s+your\s+name|your\s+name|"
    r"who\s+(?:made|created|built|developed)\s+you|introduce\s+yourself|"
    r"what\s+can\s+you\s+do|what\s+do\s+you\s+do|how\s+do\s+you\s+work|tell\s+me\s+about\s+yourself)"
    + _END,
    re.I,
)
GREETING_RE = re.compile(
    r"^\s*(?:hi+|hello+|hey+|hola|namaste|good\s+(?:morning|afternoon|evening))"
    r"[\s,!.?]*(?:there|bot|medicbot)?" + _END,
    re.I,
)
THANKS_RE = re.compile(
    r"^\s*(?:thanks|thank\s+you|thx|ty)(?:\s+(?:a\s+lot|so\s+much|very\s+much|medicbot|bot))?[\s!.]*$",
    re.I,
)
BYE_RE = re.compile(r"^\s*(?:bye|goodbye|see\s+you|good\s*night)[\s!.]*$", re.I)


def smalltalk_reply(msg):
    """Return a fixed reply for greetings / identity questions, or None for real questions."""
    text = msg.replace("’", "'")
    if IDENTITY_RE.match(text):
        return IDENTITY_REPLY
    if GREETING_RE.match(text):
        return GREETING_REPLY
    if THANKS_RE.match(text):
        return THANKS_REPLY
    if BYE_RE.match(text):
        return BYE_REPLY
    return None


# ---------- Routes ----------
@app.route("/")
def index():
    return render_template("chat.html")


@app.route("/health")
def health():
    return "ok"


@app.route("/get", methods=["POST"])
def chat():
    msg = request.form.get("msg", "").strip()[:MAX_QUESTION_CHARS]
    if not msg:
        return "Please type a question.", 400
    logger.info(f"Question: {msg}")

    # 0. Greetings and "who are you" never need the knowledge base or the LLM
    reply = smalltalk_reply(msg)
    if reply:
        logger.info("Answered with small-talk reply")
        return jsonify({"answer": reply, "sources": []})

    # 1. Retrieve chunks together with their similarity scores
    t0 = time.perf_counter()
    try:
        results = docsearch.similarity_search_with_score(msg, k=TOP_K)
    except Exception:
        logger.error("Retrieval failed:\n" + traceback.format_exc())
        return "Sorry, I couldn't search the knowledge base right now.", 500
    t_search = time.perf_counter() - t0

    # Log titles + scores for every question: use this to tune MIN_SCORE
    logger.info("Retrieved: %s", [(d.metadata.get("title"), round(s, 3)) for d, s in results])

    # 2. Keep only chunks that are relevant enough
    documents = [d for d, score in results if score >= MIN_SCORE]

    # 3. Nothing relevant -> do not call the LLM at all
    if not documents:
        return jsonify({"answer": NOT_FOUND_MESSAGE, "sources": []})

    # 4. Build the prompt and ask the LLM
    context = "\n\n".join(d.page_content for d in documents)
    final_prompt = (
        f"{system_prompt.format(context=context)}\n\n"
        f"Question:\n{msg}\n\nAnswer:"
    )

    t1 = time.perf_counter()
    try:
        answer = str(llm.invoke(final_prompt).content)
    except Exception:
        logger.error("LLM call failed:\n" + traceback.format_exc())
        return "Sorry, I couldn't generate an answer right now.", 500
    t_llm = time.perf_counter() - t1

    # 5. Unique sources (title + link); skipped if the model said it doesn't know
    sources = []
    if not answer.replace("’", "'").lower().startswith("i don't know"):
        seen = set()
        for d in documents:
            title = d.metadata.get("title", "MedlinePlus")
            if title not in seen:
                seen.add(title)
                sources.append({"title": title, "url": d.metadata.get("url")})

    logger.info(f"Timing: search {t_search:.2f}s, LLM {t_llm:.2f}s")
    logger.info(f"Response: {answer}")
    return jsonify({"answer": answer, "sources": sources})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port, debug=False)