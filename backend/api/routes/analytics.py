# backend/api/routes/analytics.py
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from collections import Counter
from backend.db.database import get_db
from backend.db import models

router = APIRouter(tags=["Analytics"])

@router.get("/analytics")
def get_dashboard_analytics(db: Session = Depends(get_db)):
    total_tx = db.query(models.Transaction).count()
    if total_tx == 0:
        return {}

    # 1. Общая сводка (включая сумму)
    summary_query = db.query(
        models.Transaction.decision, 
        func.count(models.Transaction.id),
        func.sum(models.Transaction.amount)
    ).group_by(models.Transaction.decision).all()
    
    summary = {"approve": 0, "review": 0, "reject": 0}
    total_amount = 0
    for decision, count, amount in summary_query:
        summary[decision] = count
        total_amount += (amount or 0)

    # 2. Топ причин по отказу
# backend/api/routes/analytics.py

# ... (внутри get_dashboard_analytics) ...

    # 2. Топ причин по отказу
    rejected_txs = db.query(models.Transaction.reasons).filter(models.Transaction.decision == 'reject').all()
    all_reasons = []
    
    def normalize_reason(text: str) -> str:
        if text.startswith("Подозрительное устройство"):
            return "Подозрительное устройство"
        # Объединяем все вариации крупных сумм в одну категорию
        if text.startswith("Крупная сумма") or text.startswith("Критически крупная сумма") or text.startswith("Сработало бизнес-правило"):
            return "Крупная сумма транзакции" 
        if text.startswith("Сумма превышает обычную"):
            return "Аномально высокая сумма"
        if text.startswith("Первая транзакция"):
            return "Первая транзакция пользователя"
        if text.startswith("Новое устройство"):
            return "Новое устройство"
        return text

    for tx in rejected_txs:
        if tx.reasons:
            # Используем set, чтобы для одной транзакции посчитать причину только 1 раз
            tx_unique_reasons = set()
            for r in tx.reasons:
                if r.get('type') == 'risk':
                    text = r.get('text', '')
                    normalized_text = normalize_reason(text)
                    tx_unique_reasons.add(normalized_text)
            
            # Добавляем уникальные причины этой транзакции в общий список
            all_reasons.extend(list(tx_unique_reasons))
    
    top_rejections = [{"reason": k, "count": v} for k, v in Counter(all_reasons).most_common(5)]

    # 3. Статистика по месяцам
    month_expr = func.strftime('%Y-%m', models.Transaction.created_at)
    
    # Запрос 1: Считаем количество по решениям
    monthly_counts = db.query(
        month_expr.label('month'),
        models.Transaction.decision,
        func.count(models.Transaction.id).label('count')
    ).group_by(month_expr, models.Transaction.decision).order_by(month_expr).all()

    # Запрос 2: Считаем ОБЩИЙ средний скор для каждого месяца (без разбивки по решениям)
    monthly_avg = db.query(
        month_expr.label('month'),
        func.avg(models.Transaction.score).label('avg_score')
    ).group_by(month_expr).all()

    # Собираем словарь: сначала записываем средние скоры
    monthly_data = {}
    for month, avg_score in monthly_avg:
        if not month: continue
        monthly_data[month] = {
            "month": month, 
            "approve": 0, "review": 0, "reject": 0, 
            "avg_score": round(avg_score or 0, 2) # <--- Теперь это честное среднее по ВСЕМ транзакциям месяца
        }

    # Затем добавляем количества по решениям
    for month, decision, count in monthly_counts:
        if not month: continue
        if month in monthly_data:
            monthly_data[month][decision] = count

    monthly_trends = list(monthly_data.values())

    # 4. Статистика по дням недели
    dow_expr = func.strftime('%w', models.Transaction.created_at)
    daily_query = db.query(
        dow_expr.label('dow'),
        models.Transaction.decision,
        func.count(models.Transaction.id).label('count')
    ).group_by(dow_expr, models.Transaction.decision).all()

    days_map = {"0": "Вс", "1": "Пн", "2": "Вт", "3": "Ср", "4": "Чт", "5": "Пт", "6": "Сб"}
    daily_data = {str(i): {"day": days_map[str(i)], "approve": 0, "review": 0, "reject": 0} for i in range(7)}
    for dow, decision, count in daily_query:
        if dow is not None:
            daily_data[dow][decision] = count

    # 5. НОВОЕ: Распределение скоринга (корзины от 0.0 до 1.0)
    # Группируем скоры: 0.0-0.1, 0.1-0.2 и т.д.
    score_bins = db.query(
        (func.floor(models.Transaction.score * 10) / 10).label('bin'),
        func.count(models.Transaction.id).label('count')
    ).group_by('bin').order_by('bin').all()

    score_distribution = []
    for i in range(10):
        bin_val = i / 10
        count = next((c for b, c in score_bins if b == bin_val), 0)
        score_distribution.append({"range": f"{bin_val:.1f}-{bin_val+0.1:.1f}", "count": count})

    # 6. НОВОЕ: Топ-5 пользователей по количеству отказов
    risky_users_query = db.query(
        models.Transaction.user_id,
        func.count(models.Transaction.id).label('reject_count')
    ).filter(models.Transaction.decision == 'reject').group_by(models.Transaction.user_id).order_by(func.count(models.Transaction.id).desc()).limit(5).all()
    
    top_risky_users = [{"user_id": u, "count": c} for u, c in risky_users_query]

        # 7. НОВОЕ: Общий средний скор по всей базе
    overall_avg_score = db.query(func.avg(models.Transaction.score)).scalar() or 0.0

    return {
        "summary": summary,
        "total_amount": total_amount,
        "top_rejections": top_rejections,
        "overall_avg_score": round(overall_avg_score, 2), # <--- НОВОЕ
        "monthly_trends": monthly_trends,
        "daily_trends": list(daily_data.values()),
        "score_distribution": score_distribution, # <--- НОВОЕ
        "top_risky_users": top_risky_users        # <--- НОВОЕ
    }