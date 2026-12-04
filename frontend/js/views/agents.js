// Ejecución de los agentes de IA (individual o coordinada) y su historial.
import { api, query } from "../api.js";
import { lookup } from "../store.js";
import { aiNotice, badge, esc, fmt, markdown, options, toolsUsed, withButton } from "../ui.js";

function reportCard(report) {
  const warnings = report.warnings.map((w) => `<p class="muted">⚠ ${esc(w)}</p>`).join("");
  const recs = report.recommendations.length
    ? `<h3>Recomendaciones (requieren validación humana)</h3><ul>${report.recommendations.map((r) => `<li>${esc(r)}</li>`).join("")}</ul>` : "";
  return `<div class="card ai-box">
    <div class="toolbar" style="margin-bottom:8px"><h2 style="margin:0">${esc(report.title)}</h2>
      ${badge(report.mode === "llm" ? "Modo LLM" : "Modo determinista", "ai")} <span class="muted">Ejecución #${report.run_id}</span></div>
    ${aiNotice(report.notice)}${warnings}
    <div class="markdown">${markdown(report.summary)}</div>
    <div class="markdown">${recs}</div>
    ${toolsUsed(report.tool_calls)}</div>`;
}

function handoffCard(handoff) {
  const products = handoff.rising_products.map((p) => `${esc(p.product)} (+${fmt.num(p.growth_pct)} %)`).join(", ") || "ninguno";
  return `<div class="card"><h2>Interacción entre agentes</h2>
    <div class="flow"><span class="step">1. Analista comercial</span>→<span class="step">Entrega: productos en alza y sucursales en caída</span>→<span class="step">2. Analista de inventario</span></div>
    <p><strong>Productos en alza enviados:</strong> ${products}</p>
    <p><strong>Sucursales en caída:</strong> ${esc(handoff.falling_branches.join(", ") || "ninguna")}</p>
    <p class="muted">El Analista de inventario aumenta prioridad y cantidad sugerida (+20 %) para los productos en alza.</p></div>`;
}

async function loadRuns(view) {
  const runs = await api.get("/ai/agents/runs?limit=10");
  view.querySelector("#runs-body").innerHTML = runs.map((r) => `<tr><td>#${r.id}</td><td>${fmt.date(r.created_at)}</td><td>${esc(r.agent)}</td>
    <td>${badge(r.mode, "ai")}</td><td>${r.request.handoff ? "Sí" : "No"}</td><td>${r.tool_calls.map((c) => esc(c.name)).join(", ")}</td></tr>`).join("")
    || '<tr><td colspan="6" class="empty">Sin ejecuciones</td></tr>';
}

export async function renderAgents(view) {
  const branches = await lookup("branches");
  view.innerHTML = `
    <div class="card">
      <h2>Ejecutar agentes</h2>
      <p class="muted"><strong>Analista de inventario:</strong> revisa existencias, detecta referencias agotadas o bajo el mínimo y propone reposición por proveedor.
        <strong>Analista comercial:</strong> analiza ventas por producto, categoría y sucursal, detecta tendencias y sugiere acciones.</p>
      <div class="toolbar">
        <label>Desde<input type="date" id="a-start"></label><label>Hasta<input type="date" id="a-end"></label>
        <label>Sucursal<select id="a-branch">${options(branches, "", { empty: "Todas" })}</select></label>
        <label style="flex:1;min-width:220px">Instrucción adicional (opcional)<input id="a-request" maxlength="500" placeholder="Ej.: enfócate en lácteos"></label>
      </div>
      <div class="toolbar" style="margin-top:12px">
        <button class="primary" data-run="coordinated">Análisis coordinado (ambos agentes)</button>
        <button data-run="commercial">Solo analista comercial</button>
        <button data-run="inventory">Solo analista de inventario</button>
        <label style="flex-direction:row;align-items:center;gap:6px"><input type="checkbox" id="a-writes"> Permitir crear órdenes en BORRADOR</label>
      </div>
    </div>
    <div id="a-result" class="grid"></div>
    <div class="card"><h2>Historial de ejecuciones (trazabilidad)</h2><div class="table-wrap"><table><thead><tr><th>#</th><th>Fecha</th><th>Agente</th><th>Modo</th>
      <th>Recibió handoff</th><th>Funciones usadas</th></tr></thead><tbody id="runs-body"></tbody></table></div></div>`;

  view.querySelectorAll("[data-run]").forEach((button) => {
    button.onclick = async () => {
      const params = query({ start: view.querySelector("#a-start").value, end: view.querySelector("#a-end").value, branch_id: view.querySelector("#a-branch").value });
      const body = { request: view.querySelector("#a-request").value, allow_writes: view.querySelector("#a-writes").checked };
      const result = view.querySelector("#a-result");
      result.innerHTML = '<div class="card empty">El agente está analizando los datos…</div>';
      const data = await withButton(button, () => api.post(`/ai/agents/${button.dataset.run}${params}`, body), "Análisis completado");
      if (!data) { result.innerHTML = ""; return; }
      result.innerHTML = button.dataset.run === "coordinated"
        ? handoffCard(data.handoff) + reportCard(data.commercial) + reportCard(data.inventory)
        : reportCard(data);
      await loadRuns(view);
    };
  });
  await loadRuns(view);
}
