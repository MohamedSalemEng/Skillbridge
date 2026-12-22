"""End-to-end API tests for the core flows and the rules in FR-01 to FR-29."""
from datetime import date, timedelta

from conftest import login, register, skill_id

FUTURE = (date.today() + timedelta(days=30)).isoformat()


def listing_body(client, headers, skills=(("Python", 5), ("SQL", 3), ("React", 2)), **over):
    body = {
        "title": "Backend Intern", "type": "internship", "description": "Build APIs.",
        "location": "Cairo", "duration": "3 months", "deadline": FUTURE, "positions": 2,
        "skills": [{"skill_id": skill_id(client, headers, n), "weight": w} for n, w in skills],
    }
    body.update(over)
    return body


def approved_listing(client, employer, admin, **over):
    r = client.post("/api/opportunities", json=listing_body(client, employer, **over), headers=employer)
    assert r.status_code == 201, r.text
    oid = r.json()["id"]
    r = client.patch(f"/api/admin/listings/{oid}", json={"action": "approve"}, headers=admin)
    assert r.status_code == 200, r.text
    return oid


# ---------- FR-01 to FR-04 authentication ----------
def test_register_rules(client):
    assert register(client, "student", "a@test.com").status_code == 201
    assert register(client, "student", "A@test.com").status_code == 409          # unique, case-insensitive
    assert register(client, "student", "b@test.com", password="short").status_code == 400
    r = client.post("/api/auth/register", json={"role": "student", "full_name": "X", "email": "c@test.com",
                                                "password": "Passw0rd!", "confirm_password": "Different1!"})
    assert r.status_code == 400 and "do not match" in str(r.json())
    assert register(client, "employer", "d@test.com", company=None).status_code == 400  # company required
    assert register(client, "admin", "e@test.com").status_code == 400                  # cannot self-register as admin
    assert client.post("/api/auth/register", json={"role": "student"}).status_code == 400


def test_password_is_stored_as_a_hash(client):
    from app.db import SessionLocal
    from app.models import User
    register(client, "student", "h@test.com", password="Passw0rd!")
    with SessionLocal() as db:
        user = db.query(User).filter_by(email="h@test.com").one()
    assert user.password_hash != "Passw0rd!" and user.password_hash.startswith("$2")


def test_login_generic_error_and_token(client):
    register(client, "student", "l@test.com")
    wrong_pw = client.post("/api/auth/login", json={"email": "l@test.com", "password": "nope"})
    unknown = client.post("/api/auth/login", json={"email": "ghost@test.com", "password": "nope"})
    assert wrong_pw.status_code == unknown.status_code == 401
    assert wrong_pw.json() == unknown.json()                                          # does not reveal which was wrong
    ok = client.post("/api/auth/login", json={"email": "L@test.com", "password": "Passw0rd!"})
    assert ok.status_code == 200 and ok.json()["role"] == "student" and ok.json()["access_token"]


def test_access_control_401_and_403(client, student, employer, admin):
    assert client.get("/api/students/me").status_code == 401                          # no token
    assert client.get("/api/students/me", headers={"Authorization": "Bearer garbage"}).status_code == 401
    assert client.get("/api/students/me", headers=employer).status_code == 403        # wrong role
    assert client.get("/api/opportunities/mine", headers=student).status_code == 403
    assert client.get("/api/admin/listings", headers=employer).status_code == 403
    assert client.post("/api/opportunities", json={}, headers=student).status_code == 403


# ---------- FR-07 to FR-09 student profile and skills ----------
def test_student_profile_and_skills(client, student):
    r = client.put("/api/students/me", headers=student, json={
        "full_name": "Stu Dent", "university": "Cairo University", "major": "CS", "graduation_year": 2027,
        "career_goals": "Backend", "interests": "APIs"})
    assert r.status_code == 200 and r.json()["completeness"] == 83                    # 5 of 6 items (no skill yet)
    assert client.put("/api/students/me", headers=student, json={"full_name": "X", "graduation_year": 1999}).status_code == 400

    py = skill_id(client, student, "Python")
    assert client.post("/api/students/me/skills", json={"skill_id": py}, headers=student).status_code == 201
    assert client.post("/api/students/me/skills", json={"skill_id": py}, headers=student).status_code == 409
    assert client.post("/api/students/me/skills", json={"skill_id": 9999}, headers=student).status_code == 404
    assert client.get("/api/students/me", headers=student).json()["completeness"] == 100
    r = client.delete(f"/api/students/me/skills/{py}", headers=student)
    assert r.status_code == 200 and r.json() == []
    assert client.delete(f"/api/students/me/skills/{py}", headers=student).status_code == 404


