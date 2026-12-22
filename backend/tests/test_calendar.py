"""Part C: the calendar of interviews, deadlines, placements and goals, and its .ics export (FR-47, FR-48)."""
from datetime import date, datetime, timedelta, timezone

from app.routers.calendar import CalendarEvent, to_ics
from conftest import skill_id
from test_api_flow import approved_listing
from test_hiring import add_skill, invite, soon
from test_reviews import accept, accepted_days_ago

WIDE = {"start": (date.today() - timedelta(days=200)).isoformat(), "end": (date.today() + timedelta(days=199)).isoformat()}


def events(client, headers, **params):
    r = client.get("/api/calendar", params=params or WIDE, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def by_kind(evs, kind):
    return [e for e in evs if e["kind"] == kind]


def test_student_calendar(client, employer, student, admin):
    add_skill(client, student, "Python", 2)
    applied = approved_listing(client, employer, admin, title="Applied job", deadline=(date.today() + timedelta(days=20)).isoformat())
    other = approved_listing(client, employer, admin, title="Other job", deadline=(date.today() + timedelta(days=30)).isoformat())
    approved_listing(client, employer, admin, title="Unrelated", skills=(("React", 3),))
    app_id = client.post("/api/applications", json={"opportunity_id": applied}, headers=student).json()["id"]

    iv = invite(client, employer, app_id, slots=[soon(48), soon(72)]).json()
    evs = events(client, student)
    deadlines = {e["title"]: e for e in by_kind(evs, "deadline")}
    assert deadlines["Applications close: Applied job"]["detail"].endswith("you applied")
    assert deadlines["Apply by: Other job"]["day"] == (date.today() + timedelta(days=30)).isoformat()
    assert not any("Unrelated" in t for t in deadlines)                 # does not need the student's skills
    options = by_kind(evs, "interview_option")
    assert len(options) == 2 and all(o["tentative"] and not o["all_day"] for o in options)

    client.post(f"/api/interviews/{iv['id']}/confirm", json={"slot_id": iv["slots"][0]["id"]}, headers=student)
    interview = by_kind(events(client, student), "interview")
    assert len(interview) == 1 and interview[0]["done"] is False
    start = datetime.fromisoformat(interview[0]["starts_at"].replace("Z", "+00:00"))
    end = datetime.fromisoformat(interview[0]["ends_at"].replace("Z", "+00:00"))
    assert end - start == timedelta(minutes=45) and interview[0]["location"] == "https://meet.example.com/x"
    assert not by_kind(events(client, student), "interview_option")

    # a goal with a date
    sql = skill_id(client, student, "SQL")
    target = (date.today() + timedelta(days=40)).isoformat()
    client.put("/api/growth/goals", json={"skill_id": sql, "target_level": 3, "target_date": target}, headers=student)
    goal = by_kind(events(client, student), "goal")[0]
    assert goal["day"] == target and goal["title"] == "Goal: SQL at Advanced" and goal["done"] is False

    # the date range is respected
    near = events(client, student, start=date.today().isoformat(), end=(date.today() + timedelta(days=25)).isoformat())
    assert {e["title"] for e in by_kind(near, "deadline")} == {"Applications close: Applied job"}


def test_placement_dates(client, employer, student, admin):
    app_id = accept(client, employer, student, admin, duration="6 weeks", type="project")
    accepted_days_ago(app_id, 10)
    started = date.today() - timedelta(days=10)
    s = events(client, student)
    assert by_kind(s, "placement_start")[0]["day"] == started.isoformat()
    assert by_kind(s, "placement_end")[0]["day"] == (started + timedelta(days=42)).isoformat()
    assert by_kind(s, "review_opens")[0]["day"] == (started + timedelta(days=42)).isoformat()
    assert not by_kind(s, "deadline")                                  # accepted: no deadline to watch
    e = events(client, employer)
    end = by_kind(e, "placement_end")[0]
    assert end["detail"].endswith("performance feedback opens") and end["link"] == "/employer/feedback"
    assert not by_kind(e, "review_opens")


def test_employer_calendar(client, employer, student, admin):
    oid = approved_listing(client, employer, admin, title="Data job")
    client.post("/api/opportunities", json={"title": "Waiting job", "type": "project", "description": "x", "location": "Cairo",
                                            "duration": "1 month", "deadline": (date.today() + timedelta(days=9)).isoformat(),
                                            "positions": 1, "skills": [{"skill_id": skill_id(client, employer, "SQL"), "weight": 3}]},
                headers=employer)
    client.post("/api/applications", json={"opportunity_id": oid}, headers=student)
    d = {e["title"]: e["detail"] for e in by_kind(events(client, employer), "deadline")}
    assert d["Applications close: Data job"] == "1 applicant"
    assert d["Applications close: Waiting job"] == "0 applicants · waiting for approval"
    assert client.get("/api/calendar", headers=admin).status_code == 403
    assert client.get("/api/calendar").status_code == 401


def test_range_rules(client, student):
    assert client.get("/api/calendar", params={"start": "2027-01-10", "end": "2027-01-01"}, headers=student).status_code == 400
    assert client.get("/api/calendar", params={"start": "2027-01-01", "end": "2028-06-01"}, headers=student).status_code == 400
    assert client.get("/api/calendar", params={"start": "not-a-date"}, headers=student).status_code == 400
    assert client.get("/api/calendar", headers=student).json() == []


def test_ics_file(client, employer, student, admin):
    oid = approved_listing(client, employer, admin, title="Backend, APIs; and more")
    app_id = client.post("/api/applications", json={"opportunity_id": oid}, headers=student).json()["id"]
    invite(client, employer, app_id)
    r = client.get("/api/calendar.ics", headers=student)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/calendar")
    assert 'filename="skillbridge.ics"' in r.headers["content-disposition"]
    text = r.text
    assert text.startswith("BEGIN:VCALENDAR\r\n") and text.endswith("END:VCALENDAR\r\n")
    assert text.count("BEGIN:VEVENT") == 3                              # the deadline and two offered times
    assert "SUMMARY:Applications close: Backend\\, APIs\\; and more" in text
    assert "STATUS:TENTATIVE" in text and "DTSTART;VALUE=DATE:" in text


def test_ics_folding_and_times():
    long_title = "Interview: " + "Very long title é" * 8
    ev = CalendarEvent(id="interview-1", kind="interview", title=long_title, all_day=False, day=date(2027, 1, 5),
                       starts_at=datetime(2027, 1, 5, 9, 0, tzinfo=timezone(timedelta(hours=2))),
                       ends_at=datetime(2027, 1, 5, 10, 0, tzinfo=timezone(timedelta(hours=2))), location="Room 1")
    text = to_ics([ev], "http://localhost:5173")
    lines = text.split("\r\n")
    assert all(len(line.encode()) <= 75 for line in lines)
    assert "DTSTART:20270105T070000Z" in lines and "DTEND:20270105T080000Z" in lines
    unfolded = text.replace("\r\n ", "")
    assert f"SUMMARY:{long_title}" in unfolded


# ---------- private feed for Google Calendar ----------
def test_calendar_feed_link(client, student):
    assert client.get("/api/calendar/feed", headers=student).json() == {
        "enabled": False, "url": None, "webcal_url": None, "google_url": None, "public": False}
    f = client.post("/api/calendar/feed", headers=student).json()
    assert f["enabled"] and f["url"].startswith("http://localhost:5173/api/calendar/feed/") and f["url"].endswith(".ics")
    assert f["webcal_url"].startswith("webcal://localhost:5173/") and f["public"] is False
    assert f["google_url"].startswith("https://calendar.google.com/calendar/r?cid=webcal%3A%2F%2F")
    path = f["url"].split("5173", 1)[1]

    # A goal with a date shows as the goal day and the next check-in; the feed needs no login.
    sql = skill_id(client, student, "SQL")
    client.put("/api/growth/goals", json={"skill_id": sql, "target_level": 2,
                                         "target_date": (date.today() + timedelta(days=30)).isoformat()}, headers=student)
    r = client.get(path)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/calendar")
    assert "attachment" not in r.headers.get("content-disposition", "")
    assert "SUMMARY:Goal: SQL at Intermediate" in r.text and "SUMMARY:Check in: SQL goal" in r.text
    assert "REFRESH-INTERVAL;VALUE=DURATION:PT1H" in r.text

    # A new link replaces the old one; turning it off stops it.
    new = client.post("/api/calendar/feed", headers=student).json()["url"]
    assert new != f["url"] and client.get(path).status_code == 404
    assert client.delete("/api/calendar/feed", headers=student).json()["enabled"] is False
    assert client.get(new.split("5173", 1)[1]).status_code == 404
    assert client.get("/api/calendar/feed/short.ics").status_code == 404


def test_feed_uses_public_url(client, employer, monkeypatch):
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "public_url", "https://skillbridge.example.com/")
    f = client.post("/api/calendar/feed", headers=employer).json()
    assert f["url"].startswith("https://skillbridge.example.com/api/calendar/feed/") and f["public"] is True
    assert f["google_url"].startswith("https://calendar.google.com/calendar/r?cid=https%3A%2F%2Fskillbridge.example.com")
