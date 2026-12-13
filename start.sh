
#!/bin/bash
set -e

MODEL="${OLLAMA_MODEL:-smollm2:135m}"

ollama serve > /tmp/ollama.log 2>&1 &

READY=0

for i in $(seq 1 60); do
    if curl -fsS http://127.0.0.1:11434/api/tags >/dev/null; then
        READY=1
        break
    fi
    sleep 2
done

if [ "$READY" -ne 1 ]; then
    cat /tmp/ollama.log
    exit 1
fi

ollama pull "$MODEL"

exec uvicorn main:app --host 0.0.0.0 --port "${PORT:-10000}" --workers 1
