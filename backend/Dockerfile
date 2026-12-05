FROM python:3.11

WORKDIR /app

# Копируем requirements и ставим зависимости из локальной папки wheels
COPY backend/requirements-docker.txt .
COPY wheels /wheels
RUN pip install --no-cache-dir --no-index --find-links=/wheels -r requirements-docker.txt

# Копируем папку backend
COPY backend/ ./backend/

EXPOSE 8000

# Запускаем приложение
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]