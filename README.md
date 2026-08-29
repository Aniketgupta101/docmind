---
title: DocuMind
emoji: 📄
colorFrom: blue
colorTo: gray
sdk: docker
app_port: 7860
pinned: false
---

# DocuMind — RAG Document Q&A

Upload a PDF, ask questions about it, get answers with page-cited sources.

**Stack:** FastAPI backend, Next.js frontend (static export served by FastAPI),
LangChain (PDF loading + chunking), sentence-transformers embeddings, ChromaDB
vector store, Groq (Llama 3.3 70B) for answer generation.

## Required secret

This Space needs a `GROQ_API_KEY` set under Space settings → Repository
secrets. Get one free, no credit card, at https://console.groq.com. Without
it, uploads and retrieval still work, but `/api/query` will return a 400
explaining the key is missing.

**Free tier means rate-limited, not unlimited.** As of mid-2026, Groq's free
tier for Llama 3.3 70B is roughly 30 requests/minute and 1,000 requests/day
per organization (their published limits — check console.groq.com for the
current numbers, these change). Fine for a demo or a handful of real users;
you'll see 429s if this gets real concurrent traffic. If quality matters more
than cost once you're past prototyping, swap `generate_answer()` in
`backend/app/rag.py` back to a paid provider (Anthropic, OpenAI) — it's a
~15-line function, isolated on purpose.

## Known limitation

Chroma's data directory (`/data/chroma`) is ephemeral on HF Spaces' free
tier — uploaded documents are lost when the Space restarts or rebuilds.
Enable persistent storage in Space settings if you need documents to survive
restarts.

## Local development

Backend:
```bash
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
export GROQ_API_KEY=gsk_...
uvicorn app.main:app --reload --port 8000
```

Frontend (separate terminal):
```bash
cd frontend
npm install
echo "NEXT_PUBLIC_API_BASE=http://localhost:8000" > .env.local
npm run dev
```

## Deploying to Hugging Face Spaces

```bash
# from the repo root, after creating an empty Docker Space on huggingface.co
git remote add hf https://huggingface.co/spaces/<your-username>/documind
git push hf main
```

Then add `GROQ_API_KEY` under the Space's Settings → Repository secrets
and the Space will rebuild automatically.
