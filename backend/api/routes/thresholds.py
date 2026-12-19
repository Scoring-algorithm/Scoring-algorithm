"""API для чтения и изменения порогов принятия решения."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.orm import Session

from backend.core.logging import log_audit_event
from backend.db.database import get_db
from backend.services.scoring_service import get_or_create_thresholds

router = APIRouter(tags=["Thresholds"])


class ThresholdSchema(BaseModel):
    """Входные данные для обновления порогов."""

    low_max: float = Field(ge=0.0, le=1.0, description="Граница approve/review")
    medium_max: float = Field(ge=0.0, le=1.0, description="Граница review/reject")

    @model_validator(mode="after")
    def validate_order(self):
        """Нижний порог обязан быть строго меньше верхнего."""
        if self.low_max >= self.medium_max:
            raise ValueError("low_max должен быть меньше medium_max")
        return self


@router.get("/thresholds")
def get_thresholds(db: Session = Depends(get_db)):
    """Возвращает текущие пороги (при первом запросе создаёт значения по умолчанию)."""
    return get_or_create_thresholds(db)


@router.post("/thresholds")
def update_thresholds(data: ThresholdSchema, db: Session = Depends(get_db)):
    """Обновляет пороги и пишет событие в аудит-лог."""
    th = get_or_create_thresholds(db)

    th.low_max = data.low_max
    th.medium_max = data.medium_max
    db.commit()
    db.refresh(th)

    log_audit_event(
        "thresholds_updated",
        "admin",
        {"low": th.low_max, "medium": th.medium_max},
    )
    return th
