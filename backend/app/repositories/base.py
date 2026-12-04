"""Repositorio genérico: encapsula el acceso a datos de una entidad (patrón Repository)."""
from collections.abc import Sequence
from typing import Generic, TypeVar

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.database import Base
from backend.app.core.exceptions import NotFoundError

T = TypeVar("T", bound=Base)


class SqlAlchemyRepository(Generic[T]):
    model: type[T]
    entity_label: str = "Registro"

    def __init__(self, session: Session):
        self.session = session

    def get(self, entity_id: int) -> T | None:
        return self.session.get(self.model, entity_id)

    def get_or_raise(self, entity_id: int) -> T:
        entity = self.get(entity_id)
        if entity is None:
            raise NotFoundError(f"{self.entity_label} con id {entity_id} no existe")
        return entity

    def list(self, limit: int = 500, offset: int = 0) -> Sequence[T]:
        stmt = select(self.model).order_by(self.model.id).limit(limit).offset(offset)
        return self.session.scalars(stmt).unique().all()

    def add(self, entity: T) -> T:
        self.session.add(entity)
        self.session.flush()
        return entity

    def delete(self, entity: T) -> None:
        self.session.delete(entity)
        self.session.flush()
