"""
Core RAG pipeline for DocuMind.

Ingestion:  PDF -> LangChain PyPDFLoader -> RecursiveCharacterTextSplitter -> chunks
Embedding:  sentence-transformers (all-MiniLM-L6-v2), stored in a persistent Chroma collection
Retrieval:  embed the question, similarity search against Chroma
Generation: retrieved chunks + question -> Anthropic Claude -> answer with cited chunk ids
"""

import os
import uuid
import tempfile
from typing import List, Dict, Any

import chromadb
from chromadb.utils import embedding_functions
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from groq import Groq

from .config import (
    CHROMA_PATH,
    COLLECTION_NAME,
    EMBEDDING_MODEL,
    CHUNK_SIZE,
    CHUNK_OVERLAP,
    TOP_K,
    GROQ_API_KEY,
    GROQ_MODEL,
)

# --- Embedding + vector store setup -----------------------------------------

_embedding_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
    model_name=EMBEDDING_MODEL
)

_client = chromadb.PersistentClient(path=CHROMA_PATH)

_collection = _client.get_or_create_collection(
    name=COLLECTION_NAME,
    embedding_function=_embedding_fn,
    metadata={"hnsw:space": "cosine"},
)

_splitter = RecursiveCharacterTextSplitter(
    chunk_size=CHUNK_SIZE,
    chunk_overlap=CHUNK_OVERLAP,
    separators=["\n\n", "\n", ". ", " ", ""],
)

_groq_client = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None


class RAGError(Exception):
    pass


def ingest_pdf(file_bytes: bytes, filename: str) -> Dict[str, Any]:
    """Extract text from a PDF, chunk it, embed the chunks, and store them."""
    if not file_bytes:
        raise RAGError("Uploaded file is empty.")

    doc_id = str(uuid.uuid4())[:8]

    # PyPDFLoader needs a file path, so write to a temp file first.
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp.write(file_bytes)
        tmp_path = tmp.name

    try:
        loader = PyPDFLoader(tmp_path)
        pages = loader.load()  # one LangChain Document per page, with .metadata["page"]
    except Exception as e:
        raise RAGError(f"Could not parse PDF: {e}")
    finally:
        os.unlink(tmp_path)

    if not pages:
        raise RAGError("No extractable text found in this PDF (it may be scanned images).")

    chunks = _splitter.split_documents(pages)
    if not chunks:
        raise RAGError("PDF text could not be split into chunks.")

    ids, texts, metadatas = [], [], []
    for i, chunk in enumerate(chunks):
        chunk_id = f"{doc_id}-{i}"
        ids.append(chunk_id)
        texts.append(chunk.page_content)
        metadatas.append(
            {
                "doc_id": doc_id,
                "filename": filename,
                "page": chunk.metadata.get("page", 0) + 1,  # 1-indexed for humans
                "chunk_index": i,
            }
        )

    _collection.add(ids=ids, documents=texts, metadatas=metadatas)

    return {"doc_id": doc_id, "filename": filename, "num_chunks": len(chunks)}


def list_documents() -> List[Dict[str, Any]]:
    """Return distinct ingested documents with chunk counts."""
    data = _collection.get(include=["metadatas"])
    seen: Dict[str, Dict[str, Any]] = {}
    for meta in data["metadatas"]:
        did = meta["doc_id"]
        if did not in seen:
            seen[did] = {"doc_id": did, "filename": meta["filename"], "num_chunks": 0}
        seen[did]["num_chunks"] += 1
    return list(seen.values())


def delete_document(doc_id: str) -> int:
    """Delete all chunks belonging to a document. Returns number of chunks removed."""
    existing = _collection.get(where={"doc_id": doc_id}, include=[])
    ids = existing["ids"]
    if ids:
        _collection.delete(ids=ids)
    return len(ids)


def retrieve(question: str, top_k: int = TOP_K, doc_id: str | None = None) -> List[Dict[str, Any]]:
    if _collection.count() == 0:
        raise RAGError("No documents have been uploaded yet.")

    where = {"doc_id": doc_id} if doc_id else None
    results = _collection.query(
        query_texts=[question],
        n_results=min(top_k, _collection.count()),
        where=where,
    )

    retrieved = []
    for text, meta, dist in zip(
        results["documents"][0], results["metadatas"][0], results["distances"][0]
    ):
        retrieved.append(
            {
                "text": text,
                "filename": meta["filename"],
                "page": meta["page"],
                "score": round(1 - dist, 4),  # cosine distance -> similarity
            }
        )
    return retrieved


def generate_answer(question: str, retrieved: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not _groq_client:
        raise RAGError(
            "GROQ_API_KEY is not set. Get a free key at console.groq.com and add it "
            "as an environment variable (or an HF Space secret) to enable answer "
            "generation. Note: Groq's free tier is rate-limited (not unlimited) — "
            "expect 429s under sustained concurrent use."
        )

    context_blocks = []
    for i, r in enumerate(retrieved):
        context_blocks.append(
            f"[{i+1}] (source: {r['filename']}, page {r['page']})\n{r['text']}"
        )
    context = "\n\n".join(context_blocks)

    system_prompt = (
        "You answer questions using ONLY the numbered source excerpts provided. "
        "Cite sources inline using their bracket numbers, e.g. [1], [2]. "
        "If the excerpts don't contain enough information to answer, say so plainly "
        "instead of guessing."
    )
    user_prompt = f"Source excerpts:\n\n{context}\n\nQuestion: {question}"

    response = _groq_client.chat.completions.create(
        model=GROQ_MODEL,
        max_tokens=1024,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )

    answer_text = response.choices[0].message.content

    sources = [
        {"index": i + 1, "filename": r["filename"], "page": r["page"], "score": r["score"]}
        for i, r in enumerate(retrieved)
    ]

    return {"answer": answer_text, "sources": sources}
