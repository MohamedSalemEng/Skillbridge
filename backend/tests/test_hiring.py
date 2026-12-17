"""Part B: applicant filters, candidate comparison, interview scheduling, performance feedback, notifications."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import update

from app.db import SessionLocal
from app.models import Interview
from conftest import login, register, skill_id
from test_api_flow import approved_listing
from test_reviews import accept, accepted_days_ago

FEEDBACK = {"rating": 4, "technical": 4, "communication": 5, "teamwork": 4, "reliability": 5, "would_rehire": True,
            "strengths": "Picked up the codebase quickly and asked good questions."}


def soon(hours):
    return (datetime.now(timezone.utc) + timedelta(hours=hours)).isoformat()


def add_skill(client, headers, name, level):
    r = client.post("/api/students/me/skills", json={"skill_id": skill_id(client, headers, name), "level": level}, headers=headers)
    assert r.status_code in (200, 201), r.text


def two_applicants(client, employer, student, admin):
    """stu (Python Advanced, SQL Beginner) and second (Python Beginner) apply to one listing."""
    add_skill(client, student, "Python", 3)
    add_skill(client, student, "SQL", 1)
    client.put("/api/students/me", json={"full_name": "Stu Dent", "university": "Cairo University", "graduation_year": 2027}, headers=student)
    register(client, "student", "two@test.com", "Second Student")
    second = login(client, "two@test.com")
    add_skill(client, second, "Python", 1)
    client.put("/api/students/me", json={"full_name": "Second Student", "university": "Ain Shams University", "graduation_year": 2026}, headers=second)
    oid = approved_listing(client, employer, admin, skills=(("Python", 5), ("SQL", 3)))
    for h in (student, second):
        assert client.post("/api/applications", json={"opportunity_id": oid}, headers=h).status_code == 201
    return oid, second


def applicants(client, employer, oid, **params):
    r = client.get(f"/api/opportunities/{oid}/applications", params=params, headers=employer)
    assert r.status_code == 200, r.text
    return [a["full_name"] for a in r.json()]


# ---------- FR-39 filters ----------
def test_filter_applicants(client, employer, student, admin):
    oid, _ = two_applicants(client, employer, student, admin)
    py = skill_id(client, employer, "Python")
    assert applicants(client, employer, oid) == ["Stu Dent", "Second Student"]           # best match first
    assert applicants(client, employer, oid, sort="name") == ["Second Student", "Stu Dent"]
    assert applicants(client, employer, oid, skill=f"{py}:3") == ["Stu Dent"]            # proficiency
    assert applicants(client, employer, oid, skill=str(py)) == ["Stu Dent", "Second Student"]
    assert applicants(client, employer, oid, university="ain shams") == ["Second Student"]
    assert applicants(client, employer, oid, grad_from=2027) == ["Stu Dent"]
    assert applicants(client, employer, oid, grad_to=2026) == ["Second Student"]
    assert applicants(client, employer, oid, min_score=70) == ["Stu Dent"]
    assert applicants(client, employer, oid, min_projects=1) == []
    client.post("/api/portfolio/projects", json={"title": "API", "description": "A REST API."}, headers=student)
    assert applicants(client, employer, oid, min_projects=1) == ["Stu Dent"]
    assert applicants(client, employer, oid, has_experience=True) == []
    assert applicants(client, employer, oid, status="pending") == ["Stu Dent", "Second Student"]
    row = client.get(f"/api/opportunities/{oid}/applications", headers=employer).json()[0]
    assert row["project_count"] == 1 and row["graduation_year"] == 2027
    assert {s["name"]: s["level"] for s in row["skill_levels"]} == {"Python": 3, "SQL": 1}
    assert client.get(f"/api/opportunities/{oid}/applications", params={"skill": "x:9"}, headers=employer).status_code == 400
    assert client.get(f"/api/opportunities/{oid}/applications", params={"min_score": 101}, headers=employer).status_code == 400


# ---------- FR-40 comparison ----------
def test_compare_candidates(client, employer, student, admin):
    oid, _ = two_applicants(client, employer, student, admin)
    ids = [a["application_id"] for a in client.get(f"/api/opportunities/{oid}/applications", headers=employer).json()]
    r = client.get(f"/api/opportunities/{oid}/compare", params={"ids": ids}, headers=employer)
    assert r.status_code == 200, r.text
    c = r.json()
    assert [s["name"] for s in c["required"]] == ["Python", "SQL"]
    py, sql = (s["skill_id"] for s in c["required"])
    first, second = c["candidates"]
    assert first["levels"] == {str(py): 3, str(sql): 1} and second["levels"] == {str(py): 1, str(sql): None}
    assert first["match"]["score"] > second["match"]["score"]
    assert client.get(f"/api/opportunities/{oid}/compare", params={"ids": ids[:1]}, headers=employer).status_code == 400
    assert client.get(f"/api/opportunities/{oid}/compare", params={"ids": [ids[0], 9999]}, headers=employer).status_code == 404
    register(client, "employer", "other@test.com", "Other", company="Other Co")
    other = login(client, "other@test.com")
    assert client.get(f"/api/opportunities/{oid}/compare", params={"ids": ids}, headers=other).status_code == 403


# ---------- FR-41 to FR-43 interviews ----------
def invite(client, employer, app_id, **over):
    body = {"application_id": app_id, "mode": "online", "location": "https://meet.example.com/x",
            "duration_minutes": 45, "slots": [soon(48), soon(72)], **over}
    return client.post("/api/interviews", json=body, headers=employer)


def test_interview_flow(client, employer, student, admin):
    oid = approved_listing(client, employer, admin)
    app_id = client.post("/api/applications", json={"opportunity_id": oid}, headers=student).json()["id"]

    assert invite(client, employer, app_id, slots=[soon(-1)]).status_code == 400          # past slot
    assert invite(client, employer, app_id, slots=[]).status_code == 400
    assert invite(client, employer, app_id, duration_minutes=5).status_code == 400
    r = invite(client, employer, app_id)
    assert r.status_code == 201, r.text
    iv = r.json()
    assert iv["status"] == "proposed" and len(iv["slots"]) == 2 and iv["events"][0]["action"] == "invited"
    assert invite(client, employer, app_id).status_code == 409                            # one open invitation

    note = client.get("/api/notifications", headers=student).json()
    assert note["unread"] == 1 and "invited you" in note["items"][0]["text"]

    slot = iv["slots"][1]
    r = client.post(f"/api/interviews/{iv['id']}/confirm", json={"slot_id": slot["id"]}, headers=student)
    assert r.status_code == 200 and r.json()["status"] == "confirmed" and r.json()["scheduled_at"] == r.json()["slots"][1]["starts_at"]
    assert client.post(f"/api/interviews/{iv['id']}/confirm", json={"slot_id": slot["id"]}, headers=student).status_code == 409

    r = client.post(f"/api/interviews/{iv['id']}/reschedule", json={"message": "I have an exam that day."}, headers=student)
    assert r.json()["status"] == "reschedule_requested" and r.json()["scheduled_at"] is None
    r = client.post(f"/api/interviews/{iv['id']}/slots", json={"slots": [soon(100)], "note": "Next week then"}, headers=employer)
    assert r.json()["status"] == "proposed" and len(r.json()["slots"]) == 1
    new_slot = r.json()["slots"][0]["id"]
    assert client.post(f"/api/interviews/{iv['id']}/confirm", json={"slot_id": slot["id"]}, headers=student).status_code == 404
    client.post(f"/api/interviews/{iv['id']}/confirm", json={"slot_id": new_slot}, headers=student)
    # the time has not come yet, so it cannot be completed
    assert client.post(f"/api/interviews/{iv['id']}/complete", headers=employer).status_code == 409
    with SessionLocal() as db:
        db.execute(update(Interview).values(scheduled_at=datetime.now(timezone.utc) - timedelta(hours=1)))
        db.commit()
    r = client.post(f"/api/interviews/{iv['id']}/complete", headers=employer)
    assert r.status_code == 200 and r.json()["status"] == "completed"
    actions = [e["action"] for e in r.json()["events"]]
    assert actions == ["invited", "confirmed", "reschedule_requested", "new_times", "confirmed", "completed"]

    assert len(client.get("/api/interviews", headers=student).json()) == 1
    assert len(client.get("/api/interviews", headers=employer).json()) == 1
    assert client.get("/api/interviews", headers=admin).status_code == 403
    assert invite(client, employer, app_id).status_code == 201                            # a second round is allowed


def test_interview_permissions_and_cancel(client, employer, student, admin):
    oid = approved_listing(client, employer, admin)
    app_id = client.post("/api/applications", json={"opportunity_id": oid}, headers=student).json()["id"]
    register(client, "employer", "other@test.com", "Other", company="Other Co")
    other = login(client, "other@test.com")
    assert invite(client, other, app_id).status_code == 404
    iv = invite(client, employer, app_id).json()
    register(client, "student", "nosy@test.com", "Nosy")
    nosy = login(client, "nosy@test.com")
    assert client.get(f"/api/interviews/{iv['id']}", headers=nosy).status_code == 404
    assert client.post(f"/api/interviews/{iv['id']}/confirm", json={"slot_id": iv["slots"][0]["id"]}, headers=nosy).status_code == 404
    assert client.post(f"/api/interviews/{iv['id']}/slots", json={"slots": [soon(30)]}, headers=student).status_code == 403

    r = client.post(f"/api/interviews/{iv['id']}/cancel", json={"reason": "Found another internship"}, headers=student)
    assert r.json()["status"] == "cancelled"
    assert client.post(f"/api/interviews/{iv['id']}/cancel", json={}, headers=employer).status_code == 409
    assert any("cancelled" in n["text"] for n in client.get("/api/notifications", headers=employer).json()["items"])

    # rejecting the application closes an open invitation, and no new one can be sent
    iv2 = invite(client, employer, app_id).json()
    client.patch(f"/api/applications/{app_id}/status", json={"status": "rejected"}, headers=employer)
    assert client.get(f"/api/interviews/{iv2['id']}", headers=student).json()["status"] == "cancelled"
    assert invite(client, employer, app_id).status_code == 409


# ---------- FR-44, FR-45 performance feedback ----------
def test_feedback_window_and_visibility(client, employer, student, admin):
    app_id = accept(client, employer, student, admin, duration="2 months")
    rows = client.get("/api/feedback/placements", headers=employer).json()
    assert rows[0]["state"] == "waiting"
    r = client.post("/api/feedback", json={**FEEDBACK, "application_id": app_id}, headers=employer)
    assert r.status_code == 409 and "opens" in r.json()["detail"]

    accepted_days_ago(app_id, 60)
    assert client.get("/api/feedback/placements", headers=employer).json()[0]["state"] == "open"
    assert client.post("/api/feedback", json={**FEEDBACK, "application_id": app_id, "strengths": "Too short"}, headers=employer).status_code == 400
    assert client.post("/api/feedback", json={**FEEDBACK, "application_id": app_id, "teamwork": 6}, headers=employer).status_code == 400
    assert client.post("/api/feedback", json={**FEEDBACK, "application_id": app_id}, headers=student).status_code == 403
    r = client.post("/api/feedback", json={**FEEDBACK, "application_id": app_id}, headers=employer)
    assert r.status_code == 201 and r.json()["visible"] is False
    fid = r.json()["id"]
    assert client.post("/api/feedback", json={**FEEDBACK, "application_id": app_id}, headers=employer).status_code == 409
    assert client.get("/api/feedback/placements", headers=employer).json()[0]["state"] == "done"

    mine = client.get("/api/feedback/me", headers=student).json()
    assert len(mine) == 1 and mine[0]["company_name"] == "Acme"

    # hidden: another employer sees nothing about it
    register(client, "employer", "next@test.com", "Next", company="Next Co")
    nxt = login(client, "next@test.com")
    oid2 = approved_listing(client, nxt, admin, title="Next job")
    client.post("/api/applications", json={"opportunity_id": oid2}, headers=student)
    assert client.get(f"/api/opportunities/{oid2}/applications", headers=nxt).json()[0]["feedback"] is None
    assert client.get("/api/portfolio/me", headers=student).json()["feedback"] == []

    # the student shows it: it appears for other employers and on the portfolio
    assert client.patch(f"/api/feedback/{fid}/visibility", json={"visible": True}, headers=student).json()["visible"] is True
    fb = client.get(f"/api/opportunities/{oid2}/applications", headers=nxt).json()[0]["feedback"]
    assert fb == {"average": 4.0, "count": 1, "would_rehire": 1}
    assert client.get("/api/portfolio/me", headers=student).json()["feedback"][0]["company_name"] == "Acme"

    register(client, "student", "nosy@test.com", "Nosy")
    nosy = login(client, "nosy@test.com")
    assert client.patch(f"/api/feedback/{fid}/visibility", json={"visible": False}, headers=nosy).status_code == 404


def test_feedback_only_for_accepted(client, employer, student, admin):
    oid = approved_listing(client, employer, admin)
    app_id = client.post("/api/applications", json={"opportunity_id": oid}, headers=student).json()["id"]
    r = client.post("/api/feedback", json={**FEEDBACK, "application_id": app_id}, headers=employer)
    assert r.status_code == 409


# ---------- FR-46 notifications ----------
def test_notifications_read(client, employer, student, admin):
    oid = approved_listing(client, employer, admin)
    app_id = client.post("/api/applications", json={"opportunity_id": oid}, headers=student).json()["id"]
    client.patch(f"/api/applications/{app_id}/status", json={"status": "shortlisted"}, headers=employer)
    client.patch(f"/api/applications/{app_id}/status", json={"status": "shortlisted"}, headers=employer)  # no change, no notice
    n = client.get("/api/notifications", headers=student).json()
    assert n["unread"] == 1 and "Shortlisted" in n["items"][0]["text"] and n["items"][0]["link"] == "/student/applications"
    nid = n["items"][0]["id"]
    assert client.post(f"/api/notifications/{nid}/read", headers=employer).status_code == 404
    assert client.post(f"/api/notifications/{nid}/read", headers=student).status_code == 204
    assert client.get("/api/notifications", headers=student).json()["unread"] == 0
    client.patch(f"/api/applications/{app_id}/status", json={"status": "accepted"}, headers=employer)
    client.post("/api/notifications/read", headers=student)
    assert client.get("/api/notifications", headers=student).json()["unread"] == 0
    assert client.get("/api/notifications").status_code == 401


def test_public_portfolio_shows_only_visible_feedback(client, employer, student, admin):
    app_id = accept(client, employer, student, admin, duration="1 month")
    accepted_days_ago(app_id, 31)
    fid = client.post("/api/feedback", json={**FEEDBACK, "application_id": app_id}, headers=employer).json()["id"]
    slug = client.put("/api/portfolio/visibility", json={"public": True}, headers=student).json()["portfolio_slug"]
    assert client.get(f"/api/portfolio/public/{slug}").json()["feedback"] == []
    client.patch(f"/api/feedback/{fid}/visibility", json={"visible": True}, headers=student)
    pub = client.get(f"/api/portfolio/public/{slug}").json()
    assert pub["feedback"][0]["rating"] == 4 and "improvements" not in pub["feedback"][0]
