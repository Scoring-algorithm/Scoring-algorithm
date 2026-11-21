# analytics/train_model.py
import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, roc_auc_score, average_precision_score
from sklearn.preprocessing import StandardScaler
from imblearn.over_sampling import SMOTE
import xgboost as xgb
import joblib
from pathlib import Path
import kagglehub

# ---------------------------------------------------------
# 0. Загрузка данных
# ---------------------------------------------------------
print("Загрузка датасета creditcard.csv...")
try:
    path = kagglehub.dataset_download("mlg-ulb/creditcardfraud")
    csv_path = next(Path(path).rglob("creditcard.csv"))
except Exception:
    # Фоллбек, если скачивание не удалось
    csv_path = "creditcard.csv"

df = pd.read_csv(csv_path)
print(f"Загружено {len(df)} строк. Мошенничеств: {df['Class'].sum()} ({df['Class'].mean()*100:.3f}%)")

# ---------------------------------------------------------
# 1. Подготовка признаков
# ---------------------------------------------------------
# Признаки V1-V28 уже числовые (PCA), их не трогаем.
# 'Time' и 'Amount' нужно масштабировать, так как они в других единицах.
scaler = StandardScaler()
df['scaled_amount'] = scaler.fit_transform(df['Amount'].values.reshape(-1, 1))
df['scaled_time'] = scaler.fit_transform(df['Time'].values.reshape(-1, 1))

# Удаляем исходные Time и Amount, они нам больше не нужны
df = df.drop(['Time', 'Amount'], axis=1)

# Список фичей
FEATURES = ['scaled_amount', 'scaled_time'] + [f'V{i}' for i in range(1, 29)]
X = df[FEATURES]
y = df['Class']

# ---------------------------------------------------------
# 2. Train/Test Split (стратифицированный)
# ---------------------------------------------------------
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)

print(f"Train: {len(X_train)} строк (фрод: {y_train.sum()})")
print(f"Test:  {len(X_test)} строк (фрод: {y_test.sum()})")

# ---------------------------------------------------------
# 3. SMOTE (балансировка классов)
# ---------------------------------------------------------
print("Применение SMOTE к обучающей выборке...")
# k_neighbors=5 — стандартное значение, можно уменьшить, если фродов очень мало
smote = SMOTE(random_state=42, k_neighbors=5)
X_train_res, y_train_res = smote.fit_resample(X_train, y_train)
print(f"После SMOTE: {len(X_train_res)} строк (фрод: {y_train_res.sum()})")

# ---------------------------------------------------------
# 4. Обучение XGBoost
# ---------------------------------------------------------
print("Обучение XGBoost...")
# scale_pos_weight больше не нужен, так как SMOTE уже сбалансировал классы
model = xgb.XGBClassifier(
    n_estimators=200,
    max_depth=5,
    learning_rate=0.05,
    subsample=0.8,
    colsample_bytree=0.8,
    random_state=42,
    n_jobs=-1,
    eval_metric='aucpr'  # Оптимизируем под AUPRC, так как это рекомендовано для дисбаланса
)
model.fit(X_train_res, y_train_res, eval_set=[(X_test, y_test)], verbose=False)

# ---------------------------------------------------------
# 5. Оценка (с акцентом на AUPRC)
# ---------------------------------------------------------
y_pred_proba = model.predict_proba(X_test)[:, 1]
y_pred = model.predict(X_test)

roc_auc = roc_auc_score(y_test, y_pred_proba)
auprc = average_precision_score(y_test, y_pred_proba)

print("\n--- Результаты обучения ---")
print(f"ROC-AUC: {roc_auc:.4f}")
print(f"AUPRC:   {auprc:.4f}  (главная метрика для дисбаланса)")
print(classification_report(y_test, y_pred))

# ---------------------------------------------------------
# 6. Сохранение модели и скейлера
# ---------------------------------------------------------
MODEL_DIR = Path(__file__).resolve().parent.parent / 'models' / 'champion'
MODEL_DIR.mkdir(parents=True, exist_ok=True)

joblib.dump(model, MODEL_DIR / 'model.pkl')
joblib.dump(scaler, MODEL_DIR / 'scaler.pkl')  # Скейлер тоже нужен на инференсе!

print(f"\nМодель и скейлер сохранены в: {MODEL_DIR}")