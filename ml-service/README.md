# ML-сервис

Отдельный FastAPI-процесс: обучает модели спроса на исторических бронях и отдаёт прогноз
`expected_bookings = demand_model(x) * price_rel ** e`. Контракт: `../docs/ML_SERVICE_CONTRACT.md`.

Эндпоинты: `GET /health`, `POST /train` (асинхронно, пул потоков), `POST /predict`.
Все, кроме `/health`, требуют заголовок `X-Service-Key`.

## Запуск

Переменные окружения: `DATABASE_URL`, `ML_SERVICE_KEY`, `ARTIFACTS_DIR` (по умолчанию `./artifacts`),
`TRAIN_WORKERS` (по умолчанию 2).

    pip install -r requirements.txt
    uvicorn app.main:create_app --factory --port 8001

Docker: `docker build -t ml-service .` (порт 8001, артефакты в `/data/artifacts`).

## Тесты

    pip install -r requirements-dev.txt
    pytest
    ruff check .

Тесты используют SQLite во временной папке и синтетические бронирования; PostgreSQL не нужен.
