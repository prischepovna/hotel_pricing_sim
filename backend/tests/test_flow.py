"""Сквозной сценарий: преподаватель → ученик → шаги симуляции → отчёты → рейтинг."""
import pytest
from sqlalchemy import func, select

from app.models import Forecast, SimSession, StepResult, User
from tests.conftest import API


def test_my_scenarios_shows_assignment_through_group(client, world):
    r = client.get(f"{API}/me/scenarios", headers=world["s"])
    assert r.status_code == 200
    items = r.json()
    assert len(items) == 1 and items[0]["session_id"] == world["sid"] and items[0]["session_status"] == "active"


def test_session_requires_assignment(client, auth, world):
    """student2 не входит в группу, сценарий ему не назначен."""
    r = client.post(f"{API}/sessions", headers=auth("student2"), json={"scenario_id": world["scenario"]["id"]})
    assert r.status_code == 404


def test_duplicate_session_rejected(client, world):
    r = client.post(f"{API}/sessions", headers=world["s"], json={"scenario_id": world["scenario"]["id"]})
    assert r.status_code == 409 and r.json()["code"] == "SESSION_EXISTS"


def test_hotel_creates_default_constraints(client, world):
    r = client.get(f"{API}/sessions/{world['sid']}/constraints", headers=world["s"]).json()
    by_room = {c["room_type_id"]: c for c in r}
    std = by_room[world["rooms"]["Standard"]]
    assert std["min_los"] == 1 and std["price_floor"] == 50 and std["price_ceiling"] == 300


def test_forecast_uses_active_model_and_events(client, ml, world):
    body = {"room_type_id": world["rooms"]["Standard"], "date_from": "2026-07-01", "date_to": "2026-07-03"}
    r = client.post(f"{API}/sessions/{world['sid']}/forecast", headers=world["s"], json=body)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["model_version"] == "v1" and len(out["points"]) == 3
    p1, p2 = out["points"][0], out["points"][1]  # 2 июля — событие +50 %
    assert p2["expected_demand"] > p1["expected_demand"] * 1.2
    assert ml.calls  # реально обращались к модулю прогнозирования


def test_price_validation(client, world):
    sid, rid = world["sid"], world["rooms"]["Standard"]
    base = {"room_type_id": rid, "date_from": "2026-07-01", "date_to": "2026-07-03"}
    out = client.put(f"{API}/sessions/{sid}/prices", headers=world["s"], json={**base, "price": 10})
    assert out.status_code == 422 and out.json()["code"] == "PRICE_OUT_OF_BOUNDS"
    ok = client.put(f"{API}/sessions/{sid}/prices", headers=world["s"], json={**base, "price": 120})
    assert ok.status_code == 200 and ok.json()["updated_days"] == 3
    prices = client.get(f"{API}/sessions/{sid}/prices", headers=world["s"]).json()
    assert len(prices) == 3 and all(p["price"] == 120 for p in prices)
    neg = client.put(f"{API}/sessions/{sid}/prices", headers=world["s"], json={**base, "price": -5})
    assert neg.status_code == 422
    beyond = client.put(f"{API}/sessions/{sid}/prices", headers=world["s"],
                        json={**base, "date_to": "2026-07-10", "price": 120})
    assert beyond.status_code == 422 and beyond.json()["code"] == "DATE_OUT_OF_PERIOD"


def test_constraints_validation(client, world):
    sid, rid = world["sid"], world["rooms"]["Standard"]
    bad = client.put(f"{API}/sessions/{sid}/constraints", headers=world["s"],
                     json={"room_type_id": rid, "min_los": 2, "price_floor": 200, "price_ceiling": 100})
    assert bad.status_code == 422
    zero = client.put(f"{API}/sessions/{sid}/constraints", headers=world["s"],
                      json={"room_type_id": rid, "min_los": 0, "price_floor": 50, "price_ceiling": 100})
    assert zero.status_code == 422
    # уже назначенная цена выходит за новые границы
    client.put(f"{API}/sessions/{sid}/prices", headers=world["s"],
               json={"room_type_id": rid, "date_from": "2026-07-01", "date_to": "2026-07-01", "price": 250})
    conflict = client.put(f"{API}/sessions/{sid}/constraints", headers=world["s"],
                          json={"room_type_id": rid, "min_los": 1, "price_floor": 50, "price_ceiling": 200})
    assert conflict.status_code == 422 and conflict.json()["code"] == "PRICES_OUT_OF_NEW_BOUNDS"


def test_step_calculates_kpis_and_persists(client, db, world):
    r = client.post(f"{API}/sessions/{world['sid']}/step", headers=world["s"])
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["date"] == "2026-07-01" and out["next_date"] == "2026-07-02" and out["status"] == "active"
    assert len(out["results"]) == 2
    for res in out["results"]:
        assert 0 <= res["bookings"] <= res["capacity"]
        assert res["revpar"] == pytest.approx(res["revenue"] / res["capacity"], abs=0.01)
        assert res["model_id"]
    assert db.scalar(select(func.count(StepResult.id))) == 2
    assert db.scalar(select(func.count(Forecast.id))) == 2


def test_step_is_reproducible_for_same_seed(client, db, world, auth):
    sid = world["sid"]
    first = client.post(f"{API}/sessions/{sid}/step", headers=world["s"]).json()["results"]
    session = db.get(SimSession, sid)
    # возвращаем сеанс на дату шага и повторяем расчёт на тех же входных данных
    db.query(StepResult).delete()
    session.current_date, session.status = session.scenario.period_start, "active"
    db.commit()
    second = client.post(f"{API}/sessions/{sid}/step", headers=world["s"]).json()["results"]
    assert [r["bookings"] for r in first] == [r["bookings"] for r in second]


