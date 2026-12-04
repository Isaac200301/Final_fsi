// Flujo de abastecimiento: crear orden → aprobar (humano) → recibir (actualiza inventario) o cancelar.
import { api, query } from "../api.js";
import { lookup } from "../store.js";
import { badge, confirmAction, esc, fmt, openForm, options, toast, withButton } from "../ui.js";

const STATUSES = ["BORRADOR", "PENDIENTE", "RECIBIDA", "CANCELADA"].map((s) => ({ id: s, name: s }));

function actions(order) {
  const buttons = [];
  if (order.status === "BORRADOR") buttons.push(`<button class="small primary" data-act="approve" data-id="${order.id}">Aprobar</button>`);
  if (order.status === "PENDIENTE") buttons.push(`<button class="small primary" data-act="receive" data-id="${order.id}">Recibir</button>`);
  if (["BORRADOR", "PENDIENTE"].includes(order.status)) buttons.push(`<button class="small danger" data-act="cancel" data-id="${order.id}">Cancelar</button>`);
  return `<div class="actions">${buttons.join("")}</div>`;
}

async function load(view) {
  const status = view.querySelector("#po-status").value;
  const orders = await api.get(`/purchase-orders${query({ status })}`);
  const today = new Date().toISOString().slice(0, 10);
  view.querySelector("#po-body").innerHTML = orders.slice(0, 80).map((o) => {
    const overdue = o.status === "PENDIENTE" && o.expected_date < today ? ` ${badge("VENCIDA", "critical")}` : "";
    const onTime = o.delivered_on_time === null ? "" : o.delivered_on_time ? badge("A tiempo", "ok") : badge("Tarde", "serious");
    const aiTag = o.created_by === "agente_inventario" ? ` ${badge("Propuesta IA", "ai")}` : "";
    return `<tr><td>#${o.id}${aiTag}</td><td>${badge(o.status)}${overdue}</td><td>${esc(o.supplier.name)}</td><td>${esc(o.branch.name)}</td>
      <td>${o.items.map((i) => `${esc(i.product_name)} × ${i.quantity}`).join("<br>")}</td>
      <td>${esc(o.expected_date)}</td><td>${esc(o.received_date ?? "—")} ${onTime}</td><td class="num">${fmt.money(o.total)}</td><td>${actions(o)}</td></tr>`;
  }).join("") || '<tr><td colspan="9" class="empty">Sin órdenes</td></tr>';
}

async function openCreate(view) {
  const [suppliers, branches, products] = await Promise.all([lookup("suppliers"), lookup("branches"), api.get("/products?only_active=true")]);
  const form = openForm({
    title: "Nueva orden de compra",
    submitLabel: "Crear en borrador",
    fields: `<label>Proveedor<select name="supplier" required>${options(suppliers.filter((s) => s.active), "", { empty: "Seleccione" })}</select></label>
      <label>Sucursal destino<select name="branch" required>${options(branches, "", { empty: "Seleccione" })}</select></label>
      <label>Fecha esperada (opcional)<input type="date" name="expected"></label>
      <label>Notas<input name="notes" maxlength="500"></label>
      <div class="full lines" id="po-lines"><span class="muted">Seleccione un proveedor para ver sus productos.</span></div>`,
    onSubmit: async (data, f) => {
      const items = [...f.querySelectorAll("[data-product]")].map((i) => ({ product_id: Number(i.dataset.product), quantity: Number(i.value) })).filter((i) => i.quantity > 0);
      if (!items.length) throw new Error("Indique la cantidad de al menos un producto.");
      await api.post("/purchase-orders", { supplier_id: Number(data.get("supplier")), branch_id: Number(data.get("branch")),
        expected_date: data.get("expected") || null, notes: data.get("notes"), items });
      toast("Orden creada en BORRADOR");
      await load(view);
    },
  });
  form.supplier.onchange = () => {
    const list = products.filter((p) => String(p.supplier_id) === form.supplier.value);
    form.querySelector("#po-lines").innerHTML = list.map((p) => `<label style="flex-direction:row;align-items:center;justify-content:space-between">
      ${esc(p.name)} <input type="number" min="0" max="100000" value="0" style="width:110px" data-product="${p.id}"></label>`).join("");
  };
}

export async function renderPurchasing(view) {
  view.innerHTML = `
    <div class="card toolbar">
      <label>Estado<select id="po-status">${options(STATUSES, "", { empty: "Todos" })}</select></label>
      <span style="flex:1"></span><button class="primary" id="po-new">+ Nueva orden</button>
    </div>
    <div class="card"><p class="muted" style="margin-top:0">Ciclo: BORRADOR → (aprobación humana) → PENDIENTE → RECIBIDA. Al recibir, las existencias de la sucursal aumentan y se mide si la entrega fue a tiempo.</p>
    <div class="table-wrap"><table><thead><tr><th>Orden</th><th>Estado</th><th>Proveedor</th><th>Sucursal</th><th>Productos</th><th>Entrega esperada</th>
      <th>Recibida</th><th class="num">Total</th><th></th></tr></thead><tbody id="po-body"></tbody></table></div></div>`;
  view.querySelector("#po-status").onchange = () => load(view).catch((e) => toast(e.message, "error"));
  view.querySelector("#po-new").onclick = () => openCreate(view).catch((e) => toast(e.message, "error"));
  view.querySelector("#po-body").onclick = async (e) => {
    const { act, id } = e.target.dataset;
    if (!act) return;
    const labels = { approve: "aprobar y enviar al proveedor", receive: "registrar la recepción de", cancel: "cancelar" };
    if (!confirmAction(`¿Desea ${labels[act]} la orden #${id}?`)) return;
    const done = await withButton(e.target, () => api.post(`/purchase-orders/${id}/${act}`), "Orden actualizada");
    if (done) await load(view);
  };
  await load(view);
}
