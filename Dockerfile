# Dockerfile
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=7860

WORKDIR /app

# System deps (resource limits & timezone)
RUN apt-get update && apt-get install -y --no-install-recommends \
    tzdata build-essential && \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt /app/
RUN python -m pip install --upgrade pip && pip install -r requirements.txt

COPY src/ /app/src/
COPY ui.py /app/ui.py
COPY README.md /app/README.md

EXPOSE 7860
CMD ["sh", "-lc", "streamlit run ui.py --server.port $PORT --server.address 0.0.0.0"]
