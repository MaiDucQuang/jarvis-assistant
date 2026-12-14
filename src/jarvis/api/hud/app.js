const wsProto = location.protocol === "https:" ? "wss:" : "ws:";
const ws = new WebSocket(`${wsProto}//${location.host}/ws/assistant`);

const transcriptEl = document.getElementById("transcript");
const statusBadge = document.getElementById("status-badge");
const arcRing = document.getElementById("arc-ring");
const arcLabel = document.getElementById("arc-state-label");
const chatForm = document.getElementById("chat-form");
const chatInput = document.getElementById("chat-input");
const confirmModal = document.getElementById("confirm-modal");
const confirmSummary = document.getElementById("confirm-summary");
let pendingActionId = null;

function appendMessage(role, text) {
  const div = document.createElement("div");
  div.className = `msg ${role}`;
  div.textContent = text;
  transcriptEl.appendChild(div);
  transcriptEl.scrollTop = transcriptEl.scrollHeight;
}

ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  if (data.type === "state_changed") {
    const st = data.state || "idle";
    statusBadge.textContent = st.toUpperCase();
    arcLabel.textContent = st.toUpperCase();
    arcRing.className = `arc-ring state-${st}`;
  } else if (data.type === "transcript") {
    appendMessage(data.role, data.text);
  } else if (data.type === "proactive_alert") {
    appendMessage("alert", `[${data.title}] ${data.message}`);
  } else if (data.type === "confirmation_required") {
    pendingActionId = data.action_id;
    confirmSummary.textContent = data.summary;
    confirmModal.classList.remove("hidden");
  }
};

chatForm.addEventListener("submit", (e) => {
  e.preventDefault();
  const text = chatInput.value.trim();
  if (!text) return;
  ws.send(JSON.stringify({ type: "user_message", text, mode: "text" }));
  chatInput.value = "";
});

document.getElementById("btn-barge-in").addEventListener("click", () => {
  ws.send(JSON.stringify({ type: "barge_in" }));
});

document.getElementById("btn-confirm-yes").addEventListener("click", () => {
  if (pendingActionId) {
    ws.send(JSON.stringify({ type: "confirmation_response", action_id: pendingActionId, approved: true }));
    pendingActionId = null;
  }
  confirmModal.classList.add("hidden");
});

document.getElementById("btn-confirm-no").addEventListener("click", () => {
  if (pendingActionId) {
    ws.send(JSON.stringify({ type: "confirmation_response", action_id: pendingActionId, approved: false }));
    pendingActionId = null;
  }
  confirmModal.classList.add("hidden");
});

document.getElementById("toggle-overlay").addEventListener("change", async (e) => {
  await fetch("/api/ui/toggle", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ desktop_overlay_enabled: e.target.checked }),
  });
});

document.getElementById("btn-scan-devices").addEventListener("click", async () => {
  const res = await fetch("/api/devices/scan", { method: "POST" });
  const data = await res.json();
  const box = document.getElementById("devices-list");
  box.innerHTML = `<strong>Devices (${data.discovered}):</strong><br/>` +
    (data.devices || []).map((d) => `• ${d.name} (${d.protocol})`).join("<br/>");
});
