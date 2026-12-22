"""Goal coach (FR-33): step plan, ticking steps, weekly check-ins, pace, reminders and the reward."""
from datetime import date, datetime, timedelta, timezone

from app.careers_data import seed_careers
from app.db import SessionLocal
from app.models import GoalCheckin, LearningGoal
from conftest import skill_id
from test_api_flow import approved_listing


def set_goal(client, student, name, level, days=None):
    sid = skill_id(client, student, name)
    body = {"skill_id": sid, "target_level": level,
            "target_date": (date.today() + timedelta(days=days)).isoformat() if days is not None else None}
    r = client.put("/api/growth/goals", json=body, headers=student)
    assert r.status_code == 200, r.text
    return sid, next(g for g in r.json() if g["skill_id"] == sid)


def notifications(client, headers):
    return [n["text"] for n in client.get("/api/notifications", headers=headers).json()["items"]]


def test_plan_follows_the_level_gap(client, student):
    _, g = set_goal(client, student, "SQL", 3)                      # not owned: learn levels 1 to 3
    kinds = [s["kind"] for s in g["steps"]]
    assert kinds == ["learn:1", "learn:2", "learn:3", "practice", "prove", "level"]
    assert g["total_steps"] == 6 and g["done_steps"] == 0 and g["next_step"] == "Learn the basics of SQL"
    assert g["steps"][-1]["can_tick"] is False and g["checkin_due"] is False

    client.post("/api/students/me/skills", json={"skill_id": skill_id(client, student, "Python"), "level": 2}, headers=student)
    _, py = set_goal(client, student, "Python", 4)                  # owned at 2: only levels 3 and 4
    assert [s["kind"] for s in py["steps"]] == ["learn:3", "learn:4", "practice", "prove", "level"]


def test_practice_step_uses_a_roadmap_project(client, student):
    with SessionLocal() as db:
        seed_careers(db)
        db.commit()
    _, g = set_goal(client, student, "SQL", 2)
    practice = next(s for s in g["steps"] if s["kind"] == "practice")
    assert "roadmap uses SQL" in practice["detail"]


def test_ticking_steps_and_level_steps_tick_themselves(client, student):
    sid, g = set_goal(client, student, "SQL", 3)
    first = g["steps"][0]["id"]
    assert g["status"] == "not_started"
    r = client.patch(f"/api/growth/goals/{g['id']}/steps/{first}", json={"done": True}, headers=student)
    assert r.json()[0]["done_steps"] == 1 and r.json()[0]["status"] == "in_progress"
    last = g["steps"][-1]["id"]
    assert client.patch(f"/api/growth/goals/{g['id']}/steps/{last}", json={"done": True}, headers=student).status_code == 409
    # Owning the skill at Intermediate ticks the first two learn steps.
    client.post("/api/students/me/skills", json={"skill_id": sid, "level": 2}, headers=student)
    g = client.get("/api/growth/goals", headers=student).json()[0]
    assert [s["done"] for s in g["steps"][:3]] == [True, True, False] and g["status"] == "in_progress"


def test_cv_item_ticks_the_prove_step(client, student):
    _, g = set_goal(client, student, "Docker", 2)
    client.post("/api/portfolio/projects", json={"title": "Home lab", "description": "Containers for my apps",
                                                 "skills_used": "Docker, Linux"}, headers=student)
    g = client.get("/api/growth/goals", headers=student).json()[0]
    assert next(s for s in g["steps"] if s["kind"] == "prove")["done"] is True


def test_checkin_replies(client, student):
    _, g = set_goal(client, student, "SQL", 3, days=30)
    r = client.post(f"/api/growth/goals/{g['id']}/checkins", json={"mood": "on_track"}, headers=student).json()
    assert r["reply"].startswith("Great, keep going") and "Learn the basics of SQL" in r["reply"] and r["suggested_date"] is None
    r = client.post(f"/api/growth/goals/{g['id']}/checkins", json={"mood": "stuck", "note": "Joins confuse me"},
                    headers=student).json()
    assert "30 minutes" in r["reply"] and "official documentation" in r["reply"]
    r = client.post(f"/api/growth/goals/{g['id']}/checkins", json={"mood": "behind"}, headers=student).json()
    assert r["suggested_date"] == (date.today() + timedelta(weeks=6)).isoformat()   # 6 steps, one a week
    goal = r["goals"][0]
    assert [c["mood"] for c in goal["checkins"]] == ["behind", "stuck", "on_track"]
    assert goal["checkins"][1]["note"] == "Joins confuse me"
    assert client.post(f"/api/growth/goals/{g['id']}/checkins", json={"mood": "happy"}, headers=student).status_code == 400


