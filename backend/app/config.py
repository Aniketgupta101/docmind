import os
from pathlib import Path

from dotenv import load_dotenv

# Load backend/.env for local dev (no-op if the file is missing).
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

# Where Chroma persists its data inside the container.
# NOTE: on HF Spaces' free tier this directory is ephemeral and will be wiped
# on Space restart/rebuild unless you attach persistent storage.
CHROMA_PATH = os.getenv("CHROMA_PATH", "/data/chroma")
COLLECTION_NAME = os.getenv("CHROMA_COLLECTION", "documind")

EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")

CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "800"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "120"))
TOP_K = int(os.getenv("TOP_K", "5"))

# Groq's free tier (no credit card) is the default generation provider —
# swap to another OpenAI-compatible or Anthropic-style provider by editing
# generate_answer() in rag.py if you later want a paid model instead.
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
# Cheap + solid for RAG on Groq free/paid tiers (~10x cheaper than 70B).
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
