"""Part A: proficiency-aware matching, skill tracker, goals, target skills, roadmap, CV and portfolio."""
from datetime import date, timedelta

from app.careers_data import seed_careers
from app.db import SessionLocal
from app.services.matching import RequiredSkill, compute_match
from conftest import login, register, skill_id
from test_api_flow import approved_listing, listing_body


# ---------- matching with levels (FR-22) ----------
def test_partial_credit_below_the_minimum_level():
    req = [RequiredSkill(1, "Python", 4, min_level=3), RequiredSkill(2, "SQL", 2, min_level=1)]
    full = compute_match({1: 3, 2: 1}, req)
    assert full.score == 100 and not full.partial
    part = compute_match({1: 2, 2: 1}, req)          # Python at Intermediate, needs Advanced: 4 x 2/3
    assert part.score == 78 and [p.skill.name for p in part.partial] == ["Python"]
    assert "Python (Intermediate, needs Advanced)" in part.explanation
    assert compute_match({2: 4}, req).score == 33     # Python missing
    assert compute_match({1, 2}, req).score == 100    # a plain set means fully proficient (old callers)


def test_beginner_minimum_keeps_old_scores():
    req = [RequiredSkill(1, "A", 5), RequiredSkill(2, "B", 3), RequiredSkill(3, "C", 2)]
    assert compute_match({1: 1, 2: 1}, req).score == 80 == compute_match({1, 2}, req).score


def test_listing_minimum_level_is_saved_and_scored(client, employer, student, admin):
    client.post("/api/students/me/skills", json={"skill_id": skill_id(client, student, "Python"), "level": 2}, headers=student)
    oid = approved_listing(client, employer, admin, skills=(("Python", 5),))
    body = listing_body(client, employer, skills=(("Python", 5),))
    body["skills"][0]["min_level"] = 4
    r = client.put(f"/api/opportunities/{oid}", json=body, headers=employer)
    assert r.status_code in (200, 409)  # approved listings cannot be edited; use a new one instead
    r = client.post("/api/opportunities", json=body, headers=employer)
    assert r.status_code == 201
    new = r.json()["id"]
    client.patch(f"/api/admin/listings/{new}", json={"action": "approve"}, headers=admin)
    d = client.get(f"/api/opportunities/{new}", headers=student).json()
    assert d["match"]["score"] == 50 and d["skills"][0]["partial"] and d["skills"][0]["min_level"] == 4
    bad = listing_body(client, employer, skills=(("Python", 5),))
    bad["skills"][0]["min_level"] = 5
    assert client.post("/api/opportunities", json=bad, headers=employer).status_code == 400


# ---------- tracker and goals (FR-32, FR-33) ----------
def test_levels_are_tracked_over_time(client, student):
    py = skill_id(client, student, "Python")
    client.post("/api/students/me/skills", json={"skill_id": py, "level": 1}, headers=student)
    client.patch(f"/api/growth/skills/{py}", json={"level": 3}, headers=student)
    client.patch(f"/api/growth/skills/{py}", json={"level": 3}, headers=student)   # no change, no new point
    s = next(x for x in client.get("/api/growth/skills", headers=student).json() if x["skill_id"] == py)
    assert s["level"] == 3 and [h["level"] for h in s["history"]] == [1, 3]
    assert client.patch(f"/api/growth/skills/{py}", json={"level": 5}, headers=student).status_code == 400
    assert client.patch("/api/growth/skills/99999", json={"level": 2}, headers=student).status_code == 404


def test_goal_lifecycle(client, student):
    sql = skill_id(client, student, "SQL")
    soon = (date.today() + timedelta(days=20)).isoformat()
    g = client.put("/api/growth/goals", json={"skill_id": sql, "target_level": 3, "target_date": soon}, headers=student).json()
    assert g[0]["status"] == "not_started"                     # skill not owned yet
    client.post("/api/students/me/skills", json={"skill_id": sql, "level": 2}, headers=student)
    assert client.get("/api/growth/goals", headers=student).json()[0]["status"] == "in_progress"
    client.patch(f"/api/growth/skills/{sql}", json={"level": 3}, headers=student)
    done = client.get("/api/growth/goals", headers=student).json()[0]
    assert done["status"] == "achieved" and done["achieved_at"]
    past = (date.today() - timedelta(days=1)).isoformat()
    assert client.put("/api/growth/goals", json={"skill_id": sql, "target_level": 4, "target_date": past}, headers=student).status_code == 400
    assert client.put("/api/growth/goals", json={"skill_id": sql, "target_level": 2}, headers=student).status_code == 409
    assert client.delete(f"/api/growth/goals/{done['id']}", headers=student).json() == []


