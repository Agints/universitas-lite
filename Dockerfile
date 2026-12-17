FROM registry.access.redhat.com/ubi9/python-311:latest

USER 0

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY server.py db.py qti.py lti.py schema.postgres.sql /app/
COPY web /app/web

RUN mkdir -p /app/data \
    && chown -R 10001:0 /app \
    && chmod -R g=u /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UNIVERSITAS_DB_PATH=/app/data/universitas_lite.db

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)" || exit 1

USER 10001

CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000"]
