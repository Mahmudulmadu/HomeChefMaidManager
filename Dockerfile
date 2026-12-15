# HomeChef AI: one image that serves the web app and the API.
# Build:  docker build -t homechef .
# Run:    docker run --rm -p 8000:8000 homechef   (fake-AI mode)

# --- 1. Build the web app (Next.js static export) ---------------------------
FROM node:22-alpine AS web
WORKDIR /web
COPY apps/web/package.json apps/web/package-lock.json ./
RUN npm ci
COPY apps/web/ ./
RUN npm run build

# --- 2. API image ------------------------------------------------------------
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
COPY apps/api/pyproject.toml apps/api/README.md ./
COPY apps/api/src ./src
RUN pip install .
COPY --from=web /web/out ./static

RUN useradd --create-home --uid 10001 homechef && mkdir -p /data && chown homechef /data
USER homechef

# SQLite lives in /data: it is reset to the demo data whenever the container is replaced.
ENV STATIC_DIR=/app/static \
    DATABASE_URL=sqlite:////data/homechef.db \
    PORT=8000
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn homechef.main:app --host 0.0.0.0 --port ${PORT}"]