def test_skill_search(client, student):
    names = [s["name"] for s in client.get("/api/skills", params={"q": "py"}, headers=student).json()]
    assert names == ["Python"]


# ---------- FR-12, FR-16 to FR-18 post, approve, remove ----------
def test_post_validation(client, employer):
    py = skill_id(client, employer, "Python")
    good = listing_body(client, employer)
    for bad in (
        {"deadline": (date.today() - timedelta(days=1)).isoformat()},     # not in the future
        {"deadline": date.today().isoformat()},
        {"positions": 0},
        {"type": "job"},
        {"title": ""},
        {"skills": []},                                                    # at least one skill
        {"skills": [{"skill_id": py, "weight": 6}]},                       # weight outside 1 to 5
        {"skills": [{"skill_id": py, "weight": 0}]},
        {"skills": [{"skill_id": py, "weight": 3}, {"skill_id": py, "weight": 2}]},  # duplicate skill
        {"skills": [{"skill_id": 9999, "weight": 3}]},                     # unknown skill
    ):
        r = client.post("/api/opportunities", json={**good, **bad}, headers=employer)
        assert r.status_code == 400, (bad, r.text)
    assert client.post("/api/opportunities", json=good, headers=employer).status_code == 201


def test_new_listing_is_pending_and_hidden_until_approved(client, employer, student, admin):
    oid = client.post("/api/opportunities", json=listing_body(client, employer), headers=employer).json()["id"]
    mine = client.get("/api/opportunities/mine", headers=employer).json()
    assert mine[0]["status"] == "pending_approval" and mine[0]["applicant_count"] == 0
    assert client.get("/api/opportunities", headers=student).json()["total"] == 0
    assert client.get(f"/api/opportunities/{oid}", headers=student).status_code == 404
    assert client.post("/api/applications", json={"opportunity_id": oid}, headers=student).status_code == 404

    pending = client.get("/api/admin/listings", headers=admin).json()
    assert [p["id"] for p in pending] == [oid]
    assert client.get(f"/api/admin/listings/{oid}", headers=admin).json()["skills"][0]["name"] == "Python"

    assert client.patch(f"/api/admin/listings/{oid}", json={"action": "approve"}, headers=admin).status_code == 200
    assert client.patch(f"/api/admin/listings/{oid}", json={"action": "approve"}, headers=admin).status_code == 409
    assert client.get("/api/opportunities", headers=student).json()["total"] == 1


def test_remove_needs_a_reason_and_employer_sees_it(client, employer, admin):
    oid = client.post("/api/opportunities", json=listing_body(client, employer), headers=employer).json()["id"]
    url = f"/api/admin/listings/{oid}"
    assert client.patch(url, json={"action": "remove"}, headers=admin).status_code == 400
    assert client.patch(url, json={"action": "remove", "reason": "  "}, headers=admin).status_code == 400
    assert client.patch(url, json={"action": "remove", "reason": "x" * 501}, headers=admin).status_code == 400
    assert client.patch(url, json={"action": "remove", "reason": "Misleading description"}, headers=admin).status_code == 200
    assert client.patch(url, json={"action": "remove", "reason": "again"}, headers=admin).status_code == 409
    row = client.get("/api/opportunities/mine", headers=employer).json()[0]
    assert row["status"] == "removed" and row["removal_reason"] == "Misleading description"
    assert client.patch("/api/admin/listings/9999", json={"action": "approve"}, headers=admin).status_code == 404


