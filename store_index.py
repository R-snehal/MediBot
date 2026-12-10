import os
from langchain_qdrant import QdrantVectorStore

from src.helper import load_medlineplus, text_split, get_embeddings

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
XML_PATH = os.path.join(BASE_DIR, "Data", "mplus_topics.xml")
DB_PATH = os.path.join(BASE_DIR, "qdrant_data")   # must match the path in app.py
COLLECTION_NAME = "MedicBot"

if not os.path.exists(XML_PATH):
    raise FileNotFoundError(
        f"Dataset not found at {XML_PATH}. Unzip the MedlinePlus file into Data/ "
        "and rename the XML to mplus_topics.xml"
    )

print("Loading MedlinePlus topics...")
docs = load_medlineplus(XML_PATH)
print(f"Topics: {len(docs)}")

print("Splitting into chunks...")
chunks = text_split(docs)
print(f"Chunks: {len(chunks)}")

print("Loading embedding model (first run downloads ~90 MB)...")
embeddings = get_embeddings()

print("Building vector database (this can take a few minutes)...")
QdrantVectorStore.from_documents(
    chunks,
    embedding=embeddings,
    path=DB_PATH,                    # local folder, no cloud account needed
    collection_name=COLLECTION_NAME,
    force_recreate=True,             # rebuild from scratch, no duplicate chunks
)

print(f"Done. Database saved in: {DB_PATH}")