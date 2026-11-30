"""Test setup: a separate PostgreSQL database that is recreated for every test run."""
import os

# Settings must be in place before the app is imported.
os.environ.setdefault("JWT_SECRET", "test-secret-not-for-production")
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://postgres:postgres@localhost:5432/skillbridge_test"
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Skill, User  # noqa: E402
from app.enums import Role  # noqa: E402
from app.security import hash_password  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _schema():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield
    engine.dispose()


@pytest.fixture(autouse=True)
def _clean_tables():
    """Empty every table before each test and add a small skill list."""
    with engine.begin() as conn:
        names = ", ".join(t.name for t in reversed(Base.metadata.sorted_tables))
        conn.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))
    with SessionLocal() as db:
        db.add_all([Skill(name=n) for n in ["Python", "SQL", "React", "Git", "Docker"]])
        db.add(User(email="admin@test.com", full_name="Admin", role=Role.admin, password_hash=hash_password("Admin12345!")))
        db.commit()
    yield


@pytest.fixture
def client():
    return TestClient(app)


def register(client, role, email, name="Test User", password="Passw0rd!", company=None):
    body = {
        "role": role, "full_name": name, "email": email,
        "password": password, "confirm_password": password,
    }
    if company:
        body["company_name"] = company
    return client.post("/api/auth/register", json=body)


def login(client, email, password="Passw0rd!"):
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def student(client):
    register(client, "student", "stu@test.com", "Stu Dent")
    return login(client, "stu@test.com")


@pytest.fixture
def employer(client):
    register(client, "employer", "emp@test.com", "Emp Loyer", company="Acme")
    return login(client, "emp@test.com")


@pytest.fixture
def admin(client):
    return login(client, "admin@test.com", "Admin12345!")


def skill_id(client, headers, name):
    r = client.get("/api/skills", params={"q": name}, headers=headers)
    return next(s["id"] for s in r.json() if s["name"] == name)
