FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=7860 \
    ZUGZWANG_DATA_DIR=/app/data \
    ZUGZWANG_MULTIUSER=1

WORKDIR /app

# Copy lightweight web requirements first for layer caching
COPY requirements-web.txt ./
RUN pip install --no-cache-dir -r requirements-web.txt

# Copy core backend, web server, and brand mark
COPY src ./src
COPY web ./web
COPY docs/images/logo-mark.png ./web/static/logo-mark.png

RUN mkdir -p /app/data && chmod 777 /app/data

EXPOSE 7860

CMD ["python", "-m", "web.app"]
