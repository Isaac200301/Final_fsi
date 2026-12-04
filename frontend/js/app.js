// Enrutador de la aplicación de una sola página (SPA) basado en el hash de la URL.
import { api } from "./api.js";
import { esc, toast } from "./ui.js";
import { renderDashboard } from "./views/dashboard.js";
import { renderSales } from "./views/sales.js";
import { renderInventory } from "./views/inventory.js";
import { renderPurchasing } from "./views/purchasing.js";
import { renderProducts } from "./views/products.js";
import { renderSuppliers, renderCustomers } from "./views/partners.js";
import { renderAgents } from "./views/agents.js";
import { renderChat } from "./views/chat.js";
import { renderAudit } from "./views/audit.js";

const ROUTES = {
  dashboard: ["Dashboard gerencial", renderDashboard],
  ventas: ["Ventas", renderSales],
  inventario: ["Inventario por sucursal", renderInventory],
  compras: ["Órdenes de compra", renderPurchasing],
  productos: ["Productos", renderProducts],
  proveedores: ["Proveedores", renderSuppliers],
  clientes: ["Clientes", renderCustomers],
  agentes: ["Agentes de IA", renderAgents],
  chatbot: ["Chatbot empresarial", renderChat],
  bitacora: ["Bitácora de operaciones", renderAudit],
};

async function route() {
  const modal = document.getElementById("modal");
  if (modal.open) modal.close();
  const key = location.hash.replace("#/", "") || "dashboard";
  const [title, render] = ROUTES[key] || ROUTES.dashboard;
  document.getElementById("view-title").textContent = title;
  document.querySelectorAll("#nav a").forEach((a) => a.classList.toggle("active", a.dataset.view === key));
  const view = document.getElementById("view");
  view.innerHTML = '<div class="empty">Cargando…</div>';
  try {
    await render(view);
  } catch (error) {
    view.innerHTML = `<div class="card empty">No se pudo cargar la vista: ${esc(error.message)}</div>`;
    toast(error.message, "error");
  }
}

async function showAiStatus() {
  const el = document.getElementById("ai-status");
  try {
    const status = await api.get("/ai/status");
    el.innerHTML = status.llm_enabled
      ? `IA: <strong>${esc(status.model)}</strong><br>Modo LLM (${esc(status.provider)}) con llamadas a funciones`
      : "IA: <strong>modo determinista</strong><br>Configure GOOGLE_API_KEY en .env para usar el LLM";
  } catch {
    el.textContent = "IA: estado desconocido";
  }
}

window.addEventListener("hashchange", route);
route();
showAiStatus();
