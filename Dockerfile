# Dockerfile
# Uses Chromium/Firefox/WebKit preinstalled — no runtime "playwright install" needed
FROM mcr.microsoft.com/playwright/python:v1.47.0-jammy

ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install Python deps first for better layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy project
COPY . .

# Default CMD is overridden by docker-compose per service
