
const messagesEl = document.getElementById("messages");
const inputEl = document.getElementById("questionInput");
const sendBtn = document.getElementById("sendBtn");
const chatForm = document.getElementById("chatForm");

const history = [];
let isSending = false;

function addMessage(role, content) {
  const welcome = document.getElementById("welcome");

  if (welcome) {
    welcome.remove();
  }

  const row = document.createElement("div");
  row.className = `message ${role}`;

  const avatar = document.createElement("div");
  avatar.className = "message-avatar";
  avatar.textContent = role === "user" ? "You" : "H";

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.textContent = content;

  row.append(avatar, bubble);
  messagesEl.appendChild(row);

  messagesEl.scrollTop = messagesEl.scrollHeight;

  return row;
}

async function askQuestion(question) {
  const text = String(question || "").trim();

  if (!text || isSending) {
    return;
  }

  isSending = true;
  sendBtn.disabled = true;

  addMessage("user", text);

  history.push({
    role: "user",
    content: text
  });

  inputEl.value = "";
  inputEl.style.height = "auto";

  const typingRow = addMessage("assistant", "Thinking...");

  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        message: text,
        history: history.slice(0, -1)
      })
    });

    const responseText = await response.text();

    if (!responseText.trim()) {
      throw new Error(
        `The server returned an empty response (HTTP ${response.status}).`
      );
    }

    let data;

    try {
      data = JSON.parse(responseText);
    } catch {
      throw new Error(
        `The server returned an invalid response (HTTP ${response.status}).`
      );
    }

    if (!response.ok) {
      throw new Error(
        data.detail || `Request failed (HTTP ${response.status}).`
      );
    }

    if (!data.answer || typeof data.answer !== "string") {
      throw new Error("The AI did not return a valid answer.");
    }

    typingRow.querySelector(".bubble").textContent = data.answer;

    history.push({
      role: "assistant",
      content: data.answer
    });

  } catch (error) {
    typingRow.remove();
    history.pop();

    addMessage(
      "assistant",
      `I couldn't complete that request. ${error.message}`
    );

    console.error("Chat error:", error);

  } finally {
    isSending = false;
    sendBtn.disabled = false;
    inputEl.focus();
  }
}

chatForm.addEventListener("submit", event => {
  event.preventDefault();
  askQuestion(inputEl.value);
});

inputEl.addEventListener("keydown", event => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    chatForm.requestSubmit();
  }
});

inputEl.addEventListener("input", () => {
  inputEl.style.height = "auto";
  inputEl.style.height =
    `${Math.min(inputEl.scrollHeight, 110)}px`;
});

document.querySelectorAll("[data-question]").forEach(button => {
  button.addEventListener("click", () => {
    askQuestion(button.dataset.question);
  });
});

function formatGB(bytes) {
  if (
    bytes === null ||
    bytes === undefined ||
    Number.isNaN(Number(bytes))
  ) {
    return "Not available";
  }

  return `${(Number(bytes) / (1024 ** 3)).toFixed(1)} GB`;
}

function setText(id, value) {
  const element = document.getElementById(id);

  if (element) {
    element.textContent = value || "Not available";
  }
}

async function loadSnapshot() {
  const refresh = document.getElementById("refreshBtn");

  if (!refresh) {
    return;
  }

  refresh.disabled = true;

  try {
    const response = await fetch("/api/system/summary");

    if (!response.ok) {
      throw new Error("Could not load system information.");
    }

    const data = await response.json();

    const cpu = data.cpu || {};
    const memory = data.memory || {};
    const storage = data.storage || {};
    const gpu = data.gpu || {};

    setText(
      "cpuValue",
      cpu.model ||
      (cpu.available === false ? "Not available" : "Unknown")
    );

    setText(
      "cpuSub",
      cpu.threads
        ? `${cpu.threads} logical CPUs · ${cpu.architecture || "Architecture not reported"}`
        : "Processor details not reported"
    );

    setText(
      "ramValue",
      formatGB(memory.installed_or_visible_total_bytes)
    );

    setText(
      "ramSub",
      "Memory visible to the operating system"
    );

    const disks = Array.isArray(storage.devices)
      ? storage.devices
      : [];

    setText(
      "diskValue",
      disks.length
        ? `${disks.length} device${disks.length === 1 ? "" : "s"} detected`
        : "Not detected"
    );

    const diskDetails = disks[0]
      ? [disks[0].name, disks[0].type_hint]
          .filter(Boolean)
          .join(" · ")
      : (storage.error || "Storage details not reported");

    setText("diskSub", diskDetails);

    const graphics = Array.isArray(gpu.graphics_devices)
      ? gpu.graphics_devices
      : [];

    setText(
      "gpuValue",
      graphics.length
        ? `${graphics.length} device${graphics.length === 1 ? "" : "s"} detected`
        : "Not detected"
    );

    setText(
      "gpuSub",
      graphics.length
        ? graphics[0].split(": ").slice(-1)[0]
        : (gpu.error || "Graphics details not reported")
    );

  } catch (error) {
    console.error("Hardware snapshot error:", error);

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

    if (!response.ok) {
      throw new Error("Health check failed.");
    }

    const data = await response.json();

    console.log("Backend health:", data);

  } catch (error) {
    console.error("Health check error:", error);
  }
}

const refreshBtn = document.getElementById("refreshBtn");

if (refreshBtn) {
  refreshBtn.addEventListener("click", loadSnapshot);
}

checkHealth();
loadSnapshot();
