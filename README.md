# SkillBridge – Smart Internship and Project Matching Platform

CSE 321 Software Engineering project.
Locally hosted web app: React + TypeScript + Tailwind (frontend), FastAPI (backend), PostgreSQL, JWT authentication.

## What you need

- Python 3.11 or newer
- Node.js 20 or newer
- PostgreSQL 16 (installed locally, or run it with Docker, see below)

## Run everything with Docker (alternative)

Needs [Docker Desktop](https://www.docker.com/products/docker-desktop/) installed and running. On Windows, double-click **`run_docker.bat`**: it checks Docker is running, stops the local Mailpit, builds and starts the containers, waits for the API and opens the site. **`stop_docker.bat`** stops them (the database is kept). On other systems:

```
docker compose up --build
```

| What | Address |
|---|---|
| Website | http://localhost:8080 |
| Admin site | http://admin.localhost:8080 |
| API docs | http://localhost:8000/docs |
| Emails, only without a Gmail account (Mailpit) | http://localhost:8025 |

Demo accounts and the demo script below work the same. `docker compose down -v` also deletes the database.

**Settings.** Optional values go in a `.env` file next to `docker-compose.yml`; `.env.example` lists them (`POSTGRES_PASSWORD`, `JWT_SECRET`, `SEED_PASSWORD`, `SEED_DEMO=0` to skip demo data). On Windows, `run_docker.bat` adds the Gmail account to it (see *Email* below). With plain `docker compose up` and no `SMTP_*` lines there, emails go to the Mailpit container and are not delivered. The file is in `.gitignore`, so the password is never pushed.

**Don't run both versions at once.** Docker uses ports 8000, 8080 and 8025, so close the `run_windows.bat` windows first (the script tells you if a port is busy).

## Windows shortcut

If you are on Windows with Python, Node and PostgreSQL installed, double-click `setup_windows.bat` once, then `run_windows.bat` to start. Put `email.env` in the folder first so emails are really sent (see *Email* below). The manual steps below do the same thing.

## 1. Database

Create an empty database (example uses the default `postgres` user):

```
createdb skillbridge
createdb skillbridge_test      # only needed to run the tests
```

No local PostgreSQL? With Docker:

```
docker run -d --name skillbridge-db -e POSTGRES_HOST_AUTH_METHOD=trust -p 5432:5432 postgres:16
docker exec skillbridge-db createdb -U postgres skillbridge
docker exec skillbridge-db createdb -U postgres skillbridge_test
```

## 2. Backend

```
cd backend
python -m venv .venv
source .venv/bin/activate           # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                # Windows: copy .env.example .env
```

Open `.env` and set:

| Variable | Meaning | Example |
|----------|---------|---------|
| DATABASE_URL | Database connection | `postgresql+psycopg://postgres@localhost:5432/skillbridge` |
| JWT_SECRET | Secret used to sign tokens (required, 32+ characters) | any long random string |
| JWT_EXPIRE_MINUTES | Session length | `60` |
| CORS_ORIGINS | Allowed frontend origins | `http://localhost:5173` |
| SEED_PASSWORD | Password of the demo accounts | `Demo12345!` |
| ADMIN_HOST | Separate address for administrators (optional, see below) | `admin.localhost` |

Create the tables, add demo data, and start the server:

```
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload --port 8000
```

API documentation (Swagger): http://localhost:8000/docs

## 3. Frontend

```
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 . The dev server forwards `/api` requests to the backend on port 8000.

## Administrator site (admin subdomain)

With `ADMIN_HOST=admin.localhost` set, administrators have their own entry point. Administrators can only log in at `http://admin.localhost:5173` (Docker: `http://admin.localhost:8080`); students and employers can only log in at `http://localhost:5173`. A login on the wrong address fails with the same "Invalid email or password" message, a token only works on the address it was issued for, and registration is closed on the admin address. Browsers resolve `*.localhost` to your own computer, so no hosts-file change is needed. For a real deployment, set `ADMIN_HOST` to a name such as `admin.example.com` and point it at the same server. Leave `ADMIN_HOST` empty to turn the feature off.

## Demo accounts

Password for all: the value of `SEED_PASSWORD` (default `Demo12345!`).

| Role | Email |
|------|-------|
| Student | student1@skillbridge-demo.com, student2@skillbridge-demo.com |
| Employer | employer1@skillbridge-demo.com, employer2@skillbridge-demo.com |
| Administrator | admin@skillbridge-demo.com |

## Demo script (about 5 minutes)

1. Log in as **student1**. The dashboard shows profile completeness, application counts and best matches.
2. Open **Opportunities**. Filter and sort by best match. Open a listing and read the match explanation (matched and missing skills, formula).
3. Click **Apply now**. Try again: the duplicate is blocked. Check **My applications**.
4. Open **Profile**, add a skill, and see match scores change.
5. Log out, log in as **employer1**. Open **New listing**, submit it empty to see validation messages, then post a valid one. It appears as *Pending approval*.
6. Open **http://admin.localhost:5173** (Docker: http://admin.localhost:8080) and log in as **admin**. Open **Listings**, preview the new listing and **Approve** it.
7. Back as **student1**, the new listing is visible. After applying, log in as **employer1**, open **Applicants**, and change the application status (UC-21).
8. Workplace review: as **student1**, open **Applications**. The accepted *Frontend Developer Intern* placement has a **Review workplace** button. Publish a review, then open any NileTech listing to see the company rating, or log in as **employer1** and open **Reviews**.
9. Student growth: as **student1**, open **My growth**. Change Python's level and see the history chart; open **Career roadmap** (Backend Developer is chosen) and press *I've reached this* on a skill; open **For my target internships**.
10. Goals: open the **Goals** tab and set a goal (for example Docker, Advanced, a date in a month). Press **Show the plan**: tick a step and see the progress bar and pace change. Press **Check in now**, choose *Behind* and press **Check in**: the reply offers a realistic new date when one step a week would run past yours. A week after the last check-in the goal asks again and the bell shows a reminder; when you change the skill to the target level in **Skills & progress**, the goal is reached and lists the open listings that need it.
11. CV: open **CV & portfolio**, add a project, press **Preview**, then **Download PDF**. If you uploaded your own PDF in **Profile**, Preview can switch to it; it is shown first while nothing has been added in Edit. Turn on the public link and open it in a private browser window: no login, no email shown.
12. Interviews: as **student1**, open the bell, select the invitation, pick a time and press **Confirm time**. Log in as **employer1**: the bell shows the confirmation and **Interviews** lists it under Upcoming.
13. Hiring tools: as **employer1**, open **Applicants**, open **Filters** and add *Python, Advanced+*; clear it, tick both applicants and press **Compare**. Youssef's column shows feedback from DataWave Analytics, which he chose to show.
14. Feedback: as **employer1**, open **Feedback** and give feedback on Youssef's finished QA project. Log in as **student2**, open **CV & portfolio** and switch the new feedback to *Shown*.
15. Calendar: as **student1**, open **Calendar**. The confirmed interview, the placement end, the *Apply by* deadlines and the FastAPI goal appear on their days; switch to **Agenda**, turn a type off in the legend, then press **Download .ics** and open the file in your calendar app, or press **Add to Google Calendar** for a link that stays up to date (see *Google Calendar* below). Log in as **employer1** to see interviews, listing deadlines and placement dates.
16. Your own CV: as **student1**, open **Profile** and upload any PDF under **Your own CV**. Log in as **employer1**, open **Applicants**: Mariam shows *CV attached*; press **Profile**, then **Open CV (PDF)**.
17. Email verification: register a new student. Logging in is refused until the address is confirmed. Open the email in that inbox and follow its link, then log in.
18. Password reset: on Login press **Forgot password?**, enter the address you registered in step 17 (the demo addresses have no real inbox), open the reset email and choose a new password.
19. Administration: log in on http://admin.localhost:5173. The home page shows the platform statistics; **Users** lets you search, suspend (try logging in as that user), reactivate and delete accounts.
20. Role check: while logged in as a student, open `/employer/listings`. You are redirected to the student area.

## Email

**Real email (Gmail).** SkillBridge sends its verification and password-reset emails through a Gmail account. The password cannot be on GitHub, so each new computer needs it once, in one of two ways:

1. **Team members:** get the file `email.env` privately from a teammate and put it in the project folder, next to `run_windows.bat`. `setup_windows.bat`, `run_windows.bat` and `run_docker.bat` find it and use it.
2. **With another Gmail account:** without that file, the same scripts ask for a Gmail address and its 16-letter app password (made at https://myaccount.google.com/apppasswords; the account needs 2-Step Verification). They send a test email first, and save the account in `email.env` only when that works.

`email_setup.bat` does the same on its own: it sends a test email, or asks for the account again when that fails. `email.env` is in `.gitignore`; never add it to GitHub. On macOS and Linux, copy the `SMTP_*` lines into `backend/.env` (or into `.env` next to `docker-compose.yml` for Docker), with `MAIL_VIEWER_URL=` left empty.

**No email account.** Press Enter when a script asks for the address. Emails are then **not delivered**: they stay on this computer in Mailpit (http://localhost:8025), or in the built-in development mailbox (http://localhost:5173/dev/mailbox) when Mailpit is not installed. `install_mailpit.bat` switches back to this on purpose. The development mailbox shows working links, so set `DEV_MAILBOX=false` in any real deployment.

## Google Calendar

On **Calendar**, **Add to Google Calendar** creates a private link to your events (an .ics feed). Google Calendar subscribes to it with **Other calendars → + → From URL** and keeps checking it, so new interviews, deadlines and goal check-ins appear there without downloading anything again. The link works without logging in, so it is secret: **Replace the link** makes a new one and the old one stops working, and **Turn the link off** removes it.

Google fetches the link from its own servers, so the address must be reachable from the internet. On `localhost` it is not, and the dialog says so. On Windows, **`share_windows.bat`** fixes that in one step: close the `run_windows.bat` windows, then double-click it. It downloads Cloudflare's free `cloudflared` once (into `tools\cloudflared`, which Git ignores), opens a temporary tunnel such as `https://some-random-words.trycloudflare.com` to the web client, writes that address to `PUBLIC_URL` in `backend\.env` and starts SkillBridge. No Cloudflare account is needed. The site is then also reachable from that address while the minimized cloudflared window is open and the computer is on. The address changes on every run, so add the calendar to Google again afterwards; `run_windows.bat` forgets the old address when no tunnel is running.

Elsewhere (or with Docker), start a tunnel yourself and set `PUBLIC_URL` (Docker: in `.env` next to `docker-compose.yml`), then restart the API:

```
cloudflared tunnel --url http://localhost:5173      # Docker: http://localhost:8080
PUBLIC_URL=https://<the-name-it-prints>.trycloudflare.com
```

Then create the link again. Google refreshes subscribed calendars every few hours, so a change can take a while to show there. Outlook and Apple Calendar use the **Outlook or Apple Calendar** button (a `webcal://` link) and refresh more often.

## Tests

```
cd backend
export TEST_DATABASE_URL=postgresql+psycopg://postgres@localhost:5432/skillbridge_test
export JWT_SECRET=a-test-secret-that-is-long-enough-32bytes!
pytest -q                           # 96 tests (add --cov=app for coverage)

cd ../frontend
npm test                            # 52 tests
npm run build                       # type check and production build
```

**System test cases (report, Chapter 11).** This script starts the real API on its own database, runs the 32 test cases TC-01 to TC-32 and writes what happened to `backend/acceptance/results.json`. It deletes and recreates the database named in the address, so that name must end in `_acceptance`; your normal database and `backend/.env` are not used.

```
cd backend
python acceptance/run_test_cases.py --database-url postgresql+psycopg://postgres:PASSWORD@localhost:5432/skillbridge_acceptance
```

On Windows use `.venv\Scripts\python.exe`. TC-26 to TC-28 use a browser: run `pip install playwright` first and have Chrome installed; without them these three are reported as *Not run*.

## Use cases: what works

Every use case marked Working below is implemented end to end (UI, API, database). Numbers match the Use Case Diagram and Section 4.

| ID | Use case | Status |
|----|----------|--------|
| UC-01 | Register Account | Working |
| UC-02 | Log In | Working |
| UC-03 | Log Out | Working |
| UC-04 | Verify Email Address | Working (SMTP, or the development mailbox) |
| UC-05 | Reset Password | Working (single-use 60-minute link) |
| UC-06 | Manage Student Profile | Working |
| UC-07 | Manage Skills | Working |
| UC-08 | Upload CV | Working (PDF up to 5 MB; employers open it from Applicants) |
| UC-09 | View Student Dashboard | Working |
| UC-10 | Browse and Search Opportunities | Working (filters, sort by best match, paging; listings past their deadline are hidden) |
| UC-11 | View Opportunity Details | Working |
| UC-12 | Calculate Match Score | Working (weighted rule-based engine) |
| UC-13 | Apply to Opportunity | Working (duplicates blocked) |
| UC-14 | Track My Applications | Working |
| UC-15 | Manage Company Profile | Working (stretch) |
| UC-16 | Post Opportunity | Working |
| UC-17 | Edit Opportunity | Working (stretch) |
| UC-18 | Close Opportunity | Working |
| UC-19 | View My Listings | Working |
| UC-20 | View Applicants | Working |
| UC-21 | Update Application Status | Working |
| UC-22 | Send Status Notification | Working (in-app notice; email deferred) |
| UC-23 | View Employer Dashboard | Working (stretch) |
| UC-24 | Review Listings | Working |
| UC-25 | Approve Listing | Working |
| UC-26 | Remove Listing | Working |
| UC-27 | Manage User Accounts | Working (search, suspend, reactivate, delete) |
| UC-28 | View Platform Statistics | Working (administrator home page) |
| UC-29 | Review Workplace | Working (internships after 30 days, projects when finished) |
| UC-30 | View Company Reviews | Working |
| UC-31 | Track Skill Progress | Working |
| UC-32 | Manage Learning Goals | Working (step plan, weekly check-ins with replies, pace, reminders, matching listings when reached) |
| UC-33 | Follow Career Roadmap | Working (6 curated careers) |
| UC-34 | Manage CV Items | Working |
| UC-35 | Generate and Export CV | Working (PDF via the browser's Save as PDF) |
| UC-36 | Share Public Portfolio | Working (off by default) |
| UC-37 | View Public Portfolio | Working (no login) |
| UC-38 | Filter Applicants | Working |
| UC-39 | Compare Candidates | Working (2 to 4 side by side) |
| UC-40 | Invite to Interview | Working (up to 5 times) |
| UC-41 | Respond to Interview Invitation | Working |
| UC-42 | Manage Interviews | Working (new times, cancel, complete, history) |
| UC-43 | Give Performance Feedback | Working (opens when the placement ends) |
| UC-44 | Choose Feedback Visibility | Working (hidden by default) |
| UC-45 | View Notifications | Working (bell, refreshed every minute) |
| UC-46 | View Calendar | Working (month and agenda views) |
| UC-47 | Export Calendar | Working (.ics download, and a private feed link that Google Calendar, Outlook or Apple Calendar subscribe to) |

Known limits of this version: it is designed for a small deployment (a few dozen users), and sending real email needs an SMTP account such as Gmail (500 emails a day); without one, emails go to Mailpit.

## Project layout

```
docker-compose.yml           Runs database, API, web client and Mailpit together
run_docker.bat / stop_docker.bat  Start and stop the Docker version on Windows
share_windows.bat            Start on Windows with a free tunnel, for the Google Calendar feed
.env.example                 Optional settings for Docker (copy to .env)
.github/workflows/ci.yml     GitHub Actions: backend and frontend tests on every push
backend/    FastAPI app (app/routers, app/services/matching.py), Alembic migrations, tests
frontend/   React app (src/pages, src/components, src/api.ts), tests
docs/       Use case diagram and sequence diagrams (.puml sources and .png images)
scripts_e2e_walkthrough.py   Optional browser walkthrough (Playwright)
```
