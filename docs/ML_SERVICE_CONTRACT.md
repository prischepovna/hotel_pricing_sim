# Контракт ML-сервиса

ML-сервис — отдельный FastAPI-процесс. Общается с backend по HTTP/JSON, а с PostgreSQL — напрямую
(читает `historical_bookings`, пишет `models`, `model_metrics`, `feature_importance`, `jobs`).
Схема БД описана SQLAlchemy-моделями в `backend/app/models/*.py` (источник истины; миграции — `backend/alembic`).

## Аутентификация
Заголовок `X-Service-Key: <ML_SERVICE_KEY>` обязателен для всех эндпоинтов, кроме `GET /health`.
Неверный ключ → `401 {"code":"UNAUTHORIZED",...}`.

## Формат ошибок
`{"code": "...", "message": "...", "details": null | any}` (как в backend, без correlation_id в теле;
заголовок `X-Correlation-Id` принимается и возвращается).

## GET /health
`200 {"status":"ok","db":true,"models_cached":0}`; `db=false` и `503`, если БД недоступна.

## POST /train  (асинхронно)
Запрос:
```json
{"job_id": 1, "model_id": 1, "dataset_id": 1,
 "algorithm": "ridge | random_forest | gradient_boosting", "hyperparams": {"n_estimators": 200}}
```
Ответ `202 {"job_id": 1, "status": "accepted"}` сразу; обучение идёт в фоне (пул потоков).

Фоновая обработка:
1. `jobs.status='running'`, `started_at=now`. Если задача уже `cancelled` — выйти, ничего не меняя.
2. Загрузить `historical_bookings` набора данных. Для обучения агрегировать по `checkin_date`:
   `bookings` = число НЕотменённых броней, `price_rel` = средняя цена / средняя цена по всему набору,
   `lead_time` = средний `booking_depth`, `stay_length` = средняя `stay_length`.
3. Признаки схемы v1 (`feature_schema.features`): `day_of_week`, `month`, `lead_time`, `stay_length`
   (признаки спроса без цены) + отдельно эластичность по цене.
4. Разбиение **по времени** (первые 80 % дат — train, последние 20 % — test), без перемешивания.
5. Модель спроса `demand_model` (ridge / random_forest / gradient_boosting из scikit-learn) обучается на
   признаках без цены → `bookings`. Эластичность `e` = наклон OLS в log-log:
   `log(bookings / season_pred_oof)` ~ `log(price_rel)` (season_pred_oof — out-of-fold предсказание на train).
   Если оценка не отрицательна или данных мало — взять prior `-1.2` и записать `elasticity_source="prior"`;
   итоговое `e` ограничить диапазоном [-3.0, -0.3].
6. Итоговый прогноз: `expected_bookings = demand_model(x) * price_rel ** e`. MAE и RMSE считаются на test
   именно по итоговому прогнозу (с учётом цены).
7. Важность признаков — permutation importance на test по признакам спроса (+ строка для `price_rel`,
   значение — падение качества при перемешивании `price_rel`), нормировать так, чтобы сумма = 1.
8. Артефакт: `joblib.dump` в `$ARTIFACTS_DIR/model_<model_id>.joblib`, `sha256` файла.
9. Одной транзакцией: INSERT `model_metrics` (mae, rmse), INSERT `feature_importance`, UPDATE `models`
   (`status='trained'`, `train_date`, `artifact_path`, `artifact_sha256`, `feature_schema`, `hyperparams`),
   UPDATE `jobs` (`status='completed'`, `finished_at`).
   `feature_schema` (JSON): `{"version":1,"features":[...],"scale":<средние бронирования в сутки в train>,
   "elasticity":-1.2,"elasticity_source":"estimated|prior","train_rows":N,"test_rows":M,"train_period":[d1,d2]}`.
10. Любая ошибка (в т.ч. «слишком мало данных» — минимум 60 суток) → одной транзакцией `jobs.status='failed'`,
    `error_code` (`INSUFFICIENT_DATA`, `TRAIN_ERROR`, ...), `error_message` (коротко, без стека),
    `models.status='failed'`. Исключение не должно «потеряться»: логировать.

При старте сервиса все задачи `type='train'` в статусе `running` помечаются `failed` / `error_code='INTERRUPTED'`
(а соответствующие модели — `failed`), т. к. поток обучения умер вместе с процессом.

## POST /predict
Запрос:
```json
{"model_id": 1, "items": [{"date": "2026-07-14", "price_rel": 1.1, "lead_time": 14, "stay_length": 2.5}]}
```
`price_rel` = цена / базовая цена категории номера (> 0). Ответ:
```json
{"model_id": 1, "version": "v1",
 "predictions": [{"demand_index": 1.07, "expected_bookings": 82.4, "elasticity": -1.2}]}
```
`demand_index = expected_bookings / feature_schema.scale` (1.0 — средний день обучающей выборки при базовой цене).
Ошибки: `404 MODEL_NOT_FOUND`; `409 MODEL_NOT_READY` (статус не `trained`/`retired`);
`409 ARTIFACT_CORRUPTED` (SHA-256 файла не совпал с `models.artifact_sha256` или файла нет);
`422 VALIDATION_ERROR`. Загруженные модели кэшируются по `(model_id, artifact_sha256)`.
Предсказание детерминировано. Не более 500 элементов в запросе.

Backend отправляет `model_id` активной модели; ML-сервис не решает, какая модель активна.

## Конфигурация (env)
`DATABASE_URL`, `ML_SERVICE_KEY`, `ARTIFACTS_DIR` (по умолчанию `./artifacts`), `TRAIN_WORKERS` (по умолчанию 2).
