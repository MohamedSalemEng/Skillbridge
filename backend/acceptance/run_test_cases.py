"""System test cases of Chapter 11 (Software Testing), run against the real API.

The script recreates a separate database, builds it with the migrations, loads the demo data, starts the API
and sends real HTTP requests to it. Each case prints its actual result and status; all of them are written to
acceptance/results.json. The expected results are written in the cases, before anything is run.

    cd backend
    python acceptance/run_test_cases.py --database-url postgresql+psycopg://postgres:PASSWORD@localhost:5432/skillbridge_acceptance

The database named in the address is DELETED and created again; its name must end in _acceptance.
The three browser cases also need Playwright with Chrome and the frontend's node_modules; without them they are "Not run".
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx
import psycopg

BACKEND = Path(__file__).resolve().parent.parent
PORT, WEB = 8123, 5199
API = f"http://localhost:{PORT}/api"
PW = "Passw0rd!"
DEMO = "Demo12345!"
PDF = (b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj 2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj "
       b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF")
http = httpx.Client(timeout=30)
CASES, results = [], []


class Fail(Exception):
    pass


class NotRun(Exception):
    pass


def case(cid, title, ref):
    def deco(fn):
        CASES.append((cid, title, ref, fn))
        return fn
    return deco


def check(ok, seen):
    if not ok:
        raise Fail(seen)


# ---------- helpers ----------
def call(method, path, tok=None, body=None, **kw):
    headers = {"Authorization": f"Bearer {tok}"} if tok else {}
    return http.request(method, API + path, json=body, headers=headers, **kw)


def detail(r):
    try:
        return f'{r.status_code} "{r.json()["detail"]}"'
    except Exception:
        return f"{r.status_code} (not JSON: {r.text[:40]!r})"


def register(email, role="student", company=None, password=PW):
    b = {"role": role, "full_name": "Test User", "email": email, "password": password, "confirm_password": password}
    if company:
        b["company_name"] = company
    return call("POST", "/auth/register", body=b)


def login(email, password=PW):
    return call("POST", "/auth/login", body={"email": email, "password": password})


def mail_token(email):
    m = call("GET", f"/dev/mailbox?to={email}").json()[0]
    return re.search(r"token=(\S+)", m["body"]).group(1)


def user(email, role="student", company=None):
    """A registered, verified and logged-in user."""
    r = register(email, role, company)
    assert r.status_code == 201, r.text
    assert call("POST", "/auth/verify-email", body={"token": mail_token(email)}).status_code == 200
    return login(email).json()["access_token"]


def demo(name):
    return login(f"{name}@skillbridge-demo.com", DEMO).json()["access_token"]


def skill(tok, name):
    return next(s["id"] for s in call("GET", f"/skills?q={name}", tok).json() if s["name"].lower() == name.lower())


def listing_body(tok, title, skills=(("Python", 5, 1),), days=20, **over):
    return {"title": title, "type": "internship", "description": "Test listing", "location": "Cairo",
            "duration": "3 months", "deadline": (date.today() + timedelta(days=days)).isoformat(), "positions": 1,
            "skills": [{"skill_id": skill(tok, n), "weight": w, "min_level": lv} for n, w, lv in skills], **over}


def listing(title, **kw):
    """An approved listing of employer1."""
    emp = demo("employer1")
    r = call("POST", "/opportunities", emp, listing_body(emp, title, **kw))
    assert r.status_code == 201, r.text
    assert call("PATCH", f"/admin/listings/{r.json()['id']}", demo("admin"), {"action": "approve"}).status_code == 200
    return r.json()["id"]


def sql(q, *args):
    with psycopg.connect(DSN, autocommit=True) as c:
        cur = c.execute(q, args)
        return cur.fetchone() if cur.description else None


def set_deadline(oid, days):
    sql("UPDATE opportunities SET deadline = %s WHERE id = %s", date.today() + timedelta(days=days), oid)


def applications(oid):
    return sql("SELECT count(*) FROM applications WHERE opportunity_id = %s", oid)[0]


def browse(tok, title):
    return call("GET", f"/opportunities?q={title}", tok).json()["total"]


def notices(tok):
    return [n["text"] for n in call("GET", "/notifications", tok).json()["items"]]


def upload(tok, name, data):
    return call("PUT", "/students/me/cv", tok, files={"file": (name, data, "application/pdf")})


# ---------- accounts ----------
@case("TC-01", "Register and verify the email address", "UC-01, UC-04 / FR-01, FR-05")
def tc01():
    r = register("tc01@example.com")
    v = call("POST", "/auth/verify-email", body={"token": mail_token("tc01@example.com")})
    li = login("tc01@example.com")
    check((r.status_code, v.status_code, li.status_code) == (201, 200, 200), f"{detail(r)}; {detail(v)}; {detail(li)}")
    return f'Account created (201), one email with a link; "{v.json()["message"]}"; login 200 as {li.json()["role"]}.'


@case("TC-02", "Log in before verifying the email address", "UC-04 / FR-05")
def tc02():
    register("tc02@example.com")
    r = login("tc02@example.com")
    check(r.status_code == 403 and "access_token" not in r.text, detail(r))
    return f"{detail(r)}; no token was issued."


@case("TC-03", "Register with an email that is already used", "UC-01 / FR-01")
def tc03():
    register("tc03@example.com")
    r = register("TC03@example.com")
    n = sql("SELECT count(*) FROM users WHERE lower(email) = 'tc03@example.com'")[0]
    check(r.status_code == 409 and n == 1, f"{detail(r)}; {n} accounts")
    return f"{detail(r)}; {n} account with that email in the database."


@case("TC-04", "Password length at the limits", "UC-01 / FR-01")
def tc04():
    got = {n: register(f"tc04-{n}@example.com", password="a" * n).status_code for n in (7, 8, 72, 73)}
    check(got == {7: 400, 8: 201, 72: 201, 73: 400}, str(got))
    return "7 characters: 400; 8: 201; 72: 201; 73: 400."


@case("TC-05", "Log in with a wrong password", "UC-02 / FR-02")
def tc05():
    a, b = login("student1@skillbridge-demo.com", "WrongPass1!"), login("nobody@example.com", "WrongPass1!")
    check(a.status_code == b.status_code == 401 and a.text == b.text, f"{detail(a)}; {detail(b)}")
    return f"Known email: {detail(a)}; unknown email: the same answer."


@case("TC-06", "Reset a forgotten password", "UC-05 / FR-06")
def tc06():
    old = user("tc06@example.com")
    call("POST", "/auth/forgot-password", body={"email": "tc06@example.com"})
    t = mail_token("tc06@example.com")
    new = {"token": t, "password": "NewPassw0rd!", "confirm_password": "NewPassw0rd!"}
    first, second = call("POST", "/auth/reset-password", body=new), call("POST", "/auth/reset-password", body=new)
    me, o, n = call("GET", "/auth/me", old), login("tc06@example.com"), login("tc06@example.com", "NewPassw0rd!")
    got = [x.status_code for x in (first, second, me, o, n)]
    check(got == [200, 400, 401, 401, 200], str(got))
    return "Password changed (200); the link used again: 400; the session opened before: 401; old password: 401; new password: 200."


@case("TC-07", "Open pages of another role", "UC-02 / FR-04")
def tc07():
    s = demo("student1")
    got = [call("GET", "/opportunities/mine", s).status_code, call("GET", "/admin/users", s).status_code,
           call("GET", "/opportunities/mine").status_code]
    check(got == [403, 403, 401], str(got))
    return "Student on employer listings: 403; student on admin users: 403; no login: 401."


# ---------- opportunities and applying ----------
@case("TC-08", "Search and filter opportunities", "UC-10 / FR-20")
def tc08():
    s = demo("student1")
    a = call("GET", "/opportunities?q=backend", s).json()
    b = call("GET", "/opportunities?q=zzzz", s).json()
    c = call("GET", "/opportunities?type=project", s).json()
    titles = [i["title"] for i in a["items"]]
    check(titles == ["Backend Developer Intern"] and b["total"] == 0 and c["total"] and
          all(i["type"] == "project" for i in c["items"]), f"{titles}; {b['total']}; {c['total']}")
    return f'"backend": {titles[0]} only; "zzzz": 0 results; type Project: {c["total"]} results, all projects.'


@case("TC-09", "Listing on and after its deadline day", "UC-10, UC-13 / FR-20, FR-23")
def tc09():
    oid, s = listing("Boundary listing"), user("tc09@example.com")
    set_deadline(oid, -1)
    hidden, page = browse(s, "Boundary"), call("GET", f"/opportunities/{oid}", s)
    late = call("POST", "/applications", s, {"opportunity_id": oid})
    set_deadline(oid, 0)
    shown, ok = browse(s, "Boundary"), call("POST", "/applications", s, {"opportunity_id": oid})
    got = (hidden, page.status_code, late.status_code, shown, ok.status_code)
    check(got == (0, 404, 400, 1, 201), str(got))
    return f"Deadline yesterday: not in Opportunities, page 404, applying {detail(late)}. Deadline today: listed, application saved (201)."


@case("TC-10", "Match score with partial credit", "UC-12 / FR-22")
def tc10():
    oid = listing("Score listing", skills=(("Python", 5, 3), ("SQL", 4, 2), ("Git", 2, 1)))
    s = user("tc10@example.com")
    for n, lv in (("Python", 2), ("SQL", 2)):
        call("POST", "/students/me/skills", s, {"skill_id": skill(s, n), "level": lv})
    m = call("GET", f"/opportunities/{oid}", s).json()
    score = m.get("match_score", m.get("match", {}).get("score") if isinstance(m.get("match"), dict) else None)
    check(score == 67, f"score {score}")
    return f"The listing shows a match score of {score}%."


@case("TC-11", "Apply to an opportunity", "UC-13 / FR-23")
def tc11():
    oid, s = listing("Apply listing"), user("tc11@example.com")
    r = call("POST", "/applications", s, {"opportunity_id": oid})
    mine = call("GET", "/applications/me", s).json()
    seen = call("GET", f"/opportunities/{oid}/applications", demo("employer1")).json()
    check(r.status_code == 201 and len(mine) == 1 and mine[0]["status"] == "pending" and len(seen) == 1, detail(r))
    return "Application saved (201) with status Pending; it is in My applications and in the employer's applicant list."


@case("TC-12", "Apply twice to the same opportunity", "UC-13 / FR-23")
def tc12():
    oid, s = listing("Twice listing"), user("tc12@example.com")
    call("POST", "/applications", s, {"opportunity_id": oid})
    r = call("POST", "/applications", s, {"opportunity_id": oid})
    check(r.status_code == 409 and applications(oid) == 1, f"{detail(r)}; {applications(oid)} rows")
    return f"{detail(r)}; {applications(oid)} application in the database."


@case("TC-13", "Apply to a closed listing", "UC-13 / FR-23")
def tc13():
    oid, s = listing("Closed listing"), user("tc13@example.com")
    call("POST", f"/opportunities/{oid}/close", demo("employer1"))
    r = call("POST", "/applications", s, {"opportunity_id": oid})
    check(r.status_code == 400 and applications(oid) == 0, f"{detail(r)}; {applications(oid)} rows")
    return f"{detail(r)}; {applications(oid)} applications in the database."


# ---------- employer and administrator ----------
@case("TC-14", "Post a listing and approve it", "UC-16, UC-25 / FR-12, FR-17")
def tc14():
    emp, s = demo("employer1"), demo("student1")
    r = call("POST", "/opportunities", emp, listing_body(emp, "Approval listing"))
    before = browse(s, "Approval")
    a = call("PATCH", f"/admin/listings/{r.json()['id']}", demo("admin"), {"action": "approve"})
    after = browse(s, "Approval")
    got = (r.status_code, r.json()["status"], before, a.status_code, after)
    check(got == (201, "pending_approval", 0, 200, 1), str(got))
    return "Saved as Pending approval (201) and hidden from students; after approval students see it."


@case("TC-15", "Post a listing with invalid data", "UC-16 / FR-12")
def tc15():
    emp = demo("employer1")
    bad = {"deadline today": dict(days=0), "0 positions": dict(positions=0), "no skills": dict(skills=()), "empty title": dict(title="")}
    out = []
    for name, over in bad.items():
        title = over.pop("title", "Invalid listing")
        r = call("POST", "/opportunities", emp, listing_body(emp, title, **over))
        out.append((name, r.status_code, bool(r.json().get("errors"))))
    ok = call("POST", "/opportunities", emp, listing_body(emp, "Tomorrow listing", days=1)).status_code
    n = sql("SELECT count(*) FROM opportunities WHERE title IN ('Invalid listing', '')")[0]
    check(all(c == 400 and e for _, c, e in out) and ok == 201 and n == 0, f"{out}; {ok}; {n}")
    return "; ".join(f"{a}: 400" for a, _, _ in out) + ", each naming the faulty field; nothing saved. Deadline tomorrow: 201."


@case("TC-16", "Change an application's status", "UC-21, UC-22 / FR-26")
def tc16():
    oid, s, emp = listing("Status listing"), user("tc16@example.com"), demo("employer1")
    aid = call("POST", "/applications", s, {"opportunity_id": oid}).json()["id"]
    r = call("PATCH", f"/applications/{aid}/status", emp, {"status": "shortlisted"})
    st, text = call("GET", "/applications/me", s).json()[0]["status"], notices(s)[0]
    old = call("PATCH", f"/applications/{aid}/status", emp, {"status": "under_review"})
    check(r.status_code == 200 and st == "shortlisted" and "Shortlisted" in text and old.status_code == 400, f"{detail(r)}; {st}; {detail(old)}")
    return f'Status is Shortlisted; the student\'s bell shows "{text}" The removed status Under review: 400.'


@case("TC-17", "Change an application of another employer", "UC-21 / FR-26")
def tc17():
    oid, s = listing("Owner listing"), user("tc17@example.com")
    aid = call("POST", "/applications", s, {"opportunity_id": oid}).json()["id"]
    r = call("PATCH", f"/applications/{aid}/status", demo("employer2"), {"status": "rejected"})
    st = call("GET", "/applications/me", s).json()[0]["status"]
    check(r.status_code == 403 and st == "pending", f"{detail(r)}; {st}")
    return f"{detail(r)}; the status is still Pending."


def _invite(email, title):
    oid, s, emp = listing(title), user(email), demo("employer1")
    aid = call("POST", "/applications", s, {"opportunity_id": oid}).json()["id"]
    at = lambda d: (datetime.now(timezone.utc) + timedelta(days=d)).replace(microsecond=0).isoformat()
    body = {"application_id": aid, "mode": "online", "location": "https://meet.example.com/x", "duration_minutes": 30, "slots": [at(2), at(3)]}
    return s, emp, body, call("POST", "/interviews", emp, body)


@case("TC-18", "Invite to an interview and confirm a time", "UC-40, UC-41 / FR-41, FR-42")
def tc18():
    s, emp, _, r = _invite("tc18@example.com", "Interview listing")
    iv = r.json()
    c = call("POST", f"/interviews/{iv['id']}/confirm", s, {"slot_id": iv["slots"][0]["id"]})
    day = iv["slots"][0]["starts_at"][:10]
    cal = [e["title"] for e in call("GET", f"/calendar?start={day}&end={day}", s).json()] if c.status_code == 200 else []
    check(r.status_code == 201 and c.status_code == 200 and c.json()["status"] == "confirmed" and any("Interview" in t for t in cal), f"{detail(r)}; {detail(c)}; {cal}")
    return "Invitation with 2 times sent (201); after the student picks one it is Confirmed and appears in the student's calendar."


@case("TC-19", "Invite with a past time, or twice", "UC-40 / FR-41")
def tc19():
    s, emp, body, _ = _invite("tc19@example.com", "Invite twice listing")
    again = call("POST", "/interviews", emp, body)
    past = call("POST", "/interviews", emp, {**body, "slots": [(datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()]})
    n = sql("SELECT count(*) FROM interviews WHERE application_id = %s", body["application_id"])[0]
    check(again.status_code == 409 and past.status_code == 400 and n == 1, f"{detail(again)}; {detail(past)}; {n}")
    return f"Second invitation: {detail(again)}; a time in the past: 400; {n} interview in the database."


@case("TC-20", "Suspend and reactivate a user", "UC-27 / FR-19")
def tc20():
    s, adm = user("tc20@example.com"), demo("admin")
    uid = sql("SELECT id FROM users WHERE email = 'tc20@example.com'")[0]
    a = call("POST", f"/admin/users/{uid}/suspend", adm)
    li, me = login("tc20@example.com"), call("GET", "/auth/me", s)
    call("POST", f"/admin/users/{uid}/reactivate", adm)
    back = login("tc20@example.com")
    own = sql("SELECT id FROM users WHERE role = 'admin' LIMIT 1")[0]
    prot = call("POST", f"/admin/users/{own}/suspend", adm)
    got = [x.status_code for x in (a, li, me, back, prot)]
    check(got == [200, 403, 401, 200, 403], str(got))
    return f"Login while suspended: {detail(li)}; the open session: 401; after reactivation: 200. Suspending an administrator: 403."


# ---------- CV, goals, calendar ----------
@case("TC-21", "Upload a CV and open it as the employer", "UC-08 / FR-10")
def tc21():
    oid, s = listing("CV listing"), user("tc21@example.com")
    aid = call("POST", "/applications", s, {"opportunity_id": oid}).json()["id"]
    r = upload(s, "cv.pdf", PDF)
    own, other = call("GET", f"/applications/{aid}/cv", demo("employer1")), call("GET", f"/applications/{aid}/cv", demo("employer2"))
    check(r.status_code == 200 and own.content == PDF and other.status_code in (403, 404), f"{detail(r)}; {own.status_code}; {other.status_code}")
    return f"Uploaded (200); the listing's employer opens the identical file; another employer gets {other.status_code}."


@case("TC-22", "Upload an invalid CV file", "UC-08 / FR-10, NFR-S11")
def tc22():
    s, mb5 = user("tc22@example.com"), 5 * 1024 * 1024
    fake, empty = upload(s, "cv.pdf", b"plain text"), upload(s, "cv.pdf", b"")
    big, limit = upload(s, "cv.pdf", PDF.ljust(mb5 + 1, b" ")), upload(s, "cv.pdf", PDF.ljust(mb5, b" "))
    got = [x.status_code for x in (fake, empty, big, limit)]
    check(got == [400, 400, 400, 200], str(got))
    return f"Text file named cv.pdf: {detail(fake)}; empty file: 400; 5 MB + 1 byte: {detail(big)}; exactly 5 MB: 200."


def _goal(s, name, level, days):
    r = call("PUT", "/growth/goals", s, {"skill_id": skill(s, name), "target_level": level,
                                         "target_date": (date.today() + timedelta(days=days)).isoformat()})
    return r.json()[0]


@case("TC-23", "Set a goal and check in as Behind", "UC-32 / FR-33")
def tc23():
    s = user("tc23@example.com")
    g = _goal(s, "SQL", 3, 10)
    r = call("POST", f"/growth/goals/{g['id']}/checkins", s, {"mood": "behind"}).json()
    want = (date.today() + timedelta(weeks=6)).isoformat()
    check(g["total_steps"] == 6 and r["suggested_date"] == want, f"{g['total_steps']} steps; {r['suggested_date']}")
    return "Plan with 6 steps; the reply offers a new date 6 weeks from today, one week per remaining step."


@case("TC-24", "Reach a goal", "UC-32 / FR-33")
def tc24():
    s = user("tc24@example.com")
    g = _goal(s, "SQL", 2, 30)
    last = call("PATCH", f"/growth/goals/{g['id']}/steps/{g['steps'][-1]['id']}", s, {"done": True})
    call("POST", "/students/me/skills", s, {"skill_id": g["skill_id"], "level": 2})
    g2 = call("GET", "/growth/goals", s).json()[0]
    check(last.status_code == 409 and g2["status"] == "achieved" and any(t.startswith("Goal reached") for t in notices(s)), f"{detail(last)}; {g2['status']}")
    return "The last step cannot be ticked by hand (409); setting SQL to Intermediate makes the goal Achieved and sends a Goal reached notice."


@case("TC-25", "Calendar link for Google Calendar", "UC-47 / FR-48")
def tc25():
    s = user("tc25@example.com")
    _goal(s, "SQL", 2, 30)
    path = lambda: call("POST", "/calendar/feed", s).json()["url"].split("/api", 1)[1]
    p1 = path()
    f = call("GET", p1)
    p2 = path()
    old, new = call("GET", p1), call("GET", p2)
    check(f.status_code == 200 and "BEGIN:VCALENDAR" in f.text and "Goal: SQL" in f.text and (old.status_code, new.status_code) == (404, 200), f"{f.status_code}; {old.status_code}; {new.status_code}")
    return "The link opens without a login (200) and contains the goal; after Replace the link the old one gives 404 and the new one 200."


# ---------- browser ----------
def page_for(email):
    if PAGE is None:
        raise NotRun("Playwright, Chrome or node_modules is not available")
    PAGE.goto(f"http://localhost:{WEB}/login")
    PAGE.evaluate("localStorage.clear()")
    PAGE.goto(f"http://localhost:{WEB}/login")
    PAGE.get_by_label("Email").first.fill(email)
    PAGE.locator("input[type=password]").first.fill(PW)
    PAGE.locator("form button[type=submit]").first.click()
    PAGE.wait_for_url("**/student**")
    return PAGE


@case("TC-26", "Apply in the browser", "UC-02, UC-11, UC-13 / FR-02, FR-23")
def tc26():
    oid = listing("Browser listing")
    user("tc26@example.com")
    pg = page_for("tc26@example.com")
    pg.goto(f"http://localhost:{WEB}/student/opportunities/{oid}")
    pg.get_by_role("button", name="Apply now").click()
    pg.wait_for_url("**/student/applications", timeout=8000)
    pg.get_by_text("Application submitted. It is now Pending.").wait_for(timeout=8000)
    pg.get_by_text("Browser listing").first.wait_for(timeout=8000)
    pg.goto(f"http://localhost:{WEB}/student/opportunities/{oid}")
    pg.get_by_role("button", name="Already applied").wait_for(timeout=8000)
    check(applications(oid) == 1, f"{applications(oid)} rows")
    return "My applications opens with \"Application submitted. It is now Pending.\" and shows the listing; its page now says Already applied; 1 application in the database."


@case("TC-27", "Dashboard when no opening matches", "UC-09 / FR-28")
def tc27():
    s = user("tc27@example.com")
    call("POST", "/students/me/skills", s, {"skill_id": skill(s, "Figma"), "level": 3})
    pg = page_for("tc27@example.com")
    pg.goto(f"http://localhost:{WEB}/student")
    pg.get_by_text("No current openings match your skills").wait_for(timeout=8000)
    check(pg.get_by_text("Add more skills").count() == 0, "asks to add skills")
    return '"No current openings match your skills" is shown; nothing asks the student to add skills.'


@case("TC-28", "Uploaded PDF in the CV preview", "UC-08, UC-35 / FR-10, FR-37")
def tc28():
    s = user("tc28@example.com")
    upload(s, "my_cv.pdf", PDF)
    pg = page_for("tc28@example.com")
    pg.goto(f"http://localhost:{WEB}/student/cv?view=preview")
    pg.locator('iframe[title*="my_cv.pdf"]').wait_for(timeout=8000)
    pg.get_by_role("radio", name="CV built here").click()
    check(pg.locator('iframe[title*="my_cv.pdf"]').count() == 0, "the PDF is still shown")
    return "With nothing added in Edit, Preview shows my_cv.pdf; CV built here switches to the generated CV."


# ---------- reliability and fault tolerance ----------
@case("TC-29", "Email server down after the account is saved", "UC-01, UC-04 / FR-05, NFR-R3")
def tc29():
    start_api(SMTP_HOST="localhost", SMTP_PORT="9", SMTP_STARTTLS="false")
    try:
        t = time.time()
        r = register("tc29@example.com")
        took = time.time() - t
        time.sleep(1.5)
        saved = sql("SELECT count(*) FROM users WHERE email = 'tc29@example.com'")[0]
        sent = sql("SELECT delivered FROM sent_emails WHERE to_address = 'tc29@example.com'")
        others = login("student1@skillbridge-demo.com", DEMO).status_code
    finally:
        start_api()
    sql("UPDATE email_tokens SET created_at = created_at - interval '10 minutes' WHERE user_id = (SELECT id FROM users WHERE email = 'tc29@example.com')")
    again = call("POST", "/auth/resend-verification", body={"email": "tc29@example.com"})
    v = call("POST", "/auth/verify-email", body={"token": mail_token("tc29@example.com")})
    check(r.status_code == 201 and took < 5 and saved == 1 and sent == (False,) and others == 200 and v.status_code == 200, f"{detail(r)} in {took:.1f} s; {saved}; {sent}; {others}; {detail(again)}; {detail(v)}")
    return f"Registration still answers 201 (in {took:.1f} s); the account is saved and the email is recorded as not delivered; other users can log in. When email works again, a new link can be requested and verifies the account."


@case("TC-30", "Database down before an application is saved", "UC-13 / FR-23, NFR-R2, NFR-R3")
def tc30():
    oid, s = listing("Outage listing"), user("tc30@example.com")
    with psycopg.connect(ADMIN_DSN, autocommit=True) as c:
        c.execute(f'ALTER DATABASE "{DBNAME}" ALLOW_CONNECTIONS false')
        c.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = %s", (DBNAME,))
        r = call("POST", "/applications", s, {"opportunity_id": oid})
        c.execute(f'ALTER DATABASE "{DBNAME}" ALLOW_CONNECTIONS true')
    n = applications(oid)
    t = time.time()
    retry = call("POST", "/applications", s, {"opportunity_id": oid})
    is_json = r.headers.get("content-type", "").startswith("application/json")
    check(r.status_code == 503 and is_json and n == 0 and retry.status_code == 201, f"{detail(r)}; {n} applications saved; retry after the database is back: {retry.status_code}")
    return f"{detail(r)}; {n} applications saved. Once the database is back, the same request succeeds (201) without restarting the API."


@case("TC-31", "20 identical applications at the same moment", "UC-13 / FR-23, NFR-R1")
def tc31():
    oid, s = listing("Race listing"), user("tc31@example.com")
    with ThreadPoolExecutor(20) as pool:
        codes = list(pool.map(lambda _: call("POST", "/applications", s, {"opportunity_id": oid}).status_code, range(20)))
    check(codes.count(201) == 1 and codes.count(409) == 19 and applications(oid) == 1, f"{sorted(codes)}; {applications(oid)} rows")
    return f"1 request answers 201 and 19 answer 409; {applications(oid)} application in the database."


@case("TC-32", "500 valid requests (POFOD)", "UC-10, UC-11, UC-13, UC-14 / NFR-P3")
def tc32():
    s = demo("student1")
    oid = call("GET", "/opportunities", s).json()["items"][0]["id"]
    paths = ["/opportunities", f"/opportunities/{oid}", "/applications/me", "/growth/goals", "/notifications"]

    def one(i):
        try:
            return call("GET", paths[i % 5], s).status_code
        except httpx.HTTPError:
            return 0
    t = time.time()
    with ThreadPoolExecutor(10) as pool:
        codes = list(pool.map(one, range(500)))
    bad = sum(c != 200 for c in codes)
    check(bad == 0, f"{bad} of 500 failed")
    return f"{bad} of 500 requests failed: observed POFOD {bad / 500:.1%} (10 users at a time, {time.time() - t:.0f} s)."


# ---------- set-up ----------
api_proc = None


def start_api(**env):
    global api_proc
    if api_proc:
        api_proc.terminate()
        api_proc.wait()
    api_proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(PORT)], cwd=BACKEND,
                                env={**ENV, **env}, stdout=LOG, stderr=LOG)
    for _ in range(60):
        try:
            if http.get(f"{API}/health").status_code == 200:
                return
        except httpx.HTTPError:
            time.sleep(0.5)
    raise SystemExit("The API did not start; see acceptance/api.log")


def main():
    global DSN, ADMIN_DSN, DBNAME, ENV, LOG, PAGE
    ap = argparse.ArgumentParser()
    ap.add_argument("--database-url", required=True)
    ap.add_argument("--only", help="comma-separated case IDs")
    a = ap.parse_args()
    DSN = a.database_url.replace("+psycopg", "")
    base, DBNAME = DSN.rsplit("/", 1)
    if not re.fullmatch(r"\w+_acceptance", DBNAME):
        raise SystemExit("The database name must end in _acceptance: this script deletes and recreates it.")
    ADMIN_DSN = base + "/postgres"
    with psycopg.connect(ADMIN_DSN, autocommit=True) as c:
        c.execute(f'DROP DATABASE IF EXISTS "{DBNAME}" WITH (FORCE)')
        c.execute(f'CREATE DATABASE "{DBNAME}"')
    # Set every email and host value here, so a developer's backend/.env (real Gmail) is never used by the tests.
    ENV = {**os.environ, "DATABASE_URL": a.database_url, "JWT_SECRET": "acceptance-tests-only-0123456789abcdef",
           "SMTP_HOST": "", "SMTP_USER": "", "SMTP_PASSWORD": "", "DEV_MAILBOX": "true", "ADMIN_HOST": "", "PUBLIC_URL": "",
           "SEED_PASSWORD": DEMO}
    LOG = open(BACKEND / "acceptance" / "api.log", "w")
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND, env=ENV, check=True, stdout=LOG, stderr=LOG)
    subprocess.run([sys.executable, "-m", "app.seed"], cwd=BACKEND, env=ENV, check=True, stdout=LOG, stderr=LOG)
    start_api()

    PAGE, web, pw = None, None, None
    try:
        from playwright.sync_api import sync_playwright
        npx = shutil.which("npx")
        if npx and (BACKEND.parent / "frontend" / "node_modules").exists():
            web = subprocess.Popen([npx, "vite", "--port", str(WEB), "--strictPort"], cwd=BACKEND.parent / "frontend",
                                   env={**os.environ, "VITE_API_PROXY": f"http://localhost:{PORT}"}, stdout=LOG, stderr=LOG)
            time.sleep(5)
            pw = sync_playwright().start()
            PAGE = pw.chromium.launch(channel="chrome").new_page(viewport={"width": 1280, "height": 900})
    except Exception as exc:  # the API cases do not need a browser
        print("Browser cases are not run:", str(exc).splitlines()[0])

    try:
        for cid, title, ref, fn in CASES:
            if a.only and cid not in a.only.split(","):
                continue
            try:
                status, actual = "Passed", fn()
            except NotRun as exc:
                status, actual = "Not run", str(exc)
            except Fail as exc:
                status, actual = "Failed", str(exc)
            except Exception as exc:
                status, actual = "Failed", f"{type(exc).__name__}: {str(exc).splitlines()[0]}"
            results.append({"id": cid, "title": title, "ref": ref, "status": status, "actual": actual,
                            "run_at": datetime.now().isoformat(timespec="seconds")})
            print(f"{cid} {status:8} {title}\n      {actual}")
    finally:
        if pw:
            pw.stop()
        for p in (web, api_proc):
            if p:
                p.terminate()
    (BACKEND / "acceptance" / "results.json").write_text(json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8")
    count = {s: sum(r["status"] == s for r in results) for s in ("Passed", "Failed", "Not run")}
    print("\n" + ", ".join(f"{v} {k.lower()}" for k, v in count.items()))
    sys.exit(1 if count["Failed"] else 0)


if __name__ == "__main__":
    main()
