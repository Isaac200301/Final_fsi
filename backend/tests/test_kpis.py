"""Verifica las fórmulas de los KPI contra valores calculados a mano sobre el dataset pequeño."""
import pytest

from backend.app.core.config import Settings
from backend.app.services.analytics import AnalyticsService
from backend.app.services.kpis import KpiService
from backend.tests.conftest import period


@pytest.fixture
def kpis(db, settings, clock):
    service = KpiService(AnalyticsService(db, settings, clock))
    return {k.key: k for k in service.compute(period())}


def test_total_sales_and_average_ticket(kpis):
    assert kpis["ventas_totales"].value == 26000.0          # 22 000 + 4 000 + 0
    assert kpis["ventas_totales"].previous_value == 10000.0
    assert kpis["ticket_promedio"].value == pytest.approx(26000 / 3, abs=0.01)


def test_gross_margin(kpis):
    # (26 000 − 19 000) / 26 000 × 100; costo = 16 000 + 3 000
    assert kpis["margen_bruto"].value == pytest.approx((26000 - 19000) / 26000 * 100, abs=0.01)


def test_stockout_level(kpis):
    # 6 referencias producto-sucursal activas; 1 agotada (arroz en Centro)
    assert kpis["nivel_agotamiento"].detail == {"agotadas": 1, "referencias": 6}
    assert kpis["nivel_agotamiento"].value == pytest.approx(16.67, abs=0.01)


def test_low_rotation(db, settings, clock):
    # Proporción de venta = vendidas / (vendidas + existencias):
    #   Quinua 0 / 100 = 0;  Arroz 2 / 32 = 0.0625;  Leche 5 / 29 = 0.172  → las tres bajo el umbral 0.2
    rows = AnalyticsService(db, settings, clock).low_rotation_products(period())
    assert [(r["product"], r["sell_through"]) for r in rows] == [("Quinua", 0.0), ("Arroz", 0.062), ("Leche", 0.172)]
    stricter = Settings(_env_file=None, low_rotation_threshold=0.1)
    assert [r["product"] for r in AnalyticsService(db, stricter, clock).low_rotation_products(period())] == ["Quinua", "Arroz"]


def test_order_fulfillment(kpis):
    # 3 órdenes vencidas en el periodo: 1 a tiempo, 1 tarde, 1 sin entregar → 33.33 %
    detail = kpis["cumplimiento_pedidos"].detail
    assert (detail["due_orders"], detail["on_time"], detail["late"], detail["not_delivered"]) == (3, 1, 1, 1)
    assert kpis["cumplimiento_pedidos"].value == pytest.approx(33.33, abs=0.01)


def test_recurring_customers(kpis):
    # Ana compró 2 veces, Luis 1 vez
    assert kpis["clientes_recurrentes"].value == 1
    assert kpis["clientes_recurrentes"].detail["identificados"] == 2


def test_inventory_turnover_uses_average_inventory(kpis):
    detail = kpis["rotacion_inventario"].detail
    expected_avg = (detail["start_inventory_value"] + detail["end_inventory_value"]) / 2
    assert detail["avg_inventory_value"] == pytest.approx(expected_avg, abs=0.01)
    assert kpis["rotacion_inventario"].value == pytest.approx(19000 / expected_avg, abs=0.01)


def test_branch_filter_restricts_kpis(db, settings, clock):
    service = KpiService(AnalyticsService(db, settings, clock))
    norte = {k.key: k for k in service.compute(period(branch_id=2))}
    assert norte["ventas_totales"].value == 0.0
    assert norte["nivel_agotamiento"].detail["referencias"] == 3


def test_each_kpi_has_technical_sheet(kpis):
    assert len(kpis) >= 6
    for kpi in kpis.values():
        assert kpi.name and kpi.definition and kpi.formula and kpi.source and kpi.period


def test_interpretation_mentions_alerts(db, settings, clock):
    service = KpiService(AnalyticsService(db, settings, clock))
    notes = service.interpretation(service.compute(period()))
    assert any("agotadas" in n for n in notes)
    assert any("crecieron" in n for n in notes)
