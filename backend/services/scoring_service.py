"""
Бизнес-логика скоринга транзакций.

Содержит сборку признаков, применение ML-модели, бизнес-правила (override),
принятие решения по порогам, сохранение результата и запись в аудит.
"""

import hashlib

import numpy as np
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.core.logging import get_logger, log_audit_event
from backend.db import models
from backend.ml.inference import model

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Константы скоринга
# ---------------------------------------------------------------------------

V_FEATURE_NAMES = [f"V{i}" for i in range(1, 29)]

# Пороги по умолчанию (используются, пока админ не изменил настройки).
DEFAULT_LOW_THRESHOLD = 0.3
DEFAULT_MEDIUM_THRESHOLD = 0.7

# Жёсткие бизнес-правила для очевидных случаев. Так как V1-V28 в демо-режиме
# могут генерироваться псевдослучайно, правила перекрывают решение ML-модели.
RULE_CRITICAL_AMOUNT = 1_000_000
RULE_HIGH_AMOUNT = 100_000
RULE_MEDIUM_AMOUNT = 10_000

RULE_SCORE_CRITICAL = 0.98
RULE_SCORE_HIGH = 0.85
RULE_SCORE_MEDIUM = 0.65
RULE_SCORE_LOW = 0.35


def get_or_create_thresholds(db: Session) -> models.Threshold:
    """
    Возвращает текущие пороги из БД, создавая значения по умолчанию при их отсутствии.

    Используется и в скоринге, и в API порогов, чтобы не дублировать логику.
    """
    thresholds = db.query(models.Threshold).first()
    if thresholds is None:
        thresholds = models.Threshold(
            low_max=DEFAULT_LOW_THRESHOLD,
            medium_max=DEFAULT_MEDIUM_THRESHOLD,
        )
        db.add(thresholds)
        db.commit()
        db.refresh(thresholds)
    return thresholds


def build_features(db: Session, tx_data: dict) -> dict:
    """
    Собирает исторические и бизнес-признаки пользователя для модели.

    Использует агрегатные функции SQL, чтобы не выгружать всю историю в Python.
    """
    user_id = tx_data["user_id"]
    device_id = tx_data.get("device_id")

    # 1. Средний чек и количество транзакций пользователя одним запросом
    stats = db.query(
        func.avg(models.Transaction.amount).label("avg_amount"),
        func.count(models.Transaction.id).label("tx_count"),
    ).filter(models.Transaction.user_id == user_id).first()

    avg_amount = stats.avg_amount if stats.avg_amount is not None else tx_data["amount"]
    tx_count = stats.tx_count

    # 2. Проверяем, встречалось ли устройство у этого пользователя раньше
    is_new_device = True
    if device_id:
        device_exists = db.query(models.Transaction.id).filter(
            models.Transaction.user_id == user_id,
            models.Transaction.device_id == device_id,
        ).first()
        is_new_device = device_exists is None

    # 3. Вектор бизнес-фичей (используется также в объяснениях и аудите)
    return {
        "amount": tx_data["amount"],
        "amount_ratio": round(tx_data["amount"] / avg_amount, 2) if avg_amount > 0 else 1.0,
        "is_new_device": 1 if is_new_device else 0,
        "tx_count_history": tx_count,
        "device_id": device_id,
        "transaction_type": tx_data.get("transaction_type", "payment"),
        "merchant_category": tx_data.get("merchant_category", "retail"),
        "location": tx_data.get("location", "unknown"),
    }


def generate_pseudo_features(tx_id: str) -> dict:
    """
    Генерирует стабильные псевдослучайные V1-V28 на основе хэша ID транзакции.

    Одинаковый ID всегда даёт одинаковые признаки — это важно для
    воспроизводимости демо-скоринга и аудита.
    """
    seed = int(hashlib.md5(str(tx_id).encode()).hexdigest(), 16) % (2**32)
    rng = np.random.default_rng(seed)

    return {f"V{i}": float(rng.normal(0, 1.5)) for i in range(1, 29)}


