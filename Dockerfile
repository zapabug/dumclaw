# Dumclaw v2 - Dockerfile
# Local-first AI agent platform

FROM python:3.13-slim

LABEL maintainer="Dumclaw Team"
LABEL description="Local-first AI agent platform with Nostr integration"

# Prevent Python from writing pyc files
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    git \
    && rm -rf /var/lib/apt/lists/*

# Copy application files
COPY src/ ./src/
COPY skills/ ./skills/
COPY pyproject.toml ./

# Install Python dependencies
RUN pip install --no-cache-dir -e .

# Create non-root user
RUN useradd -m -u 1000 -s /bin/bash dumclaw && \
    mkdir -p /app/data /app/skills /app/logs && \
    chown -R dumclaw:dumclaw /app

# Switch to non-root user
USER dumclaw

# Environment variables
ENV DUMCLAW_DATA_DIR=/app/data
ENV DUMCLAW_SKILLS_DIR=/app/skills
ENV PYTHONPATH=/app/src
ENV PATH=/app/bin:$PATH

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Default command
CMD ["dumclaw", "start"]

# Expose ports
EXPOSE 8000 11434
