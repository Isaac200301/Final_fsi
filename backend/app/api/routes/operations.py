"""Endpoints operativos: inventario, ventas y órdenes de compra (flujos de negocio)."""
from fastapi import APIRouter, Depends, Query, status

from backend.app.api.deps import get_inventory_service, get_purchasing_service, get_sales_service
from backend.app.models import PurchaseOrderStatus
from backend.app.schemas.catalog import InventoryAdjust, InventoryRead
from backend.app.schemas.purchasing import PurchaseOrderCreate, PurchaseOrderRead
from backend.app.schemas.sales import SaleCreate, SaleRead
from backend.app.services.inventory import InventoryService
from backend.app.services.purchasing import PurchasingService
from backend.app.services.sales import SalesService

router = APIRouter()


@router.get("/inventory", response_model=list[InventoryRead], tags=["Inventario"])
def list_inventory(branch_id: int | None = Query(None, gt=0), service: InventoryService = Depends(get_inventory_service)):
    return service.list(branch_id)


@router.post("/inventory/adjust", response_model=InventoryRead, tags=["Inventario"])
def adjust_inventory(data: InventoryAdjust, service: InventoryService = Depends(get_inventory_service)):
    return service.adjust(data)


@router.get("/sales", response_model=list[SaleRead], tags=["Ventas"])
def list_sales(branch_id: int | None = Query(None, gt=0), limit: int = Query(50, ge=1, le=500),
               service: SalesService = Depends(get_sales_service)):
    return service.list(branch_id=branch_id, limit=limit)


@router.get("/sales/{sale_id}", response_model=SaleRead, tags=["Ventas"])
def get_sale(sale_id: int, service: SalesService = Depends(get_sales_service)):
    return service.get(sale_id)


@router.post("/sales", response_model=SaleRead, status_code=status.HTTP_201_CREATED, tags=["Ventas"])
def register_sale(data: SaleCreate, service: SalesService = Depends(get_sales_service)):
    return service.register(data)


@router.get("/purchase-orders", response_model=list[PurchaseOrderRead], tags=["Compras"])
def list_orders(status_filter: PurchaseOrderStatus | None = Query(None, alias="status"),
                supplier_id: int | None = Query(None, gt=0), branch_id: int | None = Query(None, gt=0),
                service: PurchasingService = Depends(get_purchasing_service)):
    return service.list(status_filter, supplier_id, branch_id)


@router.post("/purchase-orders", response_model=PurchaseOrderRead, status_code=status.HTTP_201_CREATED, tags=["Compras"])
def create_order(data: PurchaseOrderCreate, service: PurchasingService = Depends(get_purchasing_service)):
    return service.create(data)


@router.post("/purchase-orders/{order_id}/approve", response_model=PurchaseOrderRead, tags=["Compras"])
def approve_order(order_id: int, service: PurchasingService = Depends(get_purchasing_service)):
    return service.approve(order_id)


@router.post("/purchase-orders/{order_id}/receive", response_model=PurchaseOrderRead, tags=["Compras"])
def receive_order(order_id: int, service: PurchasingService = Depends(get_purchasing_service)):
    return service.receive(order_id)


@router.post("/purchase-orders/{order_id}/cancel", response_model=PurchaseOrderRead, tags=["Compras"])
def cancel_order(order_id: int, service: PurchasingService = Depends(get_purchasing_service)):
    return service.cancel(order_id)