# ---------- FR-20 to FR-22 browse, details, matching ----------
def test_browse_filters_sort_and_match(client, employer, student, admin):
    py, sql = skill_id(client, student, "Python"), skill_id(client, student, "SQL")
    for sid in (py, sql):
        client.post("/api/students/me/skills", json={"skill_id": sid}, headers=student)

    best = approved_listing(client, employer, admin, title="Python SQL role", skills=(("Python", 5), ("SQL", 5)))
    mid = approved_listing(client, employer, admin, title="Web role", location="Remote", type="project",
                           skills=(("React", 5), ("Python", 5)))
    approved_listing(client, employer, admin, title="Frontend role", skills=(("React", 5),))

    page = client.get("/api/opportunities", headers=student).json()
    assert [i["title"] for i in page["items"]] == ["Python SQL role", "Web role", "Frontend role"]  # best match first
    assert [i["match"]["score"] for i in page["items"]] == [100, 50, 0]
    assert page["total"] == 3 and page["page_size"] == 10

    one = client.get("/api/opportunities", params={"q": "python"}, headers=student).json()
    assert {i["title"] for i in one["items"]} == {"Python SQL role", "Web role"}                      # title and skill name
    assert client.get("/api/opportunities", params={"q": "acme"}, headers=student).json()["total"] == 3  # company name
    assert client.get("/api/opportunities", params={"type": "project"}, headers=student).json()["total"] == 1
    assert client.get("/api/opportunities", params={"location": "remote"}, headers=student).json()["total"] == 1
    assert client.get("/api/opportunities", params={"skill_id": sql}, headers=student).json()["total"] == 1
    assert client.get("/api/opportunities", params={"q": "%"}, headers=student).json()["total"] == 0  # wildcard is not special
    assert client.get("/api/opportunities", params={"sort": "newest"}, headers=student).json()["items"][0]["title"] == "Frontend role"
    assert client.get("/api/opportunities", params={"sort": "bogus"}, headers=student).status_code == 400
    assert client.get("/api/opportunities", params={"type": "job"}, headers=student).status_code == 400

    d = client.get(f"/api/opportunities/{mid}", headers=student).json()
    assert d["match"]["score"] == 50 and d["can_apply"] is True
    assert [s["name"] for s in d["match"]["missing"]] == ["React"]
    assert {s["name"]: s["matched"] for s in d["skills"]} == {"Python": True, "React": False}
    assert client.get(f"/api/opportunities/{best}", headers=student).json()["match"]["score"] == 100


def test_pagination(client, employer, student, admin):
    for i in range(12):
        approved_listing(client, employer, admin, title=f"Role {i:02d}")
    p1 = client.get("/api/opportunities", params={"page": 1}, headers=student).json()
    p2 = client.get("/api/opportunities", params={"page": 2}, headers=student).json()
    assert len(p1["items"]) == 10 and len(p2["items"]) == 2 and p1["total_pages"] == 2
    assert client.get("/api/opportunities", params={"page": 0}, headers=student).status_code == 400


# ---------- FR-23 to FR-26 applications ----------
def test_apply_track_and_employer_review(client, employer, student, admin):
    py = skill_id(client, student, "Python")
    client.post("/api/students/me/skills", json={"skill_id": py}, headers=student)
    oid = approved_listing(client, employer, admin)

    r = client.post("/api/applications", json={"opportunity_id": oid}, headers=student)
    assert r.status_code == 201 and r.json()["status"] == "pending"
    app_id = r.json()["id"]
    assert client.post("/api/applications", json={"opportunity_id": oid}, headers=student).status_code == 409  # no duplicates
    assert client.post("/api/applications", json={"opportunity_id": 9999}, headers=student).status_code == 404
    assert client.post("/api/applications", json={"opportunity_id": oid}, headers=employer).status_code == 403
    d = client.get(f"/api/opportunities/{oid}", headers=student).json()
    assert d["has_applied"] is True and d["can_apply"] is False

    mine = client.get("/api/applications/me", headers=student).json()
    assert len(mine) == 1 and mine[0]["status"] == "pending"
    assert client.get("/api/applications/me", params={"status": "accepted"}, headers=student).json() == []
    assert client.get("/api/applications/me", params={"status": "bogus"}, headers=student).status_code == 400

    apps = client.get(f"/api/opportunities/{oid}/applications", headers=employer).json()
    assert apps[0]["full_name"] == "Stu Dent" and apps[0]["match"]["score"] == 50
    assert [m["name"] for m in apps[0]["match"]["missing"]] == ["SQL", "React"]
    assert client.get("/api/opportunities/mine", headers=employer).json()[0]["applicant_count"] == 1

    for status in ("shortlisted", "accepted", "rejected", "pending"):
        r = client.patch(f"/api/applications/{app_id}/status", json={"status": status}, headers=employer)
        assert r.status_code == 200 and r.json()["status"] == status
    assert client.patch(f"/api/applications/{app_id}/status", json={"status": "hired"}, headers=employer).status_code == 400
    assert client.patch("/api/applications/9999/status", json={"status": "accepted"}, headers=employer).status_code == 404
    assert client.patch(f"/api/applications/{app_id}/status", json={"status": "accepted"}, headers=student).status_code == 403
    client.patch(f"/api/applications/{app_id}/status", json={"status": "accepted"}, headers=employer)
    assert client.get("/api/applications/me", headers=student).json()[0]["status"] == "accepted"


