"""Workplace reviews (FR-30, UC-29): who may review, and when."""
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import update

from app.db import SessionLocal
from app.models import Application
from app.services.reviews import duration_days
from conftest import login, register
from test_api_flow import approved_listing

GOOD = {"rating": 4, "would_recommend": True, "comment": "Friendly team and real tasks from the first week."}


def accept(client, employer, student, admin, **listing):
    """Student applies to a new approved listing and the employer accepts. Returns the application id."""
    oid = approved_listing(client, employer, admin, **listing)
    app_id = client.post("/api/applications", json={"opportunity_id": oid}, headers=student).json()["id"]
    r = client.patch(f"/api/applications/{app_id}/status", json={"status": "accepted"}, headers=employer)
    assert r.status_code == 200
    return app_id


def accepted_days_ago(app_id, days):
    with SessionLocal() as db:
        db.execute(
            update(Application)
            .where(Application.id == app_id)
            .values(accepted_at=datetime.now(timezone.utc) - timedelta(days=days))
        )
        db.commit()


def review(client, student, app_id, **over):
    return client.post("/api/reviews", json={**GOOD, "application_id": app_id, **over}, headers=student)


def my_app(client, student, app_id):
    return next(a for a in client.get("/api/applications/me", headers=student).json() if a["id"] == app_id)


def test_duration_parsing():
    assert duration_days("3 months") == 90 and duration_days("2 weeks") == 14 and duration_days("1 year") == 365
    assert duration_days("something else") == 30


def test_internship_review_opens_30_days_after_acceptance(client, employer, student, admin):
    app_id = accept(client, employer, student, admin)
    a = my_app(client, student, app_id)
    assert a["review_state"] == "waiting"
    assert a["review_opens_on"] == (date.today() + timedelta(days=30)).isoformat()
    r = review(client, student, app_id)
    assert r.status_code == 409 and "from" in r.json()["detail"]

    accepted_days_ago(app_id, 30)
    assert my_app(client, student, app_id)["review_state"] == "open"
    r = review(client, student, app_id)
    assert r.status_code == 201 and r.json()["reviewer"] == "Verified intern"
    a = my_app(client, student, app_id)
    assert a["review_state"] == "done" and a["my_rating"] == 4


def test_project_review_opens_when_the_project_is_done(client, employer, student, admin):
    app_id = accept(client, employer, student, admin, type="project", duration="6 weeks")
    accepted_days_ago(app_id, 41)  # 6 weeks = 42 days: one day early
    assert review(client, student, app_id).status_code == 409
    accepted_days_ago(app_id, 42)
    r = review(client, student, app_id)
    assert r.status_code == 201 and r.json()["reviewer"] == "Verified project member"


def test_only_accepted_placements_once_and_only_your_own(client, employer, student, admin):
    oid = approved_listing(client, employer, admin, title="Not accepted")
    pending = client.post("/api/applications", json={"opportunity_id": oid}, headers=student).json()["id"]
    assert review(client, student, pending).status_code == 409          # still Pending
    assert my_app(client, student, pending)["review_state"] == "not_applicable"

    app_id = accept(client, employer, student, admin)
    accepted_days_ago(app_id, 60)
    register(client, "student", "other@test.com", "Other Student")
    assert review(client, login(client, "other@test.com"), app_id).status_code == 403
    assert review(client, employer, app_id).status_code == 403          # employers cannot review
    assert review(client, student, 99999).status_code == 404
    assert review(client, student, app_id).status_code == 201
    assert review(client, student, app_id).status_code == 409           # only once


def test_review_input_is_validated(client, employer, student, admin):
    app_id = accept(client, employer, student, admin)
    accepted_days_ago(app_id, 60)
    for bad in ({"rating": 0}, {"rating": 6}, {"comment": "too short"}, {"comment": " " * 30}):
        r = review(client, student, app_id, **bad)
        assert r.status_code == 400, bad


def test_status_change_away_from_accepted_closes_the_window(client, employer, student, admin):
    app_id = accept(client, employer, student, admin)
    accepted_days_ago(app_id, 60)
    client.patch(f"/api/applications/{app_id}/status", json={"status": "rejected"}, headers=employer)
    assert my_app(client, student, app_id)["review_state"] == "not_applicable"


def test_company_rating_is_shown_to_students(client, employer, student, admin):
    first = accept(client, employer, student, admin, title="One")
    second = accept(client, employer, student, admin, title="Two")
    accepted_days_ago(first, 60)
    accepted_days_ago(second, 60)
    review(client, student, first, rating=5)
    review(client, student, second, rating=2, would_recommend=False)

    emp_id = client.get("/api/auth/me", headers=employer).json()["id"]
    summary = client.get(f"/api/reviews/company/{emp_id}", headers=student).json()
    assert summary["average"] == 3.5 and summary["count"] == 2 and summary["recommend_percent"] == 50
    assert [r["opportunity_title"] for r in summary["reviews"]] == ["Two", "One"]       # newest first
    assert "full_name" not in str(summary) and "Stu Dent" not in str(summary)          # anonymous

    listing = approved_listing(client, employer, admin, title="Three")
    d = client.get(f"/api/opportunities/{listing}", headers=student).json()
    assert d["employer_id"] == emp_id and d["company_rating"] == 3.5 and d["company_review_count"] == 2
    assert client.get("/api/reviews/company/99999", headers=student).status_code == 404
    mine = client.get("/api/reviews/my-company", headers=employer).json()
    assert mine["count"] == 2 and mine["company_name"] == "Acme"
    assert client.get("/api/reviews/my-company", headers=student).status_code == 403
