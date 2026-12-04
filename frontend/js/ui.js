// Utilidades de interfaz: formato, escape de HTML, notificaciones, modales y Markdown mínimo.
const money = new Intl.NumberFormat("es-CO", { style: "currency", currency: "COP", maximumFractionDigits: 0 });
const number = new Intl.NumberFormat("es-CO", { maximumFractionDigits: 2 });

export const fmt = {
  money: (v) => money.format(v ?? 0),
  num: (v) => number.format(v ?? 0),
  date: (v) => (v ? new Date(v).toLocaleString("es-CO", { dateStyle: "medium", timeStyle: "short" }) : "—"),
  day: (v) => (v ? new Date(`${v}T00:00:00`).toLocaleDateString("es-CO", { day: "2-digit", month: "short" }) : "—"),
};

export function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

export function toast(message, type = "ok") {
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = message;
  document.getElementById("toasts").append(el);
  setTimeout(() => el.remove(), type === "error" ? 7000 : 4000);
}

const STATUS_BADGES = {
  AGOTADO: "critical", BAJO_MINIMO: "serious", RIESGO: "warning", OK: "ok",
  BORRADOR: "neutral", PENDIENTE: "warning", RECIBIDA: "ok", CANCELADA: "critical",
};
export function badge(text, kind = STATUS_BADGES[text] || "neutral") {
  return `<span class="badge ${kind}">${esc(String(text).replace("_", " "))}</span>`;
}

export function options(items, selected, { value = "id", label = "name", empty } = {}) {
  const head = empty !== undefined ? `<option value="">${esc(empty)}</option>` : "";
  return head + items.map((i) => `<option value="${esc(i[value])}" ${String(i[value]) === String(selected ?? "") ? "selected" : ""}>${esc(i[label])}</option>`).join("");
}

// Ejecuta una acción asíncrona deshabilitando el botón y mostrando el resultado o el error.
export async function withButton(button, action, successMessage) {
  button.disabled = true;
  try {
    const result = await action();
    if (successMessage) toast(successMessage);
    return result;
  } catch (error) {
    toast(error.message, "error");
    return undefined;
  } finally {
    button.disabled = false;
  }
}

// Abre un formulario modal. `onSubmit` recibe los datos del formulario; si lanza error se muestra en el modal.
export function openForm({ title, fields, submitLabel = "Guardar", onSubmit }) {
  const dialog = document.getElementById("modal");
  const form = document.getElementById("modal-form");
  form.className = "form";
  form.innerHTML = `<h2>${esc(title)}</h2>${fields}<div class="error" id="form-error"></div>
    <div class="buttons"><button type="button" value="cancel" id="form-cancel">Cancelar</button>
    <button type="submit" class="primary">${esc(submitLabel)}</button></div>`;
  form.querySelector("#form-cancel").onclick = () => dialog.close();
  form.onsubmit = async (event) => {
    event.preventDefault();
    const submit = form.querySelector("button[type=submit]");
    submit.disabled = true;
    try {
      await onSubmit(new FormData(form), form);
      dialog.close();
    } catch (error) {
      form.querySelector("#form-error").textContent = error.message;
    } finally {
      submit.disabled = false;
    }
  };
  dialog.showModal();
  return form;
}

export function confirmAction(message) {
  return window.confirm(message);
}

// Markdown mínimo y seguro (escapa primero) para los informes de los agentes.
export function markdown(text) {
  const lines = esc(text).split("\n");
  let html = "";
  let inList = false;
  for (const raw of lines) {
    const line = raw.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/(^|[^*])\*([^*\s][^*]*?)\*(?!\*)/g, "$1<em>$2</em>")
      .replace(/`(.+?)`/g, "<code>$1</code>");
    const bullet = line.match(/^\s*[-*]\s+(.*)$/) || line.match(/^\s*\d+\.\s+(.*)$/);
    if (bullet) {
      if (!inList) { html += "<ul>"; inList = true; }
      html += `<li>${bullet[1]}</li>`;
      continue;
    }
    if (inList) { html += "</ul>"; inList = false; }
    const heading = line.match(/^(#{1,4})\s+(.*)$/);
    if (/^\s*(-{3,}|\*{3,}|_{3,})\s*$/.test(raw)) html += "<hr>";
    else if (heading) html += `<h3>${heading[2]}</h3>`;
    else if (line.trim()) html += `<p>${line}</p>`;
  }
  return html + (inList ? "</ul>" : "");
}

export function toolsUsed(calls = []) {
  if (!calls.length) return "";
  const names = [...new Set(calls.map((c) => c.name))];
  return `<div class="tools-used">Funciones de negocio consultadas: ${names.map((n) => `<code>${esc(n)}</code>`).join("")}</div>`;
}

export function aiNotice(text) {
  return `<div class="ai-notice">✦ ${esc(text)}</div>`;
}
