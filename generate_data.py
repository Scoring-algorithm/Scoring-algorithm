import requests
import random
import uuid
import numpy as np
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

API_URL = "http://localhost:8000/score"
TOTAL_REQUESTS = 9573
MAX_WORKERS = 5 # Количество одновременных потоков (курьеров)

# Создаем сессию для переиспользования соединений (сильно ускоряет работу)
session = requests.Session()

USERS = ["user-1", "user-2", "user-3", "user-4", "user-5", "vip-client-88"]
DEVICES = ["iphone-12", "samsung-s21", "xiaomi-redmi", "macbook-pro"]
LOCATIONS = ["Moscow", "London", "Tokyo", "New York", "Dubai"]
MERCHANTS = ["retail", "travel", "entertainment", "utilities", "online"]

def generate_v_features(is_risky=False):
    if is_risky:
        return {f"V{i}": round(float(np.random.choice([np.random.normal(-6, 1.5), np.random.normal(6, 1.5)])), 2) for i in range(1, 29)}
    else:
        return {f"V{i}": round(float(np.random.normal(0, 1.5)), 2) for i in range(1, 29)}

def create_transaction_payload():
    rand_val = random.random()
    
    if rand_val < 0.70:
        amount = round(float(np.random.lognormal(mean=7.5, sigma=1.0)), 2)
        amount = min(amount, 9000) 
        is_risky = False
        device = random.choice(DEVICES)
        location = random.choice(LOCATIONS)
        merchant = random.choice(MERCHANTS)
    elif rand_val < 0.90:
        amount = round(random.uniform(10_000, 90_000), 2)
        is_risky = random.choice([True, False])
        device = random.choice(["unknown-pc", "linux-bot"] + DEVICES) 
        location = random.choice(["unknown"] + LOCATIONS)
        merchant = random.choice(["crypto", "entertainment"] + MERCHANTS)
    else:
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
        "v_features": generate_v_features(is_risky)
    }

def send_request(index):
    """Функция для отправки одного запроса"""
    payload = create_transaction_payload()
    try:
        # Используем сессию для отправки
        response = session.post(API_URL, json=payload)
        if response.status_code == 200:
            return True
        else:
            print(f"Ошибка {response.status_code} на запросе {index}")
            return False
    except Exception as e:
        print(f"Ошибка соединения на запросе {index}: {e}")
        return False

def main():
    print(f"Начинаем быструю генерацию {TOTAL_REQUESTS} транзакций в {MAX_WORKERS} потоков...")
    start_time = time.time()
    success_count = 0
    
    # Запускаем пул потоков
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        # Отправляем все задачи в пул
        futures = [executor.submit(send_request, i) for i in range(TOTAL_REQUESTS)]
        
        # Считаем успешные ответы по мере их завершения
        for i, future in enumerate(as_completed(futures)):
            if future.result():
                success_count += 1
                
            if (i + 1) % 200 == 0:
                print(f"Завершено: {i + 1}/{TOTAL_REQUESTS}...")

    end_time = time.time()
    print(f"\nГотово! Успешно создано {success_count} транзакций.")
    print(f"Затраченное время: {end_time - start_time:.2f} секунд.")

if __name__ == "__main__":
    main()