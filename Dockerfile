# --- Stage 1: build the Next.js frontend as a static export -----------------
FROM node:20-alpine AS frontend-build
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm install
COPY frontend/ .
RUN npm run build
# Output lands in /app/frontend/out (see next.config.mjs: output: "export")

# --- Stage 2: Python backend, serving the API + the built frontend ----------
FROM python:3.11-slim
WORKDIR /app

# /data is where Chroma persists its collection. HF Spaces' persistent
# storage (if you enable it) mounts here too. chmod 777 is deliberately loose
# because the exact UID the container runs as varies by host — tighten this
# if you're running somewhere you control the UID.
RUN mkdir -p /data/chroma && chmod -R 777 /data

COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/app ./app
COPY --from=frontend-build /app/frontend/out ./static

ENV CHROMA_PATH=/data/chroma
ENV PORT=7860
EXPOSE 7860

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "7860"]
