from src.helper import get_embeddings
from langchain_qdrant import QdrantVectorStore

db = QdrantVectorStore.from_existing_collection(
    embedding=get_embeddings(), path="qdrant_data", collection_name="MedicBot")

for q in ["high blood pressure", "why am I always tired", "what is A1C", "who won the world cup"]:
    print("\n", q)
    for doc, score in db.similarity_search_with_score(q, k=3):
        print(round(score, 3), doc.metadata["title"])

db.client.close()