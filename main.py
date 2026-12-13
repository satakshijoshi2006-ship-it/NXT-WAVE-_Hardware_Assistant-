
import json
import os
from pathlib import Path
from typing import Any

import requests
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from hardware import (
    get_cpu_info,
    get_memory_info,
    get_storage_info,
    get_gpu_info,
    get_motherboard_memory_info,
    get_all_hardware,
)

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "smollm2:135m")

app = FastAPI(title="Hardware Q&A Assistant", version="1.0.0")

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    history: list[dict[str, Any]] = Field(default_factory=list)


def get_relevant_hardware(question: str) -> dict[str, Any]:
    text = question.lower()

    if any(word in text for word in ["cpu", "processor", "core", "thread", "architecture"]):
        return {"cpu": get_cpu_info()}

    if any(word in text for word in ["ram", "memory", "dimm"]):
        return {
            "memory": get_memory_info(),
            "motherboard_memory": get_motherboard_memory_info()
        }

    if any(word in text for word in ["storage", "disk", "ssd", "hdd", "nvme"]):
        return {"storage": get_storage_info()}

    if any(word in text for word in ["gpu", "graphics", "graphic card", "display"]):
        return {"gpu": get_gpu_info()}

    if any(word in text for word in ["motherboard", "upgrade", "compatible", "slot"]):
        return get_all_hardware()

    return get_all_hardware()


def create_prompt(question: str, history: list[dict[str, Any]], hardware: dict[str, Any]) -> str:
    conversation = []

    for item in history[-4:]:
        role = item.get("role")
        content = item.get("content", "")

        if role in ("user", "assistant") and isinstance(content, str):
            conversation.append(f"{role.upper()}: {content[:500]}")

    history_text = "\n".join(conversation)

    return f"""You are a hardware question-answering assistant.

Answer using only the hardware information provided below.
Never invent specifications or claim unavailable information is known.
If a value is missing, say that it is unavailable.
Explain technical terms in simple language.
Keep the answer concise and useful.
For upgrade questions, distinguish installed memory, detected slots and maximum supported capacity.
Do not claim compatibility unless the supplied information proves it.

HARDWARE INFORMATION:
{json.dumps(hardware, default=str)}

CONVERSATION:
{history_text}

USER QUESTION:
{question}

ANSWER:"""


@app.get("/")
def home():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health():
    try:
        response = requests.get(f"{OLLAMA_URL}/api/tags", timeout=5)
        response.raise_for_status()
        models = response.json().get("models", [])
        model_available = any(
            item.get("name", "").split(":")[0] == OLLAMA_MODEL.split(":")[0]
            for item in models
        )

        return {
            "status": "ok",
            "ollama_connected": True,
            "model": OLLAMA_MODEL,
            "model_available": model_available,
            "detail": "Ollama connected" if model_available else "Ollama connected, configured model not found"
        }

    except requests.RequestException as exc:
        return {
            "status": "error",
            "ollama_connected": False,
            "model": OLLAMA_MODEL,
            "detail": str(exc)
        }


@app.get("/api/system/summary")
def system_summary():
    try:
        return get_all_hardware()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Hardware inspection failed: {exc}")


@app.post("/api/chat")
def chat(request: ChatRequest):
    user_text = request.message.strip()

    if not user_text:
        raise HTTPException(status_code=400, detail="Please enter a question.")

    try:
        hardware = get_relevant_hardware(user_text)
        prompt = create_prompt(user_text, request.history, hardware)

        response = requests.post(
            f"{OLLAMA_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "keep_alive": 0,
                "options": {
                    "temperature": 0.1,
                    "num_ctx": 1024,
                    "num_predict": 160,
                    "num_thread": 2
                }
            },
            timeout=(5, 100)
        )

        response.raise_for_status()
        data = response.json()
        answer = data.get("response", "").strip()

        if not answer:
            raise HTTPException(
                status_code=502,
                detail="The AI model returned an empty answer. Please try again."
            )

        return {
            "answer": answer,
            "model": OLLAMA_MODEL
        }

    except requests.ConnectionError:
        raise HTTPException(
            status_code=503,
            detail="Ollama is not reachable. Please try again shortly."
        )

    except requests.Timeout:
        raise HTTPException(
            status_code=504,
            detail="The AI model took too long to respond. Please try again."
        )

    except requests.HTTPError as exc:
        detail = exc.response.text[:1000] if exc.response is not None else str(exc)
        raise HTTPException(
            status_code=502,
            detail=f"Ollama returned an HTTP error: {detail}"
        )

    except requests.RequestException as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Could not communicate with Ollama: {exc}"
        )
