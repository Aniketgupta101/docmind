import os
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .rag import ingest_pdf, list_documents, delete_document, retrieve, generate_answer, RAGError
from .config import TOP_K

app = FastAPI(title="DocuMind API")

# Same-origin in production (FastAPI serves the frontend build), but keep CORS
# open for local dev where the Next.js dev server runs on a different port.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class QueryRequest(BaseModel):
    question: str
    doc_id: str | None = None
    top_k: int = TOP_K


@app.post("/api/upload")
async def upload_document(file: UploadFile = File(...)):
    if file.content_type != "application/pdf":
        raise HTTPException(400, "Only PDF files are supported.")
    contents = await file.read()
    try:
        result = ingest_pdf(contents, file.filename)
    except RAGError as e:
        raise HTTPException(400, str(e))
    return result


@app.get("/api/documents")
async def get_documents():
    return list_documents()


@app.delete("/api/documents/{doc_id}")
async def remove_document(doc_id: str):
    removed = delete_document(doc_id)
    if removed == 0:
        raise HTTPException(404, "No chunks found for that document id.")
    return {"doc_id": doc_id, "chunks_removed": removed}


@app.post("/api/query")
async def query(req: QueryRequest):
    if not req.question.strip():
        raise HTTPException(400, "Question cannot be empty.")
    try:
        retrieved = retrieve(req.question, top_k=req.top_k, doc_id=req.doc_id)
        result = generate_answer(req.question, retrieved)
    except RAGError as e:
        raise HTTPException(400, str(e))
    return result


@app.get("/api/health")
async def health():
    return {"status": "ok"}


# --- Serve the built Next.js static export -----------------------------
# frontend/out is produced by `next build` with `output: 'export'` and copied
# into ./static by the Dockerfile. This block is skipped gracefully in local
# dev if that directory doesn't exist yet (run the Next.js dev server instead).
STATIC_DIR = os.path.join(os.path.dirname(__file__), "..", "static")

if os.path.isdir(STATIC_DIR):
    app.mount("/_next", StaticFiles(directory=os.path.join(STATIC_DIR, "_next")), name="next-assets")

    @app.get("/{full_path:path}")
    async def serve_frontend(full_path: str):
        candidate = os.path.join(STATIC_DIR, full_path)
        if os.path.isfile(candidate):
            return FileResponse(candidate)
        # Next.js static export writes page routes as <route>.html
        html_candidate = os.path.join(STATIC_DIR, f"{full_path}.html".lstrip("/"))
        if os.path.isfile(html_candidate):
            return FileResponse(html_candidate)
        return FileResponse(os.path.join(STATIC_DIR, "index.html"))
