// CRUD de productos con validaciones del lado del servidor.
import { api, query } from "../api.js";
import { invalidate, lookup } from "../store.js";
import { badge, confirmAction, esc, fmt, openForm, options, toast, withButton } from "../ui.js";

function productFields(categories, suppliers, p = {}) {
  return `${p.id ? "" : `<label>SKU<input name="sku" required pattern="[A-Z]{3}-[0-9]{3,6}" placeholder="LAC-010" title="Formato AAA-000"></label>`}
    <label class="${p.id ? "full" : ""}">Nombre<input name="name" required minlength="2" maxlength="120" value="${esc(p.name ?? "")}"></label>
    <label>Categoría<select name="category_id" required>${options(categories, p.category_id, { empty: "Seleccione" })}</select></label>
    <label>Proveedor<select name="supplier_id" required>${options(suppliers, p.supplier_id, { empty: "Seleccione" })}</select></label>
    <label>Costo unitario (COP)<input name="unit_cost" type="number" min="1" step="0.01" required value="${p.unit_cost ?? ""}"></label>
    <label>Precio de venta (COP)<input name="unit_price" type="number" min="1" step="0.01" required value="${p.unit_price ?? ""}"></label>
    <label>Inventario mínimo<input name="min_stock" type="number" min="0" required value="${p.min_stock ?? 10}"></label>
    ${p.id ? `<label>Estado<select name="active">${options([{ id: "true", name: "Activo" }, { id: "false", name: "Inactivo" }], String(p.active))}</select></label>` : ""}`;
}

function payload(data) {
  const body = {
    name: data.get("name"), category_id: Number(data.get("category_id")), supplier_id: Number(data.get("supplier_id")),
    unit_cost: Number(data.get("unit_cost")), unit_price: Number(data.get("unit_price")), min_stock: Number(data.get("min_stock")),
  };
  if (data.has("sku")) body.sku = data.get("sku").toUpperCase();
  if (data.has("active")) body.active = data.get("active") === "true";
  return body;
}

async function load(view) {
  const q = view.querySelector("#p-text").value;
  const category_id = view.querySelector("#p-cat").value;
  const products = await api.get(`/products${query({ q, category_id })}`);
  view.querySelector("#p-body").innerHTML = products.map((p) => `<tr>
    <td>${esc(p.sku)}</td><td>${esc(p.name)}</td><td>${esc(p.category.name)}</td><td>${esc(p.supplier.name)}</td>
    <td class="num">${fmt.money(p.unit_cost)}</td><td class="num">${fmt.money(p.unit_price)}</td>
    <td class="num">${fmt.num(((p.unit_price - p.unit_cost) / p.unit_price) * 100)} %</td><td class="num">${p.min_stock}</td>
    <td>${p.active ? badge("Activo", "ok") : badge("Inactivo", "neutral")}</td>
    <td><div class="actions"><button class="small" data-edit="${p.id}">Editar</button><button class="small danger" data-del="${p.id}">Eliminar</button></div></td></tr>`).join("")
    || '<tr><td colspan="10" class="empty">Sin productos</td></tr>';
  return products;
}

export async function renderProducts(view) {
  const [categories, suppliers] = await Promise.all([lookup("categories"), lookup("suppliers")]);
  view.innerHTML = `
    <div class="card toolbar">
      <label>Buscar<input id="p-text" placeholder="Nombre o SKU"></label>
      <label>Categoría<select id="p-cat">${options(categories, "", { empty: "Todas" })}</select></label>
      <span style="flex:1"></span><button class="primary" id="p-new">+ Nuevo producto</button>
    </div>
    <div class="card table-wrap"><table><thead><tr><th>SKU</th><th>Nombre</th><th>Categoría</th><th>Proveedor</th><th class="num">Costo</th>
      <th class="num">Precio</th><th class="num">Margen</th><th class="num">Mínimo</th><th>Estado</th><th></th></tr></thead><tbody id="p-body"></tbody></table></div>`;
  let products = await load(view);
  const reload = async () => { products = await load(view); invalidate("products"); };
  view.querySelector("#p-text").oninput = () => reload().catch((e) => toast(e.message, "error"));
  view.querySelector("#p-cat").onchange = () => reload().catch((e) => toast(e.message, "error"));
  view.querySelector("#p-new").onclick = () => openForm({
    title: "Nuevo producto", fields: productFields(categories, suppliers),
    onSubmit: async (data) => { await api.post("/products", payload(data)); toast("Producto creado (registrado con 0 unidades en cada sucursal)"); await reload(); },
  });
  view.querySelector("#p-body").onclick = async (e) => {
    const { edit, del } = e.target.dataset;
    if (edit) {
      const product = products.find((p) => String(p.id) === edit);
      openForm({ title: `Editar ${product.name}`, fields: productFields(categories, suppliers, product),
        onSubmit: async (data) => { await api.patch(`/products/${edit}`, payload(data)); toast("Producto actualizado"); await reload(); } });
    }
    if (del && confirmAction("¿Eliminar el producto? Solo es posible si no tiene ventas ni existencias.")) {
      if ((await withButton(e.target, () => api.del(`/products/${del}`), "Producto eliminado")) !== undefined) await reload();
    }
  };
}
