FROM ghcr.io/astral-sh/uv:0.11.16 AS uv
FROM python:3.12-slim AS runtime
COPY --from=uv /uv /usr/local/bin/uv
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
ENV TEMP_STORAGE_PATH=/app/storage/temp
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/playwright
# Playwright's bundled Node needs libatomic before its dependency installer can start.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libatomic1 \
    && .venv/bin/playwright install --with-deps chromium \
    && chmod -R a+rX /opt/playwright \
    && rm -rf /var/lib/apt/lists/*
COPY ocr-models.json ./
COPY scripts/fetch_ocr_models.py ./scripts/fetch_ocr_models.py
RUN .venv/bin/python scripts/fetch_ocr_models.py
COPY app ./app
COPY alembic.ini ./alembic.ini
COPY migrations ./migrations
RUN groupadd --system app && useradd --system --gid app --home-dir /app app
RUN mkdir -p /app/storage/temp && chown -R app:app /app/storage && chmod 700 /app/storage/temp
USER app
EXPOSE 8000
CMD [".venv/bin/uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