def test_step_fails_atomically_when_ml_unavailable(client, ml, db, world):
    ml.available = False
    r = client.post(f"{API}/sessions/{world['sid']}/step", headers=world["s"])
    assert r.status_code == 503 and r.json()["code"] == "ML_UNAVAILABLE"
    session = db.get(SimSession, world["sid"])
    db.refresh(session)
    assert str(session.current_date) == "2026-07-01" and float(session.capital) == 50000
    assert db.scalar(select(func.count(StepResult.id))) == 0
    ml.available = True
    assert client.post(f"{API}/sessions/{world['sid']}/step", headers=world["s"]).status_code == 200


def test_step_rejects_price_outside_bounds_after_constraint_change(client, world, db):
    sid = world["sid"]
    from app.models import PriceConstraint

    c = db.scalar(select(PriceConstraint).where(PriceConstraint.session_id == sid))
    c.price_floor = c.price_ceiling = 999
    db.commit()
    r = client.post(f"{API}/sessions/{sid}/step", headers=world["s"])
    assert r.status_code == 422 and r.json()["code"] == "PRICE_OUT_OF_BOUNDS"


def test_min_los_reduces_bookings(client, db, world):
    sid, rid = world["sid"], world["rooms"]["Standard"]
    client.put(f"{API}/sessions/{sid}/constraints", headers=world["s"],
               json={"room_type_id": rid, "min_los": 7, "price_floor": 50, "price_ceiling": 300})
    res = client.post(f"{API}/sessions/{sid}/step", headers=world["s"]).json()["results"]
    std = next(r for r in res if r["room_type_id"] == rid)
    assert std["bookings"] <= 1  # только 3 % гостей остаются на 7 ночей


def test_full_scenario_then_report_leaderboard_and_csv(client, world, auth):
    sid = world["sid"]
    assert client.get(f"{API}/sessions/{sid}/report", headers=world["s"]).status_code == 409
    for _ in range(3):
        r = client.post(f"{API}/sessions/{sid}/step", headers=world["s"])
        assert r.status_code == 200, r.text
    assert r.json()["status"] == "completed"
    again = client.post(f"{API}/sessions/{sid}/step", headers=world["s"])
    assert again.status_code == 409 and again.json()["code"] == "SESSION_NOT_ACTIVE"

    metrics = client.get(f"{API}/sessions/{sid}/metrics", headers=world["s"]).json()
    assert len(metrics["points"]) == 3 and metrics["totals"]["days"] == 3
    t = metrics["totals"]
    assert t["revpar"] == pytest.approx(t["adr"] * t["occupancy"], abs=0.05)
    only_deluxe = client.get(f"{API}/sessions/{sid}/metrics", headers=world["s"],
                             params={"room_type_id": world["rooms"]["Deluxe"]}).json()
    assert only_deluxe["points"][0]["capacity"] == 10

    rep = client.get(f"{API}/sessions/{sid}/report", headers=world["s"])
    assert rep.status_code == 200, rep.text
    body = rep.json()
    assert len(body["by_room_type"]) == 2 and body["market_revpar"] > 0
    assert body["final_capital"] == pytest.approx(body["initial_capital"] + body["totals"]["profit"], abs=0.05)
    csv = client.get(f"{API}/sessions/{sid}/report.csv", headers=world["s"])
    assert csv.status_code == 200 and "TOTAL" in csv.text and csv.headers["content-type"].startswith("text/csv")

    board = client.get(f"{API}/scenarios/{world['scenario']['id']}/leaderboard", headers=world["t"]).json()
    assert len(board) == 1 and board[0]["rank"] == 1 and board[0]["days_played"] == 3
    decisions = client.get(f"{API}/sessions/{sid}/decisions", headers=world["t"]).json()
    assert len(decisions) == 6 and {"price", "bookings", "forecast_demand"} <= set(decisions[0])


def test_leaderboard_includes_directly_assigned_student(client, auth, db, world):
    """Ученик без группы, назначенный напрямую, тоже должен попадать в рейтинг сценария."""
    scenario_id = world["scenario"]["id"]
    student = db.scalar(select(User).where(User.login == "student2"))  # не состоит в группе
    r = client.post(f"{API}/scenarios/{scenario_id}/assign", headers=world["t"], json={"user_id": student.id})
    assert r.status_code == 201, r.text

    s = auth("student2")
    created = client.post(f"{API}/sessions", headers=s, json={"scenario_id": scenario_id})
    assert created.status_code == 201, created.text
    own_sid = created.json()["id"]
    hotel = {"starting_capital": 50000, "rooms": [
        {"room_type_id": world["rooms"]["Standard"], "quantity": 10, "fixed_cost": 10, "variable_cost": 5}]}
    assert client.put(f"{API}/sessions/{own_sid}/hotel", headers=s, json=hotel).status_code == 200
    assert client.post(f"{API}/sessions/{own_sid}/step", headers=s).status_code == 200

    board = client.get(f"{API}/scenarios/{scenario_id}/leaderboard", headers=world["t"]).json()
    row = next((x for x in board if x["student_id"] == student.id), None)
    assert row is not None and row["days_played"] == 1

    # при выборе конкретной группы безгрупповой ученик не показывается
    one_group = client.get(f"{API}/scenarios/{scenario_id}/leaderboard", headers=world["t"],
                           params={"group_id": world["group"]["id"]}).json()
    assert all(x["student_id"] != student.id for x in one_group)
    assert client.get(f"{API}/scenarios/{scenario_id}/leaderboard", headers=world["t"],
                      params={"group_id": 999}).status_code == 404
