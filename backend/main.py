"""Точка входа FastAPI-приложения Scoring Service."""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.api.routes import analytics, audit, scoring, thresholds
from backend.core.config import settings
from backend.core.logging import get_logger, set_request_id, setup_logging
from backend.db.database import Base, engine

# Логирование настраивается до создания приложения, чтобы ловить ошибки старта.
setup_logging()
logger = get_logger(__name__)

# В демо-проекте схема создаётся автоматически при старте.
# Для продакшена стоит заменить на миграции (Alembic).
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Scoring Service", version="0.1.0")

# CORS для локальной разработки (Vite) и Docker (Nginx на 80 порту).
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",    # Vite (локальная разработка)
        "http://127.0.0.1:5173",    # Vite (локальная разработка)
        "http://localhost",         # Docker (Nginx на 80 порту)
        "http://127.0.0.1",         # Docker (Nginx на 80 порту)
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_request_id(request: Request, call_next):
    """Пробрасывает X-Request-ID через все логи запроса и возвращает его в ответе."""
    rid = request.headers.get("X-Request-ID") or set_request_id()
    response = await call_next(request)
    response.headers["X-Request-ID"] = rid
    return response


app.include_router(scoring.router)
app.include_router(thresholds.router)
app.include_router(audit.router)
app.include_router(analytics.router)


@app.get("/health")
async def health():
    """Проверка живости сервиса (используется Docker/мониторингом)."""
    return {"status": "ok", "env": settings.app_env, "version": app.version}


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Логирует необработанные исключения и не отдаёт клиенту стектрейс."""
    logger.exception("Необработанная ошибка", extra={"path": request.url.path})
    return JSONResponse(status_code=500, content={"detail": "Internal error"})


# Запуск для локальной разработки:
# uvicorn backend.main:app --reload
