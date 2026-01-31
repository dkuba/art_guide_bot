
# Artivo App

**Мультиязычный сервис-бот генерации аудиогидов по картинам**

---

## 🧩 Архитектура

- `app/` — бизнес-логика (FastAPI, Celery, Telegram-бот, сервисы)
- `infra/` — инфраструктура (docker compose, nginx, alembic, Dockerfile)
- `infra/alembic/` — миграции базы данных
- `.env.example` — шаблон переменных окружения
- `README.md` — этот файл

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
   
3. **Укажи домен `api.artivo.app` в DNS**  
   (A-запись должна вести на твой сервер)

4. **Перейди в папку infra и запусти сервисы:**

   ```bash
   cd infra
   docker compose --env-file ../.env up -d --build
   ```
5. **Инициализируй базу данных (миграции):**

   ```bash
   docker compose --env-file ../.env run --rm backend alembic -c infra/alembic.ini upgrade head
   ```
6. **Проверь работу:**
   - FastAPI docs: https://api.artivo.app/docs
   - Бот: старт, выбор языка, генерация описания и озвучки
   - SSL — автоматически, сертификат Let's Encrypt

## 🗄 Миграции базы данных (Alembic)

- **Миграции находятся в папке:**  
  `infra/alembic/`

- **Создать новую миграцию:**
- 
   ```bash
   docker compose --env-file ../.env run --rm backend alembic -c infra/alembic.ini revision --autogenerate -m "описание_миграции"
  ```