"""Servicio de trazabilidad: registra las operaciones principales del sistema."""
import json
from typing import Any

from sqlalchemy.orm import Session

from backend.app.core.clock import Clock, SystemClock
from backend.app.models import AuditLog
from backend.app.repositories.traceability import AuditLogRepository


class AuditService:
    def __init__(self, session: Session, clock: Clock | None = None):
        self._repo = AuditLogRepository(session)
        self._clock = clock or SystemClock()

    def record(self, action: str, entity: str, entity_id: int | None, detail: dict[str, Any] | str = "",
               actor: str = "usuario") -> AuditLog:
        text = detail if isinstance(detail, str) else json.dumps(detail, ensure_ascii=False, default=str)
        return self._repo.add(AuditLog(
            created_at=self._clock.now(), actor=actor, action=action, entity=entity,
            entity_id=entity_id, detail=text,
        ))

    def latest(self, limit: int = 100):
        return self._repo.latest(limit)
