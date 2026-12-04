// Consulta de existencias por sucursal con estado de riesgo y ajuste por conteo físico.
import { api, query } from "../api.js";
import { lookup } from "../store.js";
import { badge, esc, fmt, openForm, options, toast } from "../ui.js";

function stockStatus(row) {
  if (row.quantity === 0) return "AGOTADO";
  if (row.quantity < row.product.min_stock) return "BAJO_MINIMO";
  return "OK";
}

async function load(view) {
  const branch = view.querySelector("#inv-branch").value;
  const onlyAlerts = view.querySelector("#inv-alerts").checked;
  const text = view.querySelector("#inv-text").value.trim().toLowerCase();
  let rows = await api.get(`/inventory${query({ branch_id: branch })}`);
  rows = rows.filter((r) => (!onlyAlerts || stockStatus(r) !== "OK") && (!text || r.product.name.toLowerCase().includes(text) || r.product.sku.toLowerCase().includes(text)));
  view.querySelector("#inv-count").textContent = `${rows.length} referencias`;
  view.querySelector("#inv-body").innerHTML = rows.map((r) => `<tr>
    <td>${esc(r.branch.name)}</td><td>${esc(r.product.sku)}</td><td>${esc(r.product.name)}</td><td>${esc(r.product.category.name)}</td>
    <td class="num">${fmt.num(r.quantity)}</td><td class="num">${fmt.num(r.product.min_stock)}</td><td>${badge(stockStatus(r))}</td>
    <td><button class="small" data-adjust="${r.id}">Ajustar</button></td></tr>`).join("") || '<tr><td colspan="8" class="empty">Sin resultados</td></tr>';
  view.querySelector("#inv-body").onclick = (e) => {
    const id = e.target.dataset.adjust;
    if (!id) return;
    const row = rows.find((r) => String(r.id) === id);
    openForm({
      title: `Ajustar existencias: ${row.product.name} (${row.branch.name})`,
      fields: `<label>Cantidad contada<input name="quantity" type="number" min="0" required value="${row.quantity}"></label>
               <label class="full">Motivo<input name="reason" required minlength="3" maxlength="200" placeholder="Conteo físico, merma, avería…"></label>`,
      onSubmit: async (data) => {
        await api.post("/inventory/adjust", { branch_id: row.branch_id, product_id: row.product_id, quantity: Number(data.get("quantity")), reason: data.get("reason") });
        toast("Inventario ajustado");
        await load(view);
      },
    });
  };
}

export async function renderInventory(view) {
  const branches = await lookup("branches");
  view.innerHTML = `
    <div class="card toolbar">
      <label>Sucursal<select id="inv-branch">${options(branches, "", { empty: "Todas" })}</select></label>
      <label>Buscar<input id="inv-text" placeholder="Nombre o SKU"></label>
      <label style="flex-direction:row;align-items:center;gap:6px"><input type="checkbox" id="inv-alerts"> Solo alertas</label>
      <span class="muted" id="inv-count"></span>
    </div>
    <div class="card table-wrap"><table><thead><tr><th>Sucursal</th><th>SKU</th><th>Producto</th><th>Categoría</th>
      <th class="num">Existencias</th><th class="num">Mínimo</th><th>Estado</th><th></th></tr></thead><tbody id="inv-body"></tbody></table></div>`;
  const reload = () => load(view).catch((e) => toast(e.message, "error"));
  view.querySelector("#inv-branch").onchange = reload;
  view.querySelector("#inv-alerts").onchange = reload;
  view.querySelector("#inv-text").oninput = reload;
  await load(view);
}
