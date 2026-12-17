"""UC-04 Verify Email Address (FR-05) and UC-05 Reset Password (FR-06), through the development mailbox."""
import re
from datetime import datetime, timedelta, timezone

from sqlalchemy import update

from app.config import get_settings
from app.db import SessionLocal
from app.models import EmailToken
from conftest import login, register


def last_link(client, email, kind):
    mails = client.get("/api/dev/mailbox", params={"to": email}).json()
    for m in mails:
        found = re.search(rf"/{kind}\?token=([\w-]+)", m["body"])
        if found:
            return found.group(1)
    raise AssertionError(f"no {kind} link for {email}")


def try_login(client, email, password="Passw0rd!"):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def test_new_account_must_verify(client):
    assert register(client, "student", "new@test.com", verify=False).status_code == 201
    r = try_login(client, "new@test.com")
    assert r.status_code == 403 and r.json()["detail"].startswith("Verify your email address")
    assert try_login(client, "new@test.com", "wrong-pass").status_code == 401   # nothing revealed without the password

    mail = client.get("/api/dev/mailbox", params={"to": "new@test.com"}).json()[0]
    assert mail["subject"] == "Confirm your SkillBridge email address"
    assert "http://localhost:5173/verify-email?token=" in mail["body"]

    token = last_link(client, "new@test.com", "verify-email")
    r = client.post("/api/auth/verify-email", json={"token": token})
    assert r.status_code == 200 and "verified" in r.json()["message"]
    assert try_login(client, "new@test.com").status_code == 200
    r = client.post("/api/auth/verify-email", json={"token": token})                   # flow 3b
    assert r.status_code == 200 and "already verified" in r.json()["message"]


def test_invalid_expired_and_resent_links(client):
    register(client, "employer", "co@test.com", company="Co", verify=False)
    assert client.post("/api/auth/verify-email", json={"token": "not-a-real-token"}).status_code == 400
    first = last_link(client, "co@test.com", "verify-email")
    with SessionLocal() as db:
        db.execute(update(EmailToken).values(expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
                                             created_at=datetime.now(timezone.utc) - timedelta(hours=25)))
        db.commit()
    r = client.post("/api/auth/verify-email", json={"token": first})
    assert r.status_code == 400 and "expired" in r.json()["detail"]                    # flow 3a

    neutral = "If the address is registered, a link has been sent."
    assert client.post("/api/auth/resend-verification", json={"email": "co@test.com"}).json()["message"] == neutral
    assert client.post("/api/auth/resend-verification", json={"email": "nobody@test.com"}).json()["message"] == neutral
    second = last_link(client, "co@test.com", "verify-email")
    assert second != first
    client.post("/api/auth/resend-verification", json={"email": "co@test.com"})          # within a minute: no new mail
    assert last_link(client, "co@test.com", "verify-email") == second
    assert client.post("/api/auth/verify-email", json={"token": second}).status_code == 200


def test_reset_password(client, student):
    neutral = "If the address is registered, a link has been sent."
    r = client.post("/api/auth/forgot-password", json={"email": "STU@test.com "})
    assert r.status_code == 202 and r.json()["message"] == neutral
    unknown = client.post("/api/auth/forgot-password", json={"email": "ghost@test.com"})
    assert unknown.status_code == 202 and unknown.json()["message"] == neutral          # flow 1a
    assert client.get("/api/dev/mailbox", params={"to": "ghost@test.com"}).json() == []

    token = last_link(client, "stu@test.com", "reset-password")
    bad = client.post("/api/auth/reset-password", json={"token": token, "password": "short", "confirm_password": "short"})
    assert bad.status_code == 400                                                          # flow 5a
    mismatch = client.post("/api/auth/reset-password", json={"token": token, "password": "NewPassw0rd!", "confirm_password": "Other123!"})
    assert mismatch.status_code == 400

    r = client.post("/api/auth/reset-password", json={"token": token, "password": "NewPassw0rd!", "confirm_password": "NewPassw0rd!"})
    assert r.status_code == 200
    assert client.get("/api/students/me", headers=student).status_code == 401              # the old session stops working
    assert try_login(client, "stu@test.com").status_code == 401                            # old password refused
    assert try_login(client, "stu@test.com", "NewPassw0rd!").status_code == 200
    again = client.post("/api/auth/reset-password", json={"token": token, "password": "Another12!", "confirm_password": "Another12!"})
    assert again.status_code == 400 and "already used" in again.json()["detail"]            # flow 4a


