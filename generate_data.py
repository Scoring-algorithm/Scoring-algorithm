"""
Генератор тестовых транзакций для нагрузочной проверки API.

Примеры:
    python generate_data.py
    python generate_data.py --count 500 --workers 8
    SCORING_API_URL=http://localhost:8000/score python generate_data.py
"""

import argparse
import os
import random
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np
import requests

DEFAULT_API_URL = os.getenv("SCORING_API_URL", "http://localhost:8000/score")
DEFAULT_TOTAL_REQUESTS = int(os.getenv("SCORING_TOTAL_REQUESTS", "2000"))
DEFAULT_MAX_WORKERS = int(os.getenv("SCORING_MAX_WORKERS", "5"))

USERS = ["user-1", "user-2", "user-3", "user-4", "user-5", "vip-client-88"]
DEVICES = ["iphone-12", "samsung-s21", "xiaomi-redmi", "macbook-pro"]
LOCATIONS = ["Moscow", "London", "Tokyo", "New York", "Dubai"]
MERCHANTS = ["retail", "travel", "entertainment", "utilities", "online"]

# requests.Session не гарантирует потокобезопасность, поэтому у каждого
# рабочего потока — своя сессия (переиспользует TCP-соединения).
_thread_local = threading.local()


def get_session() -> requests.Session:
    """Возвращает Session для текущего потока."""
    session = getattr(_thread_local, "session", None)
    if session is None:
        session = requests.Session()
        _thread_local.session = session
    return session


def generate_v_features(is_risky: bool = False) -> dict:
    """Генерирует 28 V-признаков: обычные или сдвинутые для рискованных транзакций."""
    if is_risky:
        return {
            f"V{i}": round(float(np.random.choice([np.random.normal(-6, 1.5), np.random.normal(6, 1.5)])), 2)
            for i in range(1, 29)
        }
    return {f"V{i}": round(float(np.random.normal(0, 1.5)), 2) for i in range(1, 29)}


def create_transaction_payload() -> dict:
    """Формирует случайную транзакцию с распределением по трём сценариям риска."""
    rand_val = random.random()

    if rand_val < 0.20:
        # Мелкие обычные платежи
        amount = round(float(np.random.lognormal(mean=7.5, sigma=1.0)), 2)
        amount = min(amount, 9000)
        is_risky = False
        device = random.choice(DEVICES)
        location = random.choice(LOCATIONS)
        merchant = random.choice(MERCHANTS)
    elif rand_val < 0.60:
        # Средние суммы, смесь обычных и подозрительных устройств
        amount = round(random.uniform(10_000, 90_000), 2)
        is_risky = random.choice([True, False])
        device = random.choice(["unknown-pc", "linux-bot"] + DEVICES)
        location = random.choice(["unknown"] + LOCATIONS)
        merchant = random.choice(["crypto", "entertainment"] + MERCHANTS)
    else:
        # Заведомо рискованные крупные переводы
        amount = round(random.uniform(1_000_001, 5_000_000), 2)
        is_risky = True
        device = random.choice(["unknown-pc", "linux-bot"])
        location = "unknown"
        merchant = "crypto"

    return {
        "id": f"TX-{uuid.uuid4().hex[:10].upper()}",
        "user_id": random.choice(USERS),
        "amount": amount,
        "currency": "RUB",
        "device_id": device,
        "transaction_type": random.choice(["payment", "transfer"]),
        "merchant_category": merchant,
        "location": location,
        "scaled_time": round(float(np.random.normal(0, 1)), 2),
        "v_features": generate_v_features(is_risky),
    }


def send_request(api_url: str, index: int) -> bool:
    """Отправляет одну транзакцию на /score. Возвращает True при HTTP 200."""
    payload = create_transaction_payload()
    try:
        response = get_session().post(api_url, json=payload, timeout=30)
        if response.status_code == 200:
            return True
        print(f"Ошибка {response.status_code} на запросе {index}")
        return False
    except Exception as e:
        print(f"Ошибка соединения на запросе {index}: {e}")
        return False


def parse_args() -> argparse.Namespace:
    """CLI-аргументы с дефолтами из переменных окружения."""
    parser = argparse.ArgumentParser(description="Генерация тестовых транзакций")
    parser.add_argument("--url", default=DEFAULT_API_URL, help="URL эндпоинта /score")
    parser.add_argument("--count", type=int, default=DEFAULT_TOTAL_REQUESTS, help="Число запросов")
    parser.add_argument("--workers", type=int, default=DEFAULT_MAX_WORKERS, help="Число потоков")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    print(
        f"Начинаем генерацию {args.count} транзакций в {args.workers} потоков "
        f"на {args.url}..."
    )
    start_time = time.time()
    success_count = 0

    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = [executor.submit(send_request, args.url, i) for i in range(args.count)]

        for i, future in enumerate(as_completed(futures)):
            if future.result():
                success_count += 1

            if (i + 1) % 200 == 0:
                print(f"Завершено: {i + 1}/{args.count}...")

    elapsed = time.time() - start_time
    print(f"\nГотово! Успешно создано {success_count} транзакций.")
    print(f"Затраченное время: {elapsed:.2f} секунд.")


if __name__ == "__main__":
    main()
