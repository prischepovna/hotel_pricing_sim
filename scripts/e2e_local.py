"""Сквозная проверка без Docker: backend + ML-сервис + SQLite с НАСТОЯЩИМ обучением модели.

    python scripts/e2e_local.py

Шаги: миграции → демо-данные → запуск двух сервисов → импорт датасета → обучение (ML-сервис) →
публикация → сценарий и назначение → шаги симуляции с реальным прогнозом → отчёт.
"""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
BACKEND, ML = ROOT / "backend", ROOT / "ml-service"
BACKEND_PORT, ML_PORT = 18000, 18001
API = f"http://127.0.0.1:{BACKEND_PORT}/api/v1"


def wait_http(url: str, timeout: float = 40) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if httpx.get(url, timeout=2).status_code < 500:
                return
        except httpx.HTTPError:
            time.sleep(0.5)
    raise RuntimeError(f"сервис не поднялся: {url}")


def check(cond: bool, message: str) -> None:
    print(("  [OK] " if cond else "  [FAIL] ") + message)
    if not cond:
        raise SystemExit(f"ПРОВАЛ: {message}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    work = Path(tempfile.mkdtemp(prefix="hotel_e2e_"))
    db_url = f"sqlite:///{(work / 'e2e.db').as_posix()}"
    env = {**os.environ, "DATABASE_URL": db_url, "JWT_SECRET": "e2e-secret-key-that-is-long-enough-123",
           "ML_SERVICE_KEY": "e2e-key", "ML_SERVICE_URL": f"http://127.0.0.1:{ML_PORT}",
           "ARTIFACTS_DIR": str(work / "artifacts"), "BCRYPT_ROUNDS": "4", "ENV": "development"}

    def run(cmd, cwd):
        return subprocess.run(cmd, cwd=cwd, env=env, check=True, capture_output=True, text=True)

    print("1. миграции и демо-данные")
    run([sys.executable, "-m", "alembic", "upgrade", "head"], BACKEND)
    run([sys.executable, "-m", "app.seed_demo"], BACKEND)
    csv = work / "bookings.csv"
    run([sys.executable, str(ROOT / "scripts" / "generate_synthetic_bookings.py"), "--out", str(csv), "--years", "2"], ROOT)

    procs = [
        subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(BACKEND_PORT)],
                         cwd=BACKEND, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL),
        subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:create_app", "--factory", "--port", str(ML_PORT)],
                         cwd=ML, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL),
    ]
    try:
        wait_http(f"{API}/health")
        wait_http(f"http://127.0.0.1:{ML_PORT}/health")
        health = httpx.get(f"{API}/health").json()
        check(health["status"] == "ok", f"health: {health}")

        def login(user: str) -> dict:
            r = httpx.post(f"{API}/auth/login", json={"login": user, "password": "Demo12345"})
            r.raise_for_status()
            return {"Authorization": f"Bearer {r.json()['access_token']}"}

        analyst, teacher, student = login("analyst"), login("teacher"), login("student1")

        print("2. аналитик: импорт, обучение, публикация")
        with csv.open("rb") as f:
            r = httpx.post(f"{API}/datasets/import", headers=analyst, data={"name": "synthetic"},
                           files={"file": ("bookings.csv", f, "text/csv")}, timeout=120)
        check(r.status_code == 201, f"датасет импортирован ({r.json().get('row_count')} строк)")
        dataset_id = r.json()["id"]
        r = httpx.post(f"{API}/models/train", headers=analyst,
                       json={"dataset_id": dataset_id, "algorithm": "gradient_boosting"})
        check(r.status_code == 202, "обучение принято ML-сервисом")
        job_id, model_id = r.json()["job"]["id"], r.json()["model"]["id"]
        job = {"status": "queued"}
        for _ in range(120):
            job = httpx.get(f"{API}/jobs/{job_id}", headers=analyst).json()
            if job["status"] in ("completed", "failed"):
                break
            time.sleep(1)
        check(job["status"] == "completed",
              f"задача обучения завершена (статус: {job['status']}, {job.get('error_code')}: {job.get('error_message')})")
        metrics = httpx.get(f"{API}/models/{model_id}/metrics", headers=analyst).json()
        importance = httpx.get(f"{API}/models/{model_id}/importance", headers=analyst).json()
        check(metrics["mae"] > 0 and len(importance) >= 4, f"MAE={metrics['mae']}, RMSE={metrics['rmse']}, признаков: {len(importance)}")
        check(httpx.post(f"{API}/models/{model_id}/publish", headers=analyst).json()["is_active"], "версия опубликована")

        print("3. преподаватель: сценарий и назначение")
        events = httpx.get(f"{API}/market-events", headers=teacher).json()
        scenario = httpx.post(f"{API}/scenarios", headers=teacher, json={
            "name": "E2E", "period_start": "2026-07-01", "period_end": "2026-07-05",
            "competitor_params": {"price_index": 1.0, "sensitivity": 0.5},
            "events": [{"event_id": events[0]["id"], "date_start": "2026-07-03", "date_end": "2026-07-04"}]}).json()
        users = httpx.get(f"{API}/users", headers=teacher, params={"role": "student"}).json()
        sid_user = next(u["id"] for u in users if u["login"] == "student1")
        check(httpx.post(f"{API}/scenarios/{scenario['id']}/assign", headers=teacher,
                         json={"user_id": sid_user}).status_code == 201, "сценарий назначен ученику")

        print("4. ученик: отель, прогноз, шаги симуляции")
        session = httpx.post(f"{API}/sessions", headers=student, json={"scenario_id": scenario["id"]}).json()
        rooms = httpx.get(f"{API}/room-types", headers=student).json()
        std = next(r for r in rooms if r["name"] == "Standard")
        r = httpx.put(f"{API}/sessions/{session['id']}/hotel", headers=student, json={
            "starting_capital": 100000,
            "rooms": [{"room_type_id": std["id"], "quantity": 30, "fixed_cost": 20, "variable_cost": 8}]})
        check(r.status_code == 200, "отель настроен")
        fc = httpx.post(f"{API}/sessions/{session['id']}/forecast", headers=student, json={
            "room_type_id": std["id"], "date_from": "2026-07-01", "date_to": "2026-07-05"})
        check(fc.status_code == 200 and len(fc.json()["points"]) == 5, f"прогноз получен от модели {fc.json().get('model_version')}")
        low = httpx.post(f"{API}/sessions/{session['id']}/forecast", headers=student, json={
            "room_type_id": std["id"], "date_from": "2026-07-01", "date_to": "2026-07-01", "price": 80}).json()
        high = httpx.post(f"{API}/sessions/{session['id']}/forecast", headers=student, json={
            "room_type_id": std["id"], "date_from": "2026-07-01", "date_to": "2026-07-01", "price": 160}).json()
        check(low["points"][0]["expected_demand"] > high["points"][0]["expected_demand"], "спрос убывает с ростом цены (эластичность)")
        for day in range(5):
            r = httpx.post(f"{API}/sessions/{session['id']}/step", headers=student, timeout=30)
            check(r.status_code == 200, f"шаг {day + 1}: загрузка {r.json()['results'][0]['occupancy']:.0%}")
        report = httpx.get(f"{API}/sessions/{session['id']}/report", headers=student).json()
        check(report["totals"]["days"] == 5, f"отчёт: RevPAR={report['totals']['revpar']}, прибыль={report['totals']['profit']}")
        board = httpx.get(f"{API}/scenarios/{scenario['id']}/leaderboard", headers=teacher).json()
        check(isinstance(board, list), "рейтинг доступен преподавателю")
        print("\nСКВОЗНОЙ СЦЕНАРИЙ ПРОЙДЕН")
    finally:
        for p in procs:
            p.terminate()
        for p in procs:
            p.wait(timeout=10)


if __name__ == "__main__":
    main()
