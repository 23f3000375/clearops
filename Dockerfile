# Stage 1: Dependency Builder
FROM python:3.11-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /build
COPY backend/requirements.txt /build/requirements.txt
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir --prefix=/install -r /build/requirements.txt

# Stage 2: Hardened Production Runtime (Serves Unified FastAPI + Static Frontend)
FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=7860 \
    ENVIRONMENT=production \
    DATABASE_URL=sqlite:////data/clearops_unified.db

WORKDIR /workspace

RUN useradd -m -u 1000 appuser && \
    mkdir -p /data && \
    chown -R appuser:appuser /data /workspace

COPY --from=builder /install /usr/local
COPY --chown=appuser:appuser backend /workspace/backend
COPY --chown=appuser:appuser frontend /workspace/frontend

WORKDIR /workspace/backend
USER appuser

EXPOSE 7860

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request, sys; r = urllib.request.urlopen('http://127.0.0.1:7860/health/live', timeout=4); sys.exit(0 if r.status == 200 else 1)"

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
