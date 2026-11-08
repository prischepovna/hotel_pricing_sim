# Прогресс разработки (читать при возобновлении работы)

Источник требований: ../TZ_Hotel_Pricing.md, ../Дополнение_изменения_и_диаграммы.docx
Среда: Python 3.12, Node 24, НЕТ Docker и PostgreSQL -> тесты на SQLite (модели переносимы, JSONB через with_variant).

## Этапы
- [x] 1 backend: config/db/models/security (готово)
- [x] 2 backend: alembic миграция 0001 (готово, проверена на SQLite up/down)
- [x] 3 backend: роутеры + сервисы (готово; docs/openapi.json выгружен)
- [x] 4 backend: 77 тестов проходят; ml-service 29; scripts/e2e_local.py (реальное обучение+симуляция) — ПРОЙДЕН
- [x] 5 ml-service готов (агент: 28 тестов); перепроверить pytest самому
- [x] 6 frontend готов: lint, typecheck, 55 тестов, build проходят (проверено). Не проверен в браузере вместе с живым backend.
- [x] 7 docker-compose(+prod TLS), nginx, .env.example, Dockerfile backend (Docker не установлен -> не собирались)
- [x] 8 README, docs/ARCHITECTURE.md, docs/ML_SERVICE_CONTRACT.md, docs/openapi.json

## Заметки
- 3: написаны core, deps, ml_client, audit, services/simulation.py. Осталось: schemas, services(pricing, reports, jobs, importer, auth), routers, main.py, cli, тесты.
- Готово: scripts/generate_synthetic_bookings.py, backend/app/seed_demo.py, scripts/e2e_local.py
- Осталось: docker-compose + nginx + .env.example (этап 7), README + docs (этап 8), дождаться и проверить frontend (этап 6), финальный прогон всех тестов.
\n## ПРОЕКТ ЗАВЕРШЁН (все этапы закрыты). Не проверено: сборка Docker, PostgreSQL, UI в браузере с живым backend.

## 2026-11-07
- Редизайн фронта, start-demo.ps1, scripts/load_demo_data.py, черновик пояснительной записки (КУРСАЧ/Пояснительная_записка_ЧЕРНОВИК.docx).
- Осталось: Docker/PostgreSQL, ручной прогон UI-сценариев 4–6 и 9, заглушки в записке, решение по саморегистрации, пересборка zip.
