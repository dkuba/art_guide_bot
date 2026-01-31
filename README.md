# Art Guide App

**Bot for generating audio guides for paintings**

> ⚠️ Weekend project made with “vibe‑coding”. Expect rough edges.

---

## 🧩 Architecture

- `app/` — business logic (FastAPI, Celery, Telegram bot, services)
- `infra/` — infrastructure (docker compose, nginx, alembic, Dockerfile)
- `infra/alembic/` — database migrations
- `.env.example` — environment variables template
- `README.md` — this file

---

## 🧱 Architecture Analysis (Clean Architecture)

The project follows a familiar layered structure, but it is not a strict Clean Architecture
with hard boundaries.

**What aligns with Clean Architecture:**
- Domain models (`app/models`) and schemas (`app/schemas`) are separated.
- Data access logic is extracted into a CRUD layer (`app/crud`).
- External integrations are grouped in services (S3, TTS, LLM).

**Where boundaries are blurred:**
- Frameworks are intertwined with use-case logic (FastAPI/Celery/aiogram).
- Use-case code directly depends on infrastructure details (S3, Telegram API, OpenAI).
- Configuration is pulled via global `settings` instead of DI interfaces.

**Risks of the current structure:**
- Harder to unit-test business logic in isolation.
- High coupling makes infrastructure replacements costly.
- Hidden dependencies through globals.

---

## ✅ Requirements

**Production (Docker):**
- Docker + Docker Compose
- Open ports 80/443 on the server
- Domain DNS A-record pointing to the server IP

**Development (local):**
- Python 3.11
- Poetry
- Docker (for Postgres/Redis)

---

## 🔐 Environment Variables (.env)

Copy the template and fill all required values:

```bash
cp .env.example .env
```

**Required for running:**
- `DATABASE_URL`, `ALEMBIC_DATABASE_URL`
- `API_TOKEN`
- `TG_BOT_TOKEN`, `TG_WEBHOOK_SECRET`
- `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`, `REDIS_HOST`, `REDIS_PASSWORD`
- `S3_BUCKET`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`

**For production (nginx/letsencrypt):**
- `DOMAIN`, `LETSENCRYPT_EMAIL`, `POSTGRES_PASSWORD`, `POSTGRES_DB`

**For LLM/TTS (if used):**
- `OPENAI_API_KEY` (+ `OPENAI_MODEL`)
- `SPEECHKIT_API_KEY` (+ voice settings)

> Note: when running in Docker Compose, use host `db` for Postgres and `redis` for Redis.

---

## 🚀 Quick Start (Production)

1. **Clone the project:**

   ```bash
   git clone https://github.com/yourname/artivo_project.git
   cd artivo_project
   ```

2. **Create `.env` from `.env.example`:**

   ```bash
   cp .env.example .env
   # Fill in tokens, passwords, S3 keys, etc.
   ```

   Recommended values for Docker Compose:

   ```env
   DATABASE_URL=postgresql+asyncpg://postgres:postgres@db:5432/<DB_NAME>
   ALEMBIC_DATABASE_URL=postgresql+psycopg2://postgres:postgres@db:5432/<DB_NAME>
   REDIS_HOST=redis
   ```

3. **Set your domain in `.env`:**

   ```env
   DOMAIN=api.your-domain.tld
   LETSENCRYPT_EMAIL=you@example.com
   ```

4. **Configure DNS:**
   - Your domain A-record must point to the server IP.

5. **Start services:**

   ```bash
   cd infra
   docker compose --env-file ../.env up -d --build
   ```

6. **Initialize the database (migrations):**

   ```bash
   docker compose --env-file ../.env run --rm backend alembic -c infra/alembic.ini upgrade head
   ```

7. **Check it works:**
   - FastAPI docs: `https://<DOMAIN>/docs`
   - Bot: start, select language, generate description and audio
   - SSL certificates: automatic via Let's Encrypt

---

## 🧪 Local Development

### Option A: Docker only (no Let's Encrypt)

1. In `.env` set:

   ```env
   DOMAIN=localhost
   TG_USE_WEBHOOK=false
   ```

2. Start services without Let’s Encrypt and Celery (optional):

   ```bash
   cd infra
   docker compose --env-file ../.env up -d --build nginx-proxy backend db redis
   ```

3. Open in browser:
   - `http://localhost/docs`

### Option B: Local Python + Docker (Postgres/Redis)

