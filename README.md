# Hardware Q&A Assistant for Linux

A local-first hardware chatbot built with FastAPI, Ollama (Llama 3.1), and a browser UI.

## What it does

- Accepts natural-language questions about the current Linux laptop.
- Uses Ollama tool calling to choose a hardware inspection function.
- Inspects CPU, memory, storage, GPU and optional motherboard/DIMM information.
- Parses command output into structured JSON before the LLM explains it.
- Supports follow-up questions through a short conversation history.
- Uses fixed read-only commands, `subprocess.run(..., shell=False)`, timeouts and an allow-listed tool registry.

## Requirements

- Linux laptop (Ubuntu/Debian instructions below; other distributions can use equivalent package managers).
- Python 3.10 or newer.
- Ollama installed and running.
- Ollama model `llama3.1` downloaded.
- `lscpu`, `free`, `lsblk`, `lspci`; `dmidecode` is optional.

## 1. Install system inspection utilities

Ubuntu/Debian:

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip pciutils util-linux procps dmidecode
```

## 2. Install Ollama and download the model

Install Ollama using the official instructions at https://ollama.com/download.

Then run:

```bash
ollama pull llama3.1
ollama serve
```

Keep Ollama running in a terminal. If the service is already running automatically, `ollama serve` may report that the port is in use; that is okay.

## 3. Set up the project

Extract the ZIP, open a terminal in the `hardware_qa_assistant` folder, and run:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 4. Start the backend and UI

```bash
uvicorn main:app --host 127.0.0.1 --port 8000
```

Open this address in the Linux laptop's browser:

```text
http://127.0.0.1:8000
```

Keep the terminal running while using the application. Stop the server with Ctrl+C.

## 5. Test the application

Try these questions:

1. How much RAM do I have?
2. Tell me about my CPU.
3. Is my SSD NVMe or SATA?
4. What GPU does my laptop have?
5. Can I add more RAM, and how much?
6. What about my GPU? (follow-up)

The dashboard snapshot is refreshed with the Refresh button.

## 6. RAM slots and maximum capacity permissions

The app attempts to run `dmidecode` without elevating privileges. Many Linux systems restrict this information to root. The app does NOT run the entire web server as root and does NOT prompt for a sudo password.

If DIMM/maximum-capacity information is unavailable, the chatbot should say so. You can inspect it manually in a terminal:

```bash
sudo dmidecode --type memory
sudo dmidecode --type baseboard
```

For a production deployment, do not make the whole web application root-owned just to read SMBIOS data. A safer extension is a narrowly scoped privileged helper or a carefully reviewed sudoers rule for one fixed dmidecode invocation. Do not grant unrestricted sudo access to the application user.

## Architecture

```text
Browser UI (HTML/CSS/JavaScript)
          |
          | POST /api/chat
          v
FastAPI backend
          |
          | Ollama /api/chat with tool definitions
          v
Local Llama 3.1 model
          |
          | selects one or more allow-listed tools
          v
Python hardware inspection functions
          |
          | fixed read-only commands /proc /sys
          v
Structured JSON hardware data
          |
          v
LLM explains observed facts in plain language
```

## Safety and accuracy design

- No `shell=True`.
- No command strings assembled from user prompts.
- The LLM can only select names in `TOOL_FUNCTIONS`.
- Tool arguments are ignored because the tools have no user-controlled parameters.
- Fixed command arguments are defined in `hardware.py`.
- Commands have timeouts.
- The app binds to `127.0.0.1` by default and is intended for local use.
- Hardware facts are collected by Linux tools; the model is instructed not to invent missing values.
- `dmidecode` may be missing or permission-restricted.

## Important limitations

- `free` and `/proc/meminfo` report memory visible to Linux; this is not a complete motherboard upgrade specification.
- `dmidecode` output depends on firmware/SMBIOS quality and permissions.
- Some NVMe devices may not expose a transport field; the code uses the Linux device name as a fallback hint.
- GPU identification depends on `lspci` and may not show every vendor-specific detail.
- Maximum supported RAM is not guaranteed to be exposed by firmware. The assistant must say when it cannot confirm it.

## API endpoints

- `GET /api/health` — backend and Ollama status.
- `GET /api/system/summary` — structured hardware snapshot.
- `POST /api/chat` — chatbot endpoint; JSON body: `{"message":"How much RAM do I have?","history":[]}`.

## Project structure

```text
hardware_qa_assistant/
├── main.py
├── hardware.py
├── requirements.txt
├── README.md
└── static/
    ├── index.html
    ├── style.css
    └── app.js
```
