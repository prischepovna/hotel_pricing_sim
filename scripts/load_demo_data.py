"""Наполняет ЗАПУЩЕННОЕ демо (start-demo.ps1) данными: обучает и публикует модель, создаёт сценарий,
назначает его student1 и делает несколько шагов симуляции — чтобы в интерфейсе были графики и таблицы.

    python scripts/load_demo_data.py            # backend на http://localhost:8000
"""
import sys
import tempfile
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
API = "http://localhost:8000/api/v1"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")

    def login(user: str) -> dict:
        r = httpx.post(f"{API}/auth/login", json={"login": user, "password": "Demo12345"})
        r.raise_for_status()
        return {"Authorization": f"Bearer {r.json()['access_token']}"}

    analyst, teacher, student = login("analyst"), login("teacher"), login("student1")

    print("1. датасет и обучение модели (около минуты)")
    import subprocess

    csv = Path(tempfile.mkdtemp()) / "bookings.csv"
    subprocess.run([sys.executable, str(ROOT / "scripts" / "generate_synthetic_bookings.py"), "--out", str(csv), "--years", "2"], check=True)
    with csv.open("rb") as f:
        r = httpx.post(f"{API}/datasets/import", headers=analyst, data={"name": "Демо-данные"},
                       files={"file": ("bookings.csv", f, "text/csv")}, timeout=180)
    r.raise_for_status()
    r = httpx.post(f"{API}/models/train", headers=analyst, json={"dataset_id": r.json()["id"], "algorithm": "gradient_boosting"})
    r.raise_for_status()
    job_id, model_id = r.json()["job"]["id"], r.json()["model"]["id"]
    for _ in range(180):
        job = httpx.get(f"{API}/jobs/{job_id}", headers=analyst).json()
        if job["status"] in ("completed", "failed"):
            break
        time.sleep(1)
    if job["status"] != "completed":
        raise SystemExit(f"обучение не завершилось: {job}")
    httpx.post(f"{API}/models/{model_id}/publish", headers=analyst).raise_for_status()

    print("2. сценарий и назначение")
    events = httpx.get(f"{API}/market-events", headers=teacher).json()
    scenario = httpx.post(f"{API}/scenarios", headers=teacher, json={
        "name": "Летний сезон", "period_start": "2026-07-01", "period_end": "2026-07-28",
        "competitor_params": {"price_index": 1.0, "sensitivity": 0.5},
        "events": [
            {"event_id": events[0]["id"], "date_start": "2026-07-08", "date_end": "2026-07-10"},
            {"event_id": events[1]["id"], "date_start": "2026-07-18", "date_end": "2026-07-21"},
        ]}).json()
    users = httpx.get(f"{API}/users", headers=teacher, params={"role": "student"}).json()
    uid = next(u["id"] for u in users if u["login"] == "student1")
    httpx.post(f"{API}/scenarios/{scenario['id']}/assign", headers=teacher, json={"user_id": uid}).raise_for_status()

    print("3. ученик: отель и шаги симуляции")
    session = httpx.post(f"{API}/sessions", headers=student, json={"scenario_id": scenario["id"]}).json()
    rooms = httpx.get(f"{API}/room-types", headers=student).json()
    httpx.put(f"{API}/sessions/{session['id']}/hotel", headers=student, json={
        "starting_capital": 100000,
        "rooms": [{"room_type_id": r["id"], "quantity": q, "fixed_cost": 20, "variable_cost": 8}
                  for r, q in zip(rooms[:3], (30, 15, 5), strict=False)]}).raise_for_status()
    for _ in range(14):
        httpx.post(f"{API}/sessions/{session['id']}/step", headers=student, timeout=30).raise_for_status()
    print("Готово: войдите как student1 / Demo12345 — сценарий «Летний сезон», 14 дней уже сыграно.")


if __name__ == "__main__":
    main()
