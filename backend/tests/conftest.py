from datetime import datetime, timezone
"""Test setup: a separate PostgreSQL database that is recreated for every test run."""
import os

# Settings must be in place before the app is imported.
os.environ.setdefault("JWT_SECRET", "test-secret-not-for-production")
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://postgres:postgres@localhost:5432/skillbridge_test"
)

# backend/.env holds this computer's own settings (admin address, Gmail account). The tests must not use them:
# environment variables win over the file, so set each one to its default. This also keeps tests from sending real email.
os.environ.update({
    "ADMIN_HOST": "", "APP_URL": "http://localhost:5173", "PUBLIC_URL": "", "JWT_EXPIRE_MINUTES": "60",
    "SMTP_HOST": "", "SMTP_PORT": "587", "SMTP_STARTTLS": "true", "SMTP_USER": "", "SMTP_PASSWORD": "",
    "SMTP_FROM": "SkillBridge <no-reply@skillbridge.local>", "DEV_MAILBOX": "true", "MAIL_VIEWER_URL": "",
})

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Skill, User  # noqa: E402
from app.enums import Role  # noqa: E402
from app.security import hash_password  # noqa: E402


ADMIN_HASH = hash_password("Admin12345!")  # hashed once: bcrypt is slow on purpose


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
        db.add(User(email="admin@test.com", full_name="Admin", role=Role.admin, password_hash=ADMIN_HASH,
                    email_verified_at=datetime.now(timezone.utc)))
        db.commit()
    yield


@pytest.fixture
def client():
    return TestClient(app)


def register(client, role, email, name="Test User", password="Passw0rd!", company=None, verify=True):
    """Registers an account. By default it is also marked as verified, as if the emailed link had
    been opened (FR-05); test_email_flows.py covers the real link."""
    body = {
        "role": role, "full_name": name, "email": email,
        "password": password, "confirm_password": password,
    }
    if company:
        body["company_name"] = company
    r = client.post("/api/auth/register", json=body)
    if verify and r.status_code == 201:
        from sqlalchemy import func, update

        from app.db import SessionLocal
        from app.models import User

        with SessionLocal() as db:
            db.execute(update(User).where(User.email == email.lower()).values(email_verified_at=func.now()))
            db.commit()
    return r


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
