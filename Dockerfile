# Rx-Isolate Dockerfile
# 处方AI「隔离舱」容器化部署

FROM python:3.11-slim

LABEL maintainer="Rx-Isolate Team"
LABEL description="处方AI「隔离舱」确认界面后端服务"

# Set working directory
WORKDIR /app

# Install system dependencies for OpenSSL and build tools
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Install Playwright for HTML report rendering (optional)
RUN pip install --no-cache-dir playwright && \
    playwright install chromium --with-deps

# Copy source code
COPY src/ ./src/
COPY config.yaml .
COPY data/ ./data/

# Create log directory
RUN mkdir -p /data/logs

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Environment variables
ENV PYTHONUNBUFFERED=1
ENV LOG_LEVEL=INFO

# Run the application
CMD ["uvicorn", "src.backend.main:app", "--host", "0.0.0.0", "--port", "8000"]