def test_employer_cannot_touch_another_employers_listing(client, employer, student, admin):
    oid = approved_listing(client, employer, admin)
    client.post("/api/applications", json={"opportunity_id": oid}, headers=student)
    register(client, "employer", "other@test.com", company="Other Co")
    other = login(client, "other@test.com")
    assert client.get(f"/api/opportunities/{oid}/applications", headers=other).status_code == 403
    assert client.post(f"/api/opportunities/{oid}/close", headers=other).status_code == 403
    assert client.put(f"/api/opportunities/{oid}", json=listing_body(client, other), headers=other).status_code == 403
    app_id = client.get(f"/api/opportunities/{oid}/applications", headers=employer).json()[0]["application_id"]
    assert client.patch(f"/api/applications/{app_id}/status", json={"status": "accepted"}, headers=other).status_code == 403
    assert client.get("/api/opportunities/9999/applications", headers=other).status_code == 404


def test_deadline_passed_blocks_applying(client, employer, student, admin):
    from app.db import SessionLocal
    from app.models import Opportunity
    oid = approved_listing(client, employer, admin)
    with SessionLocal() as db:
        db.get(Opportunity, oid).deadline = date.today() - timedelta(days=1)
        db.commit()
    # Past its deadline a listing is hidden from students: not in Browse, and its page is not found.
    assert client.get("/api/opportunities", headers=student).json()["total"] == 0
    assert client.get(f"/api/opportunities/{oid}", headers=student).status_code == 404
    assert client.post("/api/applications", json={"opportunity_id": oid}, headers=student).status_code == 400


def test_student_who_applied_still_sees_listing_after_deadline(client, employer, student, admin):
    from app.db import SessionLocal
    from app.models import Opportunity
    oid = approved_listing(client, employer, admin)
    assert client.post("/api/applications", json={"opportunity_id": oid}, headers=student).status_code == 201
    with SessionLocal() as db:
        db.get(Opportunity, oid).deadline = date.today() - timedelta(days=1)
        db.commit()
    d = client.get(f"/api/opportunities/{oid}", headers=student).json()
    assert d["has_applied"] is True and d["can_apply"] is False and "deadline" in d["cannot_apply_reason"]
    assert client.get("/api/opportunities", headers=student).json()["total"] == 0


# ---------- FR-13, FR-14 edit and close ----------
def test_edit_only_while_pending_and_close_only_when_approved(client, employer, student, admin):
    oid = client.post("/api/opportunities", json=listing_body(client, employer), headers=employer).json()["id"]
    assert client.post(f"/api/opportunities/{oid}/close", headers=employer).status_code == 409   # not approved yet
    r = client.put(f"/api/opportunities/{oid}", json=listing_body(client, employer, title="Edited", skills=(("Git", 4),)), headers=employer)
    assert r.status_code == 200 and r.json()["title"] == "Edited"
    assert client.put(f"/api/opportunities/{oid}", json=listing_body(client, employer, positions=0), headers=employer).status_code == 400
    full = client.get(f"/api/opportunities/mine/{oid}", headers=employer).json()
    assert full["title"] == "Edited" and [s["name"] for s in full["skills"]] == ["Git"]
    assert client.get(f"/api/opportunities/mine/{oid}", headers=student).status_code == 403
    assert client.get("/api/opportunities/mine/9999", headers=employer).status_code == 404

    client.patch(f"/api/admin/listings/{oid}", json={"action": "approve"}, headers=admin)
    assert client.put(f"/api/opportunities/{oid}", json=listing_body(client, employer), headers=employer).status_code == 409
    client.post("/api/applications", json={"opportunity_id": oid}, headers=student)

    r = client.post(f"/api/opportunities/{oid}/close", headers=employer)
    assert r.status_code == 200 and r.json()["status"] == "closed" and r.json()["applicant_count"] == 1
    assert client.post(f"/api/opportunities/{oid}/close", headers=employer).status_code == 409
    assert client.get("/api/opportunities", headers=student).json()["total"] == 0                # hidden from browse
    d = client.get(f"/api/opportunities/{oid}", headers=student).json()                           # but can still be opened
    assert d["status"] == "closed" and d["can_apply"] is False
    assert len(client.get("/api/applications/me", headers=student).json()) == 1                  # existing application stays
    assert len(client.get(f"/api/opportunities/{oid}/applications", headers=employer).json()) == 1