def test_pace_and_checkin_reminder(client, student):
    _, g = set_goal(client, student, "SQL", 3, days=30)
    assert g["pace"] == "on_track" and "every 5 days" in g["pace_text"]       # 30 days, 6 steps
    # A week later with nothing done: a check-in is due, and the reminder is sent once.
    with SessionLocal() as db:
        goal = db.get(LearningGoal, g["id"])
        goal.created_at = datetime.now(timezone.utc) - timedelta(days=8)
        goal.target_date = date.today() + timedelta(days=22)
        db.commit()
    g = client.get("/api/growth/goals", headers=student).json()[0]
    assert g["checkin_due"] is True and g["pace"] == "behind"     # 8 of 30 days gone, nothing done
    texts = notifications(client, student)
    assert texts.count("Time for a check-in on your SQL goal: how is it going?") == 1
    assert notifications(client, student).count("Time for a check-in on your SQL goal: how is it going?") == 1
    client.post(f"/api/growth/goals/{g['id']}/checkins", json={"mood": "on_track"}, headers=student)
    assert client.get("/api/growth/goals", headers=student).json()[0]["checkin_due"] is False


def test_behind_due_soon_and_overdue(client, student):
    _, g = set_goal(client, student, "SQL", 3, days=5)
    with SessionLocal() as db:
        goal = db.get(LearningGoal, g["id"])
        goal.created_at = datetime.now(timezone.utc) - timedelta(days=25)
        goal.checkins.append(GoalCheckin(mood="on_track", reply="ok", created_at=datetime.now(timezone.utc)))
        db.commit()
    g = client.get("/api/growth/goals", headers=student).json()[0]
    assert g["pace"] == "behind"
    assert "Your SQL goal is due in 5 days, with 6 of 6 steps to go." in notifications(client, student)
    with SessionLocal() as db:
        db.get(LearningGoal, g["id"]).target_date = date.today() - timedelta(days=1)
        db.commit()
    g = client.get("/api/growth/goals", headers=student).json()[0]
    assert g["status"] == "overdue" and g["pace"] == "overdue"
    texts = notifications(client, student)
    assert sum("passed its date" in t for t in texts) == 1
    # Moving the date resets the date reminders.
    new = (date.today() + timedelta(weeks=6)).isoformat()
    g = client.put("/api/growth/goals", json={"skill_id": g["skill_id"], "target_level": 3, "target_date": new},
                   headers=student).json()[0]
    assert g["status"] == "in_progress" and g["pace"] != "overdue" and g["total_steps"] == 6   # it has a check-in


def test_reaching_the_goal_shows_open_listings(client, employer, student, admin):
    approved_listing(client, employer, admin, title="Data intern", skills=(("SQL", 5),))
    sid, g = set_goal(client, student, "SQL", 2)
    client.post("/api/students/me/skills", json={"skill_id": sid, "level": 1}, headers=student)
    client.patch(f"/api/growth/skills/{sid}", json={"level": 2}, headers=student)
    g = client.get("/api/growth/goals", headers=student).json()[0]
    assert g["status"] == "achieved" and g["done_steps"] == g["total_steps"] and g["checkin_due"] is False
    assert g["open_listings"] == 1 and g["listings"][0]["title"] == "Data intern"
    n = client.get("/api/notifications", headers=student).json()["items"][0]
    assert n["text"].startswith("Goal reached: SQL at Intermediate") and "1 open listing asks for SQL" in n["text"]
    assert n["link"] == f"/student/opportunities?skill_id={sid}"
    assert client.post(f"/api/growth/goals/{g['id']}/checkins", json={"mood": "on_track"}, headers=student).status_code == 409


def test_goals_are_private(client, student):
    from conftest import register, login
    _, g = set_goal(client, student, "SQL", 2)
    register(client, "student", "other@test.com")
    other = login(client, "other@test.com")
    assert client.post(f"/api/growth/goals/{g['id']}/checkins", json={"mood": "stuck"}, headers=other).status_code == 404
    step = g["steps"][0]["id"]
    assert client.patch(f"/api/growth/goals/{g['id']}/steps/{step}", json={"done": True}, headers=other).status_code == 404


def test_behind_with_time_left_keeps_the_date(client, student):
    _, g = set_goal(client, student, "SQL", 2, days=60)          # 5 steps, a week each fits easily
    r = client.post(f"/api/growth/goals/{g['id']}/checkins", json={"mood": "behind"}, headers=student).json()
    assert r["suggested_date"] is None and r["reply"].startswith("You still have time")


def test_reminder_is_sent_once_even_when_requests_overlap(client, student):
    from concurrent.futures import ThreadPoolExecutor
    _, g = set_goal(client, student, "SQL", 3, days=30)
    with SessionLocal() as db:
        db.get(LearningGoal, g["id"]).created_at = datetime.now(timezone.utc) - timedelta(days=8)
        db.commit()
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda path: client.get(path, headers=student),
                      ["/api/growth/goals", "/api/notifications", "/api/growth/goals", "/api/notifications"]))
    assert sum("Time for a check-in" in t for t in notifications(client, student)) == 1


def test_adding_the_skill_from_profile_reaches_the_goal(client, student):
    """Defect D-01, found by TC-24: Profile added the skill without the Goal reached notice."""
    sid, _ = set_goal(client, student, "SQL", 2)
    client.post("/api/students/me/skills", json={"skill_id": sid, "level": 2}, headers=student)
    assert sum(t.startswith("Goal reached: SQL") for t in notifications(client, student)) == 1
    g = client.get("/api/growth/goals", headers=student).json()[0]
    assert g["status"] == "achieved" and g["achieved_at"] and g["done_steps"] == g["total_steps"]
