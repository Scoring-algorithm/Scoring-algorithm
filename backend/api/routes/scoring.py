"""API для скоринга транзакций, их просмотра и экспорта в CSV."""

import csv
from io import StringIO

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.db import models
from backend.db.database import get_db
from backend.services.scoring_service import (
    get_filtered_transactions,
    process_transaction,
)

router = APIRouter(tags=["Scoring"])


class TransactionRequest(BaseModel):
    """Тело запроса POST /score."""

    id: str = Field(min_length=1)
    user_id: str = Field(min_length=1)
    amount: float = Field(gt=0)
    currency: str = "RUB"
    device_id: str | None = None
    transaction_type: str | None = "payment"
    merchant_category: str | None = "retail"
    location: str | None = "unknown"
    scaled_time: float = 0.0
    v_features: dict[str, float] | None = None


@router.post("/score")
def score_transaction(tx: TransactionRequest, db: Session = Depends(get_db)):
    """Скорингует транзакцию и сохраняет результат в БД."""
    return process_transaction(db, tx.model_dump())


@router.get("/transactions")
def get_transactions(
    user_id: str | None = Query(None, description="Фильтр по ID пользователя"),
    decision: str | None = Query(None, description="Фильтр по решению скоринга"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
):
    """Постраничный список транзакций с фильтрами."""
    return get_filtered_transactions(
        db,
        user_id=user_id,
        decision=decision,
        skip=skip,
        limit=limit,
    )


@router.get("/transactions/export-csv")
def export_transactions_csv(
    user_id: str | None = Query(None, description="Фильтр по ID пользователя"),
    decision: str | None = Query(None, description="Фильтр по решению скоринга"),
    db: Session = Depends(get_db),
):
    """Выгружает транзакции в CSV (разделитель ';', UTF-8 BOM для Excel)."""
    query = db.query(models.Transaction)

    if user_id:
        query = query.filter(models.Transaction.user_id == user_id)
    if decision:
        query = query.filter(models.Transaction.decision == decision)

    transactions = query.order_by(models.Transaction.id.desc()).all()

    output = StringIO()
    # BOM нужен, чтобы Excel корректно открыл кириллицу в UTF-8.
    output.write("\ufeff")

    writer = csv.writer(output, delimiter=";")

    writer.writerow([
        "ID транзакции", "User ID", "Device ID", "Сумма", "Валюта",
        "Скоринг", "Решение", "Порог Low", "Порог Med", "Причины",
        "Дата и время (UTC)",
    ])

    for tx in transactions:
        # Склеиваем тексты причин в одну строку; r.get защищает от старых/битых записей.
        reasons_text = (
            " | ".join(str(r.get("text", "")) for r in tx.reasons if isinstance(r, dict))
            if tx.reasons
            else "—"
        )

        writer.writerow([
            tx.transaction_id,
            tx.user_id,
            tx.device_id or "",
            tx.amount,
            tx.currency,
            tx.score,
            tx.decision,
            tx.threshold_low if tx.threshold_low is not None else "—",
            tx.threshold_medium if tx.threshold_medium is not None else "—",
            reasons_text,
            tx.created_at.strftime("%Y-%m-%d %H:%M:%S") if tx.created_at else "",
        ])

    output.seek(0)
    return StreamingResponse(
        output,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=transactions_export.csv"},
    )
