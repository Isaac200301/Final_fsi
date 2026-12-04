// Bitácora de operaciones (trazabilidad).
import { api } from "../api.js";
import { badge, esc, fmt } from "../ui.js";

export async function renderAudit(view) {
  const logs = await api.get("/audit-logs?limit=200");
  view.innerHTML = `<div class="card table-wrap"><p class="muted" style="margin-top:0">Registro de las operaciones de escritura: quién, qué, cuándo y con qué datos.</p>
    <table><thead><tr><th>Fecha</th><th>Actor</th><th>Acción</th><th>Entidad</th><th>Detalle</th></tr></thead><tbody>
    ${logs.map((l) => `<tr><td>${fmt.date(l.created_at)}</td><td>${l.actor.startsWith("agente") ? badge(l.actor, "ai") : esc(l.actor)}</td>
      <td>${badge(l.action, "neutral")}</td><td>${esc(l.entity)} #${l.entity_id ?? ""}</td><td><code>${esc(l.detail)}</code></td></tr>`).join("")
      || '<tr><td colspan="5" class="empty">Aún no hay operaciones registradas. Registre una venta o una orden para verlas aquí.</td></tr>'}
    </tbody></table></div>`;
}
