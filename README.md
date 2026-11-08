# Hotel Pricing Simulator

Информационно-аналитическая система моделирования динамического ценообразования в гостиничном бизнесе
на основе прогнозных моделей машинного обучения (курсовая работа по дисциплине «Интегрированные
информационные системы и компоненты»).

Ученик управляет ценами виртуального отеля, получает прогноз спроса от активной ML-модели и запускает
шаги симуляции; преподаватель создаёт сценарии и следит за результатами; аналитик загружает исторические
данные, обучает модели и публикует версию, на которой работают прогноз и симуляция.
Требования — в `../TZ_Hotel_Pricing.md`, изменения к главам 1–2 — в `../Дополнение_изменения_и_диаграммы.docx`.

## Состав

| Компонент | Технологии | Каталог |
|---|---|---|
| Backend API | Python 3.12, FastAPI, SQLAlchemy 2, Alembic, PyJWT, bcrypt | `backend/` |
| ML-сервис | FastAPI, scikit-learn, pandas, joblib | `ml-service/` |
| Frontend | React 18, TypeScript, Vite, TanStack Query, Recharts | `frontend/` |
| СУБД | PostgreSQL 16 (в тестах — SQLite) | — |
| Развёртывание | Docker Compose, nginx (HTTP и HTTPS-вариант) | `docker-compose*.yml`, `nginx/` |

```
Браузер ──HTTP(S)──▶ nginx ──▶ frontend (статика)
                        └────▶ backend ──SQL──▶ PostgreSQL ◀──SQL── ml-service
                                  └──REST/JSON, X-Service-Key──▶ ml-service
```

Backend ↔ ML-сервис: `POST /predict` (шаг симуляции, прогноз) и `POST /train` (асинхронное обучение);
контракт — `docs/ML_SERVICE_CONTRACT.md`. Backend ↔ клиент: REST `/api/v1`, OpenAPI — `docs/openapi.json`
(в development также `/docs`).

## Быстрый старт (Docker)

```bash
cp .env.example .env            # задайте POSTGRES_PASSWORD, JWT_SECRET, ML_SERVICE_KEY, BOOTSTRAP_PASSWORD
docker compose up --build
```

Приложение: <http://localhost:8080>. При старте backend применяет миграции и создаёт первого
преподавателя (`BOOTSTRAP_LOGIN` / `BOOTSTRAP_PASSWORD`). Остальных пользователей преподаватель создаёт
в интерфейсе («Пользователи»): учеников, аналитиков.

HTTPS: положите `fullchain.pem` и `privkey.pem` в `nginx/certs/` и запустите
`docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build`
Самоподписанный сертификат для проверки:

```bash
mkdir -p nginx/certs
openssl req -x509 -nodes -newkey rsa:2048 -days 30 -keyout nginx/certs/privkey.pem \n  -out nginx/certs/fullchain.pem -subj "/CN=localhost"
```

Резервная копия и восстановление БД:

```bash
docker compose exec db pg_dump -U hotel hotel > backup.sql
docker compose exec -T db psql -U hotel hotel < backup.sql
```

## Запуск без Docker (разработка)

```bash
# backend (SQLite для простоты; для PostgreSQL укажите его DATABASE_URL)
cd backend
pip install -r requirements-dev.txt
export DATABASE_URL=sqlite:///./dev.db JWT_SECRET=dev-secret-key-that-is-long-enough-123
alembic upgrade head
python -m app.seed_demo                 # ТОЛЬКО демо: справочники и пользователи (пароль Demo12345)
uvicorn app.main:app --port 8000

# ML-сервис (тот же DATABASE_URL, абсолютный путь к файлу SQLite)
cd ml-service && pip install -r requirements-dev.txt
export DATABASE_URL=sqlite:///<тот же файл> ML_SERVICE_KEY=dev-service-key ARTIFACTS_DIR=./artifacts
uvicorn app.main:create_app --factory --port 8001

# frontend
cd frontend && npm install && npm run dev      # http://localhost:5173, прокси /api → :8000
```

Демо-данные для обучения: `python scripts/generate_synthetic_bookings.py --out demo.csv` (синтетика;
для реальной работы — набор Hotel Booking Demand, колонки `arrival_date_*`, `lead_time`, `adr`,
`stays_in_*_nights`, `is_canceled` поддерживаются напрямую).

## Тесты

```bash
cd backend && pytest                    # 77 тестов: авторизация, роли, симуляция, импорт, модели и задачи
cd ml-service && pytest                 # 29 тестов: обучение, эластичность, predict, целостность артефакта
cd frontend && npm test                 # тесты интерфейса
python scripts/e2e_local.py             # сквозная проверка: backend + ML-сервис + SQLite, реальное обучение
```

Линтеры: `ruff check` (backend, ml-service), `npm run lint` (frontend).

## Роли и возможности

| Роль | Возможности |
|---|---|
| Ученик | назначенные сценарии; настройка отеля; цены, MinLOS, границы цен; прогноз спроса; шаг симуляции; OCC/ADR/RevPAR; итоговый отчёт (CSV) |
| Преподаватель | пользователи и группы, блокировка; справочники; сценарии (события, конкуренты), назначение; рейтинг и история решений; журнал аудита |
| Аналитик | импорт CSV/XLSX с построчной валидацией; обучение моделей (фоновая задача); MAE/RMSE; важность признаков; публикация версии и откат |

## Безопасность

Пароли — bcrypt; JWT access (15 мин, в памяти браузера) + refresh в httpOnly-cookie с ротацией и
отзывом; блокировка после 5 неудачных входов; ограничение частоты запросов входа; RBAC и проверка владения
объектом на backend (чужой сеанс = 404); единый формат ошибок без стека; журнал аудита (только добавление);
контрольная сумма SHA-256 артефакта модели проверяется перед каждым прогнозом; ML-сервис закрыт ключом.

## Допущения модели симуляции

Описаны в `docs/ARCHITECTURE.md` (формулы, константы, ограничения). Данные демо-режима синтетические.
