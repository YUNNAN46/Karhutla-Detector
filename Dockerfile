FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && \
    adduser --disabled-password --gecos '' appuser && \
    mkdir -p /app/data /app/credentials && \
    chown appuser /app/data /app/credentials
COPY app/ ./app/
USER appuser
CMD ["python", "-m", "app.main"]
