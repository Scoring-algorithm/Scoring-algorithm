"""API для чтения аудит-лога (JSONL) и его экспорта в CSV."""

import csv
import json
from collections import deque
from io import StringIO
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse

from backend.core.config import settings

router = APIRouter(tags=["Audit"])


def _format_audit_details(log_data: dict) -> str:
    """Превращает payload события в компактную строку для CSV."""
    payload_data = log_data.get("payload") or {}
    event = log_data.get("event_type")

    if event == "score_decision":
        return (
            f"TX: {payload_data.get('transaction_id')} | "
            f"User: {payload_data.get('user_id')} | "
            f"Score: {payload_data.get('score')} | "
            f"Decision: {payload_data.get('decision')}"
        )
    if event == "thresholds_updated":
        return f"Low: {payload_data.get('low')} | Med: {payload_data.get('medium')}"
    return json.dumps(payload_data, ensure_ascii=False)


def _matches_filters(log_data: dict, event_type: str | None, user_id: str | None) -> bool:
    """Проверяет, подходит ли запись аудита под фильтры."""
    if event_type and log_data.get("event_type") != event_type:
        return False
    if user_id:
        payload = log_data.get("payload") or {}
        if str(payload.get("user_id")) != str(user_id):
            return False
    return True


# Роут для скачивания CSV должен находиться НАД основным роутом /audit,
# чтобы FastAPI не пытался трактовать "export-csv" как часть другого маршрута.
@router.get("/audit/export-csv")
def export_audit_csv(
    event_type: str | None = Query(None, description="Фильтр по типу события"),
    user_id: str | None = Query(None, description="Фильтр по ID пользователя"),
):
    """Генерирует CSV с записями аудита с учётом фильтров."""
    file_path = Path(settings.audit_log_path)

    output = StringIO()
    output.write("\ufeff")  # BOM для корректной кириллицы в Excel
    writer = csv.writer(output, delimiter=";")

    if not file_path.exists():
        writer.writerow(["Логи отсутствуют"])
        output.seek(0)
        return StreamingResponse(
            output,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": "attachment; filename=audit_log.csv"},
        )

    writer.writerow(["Timestamp", "Event Type", "Actor", "Details / Payload"])

    try:
        with file_path.open("r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    log_data = json.loads(line)
                except json.JSONDecodeError:
                    # Одна повреждённая строка не должна ломать весь экспорт.
                    continue

                if not _matches_filters(log_data, event_type, user_id):
                    continue

                writer.writerow([
                    log_data.get("timestamp", ""),
                    log_data.get("event_type", ""),
                    log_data.get("actor", ""),
                    _format_audit_details(log_data),
                ])
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка генерации CSV: {e}")

    output.seek(0)
    return StreamingResponse(
        output,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=audit_log.csv"},
    )


@router.get("/audit")
def get_audit_logs(
    event_type: str | None = Query(None, description="Фильтр по типу события"),
    user_id: str | None = Query(None, description="Фильтр по ID пользователя внутри payload"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
):
    """
    Читает JSONL-аудит с фильтрацией и пагинацией.

    Файл append-only, новые записи в конце. Чтобы не держать весь файл в памяти,
    deque(maxlen=...) оставляет только последние skip + limit записей с запасом.
    total считается в пределах прочитанного буфера.
    """
    file_path = Path(settings.audit_log_path)

    if not file_path.exists():
        return {"items": [], "total": 0}

    buffer_size = skip + limit

    try:
        with file_path.open("r", encoding="utf-8") as f:
            # deque читает файл построчно и автоматически выкидывает старые строки.
            last_lines = deque(f, maxlen=buffer_size * 3)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка чтения логов: {e}")

    filtered = []
    # Новые записи сверху
    for line in reversed(last_lines):
        if not line.strip():
            continue
        try:
            log_data = json.loads(line)
        except json.JSONDecodeError:
            continue

        if _matches_filters(log_data, event_type, user_id):
            filtered.append(log_data)

    paginated = filtered[skip:skip + limit]

    return {
        "items": paginated,
        "total": len(filtered),
    }
