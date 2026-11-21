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

    def get_explanations(self, features: dict, score: float) -> list[dict]:
        # Оставляем наш старый добрый XAI на бизнес-фичах
        explanations = []
        amount = features.get('amount', 0)
        if amount > 50000:
            explanations.append({"type": "risk", "text": "Крупная сумма транзакции"})
        if features.get('is_new_device') == 1:
            explanations.append({"type": "risk", "text": "Новое устройство"})
        if not explanations:
            explanations.append({"type": "safe", "text": "Стандартный профиль"})
        return explanations

model = ScoringModel(model_path=settings.model_path)