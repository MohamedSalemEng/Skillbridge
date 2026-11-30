"""Separate administrator entry point (ADMIN_HOST): who may sign in where."""
import pytest

from app.config import get_settings
from conftest import register

ADMIN = {"Host": "admin.localhost:5173"}
MAIN = {"Host": "localhost:5173"}


@pytest.fixture(autouse=True)
def admin_host(monkeypatch):
    monkeypatch.setattr(get_settings(), "admin_host", "admin.localhost")


def try_login(client, email, password, headers):
    return client.post("/api/auth/login", json={"email": email, "password": password}, headers=headers)


def test_admin_can_sign_in_only_on_admin_host(client):
    assert try_login(client, "admin@test.com", "Admin12345!", ADMIN).status_code == 200
    r = try_login(client, "admin@test.com", "Admin12345!", MAIN)
    assert r.status_code == 401 and r.json()["detail"] == "Invalid email or password"


def test_students_and_employers_are_refused_on_admin_host(client):
    register(client, "student", "stu@test.com", "Stu Dent")
    r = try_login(client, "stu@test.com", "Passw0rd!", ADMIN)
    assert r.status_code == 401 and r.json()["detail"] == "Invalid email or password"
    assert try_login(client, "stu@test.com", "Passw0rd!", MAIN).status_code == 200


def test_refusal_looks_like_a_wrong_password(client):
    wrong = try_login(client, "admin@test.com", "nope", ADMIN)
    wrong_host = try_login(client, "admin@test.com", "Admin12345!", MAIN)
    assert wrong.status_code == wrong_host.status_code == 401
    assert wrong.json() == wrong_host.json()


def test_token_is_only_valid_on_its_own_host(client):
    token = try_login(client, "admin@test.com", "Admin12345!", ADMIN).json()["access_token"]
    auth = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/admin/listings", headers={**auth, **ADMIN}).status_code == 200
    assert client.get("/api/admin/listings", headers={**auth, **MAIN}).status_code == 401


def test_registration_is_closed_on_admin_host(client):
    body = {"role": "student", "full_name": "X Y", "email": "x@test.com",
            "password": "Passw0rd!", "confirm_password": "Passw0rd!"}
    assert client.post("/api/auth/register", json=body, headers=ADMIN).status_code == 403
    assert client.post("/api/auth/register", json=body, headers=MAIN).status_code == 201


def test_without_admin_host_nothing_changes(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "admin_host", "")
    assert try_login(client, "admin@test.com", "Admin12345!", MAIN).status_code == 200
