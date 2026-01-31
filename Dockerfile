# Python
FROM python:3.11-slim

WORKDIR /app

# Создаём непривилегированного пользователя
RUN addgroup --system appuser && adduser --system --ingroup appuser appuser

COPY pyproject.toml poetry.lock ./
RUN pip install poetry && poetry config virtualenvs.create false && poetry install --only main --no-interaction --no-ansi --no-root

COPY . .

# Делаем пользователя владельцем
RUN chown -R appuser:appuser /app

# Переключаемся на непривилегированного пользователя
USER appuser

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
