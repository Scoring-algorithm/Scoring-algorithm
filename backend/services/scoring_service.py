# backend/services/scoring_service.py
from sqlalchemy.orm import Session
from sqlalchemy import func
import hashlib
import numpy as np
from backend.ml.inference import model
from backend.db import models
from backend.core.logging import get_logger, log_audit_event

logger = get_logger(__name__)

def build_features(db: Session, tx_data: dict) -> dict:
    """
    Собирает исторические и бизнес-признаки пользователя для модели.
    Использует агрегатные функции SQL для эффективности.
    """
    user_id = tx_data["user_id"]
    device_id = tx_data.get("device_id")
    
    # 1. Получаем средний чек и количество транзакций одним запросом
    stats = db.query(
        func.avg(models.Transaction.amount).label('avg_amount'),
        func.count(models.Transaction.id).label('tx_count')
    ).filter(models.Transaction.user_id == user_id).first()
    
    avg_amount = stats.avg_amount if stats.avg_amount is not None else tx_data["amount"]
    tx_count = stats.tx_count

    # 2. Проверяем, видели ли мы раньше это устройство
    is_new_device = True
    if device_id:
        device_exists = db.query(models.Transaction.id).filter(
            models.Transaction.user_id == user_id,
            models.Transaction.device_id == device_id
        ).first()
        is_new_device = device_exists is None

    # 3. Формируем вектор бизнес-фичей
    return {
        "amount": tx_data["amount"],
        "amount_ratio": round(tx_data["amount"] / avg_amount, 2) if avg_amount > 0 else 1.0,
        "is_new_device": 1 if is_new_device else 0,
        "tx_count_history": tx_count,
        "device_id": device_id, # <--- ДОБАВИТЬ СЮДА
        "transaction_type": tx_data.get("transaction_type", "payment"),
        "merchant_category": tx_data.get("merchant_category", "retail"),
        "location": tx_data.get("location", "unknown")
    }

def generate_pseudo_features(tx_id: str) -> dict:
    """
    Генерирует стабильные псевдо-случайные V1-V28 на основе хэша ID транзакции.
    Одинаковый ID всегда даст одинаковые признаки.
    """
    seed = int(hashlib.md5(str(tx_id).encode()).hexdigest(), 16) % (2**32)
    rng = np.random.default_rng(seed)
    
    v_features = {}
    for i in range(1, 29):
        # Используем нормальное распределение, как в оригинальном датасете
        v_features[f'V{i}'] = float(rng.normal(0, 1.5))
        
    return v_features

def process_transaction(db: Session, transaction_data: dict) -> dict:
    # 1. Собираем бизнес-признаки
    features = build_features(db, transaction_data)
    
    # 2. Генерируем псевдо-признаки для ML-модели (V1-V28)
    tx_id = str(transaction_data.get("id", "unknown"))
    
        # Если фронтенд передал V-признаки, используем их
    user_v_feats = transaction_data.get("v_features")
    if user_v_feats:
        # Дополняем нулями, если пользователь ввел не все 28
        for i in range(1, 29):
            if f"V{i}" not in user_v_feats:
                user_v_feats[f"V{i}"] = 0.0
        final_v_feats = user_v_feats
    else:
        # Иначе генерируем случайные для демо
        final_v_feats = generate_pseudo_features(tx_id)
    
    # 3. Формируем полный вектор для модели
    model_features = {
        'amount': features['amount'],
        'scaled_time': 0.0,  # Заглушка
        **final_v_feats
    }
    
    # 4. Получаем "сырой" скор от ML-модели
    raw_score = model.predict(model_features)
    
    # ⚠️ 5. БИЗНЕС-ПРАВИЛА (Override) ⚠️
    # Так как V1-V28 сгенерированы случайно, мы не можем полностью доверять модели.
    # Перекрываем её решение жесткими правилами для очевидных случаев.
    amount = features['amount']
    is_new_device = features['is_new_device']
    
    if amount > 1_000_000:
        score = 0.98  # Критический риск
        rule_triggered = True
    elif amount > 100_000 and is_new_device == 1:
        score = 0.85  # Высокий риск
        rule_triggered = True
    elif amount > 100_000:
        score = 0.65  # Средний риск
        rule_triggered = True
    elif amount > 10_000:
        score = 0.35  # Низкий/средний риск
        rule_triggered = True
    else:
        score = raw_score 
        rule_triggered = False

    # 6. Получаем пороги
    thresholds = db.query(models.Threshold).first()
    if not thresholds:
        thresholds = models.Threshold(low_max=0.3, medium_max=0.7)
        db.add(thresholds)
        db.commit()
        db.refresh(thresholds)
        
    # 7. Принимаем финальное решение
    if score < thresholds.low_max:
        decision = "approve"
    elif score < thresholds.medium_max:
        decision = "review"
    else:
        decision = "reject"

    # 8. Получаем объяснения (передаем decision, чтобы цвета были корректными)
    reasons = model.get_explanations(features, score, decision)
    
    # Если сработало бизнес-правило, добавляем его первым в список причин
    if rule_triggered:
        reasons.insert(0, {"type": "risk", "text": f"Сработало бизнес-правило: сумма {amount:,.0f} ₽"})

    # 9. Сохраняем в БД
    db_tx = models.Transaction(
        transaction_id=tx_id,
        user_id=transaction_data["user_id"],
        device_id=transaction_data.get("device_id"),
        amount=float(amount),
        currency=transaction_data.get("currency", "RUB"),
        score=score,
        decision=decision,
        threshold_low=thresholds.low_max,
        threshold_medium=thresholds.medium_max,
        reasons=reasons,
        model_features=final_v_feats,
        transaction_type=features.get("transaction_type"),
        merchant_category=features.get("merchant_category"),
        location=features.get("location")
    )
    db.add(db_tx)
    db.commit()
    db.refresh(db_tx)

    # 10. Пишем в аудит
    log_audit_event(
        event_type="score_decision",
        actor="scoring_service",
        payload={
            "transaction_id": db_tx.transaction_id,
            "user_id": db_tx.user_id,
            "features_used": features,
            "score": score,
            "decision": decision,
            "rule_triggered": rule_triggered
        }
    )

    return {
        "id": db_tx.transaction_id,
        "score": score,
        "decision": decision,
        "risk_level": "low" if decision == "approve" else ("medium" if decision == "review" else "high"),
        "features_used": features,
        "reasons": reasons
    }

def get_filtered_transactions(db: Session, user_id: str | None = None, decision: str | None = None, skip: int = 0, limit: int = 50):
    """
    Выборка последних транзакций из базы данных с применением динамических фильтров.
    """
    query = db.query(models.Transaction)
    
    if user_id:
        query = query.filter(models.Transaction.user_id == user_id)
    if decision:
        query = query.filter(models.Transaction.decision == decision)
        
    total = query.count()
    items = query.order_by(models.Transaction.id.desc()).offset(skip).limit(limit).all()
    
    return {"items": items, "total": total}