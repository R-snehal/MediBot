# MedicBot: Medical Reference Assistant

MedicBot answers general health questions using **Retrieval-Augmented Generation (RAG)** over [MedlinePlus](https://medlineplus.gov), the consumer health library of the U.S. National Library of Medicine. It finds the relevant health topics first, then asks an LLM to write an answer from that text only, and it shows which topics it used.

> **Disclaimer:** MedicBot is an educational project. It gives general information, cannot diagnose, and is not a substitute for professional medical advice. In an emergency, contact your local emergency number.

**Live demo:** (https://medibot-v3yt.onrender.com)

---

## Features

- **Answers grounded in a real source.** Every answer is written from MedlinePlus topic text, and the topics used are listed under the answer with links to the original pages.
- **Handles messy questions.** An LLM query-rewrite step fixes typos, maps medical terms to the library's everyday wording ("hypertension" becomes "high blood pressure"), and splits multi-part questions into separate searches.
- **Knows when it doesn't know.** Questions that don't match anything in the library score low on similarity and are refused without calling the LLM.
- **Knows who it is.** Greetings and questions like "who are you?" get a fixed reply, with no search and no LLM call.
- **Fast.** Typical timings on a laptop: search under 0.15 s, answer around 1.5 to 2 s.
- **Runs with one external service.** Embeddings run locally and the vector database is a folder in the project, so the only outside dependency is the Groq LLM API.
- **Polished chat UI.** Light and dark themes, rendered Markdown answers (sanitized), clickable sources, copy button, retry on errors, a live online/offline indicator, and a heartbeat line that animates while an answer is being prepared.

---

## How it works

```
                      User question
                            │
                            ▼
                  Flask  POST /get
                            │
             greeting / "who are you"? ──yes──► fixed reply
                            │ no
                            ▼
        Query rewrite  (Groq LLM → up to 3 clean search queries)
                            │
                            ▼
        Embed each query  (FastEmbed, all-MiniLM-L6-v2, runs locally)
                            │
                            ▼
        Qdrant (local folder) → top chunks + similarity scores
                            │
                            ▼
        Pick the best topic per query, drop anything below MIN_SCORE
                            │
              nothing left? ──yes──► "I don't know" (no LLM call)
                            │ no
                            ▼
        Send the FULL text of the chosen topics to the Groq LLM
                            │
                            ▼
        JSON { answer, sources } → chat UI (Markdown + source chips)
```

**Indexing (one time):** `store_index.py` reads the MedlinePlus XML file, turns each health topic into a document, splits it into ~800-character chunks, puts the topic title and alternative names ("also called") at the top of every chunk, embeds the chunks, and stores them in a local Qdrant folder. Each chunk also carries the full topic text so the whole topic can be sent to the LLM after a match.

---

## Tech stack

| Part | Technology |
|------|------------|
| Backend | Python, Flask, Gunicorn |
| LLM | Groq, `openai/gpt-oss-20b`, through `langchain-groq` |
| Embeddings | `all-MiniLM-L6-v2` (384 dimensions) through FastEmbed (ONNX, runs locally, no API key) |
| Vector database | Qdrant in local mode (a folder, so it can't be suspended or deleted like a free cloud cluster) |
| Data | MedlinePlus Health Topics XML (English topics) |
| Frontend | HTML, CSS, vanilla JavaScript, `marked` + `DOMPurify` for safe Markdown |
| Deployment | Render |

---

## Project structure

```
MedicBot/
├── Data/
│   └── mplus_topics.xml        # MedlinePlus dataset (download it yourself, not in the repo)
├── qdrant_data/                # vector database built by store_index.py (committed)
├── src/
│   ├── helper.py               # XML loading, chunking, local embeddings
│   ├── retrieval.py            # query cleanup, topic selection, context building
│   └── prompt.py               # system prompt
├── templates/
│   └── chat.html
├── static/
│   ├── style.css
│   └── script.js
├── app.py                      # Flask app
├── store_index.py              # builds the vector database
├── test_search.py              # checks retrieval and scores without the web app
├── requirements.txt
├── .env                        # GROQ_API_KEY (never commit this)
└── .gitignore
```

---

## Setup

### 1. Clone and install

```bash
git clone https://github.com/R-snehal/MedicBot.git
cd MedicBot

python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # Linux / macOS

pip install -r requirements.txt
```

### 2. Environment variable

Create a `.env` file in the project root:

```env
GROQ_API_KEY=your_groq_api_key
```

That is the only key needed. Get one free at [console.groq.com](https://console.groq.com).

### 3. Get the dataset

1. Open the [MedlinePlus XML page](https://medlineplus.gov/xml.html) and download the **Health Topic XML** file (the zip version works).
2. Unzip it and save the XML as `Data/mplus_topics.xml`.

### 4. Build the vector database

```bash
python store_index.py
```

This prints the number of topics and chunks, downloads the embedding model on the first run (about 90 MB), and creates the `qdrant_data/` folder. Re-running it rebuilds the database from scratch.

### 5. (Optional) Check retrieval

```bash
python test_search.py
```

Relevant questions should score roughly 0.5 to 0.7. Unrelated questions score around 0.1 to 0.2. That gap is what the `MIN_SCORE` cutoff relies on.

### 6. Run

```bash
python app.py
```

Open http://127.0.0.1:8080

---

## Configuration

Settings at the top of `app.py`:

| Setting | Default | Meaning |
|---------|---------|---------|
| `MIN_SCORE` | `0.30` | Minimum similarity for a topic to be used. Raise it to make the bot stricter. |
| `CHUNKS_PER_QUERY` | `6` | Chunks fetched per search query. |
| `REWRITE_MODEL` | `openai/gpt-oss-20b` | Model used for the query-rewrite step. A smaller Groq model also works. |
| `CREATOR` | author name | Shown when someone asks who built the bot. |

Every question logs the search queries, the topics found with their scores, and the timing, so you can tune `MIN_SCORE` from real data.

---

## Deployment (Render)

1. Push the repo to GitHub, including the `qdrant_data/` folder. Do not push `.env`, `Data/` or `model_cache/`.
2. On Render, create a **Web Service** from the repo.
3. **Build command:**
   ```
   pip install -r requirements.txt && python -c "from src.helper import get_embeddings; get_embeddings()"
   ```
   The second part downloads the embedding model during the build.
4. **Start command:**
   ```
   gunicorn app:app --workers 1 --threads 4 --timeout 120
   ```
   Use **one worker**, because local Qdrant allows only one process to open the database.
5. **Environment variables:** `GROQ_API_KEY`, and `PYTHON_VERSION` matching your local Python.
6. Optional: point a free uptime monitor at `/health` every 5 minutes so the free instance doesn't sleep.

Free instances have limited memory. If the service restarts with out-of-memory errors, check the memory graph in the Render dashboard.

---

## Example questions

```
What causes migraines?
Explain type 2 diabetes
What does an A1C test measure?
Symptoms of dehydration
How is high blood pressure treated?
What causes hypertesion? Symptoms of migraines?     (typo + two questions)
Who are you?
```

Out-of-scope questions such as "who won the world cup" are refused.

---

## Design decisions and lessons

- **Why local Qdrant and local embeddings?** The first version used a free Qdrant Cloud cluster and the hosted Hugging Face embedding API. Free clusters are suspended and then deleted after inactivity, and the hosted API proved unreliable. Moving both into the project removed two points of failure.
- **Why MedlinePlus instead of a textbook?** The earlier version indexed a commercial medical encyclopedia PDF. MedlinePlus topic summaries are public domain, come as clean structured XML, and give every answer a real, linkable source.
- **Why 800-character chunks?** The MiniLM model only embeds roughly the first 256 tokens, so the earlier 1500-character chunks were partly invisible to the search.
- **Why put the topic title in every chunk?** A chunk from the middle of a summary no longer says what it is about. Adding the title and alternative names ("also called: hypertension") helps everyday-language searches find the right topic.
- **Why query rewriting?** Reading the logs showed that "hypertension" ranked Pulmonary Hypertension above High Blood Pressure, because that topic uses the word far more often. Rewriting to everyday terms and splitting multi-part questions fixed the cases I found.
- **Why send the whole topic to the LLM?** Topics are short, and the answer to a question is often in a neighbouring chunk of the same topic. Sending only the best chunk caused partial context and unnecessary "I don't know" replies.
- **Why a score cutoff?** Without it, vector search always returns something, and the LLM would answer from irrelevant text.

---

## Limitations

- Covers about 1,000 consumer-level health topics. It cannot answer questions about drug dosing, rare conditions, or anything not in MedlinePlus summaries.
- No conversation memory: each message is answered on its own, so follow-ups like "what are its symptoms?" don't work yet.
- Emergency handling currently relies on an instruction in the prompt, which the model can miss. There is no separate keyword safety check yet.
- Source chips list the topics given to the model, which may include one it did not use.
- No formal evaluation yet, so there are no accuracy numbers to report.
- Each question makes two Groq calls (rewrite and answer), which counts against free-tier rate limits.

---

## Roadmap

- Evaluation set (retrieval hit-rate and answer faithfulness) with before/after numbers
- Keyword-based emergency and crisis notice shown before the answer
- Conversation memory with follow-up question rewriting
- Streaming answers
- Rate limiting for public deployment
- More sources (for example CDC or NIH institute pages) and hybrid keyword + vector search

---

## Data source and attribution

Health information comes from [MedlinePlus.gov](https://medlineplus.gov), a service of the National Library of Medicine, National Institutes of Health. The topic summaries used here are public domain; other MedlinePlus content may be copyrighted and is not used. This project is not endorsed by or affiliated with the NLM.

---

## License

See the `LICENSE` file.

## Author

**Rishika Snehal**
B.Tech Computer Science Engineering (AI/ML)
GitHub: https://github.com/R-snehal