def test_new_reset_link_replaces_the_old_one(client, student):
    client.post("/api/auth/forgot-password", json={"email": "stu@test.com"})
    old = last_link(client, "stu@test.com", "reset-password")
    with SessionLocal() as db:  # pretend a minute has passed
        db.execute(update(EmailToken).values(created_at=datetime.now(timezone.utc) - timedelta(minutes=2)))
        db.commit()
    client.post("/api/auth/forgot-password", json={"email": "stu@test.com"})
    new = last_link(client, "stu@test.com", "reset-password")
    body = {"password": "NewPassw0rd!", "confirm_password": "NewPassw0rd!"}
    assert client.post("/api/auth/reset-password", json={"token": old, **body}).status_code == 400
    assert client.post("/api/auth/reset-password", json={"token": new, **body}).status_code == 200


def test_mailbox_is_off_with_smtp(client, monkeypatch):
    assert client.get("/api/auth/options").json() == {"dev_mailbox": True, "mail_viewer_url": None}
    monkeypatch.setattr(get_settings(), "smtp_host", "localhost")
    monkeypatch.setattr(get_settings(), "mail_viewer_url", "http://localhost:8025")
    assert client.get("/api/dev/mailbox").status_code == 404
    assert client.get("/api/auth/options").json() == {"dev_mailbox": False, "mail_viewer_url": "http://localhost:8025"}
    monkeypatch.setattr(get_settings(), "smtp_host", "")
    monkeypatch.setattr(get_settings(), "dev_mailbox", False)
    assert client.get("/api/dev/mailbox").status_code == 404


def test_suspended_user_cannot_reset(client, student, admin):
    uid = client.get("/api/auth/me", headers=student).json()["id"]
    client.post(f"/api/admin/users/{uid}/suspend", headers=admin)
    client.post("/api/auth/forgot-password", json={"email": "stu@test.com"})
    mails = client.get("/api/dev/mailbox", params={"to": "stu@test.com"}).json()
    assert not any("reset" in m["subject"].lower() for m in mails)
    client.post(f"/api/admin/users/{uid}/reactivate", headers=admin)
    assert login(client, "stu@test.com")


class FakeSMTP:
    """Stands in for a local mail catcher such as Mailpit (plain SMTP on port 1025, no login)."""
    sent: list = []
    calls: list = []

    def __init__(self, host, port, timeout):
        FakeSMTP.calls.append(("connect", host, port))

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self):
        FakeSMTP.calls.append(("starttls",))

    def login(self, user, password):
        FakeSMTP.calls.append(("login", user))

    def send_message(self, msg):
        FakeSMTP.sent.append(msg)


class NowThread:
    """Runs the delivery at once, so the test does not have to wait for a background thread."""
    def __init__(self, target, args, daemon):
        self.target, self.args = target, args

    def start(self):
        self.target(*self.args)


def test_emails_are_delivered_to_a_local_smtp_server(client, monkeypatch):
    import app.services.email as email_service
    from app.models import SentEmail

    FakeSMTP.sent, FakeSMTP.calls = [], []
    for key, value in {"smtp_host": "localhost", "smtp_port": 1025, "smtp_starttls": False, "smtp_user": ""}.items():
        monkeypatch.setattr(get_settings(), key, value)
    monkeypatch.setattr(email_service.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(email_service.threading, "Thread", NowThread)

    register(client, "student", "mail@test.com", "Mail Test", verify=False)
    assert FakeSMTP.calls == [("connect", "localhost", 1025)]            # no STARTTLS, no login for Mailpit
    msg = FakeSMTP.sent[0]
    assert msg["To"] == "mail@test.com" and msg["Subject"] == "Confirm your SkillBridge email address"
    assert "/verify-email?token=" in msg.get_content()
    with SessionLocal() as db:
        assert db.query(SentEmail).one().delivered is True
