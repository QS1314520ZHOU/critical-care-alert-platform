# --- Build stage ---
FROM python:3.12-slim AS builder

WORKDIR /build
COPY pyproject.toml ./
RUN pip install --no-cache-dir --upgrade pip && pip install --no-cache-dir build
COPY src/ src/
RUN python -m build --wheel --outdir /build/dist

# --- Production stage ---
FROM python:3.12-slim AS production

LABEL maintainer="critical-care-alert-platform"
LABEL description="全院危重症早期预警与临床协同平台"

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd -r ccalert && useradd -r -g ccalert -d /app -s /sbin/nologin ccalert

WORKDIR /app
COPY --from=builder /build/dist/*.whl /tmp/
RUN pip install --no-cache-dir /tmp/*.whl && rm -rf /tmp/*.whl

# Copy static files
COPY src/ccalert/web/ /app/web/ || true

RUN chown -R ccalert:ccalert /app
USER ccalert

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    CCALERT_DEMO_MODE=false

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

CMD ["python", "-m", "uvicorn", "ccalert.api.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
