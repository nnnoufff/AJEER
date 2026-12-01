# Build context: repo root (see docker-compose.yml)
FROM python:3.11-slim
WORKDIR /app
COPY contracts /contracts
RUN pip install --no-cache-dir -e /contracts
COPY services/decision/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY services/decision /app
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
