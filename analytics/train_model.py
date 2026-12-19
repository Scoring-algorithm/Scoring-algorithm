"""
Обучение XGBoost-модели антифрода на датасете creditcardfraud.

Запуск (из корня проекта):
    python analytics/train_model.py

Результат: models/champion/model.pkl, scaler_amount.pkl, scaler_time.pkl.
"""

from pathlib import Path

import joblib
import kagglehub
import pandas as pd
import xgboost as xgb
from imblearn.over_sampling import SMOTE
from sklearn.metrics import (
    average_precision_score,
    classification_report,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

# Признаки в порядке, ожидаемом моделью и backend/ml/inference.py
FEATURES = ["scaled_amount", "scaled_time"] + [f"V{i}" for i in range(1, 29)]
MODEL_DIR = Path(__file__).resolve().parent.parent / "models" / "champion"


def load_dataset() -> pd.DataFrame:
    """Скачивает датасет через kagglehub; при ошибке ищет creditcard.csv рядом."""
    print("Загрузка датасета creditcard.csv...")
    try:
        path = kagglehub.dataset_download("mlg-ulb/creditcardfraud")
        csv_path = next(Path(path).rglob("creditcard.csv"))
    except Exception:
        csv_path = Path("creditcard.csv")

    df = pd.read_csv(csv_path)
    print(
        f"Загружено {len(df)} строк. Мошенничеств: {df['Class'].sum()} "
        f"({df['Class'].mean() * 100:.3f}%)"
    )
    return df


def main() -> None:
    df = load_dataset()

    # 0. Подготовка признаков.
    # ВАЖНО: для Amount и Time нужны отдельные StandardScaler'ы.
    # Раньше один scaler переобучался на Time и сохранялся вместо scaler'а суммы.
    amount_scaler = StandardScaler()
    time_scaler = StandardScaler()
    df["scaled_amount"] = amount_scaler.fit_transform(df["Amount"].values.reshape(-1, 1))
    df["scaled_time"] = time_scaler.fit_transform(df["Time"].values.reshape(-1, 1))
    df = df.drop(["Time", "Amount"], axis=1)

    X = df[FEATURES]
    y = df["Class"]

    # 1. Train/test split со стратификацией по классу
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    print(f"Train: {len(X_train)} строк (фрод: {y_train.sum()})")
    print(f"Test:  {len(X_test)} строк (фрод: {y_test.sum()})")

    # 2. SMOTE балансирует классы только на обучающей выборке,
    # тест остаётся исходным — иначе метрики будут завышены.
    print("Применение SMOTE к обучающей выборке...")
    smote = SMOTE(random_state=42, k_neighbors=5)
    X_train_res, y_train_res = smote.fit_resample(X_train, y_train)
    print(f"После SMOTE: {len(X_train_res)} строк (фрод: {y_train_res.sum()})")

    # 3. Обучение XGBoost
    print("Обучение XGBoost...")
    model = xgb.XGBClassifier(
        n_estimators=200,
        max_depth=5,
        learning_rate=0.05,
        subsample=0.8,
        colsample_bytree=0.8,
        random_state=42,
        n_jobs=-1,
        eval_metric="aucpr",
    )
    model.fit(X_train_res, y_train_res, eval_set=[(X_test, y_test)], verbose=False)

    # 4. Оценка качества
    y_pred_proba = model.predict_proba(X_test)[:, 1]
    y_pred = model.predict(X_test)

    roc_auc = roc_auc_score(y_test, y_pred_proba)
    auprc = average_precision_score(y_test, y_pred_proba)

    print("\n--- Результаты обучения ---")
    print(f"ROC-AUC: {roc_auc:.4f}")
    print(f"AUPRC:   {auprc:.4f}  (главная метрика для дисбаланса)")
    print(classification_report(y_test, y_pred))

    # 5. Сохранение модели и скейлеров
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, MODEL_DIR / "model.pkl")
    joblib.dump(amount_scaler, MODEL_DIR / "scaler_amount.pkl")
    joblib.dump(time_scaler, MODEL_DIR / "scaler_time.pkl")

    print(f"\nМодель и скейлеры сохранены в: {MODEL_DIR}")


if __name__ == "__main__":
    main()
