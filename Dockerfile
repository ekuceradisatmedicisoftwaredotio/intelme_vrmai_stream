# syntax=docker/dockerfile:1
FROM python:3.11-slim as base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies (cached layer)
COPY requirements_mvp.txt /app/
RUN pip install --no-cache-dir -r requirements_mvp.txt

# Development stage for faster builds
FROM base as development

# Copy application code (changes frequently)
COPY pyproject.toml /app/
COPY src /app/src
COPY scripts/run_api.sh /app/scripts/run_api.sh
RUN chmod +x /app/scripts/run_api.sh

# Production stage
FROM base as production

# Copy application code
COPY pyproject.toml /app/
COPY src /app/src
COPY scripts/run_api.sh /app/scripts/run_api.sh
RUN chmod +x /app/scripts/run_api.sh

# Create non-root user
RUN addgroup --system app && adduser --system --ingroup app --no-create-home app && \
    mkdir -p /app && chown -R app:app /app

# Drop privileges
USER app

EXPOSE 8000
CMD ["uvicorn", "src.app.api_gateway:app", "--host", "0.0.0.0", "--port", "8000", "--timeout-graceful-shutdown", "30"]

# Default to production stage
FROM production