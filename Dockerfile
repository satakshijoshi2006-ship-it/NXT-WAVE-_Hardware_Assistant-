
FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    curl \
    ca-certificates \
    pciutils \
    util-linux \
    procps \
    dmidecode \
    bash \
    zstd \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL https://ollama.com/install.sh | sh

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV OLLAMA_HOST=127.0.0.1:11434
ENV OLLAMA_URL=http://127.0.0.1:11434
ENV OLLAMA_MODEL=smollm2:135m
ENV OLLAMA_MODELS=/var/data/ollama
ENV OLLAMA_MAX_LOADED_MODELS=1
ENV OLLAMA_NUM_PARALLEL=1
ENV OLLAMA_MAX_QUEUE=1

EXPOSE 10000

RUN chmod +x /app/start.sh

CMD ["/bin/bash", "/app/start.sh"]
