"""Pruebas de la API REST: respuestas, validaciones y manejo de errores."""


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_dashboard_returns_kpis_charts_and_interpretation(client):
    data = client.get("/api/dashboard?start=2026-11-05&end=2026-12-04").json()
    assert len(data["kpis"]) == 8
    assert {"sales_by_day", "sales_by_branch", "sales_by_category", "top_products"} <= set(data["charts"])
    assert len(data["charts"]["sales_by_day"]) == 30
    assert data["interpretation"] and data["ai_data_usage"]


def test_dashboard_rejects_inverted_period(client):
    response = client.get("/api/dashboard?start=2026-12-04&end=2026-11-01")
    assert response.status_code == 422 and "fecha inicial" in response.json()["detail"]


def test_validation_errors_are_in_spanish(client):
    response = client.post("/api/products", json={"sku": "malo", "name": "X", "category_id": 1, "supplier_id": 1,
                                                  "unit_cost": 10, "unit_price": 20, "min_stock": 1})
    assert response.status_code == 422
    assert "no tiene el formato esperado" in response.json()["detail"]
    assert "al menos 2 caracteres" in response.json()["detail"]


def test_not_found_returns_404(client):
    response = client.get("/api/products/99999")
    assert response.status_code == 404 and "no existe" in response.json()["detail"]


def test_invalid_state_transition_returns_422(client):
    received = client.get("/api/purchase-orders?status=RECIBIDA").json()[0]
    response = client.post(f"/api/purchase-orders/{received['id']}/approve")
    assert response.status_code == 422


def test_csv_reports(client):
    response = client.get("/api/reports/replenishment.csv")
    assert response.status_code == 200 and response.headers["content-type"].startswith("text/csv")
    assert "Cantidad sugerida" in response.text.splitlines()[0]
    assert "Ventas (COP)" in client.get("/api/reports/sales-by-product.csv").text


def test_chat_endpoint_validates_and_answers(client):
    assert client.post("/api/ai/chat", json={"question": "a"}).status_code == 422
    data = client.post("/api/ai/chat", json={"question": "¿Qué proveedores tienen pedidos pendientes?"}).json()
    assert data["ai_generated"] is True and data["tool_calls"][0]["name"] == "get_pending_purchase_orders"


def test_coordinated_agents_endpoint(client):
    data = client.post("/api/ai/agents/coordinated", json={}).json()
    assert data["flow"] == ["analista_comercial", "handoff", "analista_inventario"]
    assert data["inventory"]["notice"] and data["commercial"]["run_id"]
    runs = client.get("/api/ai/agents/runs").json()
    assert {r["agent"] for r in runs} >= {"analista_comercial", "analista_inventario"}


def test_ai_status_reports_deterministic_mode(client):
    assert client.get("/api/ai/status").json()["mode"] == "determinista"
