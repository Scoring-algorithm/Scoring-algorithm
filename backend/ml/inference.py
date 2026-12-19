"""Загрузка ML-модели и скоринг транзакций."""

from pathlib import Path

import joblib
import pandas as pd

from backend.core.config import settings
from backend.core.logging import get_logger

logger = get_logger(__name__)

# Признаки, ожидаемые моделью в фиксированном порядке.
V_FEATURE_NAMES = [f"V{i}" for i in range(1, 29)]
MODEL_COLUMNS = ["scaled_amount", "scaled_time", *V_FEATURE_NAMES]

# Оценка, которая возвращается, если модель не загружена или упала при инференсе.
FALLBACK_SCORE = 0.5


class ScoringModel:
    """Обёртка над обученной XGBoost-моделью и её скейлерами."""

    def __init__(self, model_path: str):
        self.model_path = Path(model_path)
        self.model = None
        self.scaler = None
        self.time_scaler = None
        self.load_model()

    def _load_optional_pickle(self, path: Path):
        """Загружает pickle-файл, если он существует, иначе возвращает None."""
        if not path.exists():
            return None
        return joblib.load(path)

    def load_model(self) -> None:
        """Загружает модель и скейлеры из каталога рядом с model.pkl."""
        if not self.model_path.exists():
            logger.warning(
                "Файл модели не найден: %s. Будет использован fallback score=%s",
                self.model_path,
                FALLBACK_SCORE,
            )
            return

        try:
            self.model = joblib.load(self.model_path)
            model_dir = self.model_path.parent

            # Новый формат: отдельные скейлеры для Amount и Time.
            amount_scaler_path = model_dir / "scaler_amount.pkl"
            time_scaler_path = model_dir / "scaler_time.pkl"
            # Старый формат: один scaler.pkl. Поддерживаем для совместимости
            # с уже обученными артефактами.
            legacy_scaler_path = model_dir / "scaler.pkl"

            if amount_scaler_path.exists():
                self.scaler = joblib.load(amount_scaler_path)
            elif legacy_scaler_path.exists():
                self.scaler = joblib.load(legacy_scaler_path)
                logger.warning(
                    "Используется legacy-скейлер %s. Переобучите модель, "
                    "чтобы получить корректный scaler_amount.pkl",
                    legacy_scaler_path,
                )

            self.time_scaler = self._load_optional_pickle(time_scaler_path)
            logger.info(
                "ML-модель загружена. Скейлер суммы: %s, скейлер времени: %s",
                "да" if self.scaler is not None else "нет",
                "да" if self.time_scaler is not None else "нет",
            )
        except Exception as e:
            # Не роняем приложение из-за битых артефактов: сервис продолжит
            # работать с fallback-оценкой и бизнес-правилами.
            logger.error("Ошибка загрузки модели: %s", e)
            self.model = None
            self.scaler = None
            self.time_scaler = None

    def predict(self, features: dict) -> float:
        """
        Возвращает вероятность мошенничества в диапазоне [0, 1], округлённую до 0.01.

        features: словарь с ключами amount, scaled_time и V1..V28.
        """
        if self.model is None:
            return FALLBACK_SCORE

        try:
            # Сумма масштабируется тем же скейлером, что и при обучении.
            amount = float(features.get("amount", 0) or 0)
            if self.scaler is not None:
                scaled_amount = float(self.scaler.transform([[amount]])[0][0])
            else:
                scaled_amount = amount

            # scaled_time уже приходит масштабированным (см. train_model.py).
            row = [scaled_amount, float(features.get("scaled_time", 0.0) or 0.0)]
            row.extend(float(features.get(name, 0.0) or 0.0) for name in V_FEATURE_NAMES)

            features_df = pd.DataFrame([row], columns=MODEL_COLUMNS)
            probabilities = self.model.predict_proba(features_df)[0]

            # Индекс класса "мошенничество" ищем по classes_, а не хардкодим [0][1].
            classes = list(getattr(self.model, "classes_", [0, 1]))
            try:
                positive_index = classes.index(1)
            except ValueError:
                positive_index = len(probabilities) - 1

            return round(float(probabilities[positive_index]), 2)
        except Exception as e:
            logger.error("Ошибка предсказания модели: %s", e)
            return FALLBACK_SCORE

    def get_explanations(self, features: dict, score: float, decision: str) -> list[dict]:
        """Формирует человекочитаемые причины решения для UI и аудита."""
        explanations: list[dict] = []

        amount = features.get("amount", 0)
        ratio = features.get("amount_ratio", 1.0)
        is_new_device = features.get("is_new_device", 0)
        device_id = features.get("device_id", "")
        tx_count = features.get("tx_count_history", 0)

        risk_type = "risk" if decision in ["reject", "review"] else "neutral"

        # 1. Сумма (абсолютная и относительная к среднему чеку пользователя)
        if amount > 50000:
            explanations.append({"type": risk_type, "text": "Крупная сумма транзакции"})
        elif amount > 10000 and ratio < 0.5:
            # Средняя сумма, но ниже обычной: нейтральная формулировка.
            explanations.append({"type": "neutral", "text": "Сумма ниже обычной, но существенная"})
        elif ratio > 3.0:
            explanations.append({"type": risk_type, "text": f"Сумма превышает обычную в {ratio:.1f} раз(а)"})
        elif ratio < 0.5 and amount < 10000:
            explanations.append({"type": "safe", "text": "Сумма значительно ниже обычной"})

        # 2. Устройство: отдельно отмечаем известные подозрительные ID и новые устройства
        suspicious_devices = ("unknown-pc", "linux-bot")
        if device_id in suspicious_devices:
            explanations.append({"type": risk_type, "text": f"Подозрительное устройство ({device_id})"})
        elif is_new_device == 1:
            explanations.append({"type": risk_type, "text": "Новое устройство"})
        else:
            explanations.append({"type": "safe", "text": "Привычное устройство"})

        # 3. История пользователя
        if tx_count == 0:
            explanations.append({"type": risk_type, "text": "Первая транзакция пользователя"})
        elif tx_count > 5:
            explanations.append({"type": "safe", "text": "Стабильная история транзакций"})

        if not explanations:
            explanations.append({"type": "neutral", "text": "Стандартный профиль"})

        return explanations


# Глобальный экземпляр: модель загружается один раз при старте приложения.
model = ScoringModel(model_path=settings.model_path)
