FROM python:3.11-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8765 \
    DEMO_MODE=true

COPY requirements.txt pyproject.toml ./
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src
COPY inspector ./inspector
COPY data/eval_manifest_v1.json ./data/eval_manifest_v1.json
COPY scripts/serve_inspector.py ./scripts/serve_inspector.py

RUN mkdir -p reports/private

EXPOSE 8765
CMD ["python", "scripts/serve_inspector.py"]
