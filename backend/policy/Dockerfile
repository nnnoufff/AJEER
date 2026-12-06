# Build context: repo root (see docker-compose.yml)
FROM python:3.11-slim
WORKDIR /app
# Tesseract OCR with Arabic + English data (scanned policies)
RUN apt-get update \
 && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-ara tesseract-ocr-eng \
 && rm -rf /var/lib/apt/lists/*
COPY contracts /contracts
RUN pip install --no-cache-dir -e /contracts
COPY backend/policy/requirements.txt backend/policy/requirements-ml.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
 && pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu -r requirements-ml.txt
COPY backend/policy /app
# Index and model cache live on the shared /data volume (git-ignored), so they survive rebuilds.
ENV POLICY_INDEX_DIR=/data/policy_index \
    HF_HOME=/data/hf_cache \
    EMBEDDING_MODEL=intfloat/multilingual-e5-base
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
