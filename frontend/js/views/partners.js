// CRUD de proveedores y clientes.
import { api } from "../api.js";
import { invalidate } from "../store.js";
import { badge, confirmAction, esc, openForm, options, toast, withButton } from "../ui.js";

function supplierFields(s = {}) {
  return `<label class="full">Razón social<input name="name" required minlength="2" maxlength="100" value="${esc(s.name ?? "")}"></label>
    ${s.id ? "" : `<label>NIT<input name="nit" required pattern="[0-9]{6,12}-[0-9]" placeholder="900123456-7"></label>`}
    <label>Correo<input name="email" type="email" required value="${esc(s.email ?? "")}"></label>
    <label>Teléfono<input name="phone" required minlength="7" maxlength="30" value="${esc(s.phone ?? "")}"></label>
    <label>Tiempo de entrega (días)<input name="lead_time_days" type="number" min="1" max="60" required value="${s.lead_time_days ?? 3}"></label>
    ${s.id ? `<label>Estado<select name="active">${options([{ id: "true", name: "Activo" }, { id: "false", name: "Inactivo" }], String(s.active))}</select></label>` : ""}`;
}

export async function renderSuppliers(view) {
  view.innerHTML = `<div class="card toolbar"><span class="muted">Proveedores que abastecen las sucursales.</span><span style="flex:1"></span>
    <button class="primary" id="s-new">+ Nuevo proveedor</button></div>
    <div class="card table-wrap"><table><thead><tr><th>Razón social</th><th>NIT</th><th>Correo</th><th>Teléfono</th><th class="num">Entrega (días)</th><th>Estado</th><th></th></tr></thead>
    <tbody id="s-body"></tbody></table></div>`;
  let suppliers = [];
  const load = async () => {
    suppliers = await api.get("/suppliers");
    invalidate("suppliers");
    view.querySelector("#s-body").innerHTML = suppliers.map((s) => `<tr><td>${esc(s.name)}</td><td>${esc(s.nit)}</td><td>${esc(s.email)}</td>
      <td>${esc(s.phone)}</td><td class="num">${s.lead_time_days}</td><td>${s.active ? badge("Activo", "ok") : badge("Inactivo", "neutral")}</td>
      <td><button class="small" data-edit="${s.id}">Editar</button></td></tr>`).join("");
  };
  const body = (data) => {
    const b = { name: data.get("name"), email: data.get("email"), phone: data.get("phone"), lead_time_days: Number(data.get("lead_time_days")) };
    if (data.has("nit")) b.nit = data.get("nit");
    if (data.has("active")) b.active = data.get("active") === "true";
    return b;
  };
  view.querySelector("#s-new").onclick = () => openForm({ title: "Nuevo proveedor", fields: supplierFields(),
    onSubmit: async (data) => { await api.post("/suppliers", body(data)); toast("Proveedor creado"); await load(); } });
  view.querySelector("#s-body").onclick = (e) => {
    const s = suppliers.find((x) => String(x.id) === e.target.dataset.edit);
    if (s) openForm({ title: `Editar ${s.name}`, fields: supplierFields(s),
      onSubmit: async (data) => { await api.patch(`/suppliers/${s.id}`, body(data)); toast("Proveedor actualizado"); await load(); } });
  };
  await load();
}

function customerFields(c = {}) {
  return `<label class="full">Nombre completo<input name="full_name" required minlength="3" maxlength="120" value="${esc(c.full_name ?? "")}"></label>
    ${c.id ? "" : `<label>Documento<input name="document" required pattern="[0-9]{6,12}"></label>`}
    <label>Correo<input name="email" type="email" required value="${esc(c.email ?? "")}"></label>
    <label>Teléfono<input name="phone" required minlength="7" maxlength="30" value="${esc(c.phone ?? "")}"></label>`;
}

export async function renderCustomers(view) {
  view.innerHTML = `<div class="card toolbar"><label>Buscar<input id="c-text" placeholder="Nombre o documento"></label><span style="flex:1"></span>
    <button class="primary" id="c-new">+ Nuevo cliente</button></div>
    <div class="card table-wrap"><table><thead><tr><th>Documento</th><th>Nombre</th><th>Correo</th><th>Teléfono</th><th></th></tr></thead>
    <tbody id="c-body"></tbody></table><p class="muted">Todos los clientes son ficticios.</p></div>`;
  let customers = [];
  const render = () => {
    const text = view.querySelector("#c-text").value.toLowerCase();
    const rows = customers.filter((c) => !text || c.full_name.toLowerCase().includes(text) || c.document.includes(text)).slice(0, 100);
    view.querySelector("#c-body").innerHTML = rows.map((c) => `<tr><td>${esc(c.document)}</td><td>${esc(c.full_name)}</td><td>${esc(c.email)}</td><td>${esc(c.phone)}</td>
      <td><div class="actions"><button class="small" data-edit="${c.id}">Editar</button><button class="small danger" data-del="${c.id}">Eliminar</button></div></td></tr>`).join("");
  };
  const load = async () => { customers = await api.get("/customers"); render(); };
  const body = (data) => {
    const b = { full_name: data.get("full_name"), email: data.get("email"), phone: data.get("phone") };
    if (data.has("document")) b.document = data.get("document");
    return b;
  };
  view.querySelector("#c-text").oninput = render;
  view.querySelector("#c-new").onclick = () => openForm({ title: "Nuevo cliente", fields: customerFields(),
    onSubmit: async (data) => { await api.post("/customers", body(data)); toast("Cliente creado"); await load(); } });
  view.querySelector("#c-body").onclick = async (e) => {
    const { edit, del } = e.target.dataset;
    const c = customers.find((x) => String(x.id) === (edit || del));
    if (edit) openForm({ title: `Editar ${c.full_name}`, fields: customerFields(c),
      onSubmit: async (data) => { await api.patch(`/customers/${c.id}`, body(data)); toast("Cliente actualizado"); await load(); } });
    if (del && confirmAction(`¿Eliminar a ${c.full_name}? Solo es posible si no tiene compras.`)) {
      if ((await withButton(e.target, () => api.del(`/customers/${c.id}`), "Cliente eliminado")) !== undefined) await load();
    }
  };
  await load();
}
