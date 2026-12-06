# Build context: repo root (see docker-compose.yml)
# Mock image (default): docker compose build vision
# Real model image:     docker compose build --build-arg WITH_MODEL=true vision
#                       then VISION_MOCK=false in .env and the weights at data/models/damage-seg.pt
FROM python:3.11-slim
ARG WITH_MODEL=false
WORKDIR /app
COPY contracts /contracts
RUN pip install --no-cache-dir -e /contracts
COPY backend/vision/requirements.txt backend/vision/requirements-model.txt ./
RUN pip install --no-cache-dir -r requirements.txt
RUN if [ "$WITH_MODEL" = "true" ]; then \
      apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/* && \
      pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu && \
      pip install --no-cache-dir -r requirements-model.txt ; \
    fi
COPY backend/vision /app
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
