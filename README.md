# Art Guide App

**Бот генерации аудиогидов по картинам**

---

## 🧩 Архитектура

- `app/` — бизнес-логика (FastAPI, Celery, Telegram-бот, сервисы)
- `infra/` — инфраструктура (docker compose, nginx, alembic, Dockerfile)
- `infra/alembic/` — миграции базы данных
- `.env.example` — шаблон переменных окружения
- `README.md` — этот файл

---

## ✅ Требования

**Production (Docker):**
- Docker + Docker Compose
- Открытые порты 80/443 на сервере
- Доменные записи (A-запись домена на IP сервера)

**Development (локально):**
- Python 3.11
- Poetry
- Docker (для Postgres/Redis)

---

## 🔐 Переменные окружения (.env)

Скопируй шаблон и заполни все обязательные значения:

```bash
cp .env.example .env
```

**Обязательные для запуска:**
- `DATABASE_URL`, `ALEMBIC_DATABASE_URL`
- `API_TOKEN`
- `TG_BOT_TOKEN`, `TG_WEBHOOK_SECRET`
- `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`, `REDIS_HOST`, `REDIS_PASSWORD`
- `S3_BUCKET`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`

**Для production (nginx/letsencrypt):**
- `DOMAIN`, `LETSENCRYPT_EMAIL`, `POSTGRES_PASSWORD`, `POSTGRES_DB`

**Для LLM/TTS:**
- `OPENAI_API_KEY` (+ `OPENAI_MODEL`)
- `SPEECHKIT_API_KEY` (+ настройки голоса)

> Примечание: при запуске в Docker Compose используй host `db` для Postgres и `redis` для Redis.

---

## 🚀 Быстрый старт (Production)

1. **Клонируй проект:**

   ```bash
   git clone https://github.com/yourname/artivo_project.git
   cd artivo_project
   ```

2. **Создай `.env` на основе `.env.example`:**

   ```bash
   cp .env.example .env
   # Заполни токены, пароли, ключи S3 и прочее
   ```

   Рекомендуемые значения для Docker Compose:

   ```env
   DATABASE_URL=postgresql+asyncpg://postgres:postgres@db:5432/<DB_NAME>
   ALEMBIC_DATABASE_URL=postgresql+psycopg2://postgres:postgres@db:5432/<DB_NAME>
   REDIS_HOST=redis
   ```

3. **Укажи свой домен в `.env`:**

   ```env
   DOMAIN=api.your-domain.tld
   LETSENCRYPT_EMAIL=you@example.com
   ```

4. **Настрой DNS:**
   - A-запись домена должна вести на IP сервера.

5. **Запусти сервисы:**

   ```bash
   cd infra
   docker compose --env-file ../.env up -d --build
   ```

6. **Инициализируй базу данных (миграции):**

   ```bash
   docker compose --env-file ../.env run --rm backend alembic -c infra/alembic.ini upgrade head
   ```

7. **Проверь работу:**
   - FastAPI docs: `https://<DOMAIN>/docs`
   - Бот: старт, выбор языка, генерация описания и озвучки
   - SSL сертификаты: автоматически через Let's Encrypt

---

## 🧪 Локальный запуск (Development)

### Вариант A: только Docker (без Let's Encrypt)

1. В `.env` установи:

   ```env
   DOMAIN=localhost
   TG_USE_WEBHOOK=false
   ```

2. Запусти сервисы без Let’s Encrypt и Celery (по желанию):

   ```bash
   cd infra
   docker compose --env-file ../.env up -d --build nginx-proxy backend db redis
   ```

3. Открой в браузере:
   - `http://localhost/docs`

### Вариант B: локальный Python + Docker (Postgres/Redis)

1. В `.env` установи:

   ```env
   TG_USE_WEBHOOK=false
   ```

2. Добавь порты для Postgres/Redis через override:

   ```bash
   cat <<'EOF' > infra/docker-compose.override.yml
   services:
     db:
       ports:
         - "5432:5432"
     redis:
       ports:
         - "6379:6379"
   EOF
   ```

3. Подними только Postgres и Redis:

   ```bash
   cd infra
   docker compose --env-file ../.env up -d db redis
   ```

4. Установи зависимости и запусти приложение:

   ```bash
   cd ..
   poetry install
   poetry run uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```

5. Открой в браузере:
   - `http://localhost:8000/docs`

> Важно: если `TG_USE_WEBHOOK=false`, запусти бота в режиме polling:
>
> ```bash
> poetry run python -m app.bot.main
> ```

---

## 🗄 Миграции базы данных (Alembic)

- **Миграции находятся в папке:** `infra/alembic/`

- **Создать новую миграцию:**

  ```bash
  docker compose --env-file ../.env run --rm backend alembic -c infra/alembic.ini revision --autogenerate -m "описание_миграции"
  ```

---

## 🔐 Доступ к Swagger /docs

Документация защищена API токеном:

1. Перейди на:

   ```
   /docs-login?token=<API_TOKEN>
   ```

2. После этого `/docs`, `/redoc`, `/openapi.json` станут доступны в браузере.

---

## ❗ Частые проблемы

- **Ошибка запуска из-за отсутствующих переменных:**
  Проверь, что все обязательные значения заполнены в `.env`.

- **Webhook не работает:**
  Проверь `TG_WEBHOOK_URL`, `TG_WEBHOOK_SECRET` и доступность домена из интернета.

- **Нет доступа к /docs:**
  Проверь `API_TOKEN` и зайди через `/docs-login`.

---

## 📎 Полезно

- Чтобы перезапустить сервисы: `docker compose --env-file ../.env up -d --build`
- Чтобы посмотреть логи: `docker compose logs -f backend`
