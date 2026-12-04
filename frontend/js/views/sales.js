// Flujo de negocio de ventas: registrar una venta (valida existencias) y consultar el historial.
import { api, query } from "../api.js";
import { lookup } from "../store.js";
import { esc, fmt, options, toast, withButton } from "../ui.js";

function lineTemplate(products) {
  return `<div class="line">
    <select name="product" required>${options(products, "", { label: "label", empty: "Seleccione un producto" })}</select>
    <input name="qty" type="number" min="1" max="1000" value="1" required aria-label="Cantidad">
    <button type="button" class="small danger" data-remove>Quitar</button></div>`;
}

async function loadSales(view) {
  const branch = view.querySelector("#list-branch").value;
  const sales = await api.get(`/sales${query({ branch_id: branch, limit: 40 })}`);
  view.querySelector("#sales-body").innerHTML = sales.length ? sales.map((s) => `<tr>
      <td>#${s.id}</td><td>${fmt.date(s.created_at)}</td><td>${esc(s.branch.name)}</td>
      <td>${esc(s.customer?.full_name ?? "Consumidor final")}</td>
      <td>${s.items.map((i) => `${esc(i.product_name)} × ${i.quantity}`).join("<br>")}</td>
      <td class="num">${fmt.money(s.total)}</td></tr>`).join("")
    : '<tr><td colspan="6" class="empty">Sin ventas</td></tr>';
}

export async function renderSales(view) {
  const [branches, products, customers] = await Promise.all([lookup("branches"), api.get("/products?only_active=true"), api.get("/customers")]);
  const productOptions = products.map((p) => ({ id: p.id, label: `${p.name} — ${fmt.money(p.unit_price)}` }));
  const customerOptions = customers.map((c) => ({ id: c.id, name: `${c.full_name} (${c.document})` }));
  view.innerHTML = `
    <div class="card">
      <h2>Registrar venta</h2>
      <p class="muted">Flujo completo: validar existencias en la sucursal → descontar inventario → registrar venta con costo y margen → bitácora.</p>
      <form id="sale-form" class="grid" style="gap:12px">
        <div class="toolbar">
          <label>Sucursal<select name="branch" required>${options(branches, "", { empty: "Seleccione" })}</select></label>
          <label>Cliente<select name="customer">${options(customerOptions, "", { empty: "Consumidor final" })}</select></label>
        </div>
        <div class="lines" id="lines">${lineTemplate(productOptions)}</div>
        <div class="toolbar"><button type="button" id="add-line">+ Agregar producto</button><span style="flex:1"></span>
          <button type="submit" class="primary">Registrar venta</button></div>
      </form>
      <div id="sale-result"></div>
    </div>
    <div class="card">
      <div class="toolbar" style="margin-bottom:12px"><h2 style="margin:0">Últimas ventas</h2><span style="flex:1"></span>
        <label>Sucursal<select id="list-branch">${options(branches, "", { empty: "Todas" })}</select></label></div>
      <div class="table-wrap"><table><thead><tr><th>Venta</th><th>Fecha</th><th>Sucursal</th><th>Cliente</th><th>Productos</th><th class="num">Total</th></tr></thead>
      <tbody id="sales-body"></tbody></table></div>
    </div>`;

  const lines = view.querySelector("#lines");
  view.querySelector("#add-line").onclick = () => lines.insertAdjacentHTML("beforeend", lineTemplate(productOptions));
  lines.onclick = (e) => { if (e.target.matches("[data-remove]") && lines.children.length > 1) e.target.closest(".line").remove(); };
  view.querySelector("#list-branch").onchange = () => loadSales(view).catch((e) => toast(e.message, "error"));

  const form = view.querySelector("#sale-form");
  form.onsubmit = async (event) => {
    event.preventDefault();
    const items = [...lines.querySelectorAll(".line")].map((l) => ({
      product_id: Number(l.querySelector("[name=product]").value), quantity: Number(l.querySelector("[name=qty]").value),
    }));
    const payload = { branch_id: Number(form.branch.value), customer_id: form.customer.value ? Number(form.customer.value) : null, items };
    const sale = await withButton(form.querySelector("button[type=submit]"), () => api.post("/sales", payload), "Venta registrada correctamente");
    if (!sale) return;
    view.querySelector("#sale-result").innerHTML = `<p><strong>Venta #${sale.id}</strong> en ${esc(sale.branch.name)} por <strong>${fmt.money(sale.total)}</strong>
      (utilidad bruta ${fmt.money(sale.total - sale.total_cost)}). El inventario fue actualizado.</p>`;
    lines.innerHTML = lineTemplate(productOptions);
    await loadSales(view);
  };
  await loadSales(view);
}
