"""
Настройки приложения. Читаются из .env-файла и переменных окружения.

По умолчанию используется config/.env.dev. Переменная окружения ENV_FILE
позволяет указать другой файл (например, config/.env.prod в Docker/CI).
"""

import os

from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_ENV_FILE = "config/.env.dev"


class Settings(BaseSettings):
    """Единая точка конфигурации backend-приложения."""

    # Окружение
    app_env: str = "dev"                       # dev | stage
    debug: bool = True

    # Порты
    backend_port: int = 8000
    frontend_port: int = 5173

    # Логирование
    log_level: str = "DEBUG"                   # DEBUG для dev, INFO для stage
    log_dir: str = "logs"
    audit_log_path: str = "logs/audit_dev.jsonl"

    # Модели
    model_path: str = "models/champion/model.pkl"

    # Fallback
    fallback_enabled: bool = False

    # База данных. По умолчанию — локальный SQLite-файл в корне проекта.
    database_url: str = "sqlite:///./scoring.db"

    model_config = SettingsConfigDict(
        # ENV_FILE читается в момент импорта модуля, поэтому имя файла
        # можно переопределить через docker-compose или командную строку.
        env_file=os.getenv("ENV_FILE", DEFAULT_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
        # Поле model_path начинается с "model_", отключаем предупреждение pydantic.
        protected_namespaces=(),
    )


settings = Settings()
