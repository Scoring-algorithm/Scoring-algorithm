"""API для аналитического дашборда (агрегаты по транзакциям)."""

from collections import Counter

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.db import models
from backend.db.database import get_db

router = APIRouter(tags=["Analytics"])


def normalize_reason(text: str) -> str:
    """Сводит вариации текстов причин к единым категориям для топа отказов."""
    if text.startswith("Подозрительное устройство"):
        return "Подозрительное устройство"
    # Объединяем все вариации крупных сумм в одну категорию
    if (
        text.startswith("Крупная сумма")
        or text.startswith("Критически крупная сумма")
        or text.startswith("Сработало бизнес-правило")
    ):
        return "Крупная сумма транзакции"
    if text.startswith("Сумма превышает обычную"):
        return "Аномально высокая сумма"
    if text.startswith("Первая транзакция"):
        return "Первая транзакция пользователя"
    if text.startswith("Новое устройство"):
        return "Новое устройство"
    return text


@router.get("/analytics")
def get_dashboard_analytics(db: Session = Depends(get_db)):
    """Возвращает все агрегаты, необходимые дашборду, за несколько SQL-запросов."""
    total_tx = db.query(models.Transaction).count()
    if total_tx == 0:
        return {}

    # 1. Общая сводка по решениям + общая сумма
    summary_query = db.query(
        models.Transaction.decision,
        func.count(models.Transaction.id),
        func.sum(models.Transaction.amount),
    ).group_by(models.Transaction.decision).all()

    summary = {"approve": 0, "review": 0, "reject": 0}
    total_amount = 0.0
    for decision, count, amount in summary_query:
        if decision in summary:
            summary[decision] = count
        total_amount += amount or 0

    # 2. Топ причин по отказам.
    # Причины хранятся в JSON, поэтому агрегируем их в Python: для каждой
    # транзакции учитываем каждую категорию причины не более одного раза.
    rejected_txs = db.query(models.Transaction.reasons).filter(
        models.Transaction.decision == "reject"
    ).all()

    all_reasons: list[str] = []
    for tx in rejected_txs:
        if not tx.reasons:
            continue
        tx_unique_reasons = set()
        for r in tx.reasons:
            if isinstance(r, dict) and r.get("type") == "risk":
                tx_unique_reasons.add(normalize_reason(r.get("text", "")))
        all_reasons.extend(tx_unique_reasons)

    top_rejections = [
        {"reason": reason, "count": count}
        for reason, count in Counter(all_reasons).most_common(5)
    ]

    # 3. Статистика по месяцам
    month_expr = func.strftime("%Y-%m", models.Transaction.created_at)

    monthly_counts = db.query(
        month_expr.label("month"),
        models.Transaction.decision,
        func.count(models.Transaction.id).label("count"),
    ).group_by(month_expr, models.Transaction.decision).order_by(month_expr).all()

    # Средний скор считаем по всем транзакциям месяца (без разбивки по решениям)
    monthly_avg = db.query(
        month_expr.label("month"),
        func.avg(models.Transaction.score).label("avg_score"),
    ).group_by(month_expr).all()

    monthly_data: dict[str, dict] = {}
    for month, avg_score in monthly_avg:
        if not month:
            continue
        monthly_data[month] = {
            "month": month,
            "approve": 0,
            "review": 0,
            "reject": 0,
            "avg_score": round(avg_score or 0, 2),
        }

    for month, decision, count in monthly_counts:
        if not month or month not in monthly_data:
            continue
        if decision in ("approve", "review", "reject"):
            monthly_data[month][decision] = count

    monthly_trends = list(monthly_data.values())

    # 4. Статистика по дням недели (SQLite strftime('%w'): 0 = воскресенье)
    dow_expr = func.strftime("%w", models.Transaction.created_at)
    daily_query = db.query(
        dow_expr.label("dow"),
        models.Transaction.decision,
        func.count(models.Transaction.id).label("count"),
    ).group_by(dow_expr, models.Transaction.decision).all()

    days_map = {"0": "Вс", "1": "Пн", "2": "Вт", "3": "Ср", "4": "Чт", "5": "Пт", "6": "Сб"}
    daily_data = {
        str(i): {"day": days_map[str(i)], "approve": 0, "review": 0, "reject": 0}
        for i in range(7)
    }
    for dow, decision, count in daily_query:
        if dow is not None and dow in daily_data and decision in ("approve", "review", "reject"):
            daily_data[dow][decision] = count

    # 5. Распределение скоринга по корзинам 0.0-0.1, 0.1-0.2, ... 0.9-1.0
    score_bins = db.query(
        (func.floor(models.Transaction.score * 10) / 10).label("bin"),
        func.count(models.Transaction.id).label("count"),
    ).group_by("bin").order_by("bin").all()

    score_distribution = []
    for i in range(10):
        bin_val = i / 10
        count = next((c for b, c in score_bins if b == bin_val), 0)
        score_distribution.append({
            "range": f"{bin_val:.1f}-{bin_val + 0.1:.1f}",
            "count": count,
        })

    # 6. Топ-5 пользователей по количеству отказов
    risky_users_query = db.query(
        models.Transaction.user_id,
        func.count(models.Transaction.id).label("reject_count"),
    ).filter(
        models.Transaction.decision == "reject"
    ).group_by(
        models.Transaction.user_id
    ).order_by(
        func.count(models.Transaction.id).desc()
    ).limit(5).all()

    top_risky_users = [{"user_id": u, "count": c} for u, c in risky_users_query]

    # 7. Общий средний скор по всей базе
    overall_avg_score = db.query(func.avg(models.Transaction.score)).scalar() or 0.0

    return {
        "summary": summary,
        "total_amount": total_amount,
        "top_rejections": top_rejections,
        "overall_avg_score": round(overall_avg_score, 2),
        "monthly_trends": monthly_trends,
        "daily_trends": list(daily_data.values()),
        "score_distribution": score_distribution,
        "top_risky_users": top_risky_users,
    }
