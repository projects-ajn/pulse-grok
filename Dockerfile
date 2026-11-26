FROM python:3.12-slim
WORKDIR /app
COPY src/ ./src/
ENV PYTHONPATH=/app/src \
    PULSE_INTERVAL=10
CMD ["python", "-m", "pulse.ingest"]
