"""Repositorios de trazabilidad."""
from collections.abc import Sequence

from sqlalchemy import select

from backend.app.models import AgentRun, AuditLog
from backend.app.repositories.base import SqlAlchemyRepository


class AuditLogRepository(SqlAlchemyRepository[AuditLog]):
    model = AuditLog
    entity_label = "Registro de bitácora"

    def latest(self, limit: int = 100) -> Sequence[AuditLog]:
        return self.session.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)).all()


class AgentRunRepository(SqlAlchemyRepository[AgentRun]):
    model = AgentRun
    entity_label = "Ejecución de agente"

    def latest(self, agent: str | None = None, limit: int = 50) -> Sequence[AgentRun]:
        stmt = select(AgentRun).order_by(AgentRun.id.desc()).limit(limit)
        if agent:
            stmt = stmt.where(AgentRun.agent == agent)
        return self.session.scalars(stmt).all()