def process_transaction(db: Session, transaction_data: dict) -> dict:
    """Полный цикл скоринга одной транзакции: признаки -> модель -> правила -> БД -> аудит."""
    # 1. Бизнес-признаки
    features = build_features(db, transaction_data)

    # 2. V-признаки для ML-модели
    tx_id = str(transaction_data.get("id", "unknown"))
    user_v_feats = transaction_data.get("v_features")

    if user_v_feats:
        # Дополняем отсутствующие признаки нулями и игнорируем лишние ключи,
        # чтобы в модель всегда попадал ровно V1..V28. Входной словарь не мутируем.
        final_v_feats = {name: float(user_v_feats.get(name, 0.0)) for name in V_FEATURE_NAMES}
    else:
        # Псевдо-признаки для демо-режима (см. generate_pseudo_features)
        final_v_feats = generate_pseudo_features(tx_id)

    # 3. Полный вектор для модели
    model_features = {
        "amount": features["amount"],
        "scaled_time": float(transaction_data.get("scaled_time", 0.0) or 0.0),
        **final_v_feats,
    }

    # 4. Сырой скор ML-модели
    raw_score = model.predict(model_features)

    # 5. Бизнес-правила (override)
    amount = features["amount"]
    is_new_device = features["is_new_device"]

    if amount > RULE_CRITICAL_AMOUNT:
        score = RULE_SCORE_CRITICAL  # Критический риск
        rule_triggered = True
    elif amount > RULE_HIGH_AMOUNT and is_new_device == 1:
        score = RULE_SCORE_HIGH      # Высокий риск: крупная сумма + новое устройство
        rule_triggered = True
    elif amount > RULE_HIGH_AMOUNT:
        score = RULE_SCORE_MEDIUM    # Средний риск
        rule_triggered = True
    elif amount > RULE_MEDIUM_AMOUNT:
        score = RULE_SCORE_LOW       # Низкий/средний риск
        rule_triggered = True
    else:
        score = raw_score
        rule_triggered = False

    # 6. Пороги принятия решения
    thresholds = get_or_create_thresholds(db)

    # 7. Финальное решение
    if score < thresholds.low_max:
        decision = "approve"
    elif score < thresholds.medium_max:
        decision = "review"
    else:
        decision = "reject"

    # 8. Объяснения для UI
    reasons = model.get_explanations(features, score, decision)

    # Если сработало бизнес-правило, добавляем его первым в список причин
    if rule_triggered:
        reasons.insert(
            0,
            {
                "type": "risk",
                "text": f"Сработало бизнес-правило: сумма {amount:,.0f} ₽",
            },
        )

    # 9. Сохранение в БД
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
        location=features.get("location"),
    )
    db.add(db_tx)
    db.commit()
    db.refresh(db_tx)

    # 10. Аудит (append-only JSONL)
    log_audit_event(
        event_type="score_decision",
        actor="scoring_service",
        payload={
            "transaction_id": db_tx.transaction_id,
            "user_id": db_tx.user_id,
            "features_used": features,
            "score": score,
            "decision": decision,
            "rule_triggered": rule_triggered,
        },
    )

    return {
        "id": db_tx.transaction_id,
        "score": score,
        "decision": decision,
        "risk_level": "low" if decision == "approve" else ("medium" if decision == "review" else "high"),
        "features_used": features,
        "reasons": reasons,
    }


def get_filtered_transactions(
    db: Session,
    user_id: str | None = None,
    decision: str | None = None,
    skip: int = 0,
    limit: int = 50,
):
    """Выборка транзакций с фильтрами, сортировкой от новых к старым и пагинацией."""
    query = db.query(models.Transaction)

    if user_id:
        query = query.filter(models.Transaction.user_id == user_id)
    if decision:
        query = query.filter(models.Transaction.decision == decision)

    total = query.count()
    items = query.order_by(models.Transaction.id.desc()).offset(skip).limit(limit).all()

    return {"items": items, "total": total}
