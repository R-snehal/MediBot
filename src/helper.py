import os
import re
import html
import xml.etree.ElementTree as ET

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from fastembed import TextEmbedding

# Project root = one folder above src/. Used so the model cache always
# lands in the same place, no matter where you run the script from.
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def clean_html(text):
    """full-summary contains HTML; convert it to plain text."""
    text = re.sub(r"</?(p|ul|ol|br)[^>]*>", "\n", text)
    text = re.sub(r"<li[^>]*>", "\n- ", text)
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"\n\s*\n+", "\n\n", html.unescape(text)).strip()


def load_medlineplus(xml_path):
    """One health topic = one Document, with title and URL kept as metadata."""
    root = ET.parse(xml_path).getroot()
    docs = []
    for topic in root.iter("health-topic"):
        if topic.get("language") != "English":
            continue
        body = clean_html(topic.findtext("full-summary") or "")
        if len(body) < 100:          # skips topics with no real summary
            continue
        aliases = [a.text for a in topic.findall("also-called") if a.text]
        docs.append(Document(
            page_content=body,
            metadata={
                "source": "MedlinePlus",
                "title": topic.get("title"),
                "url": topic.get("url"),
                "also_called": ", ".join(aliases),
            },
        ))
    return docs


def text_split(docs):
    splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100)
    chunks = splitter.split_documents(docs)
    # Put the topic name inside every chunk so a chunk from the middle
    # of a summary still "knows" what it is about.
    for c in chunks:
        header = c.metadata["title"]
        if c.metadata["also_called"]:
            header += f" (also called: {c.metadata['also_called']})"
        c.page_content = f"{header}\n{c.page_content}"
    return chunks


class MiniLMEmbeddings(Embeddings):
    """Runs all-MiniLM-L6-v2 locally with FastEmbed (no API, no token)."""

    def __init__(self):
        self.model = TextEmbedding(
            "sentence-transformers/all-MiniLM-L6-v2",
            cache_dir=os.path.join(BASE_DIR, "model_cache"),
        )

    def embed_documents(self, texts):
        return [v.tolist() for v in self.model.embed(texts)]

    def embed_query(self, text):
        return next(iter(self.model.embed([text]))).tolist()


def get_embeddings():
    return MiniLMEmbeddings()