FROM python:3.13-slim
WORKDIR /app
COPY requirements-server.txt .
RUN pip install --no-cache-dir -r requirements-server.txt
COPY server.py http_app.py shop_db.py ./
RUN useradd --system --uid 10001 app
USER app
EXPOSE 8000
# SHOP_ISSUER, SHOP_JWKS_URL, SHOP_RESOURCE, SHOP_HOSTS and SHOP_STATE_KEY come from the platform.
# Keep SHOP_STATE_KEY in its secret store.
CMD ["uvicorn", "http_app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
