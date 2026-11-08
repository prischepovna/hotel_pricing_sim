"""Разграничение доступа по ролям и владению объектами."""
import pytest

from tests.conftest import API


@pytest.mark.parametrize(
    ("who", "method", "path", "allowed"),
    [
        ("student", "get", "/users", False),
        ("analyst", "get", "/users", False),
        ("teacher", "get", "/users", True),
        ("student", "get", "/datasets", False),
        ("teacher", "get", "/datasets", False),
        ("analyst", "get", "/datasets", True),
        ("student", "get", "/models", False),
        ("analyst", "get", "/models", True),
        ("student", "get", "/jobs", False),
        ("student", "get", "/scenarios", False),
        ("analyst", "get", "/scenarios", False),
        ("teacher", "get", "/scenarios", True),
        ("teacher", "get", "/me/scenarios", False),
        ("student", "get", "/me/scenarios", True),
        ("student", "get", "/audit", False),
        ("teacher", "get", "/audit", True),
        ("student", "post", "/room-types", False),
    ],
)
def test_role_matrix(client, auth, who, method, path, allowed):
    r = getattr(client, method)(f"{API}{path}", headers=auth(who), **({"json": {}} if method == "post" else {}))
    assert (r.status_code != 403) is allowed, r.text


def test_reference_data_readable_by_all_roles(client, auth):
    for who in ("student", "teacher", "analyst"):
        assert client.get(f"{API}/room-types", headers=auth(who)).status_code == 200


def test_student_cannot_touch_foreign_session(client, auth, world):
    s2 = auth("student2")
    sid = world["sid"]
    for method, suffix, body in [
        ("get", "", None), ("get", "/metrics", None), ("get", "/hotel", None), ("get", "/prices", None),
        ("post", "/step", None), ("get", "/report", None), ("get", "/decisions", None),
        ("put", "/prices", {"room_type_id": 1, "date_from": "2026-07-01", "date_to": "2026-07-01", "price": 100}),
    ]:
        kwargs = {"json": body} if body else {}
        r = getattr(client, method)(f"{API}/sessions/{sid}{suffix}", headers=s2, **kwargs)
        assert r.status_code == 404, (method, suffix, r.status_code)


def test_foreign_teacher_cannot_see_session_or_scenario(client, auth, world):
    t2 = auth("teacher2")
    assert client.get(f"{API}/sessions/{world['sid']}", headers=t2).status_code == 404
    assert client.get(f"{API}/scenarios/{world['scenario']['id']}", headers=t2).status_code == 404
    assert client.get(f"{API}/scenarios/{world['scenario']['id']}/leaderboard", headers=t2).status_code == 404
    own = client.get(f"{API}/sessions/{world['sid']}", headers=world["t"])
    assert own.status_code == 200


def test_teacher_cannot_modify_students_session(client, world):
    r = client.post(f"{API}/sessions/{world['sid']}/step", headers=world["t"])
    assert r.status_code == 403


def test_blocking_user_revokes_access(client, auth, db, world):
    s = world["s"]
    me = client.get(f"{API}/me", headers=s).json()
    r = client.post(f"{API}/users/{me['id']}/block", headers=world["t"])
    assert r.status_code == 200 and r.json()["status"] == "blocked"
    assert client.get(f"{API}/me", headers=s).status_code == 401
    assert client.post(f"{API}/auth/login", json={"login": "student", "password": "Passw0rd!"}).status_code == 403
    assert client.post(f"{API}/users/{me['id']}/unblock", headers=world["t"]).json()["status"] == "active"


def test_teacher_cannot_block_self(client, auth):
    me = client.get(f"{API}/me", headers=auth("teacher")).json()
    assert client.post(f"{API}/users/{me['id']}/block", headers=auth("teacher")).status_code == 422


def test_user_management_validation(client, auth):
    t = auth("teacher")
    good = {"login": "newstudent", "password": "Passw0rd1", "full_name": "Новый Ученик", "role_code": "student"}
    assert client.post(f"{API}/users", headers=t, json=good).status_code == 201
    assert client.post(f"{API}/users", headers=t, json=good).json()["code"] == "LOGIN_TAKEN"
    assert client.post(f"{API}/users", headers=t, json={**good, "login": "x y", "password": "weak"}).status_code == 422
    listed = client.get(f"{API}/users", headers=t, params={"role": "student", "q": "newstudent"}).json()
    assert [u["login"] for u in listed] == ["newstudent"]
    assert client.get(f"{API}/users", headers=t, params={"limit": 1000}).status_code == 422


def test_reference_data_cannot_be_deleted_when_used(client, world):
    rid = world["rooms"]["Standard"]
    r = client.delete(f"{API}/room-types/{rid}", headers=world["t"])
    assert r.status_code == 409 and r.json()["code"] == "REFERENCE_IN_USE"


def test_scenario_with_sessions_is_immutable(client, world, scenario_payload):
    sc_id = world["scenario"]["id"]
    assert client.put(f"{API}/scenarios/{sc_id}", headers=world["t"], json=scenario_payload).status_code == 409
    assert client.delete(f"{API}/scenarios/{sc_id}", headers=world["t"]).status_code == 409


def test_scenario_validation(client, auth, scenario_payload):
    t = auth("teacher")
    bad = {**scenario_payload, "period_start": "2026-08-01", "period_end": "2026-07-01"}
    assert client.post(f"{API}/scenarios", headers=t, json=bad).status_code == 422
    early = {"event_id": 1, "date_start": "2026-06-01", "date_end": "2026-06-02"}
    out_of_period = {**scenario_payload, "events": [early]}
    assert client.post(f"{API}/scenarios", headers=t, json=out_of_period).status_code == 422
    missing = {**scenario_payload, "events": [{"event_id": 999, "date_start": "2026-07-01", "date_end": "2026-07-01"}]}
    assert client.post(f"{API}/scenarios", headers=t, json=missing).json()["code"] == "EVENT_NOT_FOUND"


def test_assignment_requires_exactly_one_target(client, auth, scenario_payload):
    t = auth("teacher")
    sc = client.post(f"{API}/scenarios", headers=t, json=scenario_payload).json()
    assert client.post(f"{API}/scenarios/{sc['id']}/assign", headers=t, json={}).status_code == 422
    both = {"user_id": 1, "group_id": 1}
    assert client.post(f"{API}/scenarios/{sc['id']}/assign", headers=t, json=both).status_code == 422


def test_error_format_and_correlation_id(client):
    r = client.get(f"{API}/me", headers={"X-Correlation-Id": "abc-123"})
    body = r.json()
    assert set(body) == {"code", "message", "details", "correlation_id"}
    assert body["correlation_id"] == "abc-123" and r.headers["X-Correlation-Id"] == "abc-123"
    assert client.get(f"{API}/nonexistent").json()["code"] == "NOT_FOUND"


def test_health_reports_dependencies(client, ml):
    assert client.get(f"{API}/health").json() == {"status": "ok", "db": True, "ml": True}
    ml.available = False
    assert client.get(f"{API}/health").json()["status"] == "degraded"
