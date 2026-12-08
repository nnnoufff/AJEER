#!/usr/bin/env bash
# Start the AJEER backend in one Hugging Face Space. Member 4.
# vision :8101, policy :8102, decision :8103 listen on 127.0.0.1 only; the gateway is public on $PORT (7860).
# Space secrets: DATABASE_URL (Postgres, e.g. Neon), JWT_SECRET, LLM_API_KEY, HF_TOKEN + AJEER_ASSETS_REPO.
set -euo pipefail
# --ws none: no service uses websockets, and uvicorn 0.32 fails to start with newer websockets releases.
cd /srv

if [ -z "${JWT_SECRET:-}" ] || [ "${JWT_SECRET}" = "change-me" ]; then
  echo "JWT_SECRET is not set: add a long random value in the Space secrets." >&2
  exit 1
fi
if [ -z "${DATABASE_URL:-}" ]; then
  echo "WARNING: DATABASE_URL is not set: using SQLite in the container, wiped at every restart." >&2
  export DATABASE_URL="sqlite:////data/ajeer.db"
fi

# The damage model and the policy index come from a private Hugging Face repo (never from GitHub).
python /srv/fetch_assets.py

export MOCK=false
mkdir -p /data/photos

# Vision: the damage model + the car detector baked into the image. Photos are read from /data.
(cd /srv/backend/vision && \
  VISION_MODEL_PATH=/data/models/damage-seg.pt VISION_PHOTO_ROOT=/data \
  VISION_CAR_MODEL="$( [ -f /opt/weights/yolov8n.pt ] && echo /opt/weights/yolov8n.pt || echo yolov8n.pt )" \
  PYTHONPATH=. exec uvicorn app.main:app --ws none --host 127.0.0.1 --port 8101) &

# Policy: no LLM here (the only LLM is the gateway agent), the embedding model from the image cache, offline.
(cd /srv/backend/policy && \
  LLM_API_KEY= HF_HUB_OFFLINE=1 EMBEDDING_MODEL=intfloat/multilingual-e5-base POLICY_INDEX_DIR=/data/policy_index \
  PYTHONPATH=. exec uvicorn app.main:app --ws none --host 127.0.0.1 --port 8102) &

(cd /srv/backend/decision && PYTHONPATH=. exec uvicorn app.main:app --ws none --host 127.0.0.1 --port 8103) &

# The Space's disk is not kept across restarts: keep a copy of every photo in the database (PHOTO_DB_COPY).
cd /srv/backend/gateway
export VISION_URL=http://127.0.0.1:8101 POLICY_URL=http://127.0.0.1:8102 DECISION_URL=http://127.0.0.1:8103 \
       PHOTO_DIR=/data/photos PHOTO_DB_COPY="${PHOTO_DB_COPY:-true}" PYTHONPATH=.
exec uvicorn app.main:app --ws none --host 0.0.0.0 --port "${PORT:-7860}" --proxy-headers --forwarded-allow-ips='*'
