"use client";

import { useState, useEffect, useCallback } from "react";

// In production this app is served by FastAPI from the same origin, so a
// relative path works. For local dev against a separately-running backend
// (e.g. `uvicorn` on :8000 while this runs on :3000), set
// NEXT_PUBLIC_API_BASE=http://localhost:8000 in a .env.local file.
const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "";

export default function Home() {
  const [documents, setDocuments] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState("");

  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [answer, setAnswer] = useState(null);
  const [askError, setAskError] = useState("");

  const loadDocuments = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}/api/documents`);
      if (res.ok) setDocuments(await res.json());
    } catch {
      // backend not reachable yet — leave the list empty rather than crash the UI
    }
  }, []);

  useEffect(() => {
    loadDocuments();
  }, [loadDocuments]);

  async function handleUpload(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setUploadError("");
    try {
      const formData = new FormData();
      formData.append("file", file);
      const res = await fetch(`${API_BASE}/api/upload`, { method: "POST", body: formData });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Upload failed");
      await loadDocuments();
    } catch (err) {
      setUploadError(err.message);
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  }

  async function handleDelete(docId) {
    await fetch(`${API_BASE}/api/documents/${docId}`, { method: "DELETE" });
    await loadDocuments();
  }

  async function handleAsk(e) {
    e.preventDefault();
    if (!question.trim()) return;
    setAsking(true);
    setAskError("");
    setAnswer(null);
    try {
      const res = await fetch(`${API_BASE}/api/query`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Query failed");
      setAnswer(data);
    } catch (err) {
      setAskError(err.message);
    } finally {
      setAsking(false);
    }
  }

  return (
    <main style={{ maxWidth: 760, margin: "0 auto", padding: "40px 20px" }}>
      <h1 style={{ fontSize: 28, marginBottom: 4 }}>DocuMind</h1>
      <p style={{ color: "#9aa0a6", marginTop: 0 }}>
        RAG-powered PDF Q&amp;A with cited sources.
      </p>

      <section style={{ marginTop: 32 }}>
        <h2 style={{ fontSize: 16, textTransform: "uppercase", letterSpacing: 0.5, color: "#9aa0a6" }}>
          Documents
        </h2>
        <label
          style={{
            display: "inline-block",
            padding: "10px 16px",
            border: "1px solid #333",
            borderRadius: 8,
            cursor: "pointer",
            background: "#16181c",
          }}
        >
          {uploading ? "Uploading…" : "Upload a PDF"}
          <input type="file" accept="application/pdf" onChange={handleUpload} style={{ display: "none" }} disabled={uploading} />
        </label>
        {uploadError && <p style={{ color: "#ff6b6b" }}>{uploadError}</p>}

        <ul style={{ listStyle: "none", padding: 0, marginTop: 16 }}>
          {documents.length === 0 && <li style={{ color: "#666" }}>No documents uploaded yet.</li>}
          {documents.map((doc) => (
            <li
              key={doc.doc_id}
              style={{ display: "flex", justifyContent: "space-between", padding: "8px 0", borderBottom: "1px solid #222" }}
            >
              <span>
                {doc.filename} <span style={{ color: "#666" }}>({doc.num_chunks} chunks)</span>
              </span>
              <button onClick={() => handleDelete(doc.doc_id)} style={{ background: "none", border: "none", color: "#ff6b6b", cursor: "pointer" }}>
                remove
              </button>
            </li>
          ))}
        </ul>
      </section>

      <section style={{ marginTop: 40 }}>
        <h2 style={{ fontSize: 16, textTransform: "uppercase", letterSpacing: 0.5, color: "#9aa0a6" }}>
          Ask a question
        </h2>
        <form onSubmit={handleAsk} style={{ display: "flex", gap: 8 }}>
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="What does the document say about…?"
            style={{ flex: 1, padding: 10, borderRadius: 8, border: "1px solid #333", background: "#111", color: "#eee" }}
          />
          <button
            type="submit"
            disabled={asking || documents.length === 0}
            style={{ padding: "10px 20px", borderRadius: 8, border: "none", background: "#3b82f6", color: "#fff", cursor: "pointer" }}
          >
            {asking ? "Thinking…" : "Ask"}
          </button>
        </form>
        {askError && <p style={{ color: "#ff6b6b" }}>{askError}</p>}

        {answer && (
          <div style={{ marginTop: 20, padding: 16, background: "#111418", borderRadius: 8 }}>
            <p style={{ whiteSpace: "pre-wrap", lineHeight: 1.6 }}>{answer.answer}</p>
            {answer.sources?.length > 0 && (
              <div style={{ marginTop: 16, fontSize: 13, color: "#9aa0a6" }}>
                <strong>Sources</strong>
                <ul>
                  {answer.sources.map((s) => (
                    <li key={s.index}>
                      [{s.index}] {s.filename}, page {s.page} — similarity {s.score}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </section>
    </main>
  );
}
