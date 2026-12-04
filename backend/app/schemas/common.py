"""DTOs transversales: filtros de periodo y bitácora."""
from datetime import date, datetime, timedelta

from pydantic import BaseModel, Field, model_validator

from backend.app.schemas.catalog import ORMModel


class PeriodFilter(BaseModel):
    """Periodo de análisis [start, end] (ambos inclusive) y sucursal opcional."""

    start: date = Field(default_factory=lambda: date.today() - timedelta(days=29))
    end: date = Field(default_factory=date.today)
    branch_id: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def validate_range(self) -> "PeriodFilter":
        if self.start > self.end:
            raise ValueError("La fecha inicial no puede ser posterior a la final")
        if (self.end - self.start).days > 366:
            raise ValueError("El periodo máximo de análisis es de un año")
        return self

    @property
    def days(self) -> int:
        return (self.end - self.start).days + 1

    @property
    def start_dt(self) -> datetime:
        return datetime.combine(self.start, datetime.min.time())

    @property
    def end_dt_exclusive(self) -> datetime:
        return datetime.combine(self.end + timedelta(days=1), datetime.min.time())


class AuditLogRead(ORMModel):
    id: int
    created_at: datetime
    actor: str
    action: str
    entity: str
    entity_id: int | None
    detail: str
