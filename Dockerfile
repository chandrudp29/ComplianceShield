FROM python:3.11-slim

WORKDIR /app

# System deps needed to compile spaCy's C extensions
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc g++ \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Download spaCy model at BUILD time, not runtime.
# This means startup is fast — model is baked into the image.
# Trade-off: image size ~1.5GB. Acceptable for on-prem enterprise deployment.
RUN python -m spacy download en_core_web_lg

COPY . .

# SQLite data dir — will be overridden by a volume mount in docker-compose
RUN mkdir -p /app/data

EXPOSE 8000 8501