# ---------- FR-28, FR-11, FR-29 dashboards and company profile ----------
def test_student_dashboard(client, employer, student, admin):
    for name in ("Python", "SQL"):
        client.post("/api/students/me/skills", json={"skill_id": skill_id(client, student, name)}, headers=student)
    a = approved_listing(client, employer, admin, title="A", skills=(("Python", 5), ("SQL", 5)))
    approved_listing(client, employer, admin, title="B", skills=(("Python", 5), ("React", 5)))
    approved_listing(client, employer, admin, title="C", skills=(("React", 5), ("Docker", 5)))
    client.post("/api/applications", json={"opportunity_id": a}, headers=student)

    d = client.get("/api/students/me/dashboard", headers=student).json()
    assert [c["title"] for c in d["recommended"]] == ["B"]          # applied (A) and 0% matches (C) are excluded
    assert d["application_counts"]["pending"] == 1 and d["application_counts"]["accepted"] == 0
    # Most demanded: Python and React are each required by 2 open listings; the student has Python only.
    assert d["in_demand_skills"][:2] == [
        {"name": "Python", "listings": 2, "have": True},
        {"name": "React", "listings": 2, "have": False},
    ]
    assert d["has_skills"] is True and d["completeness"] < 100


def test_new_student_gets_no_recommendations(client, employer, student, admin):
    approved_listing(client, employer, admin)
    d = client.get("/api/students/me/dashboard", headers=student).json()
    assert d["has_skills"] is False and d["recommended"] == []
    assert d["in_demand_skills"][0]["have"] is False      # demand is shown even without skills


def test_recommendations_are_sorted_best_match_first(client, employer, student, admin):
    for name in ("Python", "SQL"):
        client.post("/api/students/me/skills", json={"skill_id": skill_id(client, student, name)}, headers=student)
    approved_listing(client, employer, admin, title="Low", skills=(("Python", 1), ("React", 2)))    # 33%
    approved_listing(client, employer, admin, title="High", skills=(("Python", 5), ("SQL", 5)))    # 100%
    approved_listing(client, employer, admin, title="Mid", skills=(("Python", 2), ("React", 1)))    # 67%
    d = client.get("/api/students/me/dashboard", headers=student).json()
    assert [(c["title"], c["match"]["score"]) for c in d["recommended"]] == [("High", 100), ("Mid", 67), ("Low", 33)]


def test_duration_must_be_a_positive_number_and_unit(client, employer):
    for bad in ("0 months", "0 weeks", "three months", "3", "months"):
        r = client.post("/api/opportunities", json=listing_body(client, employer, duration=bad), headers=employer)
        assert r.status_code == 400 and "duration" in r.json()["errors"], bad
    r = client.post("/api/opportunities", json=listing_body(client, employer, duration=" 2 Weeks "), headers=employer)
    assert r.status_code == 201
    assert client.get(f"/api/opportunities/mine/{r.json()['id']}", headers=employer).json()["duration"] == "2 weeks"


def test_admin_approved_tab_shows_most_recent_first(client, employer, admin):
    first = approved_listing(client, employer, admin, title="Approved first")
    second = approved_listing(client, employer, admin, title="Approved second")
    rows = client.get("/api/admin/listings", params={"status": "approved"}, headers=admin).json()
    assert [r["id"] for r in rows] == [second, first]
    assert rows[0]["reviewed_at"] is not None


def test_company_profile_and_employer_dashboard(client, employer, student, admin):
    assert client.get("/api/employers/me", headers=employer).json()["company_name"] == "Acme"
    r = client.put("/api/employers/me", headers=employer, json={"company_name": "Acme Ltd", "website": "https://acme.test"})
    assert r.status_code == 200 and r.json()["company_name"] == "Acme Ltd"
    assert client.put("/api/employers/me", headers=employer, json={"company_name": ""}).status_code == 400
    assert client.put("/api/employers/me", headers=employer, json={"company_name": "X", "website": "acme"}).status_code == 400

    oid = approved_listing(client, employer, admin)
    client.post("/api/applications", json={"opportunity_id": oid}, headers=student)
    d = client.get("/api/employers/me/dashboard", headers=employer).json()
    assert d["active_listings"] == 1 and d["total_applicants"] == 1 and d["applicants_by_status"]["pending"] == 1
    assert d["listings"][0]["applicants"] == 1
