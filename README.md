# MediBot: AI Medical Assistant

A Retrieval-Augmented Generation (RAG) chatbot that answers medical questions using a curated knowledge base instead of relying only on the LLM's memory. Built with Flask, LangChain, Qdrant Cloud and Groq.

**Live demo:** [add your Render link here]

> ⚠️ **Disclaimer:** MedicBot is an educational project. It is not a substitute for professional medical advice, diagnosis or treatment. Always consult a qualified healthcare provider.

---

## Features

- Answers grounded in retrieved context from a vector database (21,793+ indexed chunks)
- Fast inference using `openai/gpt-oss-20b` served through Groq
- Semantic search over the knowledge base with Qdrant Cloud
- Simple Flask web interface for chatting
- Deployed on Render

## Tech Stack

| Layer | Technology |
|---|---|
| Language | Python |
| Web framework | Flask |
| Orchestration | LangChain |
| Vector database | Qdrant Cloud |
| LLM | `openai/gpt-oss-20b` via Groq |
| Embeddings | Hugging Face embeddings (`HuggingFaceEndpointEmbeddings`) |
| Deployment | Render |

## How It Works

```
User question
     │
     ▼
Embed query ──► Qdrant similarity search ──► Top-k relevant chunks
                                                    │
                                                    ▼
                         Prompt = question + retrieved context
                                                    │
                                                    ▼
                                   Groq LLM (gpt-oss-20b)
                                                    │
                                                    ▼
                                     Answer shown in Flask UI
```

1. **Ingestion:** source documents are split into chunks, embedded, and stored in a Qdrant collection.
2. **Retrieval:** the user's question is embedded and the most similar chunks are fetched.
3. **Generation:** the chunks are passed to the LLM as context, and it generates a grounded answer.

## Project Structure

```
medicbot/
├── app.py              # Flask app and chat route
├── store_index.py      # Ingestion script: chunk, embed, upload to Qdrant
├── src/                # Helper modules (loaders, embeddings, prompts)
├── templates/          # HTML templates
├── static/             # CSS / JS
├── data/               # Source documents
├── requirements.txt
└── .env.example
```

> Adjust this tree to match your actual repo layout.

## Getting Started

### Prerequisites

- Python 3.10+
- A [Qdrant Cloud](https://cloud.qdrant.io/) cluster
- A [Groq](https://console.groq.com/) API key
- A [Hugging Face](https://huggingface.co/settings/tokens) access token

### Installation

```bash
git clone https://github.com/<your-username>/medicbot.git
cd medicbot
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### Environment Variables

Create a `.env` file in the project root:

```env
GROQ_API_KEY=your_groq_api_key
HUGGINGFACEHUB_API_TOKEN=your_hf_token
QDRANT_URL=https://your-cluster.qdrant.io
QDRANT_API_KEY=your_qdrant_api_key
QDRANT_COLLECTION=medicbot
```

### Build the Vector Index

Run the ingestion script once to create the Qdrant collection and upload the embedded chunks. Re-run it any time the collection is deleted or the data changes.

```bash
python store_index.py
```

### Run Locally

```bash
python app.py
```

Then open `http://localhost:5000`.

## Deployment (Render)

1. Push the repo to GitHub.
2. Create a new **Web Service** on Render and connect the repo.
3. Set the build command to `pip install -r requirements.txt`.
4. Set the start command to `gunicorn app:app`.
5. Add the environment variables from the section above in Render's dashboard.

## Troubleshooting

- **Empty or irrelevant answers:** the Qdrant collection may be missing. Re-run `store_index.py`.
- **Embedding errors:** check that your Hugging Face token is valid and the embedding endpoint is reachable.
- **Slow first response on Render:** free-tier services sleep when idle and take a moment to wake up.

## Roadmap

- [ ] Show source citations alongside each answer
- [ ] Add conversation memory for follow-up questions
- [ ] Add a retrieval evaluation set and report metrics
- [ ] Add safety guardrails for emergency symptoms
- [ ] Support uploading personal documents (e.g., reports)

## Author

**Rishika**
B.Tech CSE (AI/ML), VIT Bhopal
[LinkedIn](#) · [GitHub](#)

## License

Distributed under the MIT License. See `LICENSE` for details.
