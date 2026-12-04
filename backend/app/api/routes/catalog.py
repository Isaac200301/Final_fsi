"""Endpoints de catálogo: sucursales, categorías, productos, proveedores y clientes (CRUD)."""
from fastapi import APIRouter, Depends, Query, status

from backend.app.api.deps import get_customer_service, get_product_service, get_supplier_service
from backend.app.schemas.catalog import (
    BranchRead, CategoryRead, ProductCreate, ProductRead, ProductUpdate, SupplierCreate, SupplierRead, SupplierUpdate,
)
from backend.app.schemas.sales import CustomerCreate, CustomerRead, CustomerUpdate
from backend.app.services.catalog import CustomerService, ProductService, SupplierService

router = APIRouter(tags=["Catálogo"])


@router.get("/branches", response_model=list[BranchRead])
def list_branches(service: ProductService = Depends(get_product_service)):
    return service.branches()


@router.get("/categories", response_model=list[CategoryRead])
def list_categories(service: ProductService = Depends(get_product_service)):
    return service.categories()


@router.get("/products", response_model=list[ProductRead])
def list_products(q: str | None = Query(None, max_length=60), category_id: int | None = Query(None, gt=0),
                  only_active: bool = False, service: ProductService = Depends(get_product_service)):
    return service.search(q, category_id, only_active)


@router.get("/products/{product_id}", response_model=ProductRead)
def get_product(product_id: int, service: ProductService = Depends(get_product_service)):
    return service.get(product_id)


@router.post("/products", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
def create_product(data: ProductCreate, service: ProductService = Depends(get_product_service)):
    return service.create(data)


@router.patch("/products/{product_id}", response_model=ProductRead)
def update_product(product_id: int, data: ProductUpdate, service: ProductService = Depends(get_product_service)):
    return service.update(product_id, data)


@router.delete("/products/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(product_id: int, service: ProductService = Depends(get_product_service)):
    service.delete(product_id)


@router.get("/suppliers", response_model=list[SupplierRead])
def list_suppliers(service: SupplierService = Depends(get_supplier_service)):
    return service.list()


@router.post("/suppliers", response_model=SupplierRead, status_code=status.HTTP_201_CREATED)
def create_supplier(data: SupplierCreate, service: SupplierService = Depends(get_supplier_service)):
    return service.create(data)


@router.patch("/suppliers/{supplier_id}", response_model=SupplierRead)
def update_supplier(supplier_id: int, data: SupplierUpdate, service: SupplierService = Depends(get_supplier_service)):
    return service.update(supplier_id, data)


@router.get("/customers", response_model=list[CustomerRead])
def list_customers(service: CustomerService = Depends(get_customer_service)):
    return service.list()


@router.post("/customers", response_model=CustomerRead, status_code=status.HTTP_201_CREATED)
def create_customer(data: CustomerCreate, service: CustomerService = Depends(get_customer_service)):
    return service.create(data)


@router.patch("/customers/{customer_id}", response_model=CustomerRead)
def update_customer(customer_id: int, data: CustomerUpdate, service: CustomerService = Depends(get_customer_service)):
    return service.update(customer_id, data)


@router.delete("/customers/{customer_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_customer(customer_id: int, service: CustomerService = Depends(get_customer_service)):
    service.delete(customer_id)
