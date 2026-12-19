"""ORM-модели базы данных."""

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Float, Integer, JSON, String

from backend.db.database import Base


class Transaction(Base):
    """История транзакций и результатов скоринга."""

    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, index=True)
    transaction_id = Column(String, index=True)
    user_id = Column(String, index=True)
    device_id = Column(String, nullable=True)
    amount = Column(Float)
    currency = Column(String)
    score = Column(Float)
    decision = Column(String)
    # Пороги сохраняются на момент решения, чтобы история не зависела
    # от последующих изменений настроек.
    threshold_low = Column(Float, nullable=True)
    threshold_medium = Column(Float, nullable=True)
    reasons = Column(JSON, nullable=True)
    transaction_type = Column(String, nullable=True)
    # Для отладки сохраняем V-признаки, которые реально ушли в модель.
    model_features = Column(JSON, nullable=True)
    merchant_category = Column(String, nullable=True)
    location = Column(String, nullable=True)
    # Время создания хранится в UTC (SQLite возвращает naive-datetime).
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class Threshold(Base):
    """Пороги принятия решения: approve / review / reject."""

    __tablename__ = "thresholds"

    id = Column(Integer, primary_key=True, index=True)
    low_max = Column(Float, default=0.3)
    medium_max = Column(Float, default=0.7)
