FROM python:3.11-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 PORT=8765 \
    DEMO_MODE=true \
    MAX_GLOBAL_LIVE_CALLS=100

COPY requirements.txt pyproject.toml ./
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src
COPY inspector ./inspector
COPY data/eval_manifest_v1.json ./data/eval_manifest_v1.json
COPY data/fixtures/tiruppur_po_B17.pdf ./data/fixtures/tiruppur_po_B17.pdf
COPY data/fixtures/tiruppur_po_B17_extracted.json ./data/fixtures/tiruppur_po_B17_extracted.json
COPY scripts/serve_inspector.py ./scripts/serve_inspector.py

RUN mkdir -p reports/private && chown nobody reports/private
USER nobody

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ.get('PORT', '8765') + '/health', timeout=3)" || exit 1

EXPOSE 8765
CMD ["python", "scripts/serve_inspector.py"]
