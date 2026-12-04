"""Proveedores de dependencias (inyección de dependencias de FastAPI)."""
from datetime import date

from fastapi import Depends, Query
from pydantic import ValidationError
from sqlalchemy.orm import Session

from backend.app.ai.agents.commercial_agent import CommercialAnalystAgent
from backend.app.ai.agents.inventory_agent import InventoryAnalystAgent
from backend.app.ai.agents.orchestrator import AgentOrchestrator
from backend.app.ai.chatbot.service import ChatbotService
from backend.app.ai.llm.anthropic_client import build_llm
from backend.app.ai.llm.base import ToolCallingLLM
from backend.app.ai.tools.business_tools import READ_ONLY_TOOLS, BusinessToolFactory
from backend.app.ai.tools.registry import ToolRegistry
from backend.app.core.clock import Clock, SystemClock
from backend.app.core.config import Settings, get_settings
from backend.app.core.database import get_db
from backend.app.core.exceptions import BusinessRuleError
from backend.app.api.errors import translate
from backend.app.schemas.common import PeriodFilter
from backend.app.services.analytics import AnalyticsService
from backend.app.services.audit import AuditService
from backend.app.services.catalog import CustomerService, ProductService, SupplierService
from backend.app.services.inventory import InventoryService
from backend.app.services.kpis import KpiService
from backend.app.services.purchasing import PurchasingService
from backend.app.services.reports import ReportService
from backend.app.services.sales import SalesService

_system_clock = SystemClock()


def get_clock() -> Clock:
    return _system_clock


def get_llm(settings: Settings = Depends(get_settings)) -> ToolCallingLLM | None:
    return build_llm(settings)


def get_period(start: date | None = Query(None), end: date | None = Query(None),
               branch_id: int | None = Query(None, gt=0)) -> PeriodFilter:
    data = {"branch_id": branch_id}
    if start:
        data["start"] = start
    if end:
        data["end"] = end
    try:
        return PeriodFilter(**data)
    except ValidationError as exc:
        raise BusinessRuleError("; ".join(translate(e) for e in exc.errors())) from exc


def get_audit(db: Session = Depends(get_db), clock: Clock = Depends(get_clock)) -> AuditService:
    return AuditService(db, clock)


def get_product_service(db: Session = Depends(get_db), audit: AuditService = Depends(get_audit)) -> ProductService:
    return ProductService(db, audit)


def get_supplier_service(db: Session = Depends(get_db), audit: AuditService = Depends(get_audit)) -> SupplierService:
    return SupplierService(db, audit)


def get_customer_service(db: Session = Depends(get_db), audit: AuditService = Depends(get_audit)) -> CustomerService:
    return CustomerService(db, audit)


def get_inventory_service(db: Session = Depends(get_db), audit: AuditService = Depends(get_audit)) -> InventoryService:
    return InventoryService(db, audit)


def get_sales_service(db: Session = Depends(get_db), audit: AuditService = Depends(get_audit),
                      clock: Clock = Depends(get_clock)) -> SalesService:
    return SalesService(db, audit, clock)


def get_purchasing_service(db: Session = Depends(get_db), audit: AuditService = Depends(get_audit),
                           clock: Clock = Depends(get_clock)) -> PurchasingService:
    return PurchasingService(db, audit, clock)


def get_analytics(db: Session = Depends(get_db), settings: Settings = Depends(get_settings),
                  clock: Clock = Depends(get_clock)) -> AnalyticsService:
    return AnalyticsService(db, settings, clock)


def get_kpi_service(analytics: AnalyticsService = Depends(get_analytics)) -> KpiService:
    return KpiService(analytics)


def get_report_service(analytics: AnalyticsService = Depends(get_analytics)) -> ReportService:
    return ReportService(analytics)


def get_tools(db: Session = Depends(get_db), clock: Clock = Depends(get_clock)) -> ToolRegistry:
    return BusinessToolFactory(db, clock).build()


def get_chatbot(tools: ToolRegistry = Depends(get_tools), llm: ToolCallingLLM | None = Depends(get_llm),
                clock: Clock = Depends(get_clock)) -> ChatbotService:
    return ChatbotService(tools.subset(READ_ONLY_TOOLS), llm, clock)


def get_inventory_agent(tools: ToolRegistry = Depends(get_tools), db: Session = Depends(get_db),
                        llm: ToolCallingLLM | None = Depends(get_llm), clock: Clock = Depends(get_clock)) -> InventoryAnalystAgent:
    return InventoryAnalystAgent(tools, db, llm, clock)


def get_commercial_agent(tools: ToolRegistry = Depends(get_tools), db: Session = Depends(get_db),
                         llm: ToolCallingLLM | None = Depends(get_llm), clock: Clock = Depends(get_clock)) -> CommercialAnalystAgent:
    return CommercialAnalystAgent(tools, db, llm, clock)


def get_orchestrator(commercial: CommercialAnalystAgent = Depends(get_commercial_agent),
                     inventory: InventoryAnalystAgent = Depends(get_inventory_agent)) -> AgentOrchestrator:
    return AgentOrchestrator(commercial, inventory)