1. In `.env` set:

   ```env
   TG_USE_WEBHOOK=false
   ```

2. Add ports for Postgres/Redis via override:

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

3. Start only Postgres and Redis:

   ```bash
   cd infra
   docker compose --env-file ../.env up -d db redis
   ```

4. Install dependencies and run the app:

   ```bash
   cd ..
   poetry install
   poetry run uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```

5. Open in browser:
   - `http://localhost:8000/docs`

> Important: if `TG_USE_WEBHOOK=false`, run the bot in polling mode:
>
> ```bash
> poetry run python -m app.bot.main
> ```

---

## 🗄 Database Migrations (Alembic)

- **Migrations are located in:** `infra/alembic/`

- **Create a new migration:**

  ```bash
  docker compose --env-file ../.env run --rm backend alembic -c infra/alembic.ini revision --autogenerate -m "migration_description"
  ```

---

## 🔐 Swagger /docs Access

Docs are protected by API token:

1. Go to:

   ```
   /docs-login?token=<API_TOKEN>
   ```

2. After that `/docs`, `/redoc`, `/openapi.json` are accessible in the browser.

---

## ❗ Common Issues

- **Startup error due to missing env vars:**
  Ensure all required values are set in `.env`.

- **Webhook not working:**
  Check `TG_WEBHOOK_URL`, `TG_WEBHOOK_SECRET`, and that your domain is reachable from the internet.

- **No access to /docs:**
  Check `API_TOKEN` and log in via `/docs-login`.

---

## 📎 Handy

- Restart services: `docker compose --env-file ../.env up -d --build`
- View logs: `docker compose logs -f backend`

---

## TODO (Clean Architecture)

- Move use-case logic into `app/use_cases/` without FastAPI/Celery/aiogram dependencies.
- Introduce ports/interfaces for external services: LLM, TTS, S3, Telegram.
- Implement adapters in `app/services/` and inject them via DI.
- Remove direct `settings` access from business logic; pass config via inputs.
- Split domain models from ORM models if SQLAlchemy independence is needed.
- Add unit tests for use-cases without infrastructure.

---

# Art Guide App (RU)

**Бот генерации аудиогидов по картинам**

> ⚠️ Проект выходного дня, сделан в формате "вайб‑кодинга". Возможны шероховатости.

---

## 🧩 Архитектура

- `app/` — бизнес-логика (FastAPI, Celery, Telegram-бот, сервисы)
- `infra/` — инфраструктура (docker compose, nginx, alembic, Dockerfile)
- `infra/alembic/` — миграции базы данных
- `.env.example` — шаблон переменных окружения
- `README.md` — этот файл

---

## 🧱 Анализ архитектуры (Clean Architecture)

Проект использует знакомую структуру, но сейчас это скорее "слоистая" архитектура
по фичам, а не строгая Clean Architecture с жёсткими границами.

**Что соответствует Clean Architecture:**
- Есть разделение на доменные модели (`app/models`) и схемы (`app/schemas`).
- Логика доступа к данным вынесена в CRUD слой (`app/crud`).
- Есть сервисы, отвечающие за интеграции (S3, TTS, LLM).

**Где есть нарушения/смещение границ:**
- Фреймворки напрямую вызывают бизнес-логику и наоборот (FastAPI/Celery/aiogram)
  находятся рядом с use-case логикой.
- В use-case коде используются инфраструктурные детали (S3, Telegram API, OpenAI).
- Конфигурация и зависимости тянутся напрямую из `settings` внутри модулей,
  вместо передачи через интерфейсы/контейнер.

**Риски от текущей структуры:**
- Сложнее тестировать бизнес-логику изолированно.
- Сильная связность между слоями затрудняет замену инфраструктуры.
- Больше "скрытых" зависимостей через глобальные настройки.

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

**Для LLM/TTS (если используешь):**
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

---

## TODO (Clean Architecture)

- Вынести use-case логику в отдельный слой `app/use_cases/` без зависимостей на FastAPI/Celery/aiogram.
- Создать интерфейсы (ports) для внешних сервисов: LLM, TTS, S3, Telegram.
- Реализовать adapters в `app/services/` и внедрять их через DI.
- Убрать прямой доступ к `settings` из бизнес-логики, передавать конфиг через входы.
- Разделить доменные модели и ORM-модели, если потребуется независимость от SQLAlchemy.
- Добавить unit-тесты на use-cases без инфраструктуры.
