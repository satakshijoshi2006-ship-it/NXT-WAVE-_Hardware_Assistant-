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
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1")

app = FastAPI(title="Hardware Q&A Assistant", version="1.0.0")
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    history: list[dict[str, str]] = Field(default_factory=list)


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_memory_info",
            "description": "Inspect installed RAM and operating-system memory usage.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_cpu_info",
            "description": "Inspect processor model, cores, threads and architecture.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_storage_info",
            "description": "Inspect storage devices and identify NVMe/SATA/other transport when available.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_gpu_info",
            "description": "Inspect graphics devices using PCI information.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_motherboard_memory_info",
            "description": "Inspect motherboard and DIMM slot information. Maximum supported memory may be unavailable on some systems.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_all_hardware",
            "description": "Inspect CPU, memory, storage, GPU and available motherboard memory details.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
]

TOOL_FUNCTIONS = {
    "get_memory_info": get_memory_info,
    "get_cpu_info": get_cpu_info,
    "get_storage_info": get_storage_info,
    "get_gpu_info": get_gpu_info,
    "get_motherboard_memory_info": get_motherboard_memory_info,
    "get_all_hardware": get_all_hardware,
}

SYSTEM_PROMPT = """
You are a careful Linux laptop hardware assistant.
You MUST call the relevant hardware inspection tool before answering questions about
this machine. Never guess hardware specifications. Use only facts returned by tools.
If a field is missing, permission denied, or marked unavailable, say that clearly.
Do not claim that a device is upgradeable unless the collected data supports it.
For RAM upgrade questions, distinguish installed RAM, detected slot count, empty slots,
and maximum motherboard capacity. If maximum capacity is unavailable, explain that it
cannot be confirmed from the current inspection.
Explain technical terms in plain language. Keep answers useful and concise.
Only call the provided tools; never request or execute arbitrary shell commands.
For follow-up questions, use conversation context, but re-inspect hardware when needed.
"""

def run_tool(name: str) -> dict[str, Any]:
    function = TOOL_FUNCTIONS.get(name)
    if function is None:
        return {"error": "Tool is not allow-listed."}
    try:
        return function()
    except Exception as exc:
        return {"error": f"Inspection failed: {type(exc).__name__}: {exc}"}


@app.get("/")
def home():
    return FileResponse(BASE_DIR / "static" / "index.html")


@app.get("/api/health")
def health():
    ollama_ok = False
    detail = "Ollama not reachable"
    try:
        response = requests.get(f"{OLLAMA_URL}/api/tags", timeout=3)
        ollama_ok = response.ok
        detail = "Ollama connected" if response.ok else f"Ollama returned HTTP {response.status_code}"
    except requests.RequestException:
        pass
    return {
        "status": "ok",
        "ollama_connected": ollama_ok,
        "model": OLLAMA_MODEL,
        "detail": detail,
    }


@app.get("/api/system/summary")
def system_summary():
    return get_all_hardware()


@app.post("/api/chat")
def chat(request: ChatRequest):
    user_text = request.message.strip()
    if not user_text:
        raise HTTPException(status_code=400, detail="Please enter a question.")

    # Accept only simple user/assistant history messages, and cap the context.
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for item in request.history[-10:]:
        role = item.get("role")
        content = item.get("content", "")
        if role in ("user", "assistant") and isinstance(content, str):
            messages.append({"role": role, "content": content[:2000]})
    messages.append({"role": "user", "content": user_text})

    try:
        for _ in range(5):
            response = requests.post(
                f"{OLLAMA_URL}/api/chat",
                json={
                    "model": OLLAMA_MODEL,
                    "messages": messages,
                    "tools": TOOLS,
                    "stream": False,
                    "options": {"temperature": 0.1},
                },
                timeout=120,
            )
            response.raise_for_status()
            data = response.json()
            assistant_message = data.get("message", {})
            tool_calls = assistant_message.get("tool_calls", [])

            if not tool_calls:
                answer = assistant_message.get("content", "").strip()
                if not answer:
                    answer = "I couldn't produce an answer from the available hardware information."
                return {"answer": answer, "model": OLLAMA_MODEL}

            messages.append(assistant_message)
            for call in tool_calls:
                function_data = call.get("function", {})
                tool_name = function_data.get("name", "")
                # Arguments are intentionally ignored: every inspection tool has fixed arguments.
                result = run_tool(tool_name)
                messages.append({
                    "role": "tool",
                    "name": tool_name,
                    "content": json.dumps(result),
                })

        return {
            "answer": "I gathered the available hardware information, but the model requested too many inspection steps. Please ask a more specific question.",
            "model": OLLAMA_MODEL,
        }

    except requests.ConnectionError:
        raise HTTPException(
            status_code=503,
            detail="Ollama is not running. Start Ollama and make sure the selected model is installed.",
        )
    except requests.Timeout:
        raise HTTPException(status_code=504, detail="The local AI model took too long to respond.")
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail=f"Could not communicate with Ollama: {exc}")
