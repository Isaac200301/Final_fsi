"""Endpoints de IA: chatbot y agentes."""
import json

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.ai.agents.base import AgentContext
from backend.app.ai.agents.commercial_agent import CommercialAnalystAgent
from backend.app.ai.agents.inventory_agent import InventoryAnalystAgent
from backend.app.ai.agents.orchestrator import AgentOrchestrator
from backend.app.ai.chatbot.service import ChatbotService
from backend.app.api.deps import (
    get_chatbot, get_commercial_agent, get_inventory_agent, get_orchestrator, get_period,
)
from backend.app.core.config import Settings, get_settings
from backend.app.core.database import get_db
from backend.app.repositories.traceability import AgentRunRepository
from backend.app.schemas.common import PeriodFilter

router = APIRouter(prefix="/ai", tags=["Inteligencia artificial"])


class ChatTurn(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(max_length=4000)


class ChatRequest(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    history: list[ChatTurn] = Field(default_factory=list, max_length=20)


class AgentRequest(BaseModel):
    request: str = Field(default="", max_length=500)
    allow_writes: bool = Field(default=False, description="Permite al agente de inventario crear órdenes en BORRADOR")


@router.get("/status")
def ai_status(settings: Settings = Depends(get_settings)):
    return {"llm_enabled": settings.llm_enabled, "provider": settings.llm_provider if settings.llm_enabled else None,
            "model": settings.model_name if settings.llm_enabled else None,
            "mode": "llm" if settings.llm_enabled else "determinista"}


@router.post("/chat")
def chat(data: ChatRequest, chatbot: ChatbotService = Depends(get_chatbot)):
    return chatbot.ask(data.question, [t.model_dump() for t in data.history]).to_dict()


@router.post("/agents/inventory")
def run_inventory_agent(data: AgentRequest, period: PeriodFilter = Depends(get_period),
                        agent: InventoryAnalystAgent = Depends(get_inventory_agent)):
    return agent.run(AgentContext(period=period, request=data.request, allow_writes=data.allow_writes)).to_dict()


@router.post("/agents/commercial")
def run_commercial_agent(data: AgentRequest, period: PeriodFilter = Depends(get_period),
                         agent: CommercialAnalystAgent = Depends(get_commercial_agent)):
    return agent.run(AgentContext(period=period, request=data.request)).to_dict()


@router.post("/agents/coordinated")
def run_coordinated(data: AgentRequest, period: PeriodFilter = Depends(get_period),
                    orchestrator: AgentOrchestrator = Depends(get_orchestrator)):
    return orchestrator.run(AgentContext(period=period, request=data.request, allow_writes=data.allow_writes)).to_dict()


@router.get("/agents/runs")
def agent_runs(agent: str | None = Query(None, max_length=60), limit: int = Query(20, ge=1, le=100),
               db: Session = Depends(get_db)):
    return [{"id": r.id, "created_at": r.created_at, "agent": r.agent, "mode": r.mode,
             "request": json.loads(r.request), "summary": r.summary, "tool_calls": json.loads(r.tool_calls)}
            for r in AgentRunRepository(db).latest(agent, limit)]
