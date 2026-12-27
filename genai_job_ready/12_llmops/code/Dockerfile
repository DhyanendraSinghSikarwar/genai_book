FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 LEDGER=/data/ledger.db
WORKDIR /srv
# Dependencies first: this layer is reused until the requirements change.
COPY requirements-runtime.txt .
# The optional "ca" secret is for company networks with their own certificate authority.
RUN --mount=type=secret,id=ca \
    if [ -f /run/secrets/ca ]; then export PIP_CERT=/run/secrets/ca; fi; \
    pip install --no-cache-dir -r requirements-runtime.txt
COPY app app
RUN useradd --uid 10001 --no-create-home appuser && mkdir /data && chown appuser /data
USER 10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s \
  CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"]
# One worker per container; scale with more containers.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
