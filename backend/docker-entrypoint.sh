#!/bin/sh
# Применяет миграции БД, создаёт первого преподавателя (если заданы BOOTSTRAP_*) и запускает сервер.
set -e
alembic upgrade head
python -m app.cli bootstrap
exec "$@"
