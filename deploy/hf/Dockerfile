# AJEER backend in one Hugging Face Space (Docker SDK). Member 4.
# Build context: the folder make_space.py writes (contracts/, backend/<service>/, deploy files at the root).
# Four services in one container: vision, policy and decision on 127.0.0.1 only; the gateway is the one public port.
FROM python:3.11-slim

# Tesseract with Arabic + English (policy OCR); libgl/glib for OpenCV (vision).
RUN apt-get update \
 && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-ara tesseract-ocr-eng libgl1 libglib2.0-0 curl \
 && rm -rf /var/lib/apt/lists/*

# Hugging Face runs the container as user 1000.
RUN useradd -m -u 1000 user
ENV HOME=/home/user PATH=/home/user/.local/bin:$PATH PYTHONUNBUFFERED=1 \
    HF_HOME=/opt/hf_cache YOLO_CONFIG_DIR=/opt/yolo

# CPU torch first, so the other requirements do not pull the CUDA build.
RUN pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu

COPY contracts /srv/contracts
# Editable, as in the per-service images: the seed data is read from contracts/fixtures next to the package.
RUN pip install --no-cache-dir -e /srv/contracts
COPY backend/gateway/requirements.txt /tmp/req/gateway.txt
COPY backend/vision/requirements.txt backend/vision/requirements-model.txt /tmp/req/vision/
COPY backend/policy/requirements.txt backend/policy/requirements-ml.txt /tmp/req/policy/
COPY backend/decision/requirements.txt /tmp/req/decision.txt
RUN pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu \
      -r /tmp/req/gateway.txt -r /tmp/req/vision/requirements.txt -r /tmp/req/vision/requirements-model.txt \
      -r /tmp/req/policy/requirements.txt -r /tmp/req/policy/requirements-ml.txt -r /tmp/req/decision.txt \
      huggingface_hub

# Public models, downloaded once at build time: the embedding model (policy) and the car detector (vision filter).
RUN mkdir -p /opt/hf_cache /opt/yolo /opt/weights \
 && python -c "from sentence_transformers import SentenceTransformer as S; S('intfloat/multilingual-e5-base')" \
 && cd /opt/weights && python -c "from ultralytics import YOLO; YOLO('yolov8n.pt')" \
 && chown -R user:user /opt/hf_cache /opt/yolo /opt/weights

COPY backend /srv/backend
COPY start.sh fetch_assets.py /srv/
RUN mkdir -p /data && chown -R user:user /data /srv && chmod +x /srv/start.sh

USER user
WORKDIR /srv
EXPOSE 7860
CMD ["/srv/start.sh"]
