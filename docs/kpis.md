# Ficha técnica de los KPI

Periodo de análisis por defecto: últimos 30 días (configurable con los filtros del dashboard: fechas y sucursal).
Todos se calculan en `backend/app/services/analytics.py` y `backend/app/services/kpis.py`, la misma fuente que usan
el chatbot (`get_kpis`) y los agentes. Las fórmulas están verificadas en `backend/tests/test_kpis.py`.

| # | KPI | Definición | Fórmula | Fuente de datos | Periodo |
|---|---|---|---|---|---|
| 1 | Ventas totales | Valor facturado en el periodo | Σ `sales.total` | `sales` | Periodo filtrado (compara con el anterior de igual duración) |
| 2 | Ticket promedio | Valor medio por venta | Ventas totales / número de ventas | `sales` | Periodo filtrado |
| 3 | Margen bruto | % de las ventas que queda tras el costo | (Ventas − costo vendido) / ventas × 100 | `sales.total`, `sales.total_cost` | Periodo filtrado |
| 4 | Nivel de agotamiento | % de referencias producto-sucursal sin existencias | Referencias con existencias = 0 / referencias activas × 100 | `inventory`, `products` | Existencias actuales |
| 5 | Productos de baja rotación | Productos que se venden poco frente a lo que hay | Nº de productos con vendidas / (vendidas + existencias) < umbral (0,2) | `sale_items`, `inventory` | Periodo filtrado |
| 6 | Cumplimiento de pedidos | Órdenes entregadas a tiempo | Órdenes recibidas con fecha ≤ fecha esperada / órdenes con fecha esperada vencida en el periodo × 100 | `purchase_orders` | Periodo filtrado |
| 7 | Clientes recurrentes | Clientes con más de una compra | Nº de clientes identificados con > 1 compra | `sales`, `customers` | Periodo filtrado |
| 8 | Rotación de inventario | Veces que se vendió el inventario promedio | Costo vendido / ((inventario inicial + final) / 2), a costo actual | `sale_items`, `purchase_orders`, `inventory` | Periodo filtrado |

## Criterios auxiliares (usados por el agente de inventario y el KPI 4)

- **AGOTADO**: existencias = 0. **BAJO_MINIMO**: existencias < inventario mínimo del producto.
  **RIESGO**: días de cobertura (existencias / demanda diaria) < `STOCKOUT_COVERAGE_DAYS` (7).
- **Cantidad sugerida** = demanda diaria × (tiempo de entrega del proveedor + días objetivo) + mínimo − existencias − unidades ya pedidas.