def test_skills_for_target_internships(client, employer, student, admin):
    client.post("/api/students/me/skills", json={"skill_id": skill_id(client, student, "Python"), "level": 2}, headers=student)
    approved_listing(client, employer, admin, title="Backend", skills=(("Python", 5), ("SQL", 3)))
    t = client.get("/api/growth/target-skills", headers=student).json()
    assert t["listing_count"] == 1
    names = {s["name"]: s["status"] for s in t["skills"]}
    assert names == {"SQL": "missing", "Python": "met"}
    assert t["skills"][0]["name"] == "SQL"                     # gaps first


# ---------- roadmap (FR-35) ----------
def test_roadmap_from_career(client, student):
    with SessionLocal() as db:
        seed_careers(db)
        db.commit()
    careers = client.get("/api/growth/careers", headers=student).json()
    emb = next(c for c in careers if c["name"] == "Embedded Systems Engineer")
    assert client.get("/api/growth/roadmap", headers=student).json()["career"] is None
    r = client.put("/api/growth/career", json={"career_id": emb["id"]}, headers=student).json()
    assert [s["title"] for s in r["stages"]] == ["Foundations", "Core skills", "Advanced"]
    assert r["progress"] == 0 and r["next_stage"] == 1 and all(s["projects"] for s in r["stages"])
    c_skill = next(s for s in r["stages"][0]["skills"] if s["name"] == "C")
    r = client.post(f"/api/growth/roadmap/skills/{c_skill['skill_id']}/reached", headers=student).json()
    assert next(s for s in r["stages"][0]["skills"] if s["name"] == "C")["status"] == "met" and r["progress"] > 0
    tracked = {s["name"]: s["level"] for s in client.get("/api/growth/skills", headers=student).json()}
    assert tracked["C"] == c_skill["target_level"]              # roadmap updates the tracker
    assert client.post("/api/growth/roadmap/skills/99999/reached", headers=student).status_code == 404
    assert client.put("/api/growth/career", json={"career_id": 99999}, headers=student).status_code == 404


# ---------- CV and portfolio (FR-36 to FR-38) ----------
def test_cv_items_and_validation(client, student, employer):
    p = client.post("/api/portfolio/projects", json={"title": "API", "description": "Built an API",
                    "link": "https://github.com/x/y", "start_date": "2026-01-01", "end_date": "2026-03-01"}, headers=student)
    assert p.status_code == 201
    assert client.post("/api/portfolio/projects", json={"title": "Bad", "description": "x", "link": "github.com"},
                       headers=student).status_code == 400
    assert client.post("/api/portfolio/experience", json={"role": "TA", "organization": "Uni", "start_date": "2026-05-01",
                       "end_date": "2026-01-01"}, headers=student).status_code == 400
    future = (date.today() + timedelta(days=5)).isoformat()
    assert client.post("/api/portfolio/certificates", json={"name": "SQL", "issuer": "X", "issued_on": future},
                       headers=student).status_code == 400
    client.post("/api/portfolio/experience", json={"role": "TA", "organization": "Uni", "start_date": "2026-01-01"}, headers=student)
    cv = client.get("/api/portfolio/me", headers=student).json()
    assert cv["email"] == "stu@test.com" and len(cv["projects"]) == 1 and cv["experience"][0]["end_date"] is None

    pid = p.json()["id"]
    edited = client.put(f"/api/portfolio/projects/{pid}", json={"title": "API v2", "description": "More"}, headers=student)
    assert edited.json()["title"] == "API v2"
    register(client, "student", "other@test.com", "Other")
    other = login(client, "other@test.com")
    assert client.delete(f"/api/portfolio/projects/{pid}", headers=other).status_code == 404     # not theirs
    assert client.get("/api/portfolio/me", headers=employer).status_code == 403
    assert client.delete(f"/api/portfolio/projects/{pid}", headers=student).status_code == 204


def test_public_portfolio_is_opt_in_and_hides_email(client, student):
    cv = client.get("/api/portfolio/me", headers=student).json()
    assert cv["portfolio_public"] is False and cv["portfolio_slug"] is None
    slug = client.put("/api/portfolio/visibility", json={"public": True}, headers=student).json()["portfolio_slug"]
    pub = client.get(f"/api/portfolio/public/{slug}")              # no token needed
    assert pub.status_code == 200 and pub.json()["email"] is None and pub.json()["full_name"] == "Stu Dent"
    client.put("/api/portfolio/visibility", json={"public": False}, headers=student)
    assert client.get(f"/api/portfolio/public/{slug}").status_code == 404
    again = client.put("/api/portfolio/visibility", json={"public": True}, headers=student).json()["portfolio_slug"]
    assert again == slug                                           # same link comes back
    assert client.get("/api/portfolio/public/not-a-real-slug").status_code == 404
