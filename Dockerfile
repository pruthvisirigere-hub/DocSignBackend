FROM python:3.11-slim AS builder

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt


FROM python:3.11-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends libpq5 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --no-log-init appuser

COPY --from=builder /install /usr/local

WORKDIR /app
COPY . .
RUN chmod +x entry.sh && chown -R appuser:appuser /app

USER appuser

ENV DJANGO_SETTINGS_MODULE=docspace_core.settings \
    PYTHONUNBUFFERED=1

EXPOSE 8000

ENTRYPOINT ["./entry.sh"]
