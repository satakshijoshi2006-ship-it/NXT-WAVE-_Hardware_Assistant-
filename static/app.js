const messagesEl = document.getElementById("messages");
const inputEl = document.getElementById("questionInput");
const sendBtn = document.getElementById("sendBtn");
const history = [];

function addMessage(role, content) {
  const welcome = document.getElementById("welcome");
  if (welcome) welcome.remove();

  const row = document.createElement("div");
  row.className = `message ${role}`;

  const avatar = document.createElement("div");
  avatar.className = "message-avatar";
  avatar.textContent = role === "user" ? "You" : "H";

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  // Use textContent so user and model text is never treated as HTML.
  bubble.textContent = content;

  row.append(avatar, bubble);
  messagesEl.appendChild(row);
  messagesEl.scrollTop = messagesEl.scrollHeight;
  return row;
}

async function askQuestion(question) {
  const text = question.trim();
  if (!text || sendBtn.disabled) return;

  addMessage("user", text);
  history.push({ role: "user", content: text });
  inputEl.value = "";
  inputEl.style.height = "auto";
  sendBtn.disabled = true;

  const typing = document.createElement("div");
  typing.className = "typing";
  typing.textContent = "Checking the available hardware information…";
  messagesEl.appendChild(typing);
  messagesEl.scrollTop = messagesEl.scrollHeight;

  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text, history: history.slice(0, -1) })
    });
    const data = await response.json();
    typing.remove();
    if (!response.ok) throw new Error(data.detail || "The request could not be completed.");
    addMessage("assistant", data.answer || "No answer was returned.");
    history.push({ role: "assistant", content: data.answer || "" });
  } catch (error) {
    typing.remove();
    addMessage("assistant", `I couldn't complete that request. ${error.message}`);
    history.pop();
  } finally {
    sendBtn.disabled = false;
    inputEl.focus();
  }
}

document.getElementById("chatForm").addEventListener("submit", event => {
  event.preventDefault();
  askQuestion(inputEl.value);
});

inputEl.addEventListener("keydown", event => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    document.getElementById("chatForm").requestSubmit();
  }
});
inputEl.addEventListener("input", () => {
  inputEl.style.height = "auto";
  inputEl.style.height = `${Math.min(inputEl.scrollHeight, 110)}px`;
});

document.querySelectorAll("[data-question]").forEach(button => {
  button.addEventListener("click", () => askQuestion(button.dataset.question));
});

function formatGB(bytes) {
  if (bytes === null || bytes === undefined || Number.isNaN(Number(bytes))) return "Not available";
  return `${(Number(bytes) / (1024 ** 3)).toFixed(1)} GB`;
}

function setText(id, value) {
  document.getElementById(id).textContent = value || "Not available";
}

async function loadSnapshot() {
  const refresh = document.getElementById("refreshBtn");
  refresh.disabled = true;
  try {
    const response = await fetch("/api/system/summary");
    if (!response.ok) throw new Error("Could not load system information.");
    const data = await response.json();

    const cpu = data.cpu || {};
    const memory = data.memory || {};
    const storage = data.storage || {};
    const gpu = data.gpu || {};

    setText("cpuValue", cpu.model || (cpu.available === false ? "Not available" : "Unknown"));
    setText("cpuSub", cpu.threads ? `${cpu.threads} logical CPUs · ${cpu.architecture || "Architecture not reported"}` : "Processor details not reported");

    setText("ramValue", formatGB(memory.installed_or_visible_total_bytes));
    setText("ramSub", "Memory visible to the operating system");

    const disks = Array.isArray(storage.devices) ? storage.devices : [];
    setText("diskValue", disks.length ? `${disks.length} device${disks.length === 1 ? "" : "s"} detected` : "Not detected");
    const diskDetails = disks[0]
      ? [disks[0].name, disks[0].type_hint].filter(Boolean).join(" · ")
      : (storage.error || "Storage details not reported");
    setText("diskSub", diskDetails);

    const graphics = Array.isArray(gpu.graphics_devices) ? gpu.graphics_devices : [];
    setText("gpuValue", graphics.length ? graphics.length === 1 ? "1 device detected" : `${graphics.length} devices detected` : "Not detected");
    setText("gpuSub", graphics.length ? graphics[0].split(": ").slice(-1)[0] : (gpu.error || "Graphics details not reported"));
  } catch (error) {
    setText("cpuValue", "Unavailable");
    setText("ramValue", "Unavailable");
    setText("diskValue", "Unavailable");
    setText("gpuValue", "Unavailable");
  } finally {
    refresh.disabled = false;
  }
}

async function checkHealth() {
  try {
    const response = await fetch("/api/health");
    if (!response.ok) throw new Error("Health check failed");
    const data = await response.json();
    const connected = Boolean(data.ollama_connected);
    // Connection state is intentionally not shown in the redesigned interface.
    void connected;
  } catch {
    // Keep connection failures out of the visible interface.

  }
}

document.getElementById("refreshBtn").addEventListener("click", loadSnapshot);
checkHealth();
loadSnapshot();
