// Chatbot empresarial: preguntas en lenguaje natural respondidas con datos del sistema.
import { api } from "../api.js";
import { esc, markdown, toolsUsed } from "../ui.js";

const SUGGESTIONS = [
  "¿Cuáles son los productos con mayor volumen de ventas?",
  "¿Qué productos presentan riesgo de agotamiento?",
  "¿Qué sucursal tiene el menor nivel de ventas?",
  "¿Qué proveedores tienen pedidos pendientes?",
  "Muéstrame los KPI del último mes",
  "¿Quiénes son los clientes más frecuentes?",
  "¿Cuál es el precio del café?",
  "¿Cuál es la capital de Francia?",
];
const history = [];

function bubble(role, html) {
  return `<div class="msg ${role}">${html}</div>`;
}

export async function renderChat(view) {
  view.innerHTML = `<div class="card chat">
    <div class="chat-log" id="chat-log">${bubble("bot", "Hola, soy el asistente del ERP de MercaRío. Pregúntame sobre ventas, inventario, proveedores, clientes o KPI.")}
      ${history.map((t) => (t.role === "user" ? bubble("user", esc(t.content)) : bubble("bot md", markdown(t.content)))).join("")}</div>
    <div class="suggestions">${SUGGESTIONS.map((s) => `<button type="button">${esc(s)}</button>`).join("")}</div>
    <form class="chat-form" id="chat-form"><input id="chat-input" maxlength="500" placeholder="Escriba su pregunta…" autocomplete="off" required>
      <button class="primary" type="submit">Enviar</button></form></div>`;
  const log = view.querySelector("#chat-log");
  const input = view.querySelector("#chat-input");
  const form = view.querySelector("#chat-form");
  log.scrollTop = log.scrollHeight;

  const ask = async (question) => {
    log.insertAdjacentHTML("beforeend", bubble("user", esc(question)));
    log.insertAdjacentHTML("beforeend", bubble("bot", '<span class="muted">Consultando los datos…</span>'));
    const pending = log.lastElementChild;
    log.scrollTop = log.scrollHeight;
    form.querySelector("button").disabled = true;
    try {
      const data = await api.post("/ai/chat", { question, history: history.slice(-10) });
      const mode = data.mode === "llm" ? "IA generativa (LLM)" : "modo determinista";
      pending.classList.add("md");
      pending.innerHTML = `${markdown(data.answer)}<span class="meta">✦ ${esc(data.notice)} · ${mode}</span>${toolsUsed(data.tool_calls)}`
        + data.warnings.map((w) => `<span class="meta">⚠ ${esc(w)}</span>`).join("");
      history.push({ role: "user", content: question }, { role: "assistant", content: data.answer });
    } catch (error) {
      pending.innerHTML = `<span style="color:var(--critical)">${esc(error.message)}</span>`;
    } finally {
      form.querySelector("button").disabled = false;
      log.scrollTop = log.scrollHeight;
    }
  };
  form.onsubmit = (e) => { e.preventDefault(); const q = input.value.trim(); if (q.length < 2) return; input.value = ""; ask(q); };
  view.querySelectorAll(".suggestions button").forEach((b) => { b.onclick = () => ask(b.textContent); });
  input.focus();
}
