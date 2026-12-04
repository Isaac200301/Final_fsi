// Dashboard gerencial: tarjetas KPI con ficha técnica, gráficos, filtros e interpretación.
import { api, query } from "../api.js";
import { lookup } from "../store.js";
import { esc, fmt, options, toast } from "../ui.js";

const charts = [];
const state = { start: "", end: "", branch_id: "" };

function css(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

function formatKpi(kpi) {
  if (kpi.unit === "COP") return fmt.money(kpi.value);
  if (kpi.unit === "%") return `${fmt.num(kpi.value)} %`;
  if (kpi.unit === "veces") return `${fmt.num(kpi.value)}×`;
  return `${fmt.num(kpi.value)} ${kpi.unit}`;
}

function delta(kpi) {
  if (kpi.previous_value === null || kpi.previous_value === undefined) return "";
  if (!kpi.previous_value) return '<div class="delta">Sin datos del periodo anterior</div>';
  const change = ((kpi.value - kpi.previous_value) / kpi.previous_value) * 100;
  const arrow = change >= 0 ? "▲" : "▼";
  return `<div class="delta">${arrow} ${fmt.num(Math.abs(change))} % vs periodo anterior</div>`;
}

function kpiCard(kpi) {
  return `<div class="card kpi">
    <div class="label">${esc(kpi.name)}</div>
    <div class="value">${esc(formatKpi(kpi))}</div>
    ${delta(kpi)}
    <details><summary>Ficha del indicador</summary>
      <p><strong>Definición:</strong> ${esc(kpi.definition)}</p>
      <p><strong>Fórmula:</strong> ${esc(kpi.formula)}</p>
      <p><strong>Periodo:</strong> ${esc(kpi.period)}</p>
      <p><strong>Fuente:</strong> ${esc(kpi.source)}</p>
    </details></div>`;
}

function baseOptions(horizontal = false, money = true) {
  const tick = { color: css("--text-2") };
  const valueAxis = { grid: { color: css("--grid") }, ticks: { ...tick, callback: (v) => (money ? fmt.money(v) : fmt.num(v)) }, beginAtZero: true };
  const categoryAxis = { grid: { display: false }, ticks: tick };
  return {
    responsive: true, maintainAspectRatio: false, indexAxis: horizontal ? "y" : "x",
    interaction: { mode: "index", intersect: false },
    plugins: { legend: { display: false }, tooltip: { callbacks: { label: (c) => ` ${money ? fmt.money(c.parsed[horizontal ? "x" : "y"]) : fmt.num(c.parsed.y)}` } } },
    scales: horizontal ? { x: valueAxis, y: categoryAxis } : { x: categoryAxis, y: valueAxis },
  };
}

function drawCharts(data) {
  charts.splice(0).forEach((c) => c.destroy());
  if (!window.Chart) return;
  const color = css("--series-1");
  const bar = { backgroundColor: color, borderRadius: 4, borderSkipped: "start", maxBarThickness: 28 };
  const byDay = data.charts.sales_by_day;
  charts.push(new Chart(document.getElementById("chart-day"), {
    type: "line",
    data: { labels: byDay.map((d) => fmt.day(d.date)), datasets: [{ data: byDay.map((d) => d.revenue), borderColor: color, backgroundColor: color, borderWidth: 2, pointRadius: 0, pointHoverRadius: 5, tension: 0.25 }] },
    options: baseOptions(),
  }));
  const branches = data.charts.sales_by_branch;
  charts.push(new Chart(document.getElementById("chart-branch"), {
    type: "bar", data: { labels: branches.map((b) => b.branch.replace("MercaRío ", "")), datasets: [{ data: branches.map((b) => b.revenue), ...bar }] },
    options: baseOptions(),
  }));
  const categories = data.charts.sales_by_category;
  charts.push(new Chart(document.getElementById("chart-category"), {
    type: "bar", data: { labels: categories.map((c) => c.category), datasets: [{ data: categories.map((c) => c.revenue), ...bar }] },
    options: baseOptions(true),
  }));
  const top = data.charts.top_products;
  charts.push(new Chart(document.getElementById("chart-top"), {
    type: "bar", data: { labels: top.map((p) => p.product), datasets: [{ data: top.map((p) => p.revenue), ...bar }] },
    options: baseOptions(true),
  }));
}

async function load(view) {
  const data = await api.get(`/dashboard${query(state)}`);
  state.start = data.period.start;
  state.end = data.period.end;
  view.querySelector("#f-start").value = state.start;
  view.querySelector("#f-end").value = state.end;
  view.querySelector("#kpis").innerHTML = data.kpis.map(kpiCard).join("");
  view.querySelector("#interpretation").innerHTML = data.interpretation.map((t) => `<li>${esc(t)}</li>`).join("");
  view.querySelector("#ai-usage").innerHTML = data.ai_data_usage.map((t) => `<li>${esc(t)}</li>`).join("");
  view.querySelector("#period-label").textContent = `${data.period.days} días`;
  drawCharts(data);
}

export async function renderDashboard(view) {
  const branches = await lookup("branches");
  view.innerHTML = `
    <div class="card toolbar">
      <label>Desde<input type="date" id="f-start"></label>
      <label>Hasta<input type="date" id="f-end"></label>
      <label>Sucursal<select id="f-branch">${options(branches, state.branch_id, { empty: "Todas las sucursales" })}</select></label>
      <button class="primary" id="f-apply">Aplicar filtros</button>
      <button id="f-reset">Últimos 30 días</button>
      <span class="muted" id="period-label"></span>
      <span style="flex:1"></span>
      <button id="dl-sales">Exportar ventas (CSV)</button>
      <button id="dl-repl">Exportar reposición (CSV)</button>
    </div>
    <div class="kpis" id="kpis"></div>
    <div class="grid grid-2">
      <div class="card"><h2>Ventas por día (COP)</h2><div class="chart-box"><canvas id="chart-day" aria-label="Ventas por día"></canvas></div></div>
      <div class="card"><h2>Ventas por sucursal (COP)</h2><div class="chart-box"><canvas id="chart-branch" aria-label="Ventas por sucursal"></canvas></div></div>
      <div class="card"><h2>Ventas por categoría (COP)</h2><div class="chart-box"><canvas id="chart-category" aria-label="Ventas por categoría"></canvas></div></div>
      <div class="card"><h2>Productos con más ingresos (COP)</h2><div class="chart-box"><canvas id="chart-top" aria-label="Top productos"></canvas></div></div>
    </div>
    <div class="grid grid-2">
      <div class="card"><h2>Interpretación de resultados</h2><ul class="interpretation" id="interpretation"></ul></div>
      <div class="card ai-box"><h2>Cómo usan estos datos el chatbot y los agentes</h2><ul class="interpretation" id="ai-usage"></ul></div>
    </div>`;
  const read = () => {
    state.start = view.querySelector("#f-start").value;
    state.end = view.querySelector("#f-end").value;
    state.branch_id = view.querySelector("#f-branch").value;
  };
  view.querySelector("#f-apply").onclick = () => { read(); load(view).catch((e) => toast(e.message, "error")); };
  view.querySelector("#f-reset").onclick = () => { Object.assign(state, { start: "", end: "" }); load(view); };
  view.querySelector("#dl-sales").onclick = () => { read(); location.href = `/api/reports/sales-by-product.csv${query(state)}`; };
  view.querySelector("#dl-repl").onclick = () => { read(); location.href = `/api/reports/replenishment.csv${query(state)}`; };
  await load(view);
}
