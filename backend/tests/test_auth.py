from datetime import timedelta

import jwt
from sqlalchemy import select

from app.core.config import get_settings
from app.core.security import hash_password, password_is_strong, utcnow, verify_password
from app.models import AuditLog, User
from tests.conftest import PASSWORD

API = "/api/v1"


def login(client, who="student", password=PASSWORD):
    return client.post(f"{API}/auth/login", json={"login": who, "password": password})


def test_password_hashing_and_policy():
    h = hash_password("Secret123")
    assert h != "Secret123" and verify_password("Secret123", h) and not verify_password("wrong", h)
    assert password_is_strong("abcdefg1") and not password_is_strong("short1") and not password_is_strong("onlyletters")


def test_login_returns_role_and_sets_httponly_cookie(client):
    r = login(client, "analyst")
    assert r.status_code == 200
    body = r.json()
    assert body["user"]["role_code"] == "analyst" and body["access_token"]
    assert "httponly" in r.headers["set-cookie"].lower()


def test_wrong_password_and_unknown_user_are_indistinguishable(client):
    a = login(client, "student", "bad-password1")
    b = login(client, "nobody", "bad-password1")
    assert a.status_code == b.status_code == 401
    assert a.json()["code"] == b.json()["code"] == "INVALID_CREDENTIALS"


def test_account_locks_after_failed_attempts(client, db):
    for _ in range(get_settings().max_failed_attempts):
        assert login(client, "student", "bad-password1").status_code == 401
    r = login(client, "student")  # даже верный пароль не пускает
    assert r.status_code == 423 and r.json()["code"] == "ACCOUNT_LOCKED"
    user = db.scalar(select(User).where(User.login == "student"))
    db.refresh(user)
    user.locked_until = utcnow() - timedelta(seconds=1)
    db.commit()
    assert login(client).status_code == 200
    assert db.scalar(select(AuditLog).where(AuditLog.action == "auth.locked")) is not None


def test_unblock_clears_temporary_login_lock(client, auth, db):
    """Разблокировка преподавателем снимает и блокировку по неудачным попыткам входа."""
    for _ in range(get_settings().max_failed_attempts):
        assert login(client, "student", "bad-password1").status_code == 401
    assert login(client, "student").status_code == 423  # верный пароль тоже не пускает

    student = db.scalar(select(User).where(User.login == "student"))
    db.refresh(student)
    assert student.locked_until is not None

    r = client.post(f"{API}/users/{student.id}/unblock", headers=auth("teacher"))
    assert r.status_code == 200 and r.json()["status"] == "active"

    db.refresh(student)
    assert student.failed_attempts == 0 and student.locked_until is None
    assert login(client, "student").status_code == 200


def test_blocked_user_cannot_login(client, db):
    user = db.scalar(select(User).where(User.login == "student"))
    user.status = "blocked"
    db.commit()
    r = login(client)
    assert r.status_code == 403 and r.json()["code"] == "ACCOUNT_BLOCKED"


def test_protected_endpoint_requires_token(client):
    r = client.get(f"{API}/me")
    assert r.status_code == 401 and r.json()["code"] == "UNAUTHORIZED"
    assert r.json()["correlation_id"]


def test_expired_and_forged_tokens_rejected(client):
    s = get_settings()
    expired = jwt.encode({"sub": "1", "role": "teacher", "type": "access", "exp": utcnow() - timedelta(hours=1)},
                         s.jwt_secret, algorithm=s.jwt_algorithm)
    r = client.get(f"{API}/me", headers={"Authorization": f"Bearer {expired}"})
    assert r.status_code == 401 and r.json()["code"] == "TOKEN_EXPIRED"
    forged = jwt.encode({"sub": "1", "role": "teacher", "type": "access"}, "other-secret", algorithm="HS256")
    assert client.get(f"{API}/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


def test_role_comes_from_database_not_token(client, auth):
    """Студент с токеном, в котором заявлена роль teacher, всё равно не получает доступ."""
    s = get_settings()
    user_id = client.get(f"{API}/me", headers=auth("student")).json()["id"]
    token = jwt.encode({"sub": str(user_id), "role": "teacher", "type": "access",
                        "exp": utcnow() + timedelta(minutes=5)}, s.jwt_secret, algorithm=s.jwt_algorithm)
    r = client.get(f"{API}/users", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 403


def test_refresh_rotates_and_reuse_revokes_all(client):
    login(client)
    old_cookie = client.cookies.get("refresh_token")
    r = client.post(f"{API}/auth/refresh")
    assert r.status_code == 200 and client.cookies.get("refresh_token") != old_cookie
    # повторное предъявление уже использованного токена — отказ и отзыв всех сессий
    client.cookies.set("refresh_token", old_cookie, path="/api/v1/auth")
    assert client.post(f"{API}/auth/refresh").status_code == 401
    assert client.post(f"{API}/auth/refresh").status_code == 401


def test_logout_revokes_refresh_token(client):
    login(client)
    assert client.post(f"{API}/auth/logout").status_code == 204
    assert client.post(f"{API}/auth/refresh").status_code == 401


def test_change_password(client, auth):
    h = auth("student")
    bad = client.post(f"{API}/me/password", headers=h, json={"old_password": "nope12345", "new_password": "NewPass123"})
    assert bad.status_code == 400
    weak = client.post(f"{API}/me/password", headers=h, json={"old_password": PASSWORD, "new_password": "weak"})
    assert weak.status_code == 422 and weak.json()["code"] == "VALIDATION_ERROR"
    ok = client.post(f"{API}/me/password", headers=h, json={"old_password": PASSWORD, "new_password": "NewPass123"})
    assert ok.status_code == 204
    assert login(client, "student", "NewPass123").status_code == 200
    assert login(client, "student", PASSWORD).status_code == 401


def test_profile_update(client, auth):
    r = client.put(f"{API}/me", headers=auth("student"), json={"full_name": "Иван Петров", "email": "ivan@example.com"})
    assert r.status_code == 200 and r.json()["full_name"] == "Иван Петров"
    bad = client.put(f"{API}/me", headers=auth("student"), json={"email": "not-an-email"})
    assert bad.status_code == 422
