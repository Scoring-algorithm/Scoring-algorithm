# backend/ml/inference.py
import os
import joblib
import pandas as pd
import numpy as np # <--- Добавили
from backend.core.config import settings
from backend.core.logging import get_logger

logger = get_logger(__name__)

class ScoringModel:
    def __init__(self, model_path: str):
        self.model_path = model_path
        self.model = None
        self.scaler = None
        self.load_model()

    def load_model(self):
        try:
            if os.path.exists(self.model_path):
                self.model = joblib.load(self.model_path)
                # Загружаем скейлер
                scaler_path = self.model_path.replace('model.pkl', 'scaler.pkl')
                if os.path.exists(scaler_path):
                    self.scaler = joblib.load(scaler_path)
                logger.info(f"ML-модель загружена. Скейлер: {'Да' if self.scaler else 'Нет'}")
            else:
                logger.warning(f"Файл модели не найден!")
        except Exception as e:
            logger.error(f"Ошибка загрузки модели: {e}")

    def predict(self, features: dict) -> float:
        if self.model is None:
            return 0.5
            
        try:
            # Масштабируем сумму (StandardScaler из sklearn)
            amount = features.get('amount', 0)
            if self.scaler:
                scaled_amount = self.scaler.transform([[amount]])[0][0]
            else:
                scaled_amount = amount

            # Собираем DataFrame в том же порядке, в котором обучались
            cols = ['scaled_amount', 'scaled_time'] + [f'V{i}' for i in range(1, 29)]
            
            # Формируем строку данных
            row_data = [scaled_amount, features.get('scaled_time', 0.0)]
            for i in range(1, 29):
                row_data.append(features.get(f'V{i}', 0.0))
                
            features_df = pd.DataFrame([row_data], columns=cols)
            
            prob = self.model.predict_proba(features_df)[0][1]
            return round(float(prob), 2)
            
        except Exception as e:
            logger.error(f"Ошибка предсказания модели: {e}")
            return 0.5

    def get_explanations(self, features: dict, score: float, decision: str) -> list[dict]:
        explanations = []
        
        amount = features.get('amount', 0)
        ratio = features.get('amount_ratio', 1.0)
        is_new_device = features.get('is_new_device', 0)
        device_id = features.get('device_id', '') # <--- ДОБАВЛЯЕМ ДЕВАЙС
        tx_count = features.get('tx_count_history', 0)

        risk_type = "risk" if decision in ["reject", "review"] else "neutral"
        
        # 1. Сумма (Абсолютная и относительная)
        if amount > 50000:
            explanations.append({"type": risk_type, "text": "Крупная сумма транзакции"})
        elif amount > 10000 and ratio < 0.5:
            # Если сумма средняя, но ниже обычной, не пишем "safe", а пишем нейтрально
            explanations.append({"type": "neutral", "text": "Сумма ниже обычной, но существенная"})
        elif ratio > 3.0:
            explanations.append({"type": risk_type, "text": f"Сумма превышает обычную в {ratio:.1f} раз(а)"})
        elif ratio < 0.5 and amount < 10000:
            explanations.append({"type": "safe", "text": "Сумма значительно ниже обычной"})

        # 2. Устройство (Проверяем не только "новое/старое", но и "подозрительное")
        suspicious_devices = ["unknown-pc", "linux-bot"]
        if device_id in suspicious_devices:
            explanations.append({"type": risk_type, "text": f"Подозрительное устройство ({device_id})"})
        elif is_new_device == 1:
            explanations.append({"type": risk_type, "text": "Новое устройство"})
        else:
            explanations.append({"type": "safe", "text": "Привычное устройство"})

        # 3. История
        if tx_count == 0:
            explanations.append({"type": risk_type, "text": "Первая транзакция пользователя"})
        elif tx_count > 5:
            explanations.append({"type": "safe", "text": "Стабильная история транзакций"})

        if not explanations:
            explanations.append({"type": "neutral", "text": "Стандартный профиль"})
            
        return explanations

model = ScoringModel(model_path=settings.model_path)