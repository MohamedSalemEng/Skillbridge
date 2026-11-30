# SkillBridge – Smart Internship and Project Matching Platform

CSE 321 Software Engineering, Deliverable 03 (first implementation).
Locally hosted web app: React + TypeScript + Tailwind (frontend), FastAPI (backend), PostgreSQL, JWT authentication.

## What you need

- Python 3.11 or newer
- Node.js 20 or newer
- PostgreSQL 16 (installed locally, or run it with Docker, see below)

## Run everything with Docker (alternative)

With Docker Desktop installed, one command starts PostgreSQL, the API and the web client, builds the tables and loads the demo data:

```
docker compose up --build
```

Then open http://localhost:8080 (API docs at http://localhost:8000/docs). Demo accounts and the demo script below work the same. Stop with `Ctrl+C`; `docker compose down -v` also deletes the database. Optional settings (put them in a `.env` file next to `docker-compose.yml`): `POSTGRES_PASSWORD`, `JWT_SECRET`, `SEED_PASSWORD`, and `SEED_DEMO=0` to skip demo data.

## Windows shortcut

If you are on Windows with Python, Node and PostgreSQL installed, double-click `setup_windows.bat` once, then `run_windows.bat` to start. The manual steps below do the same thing.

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
5. Log out, log in as **employer1**. Open **Post opportunity**, submit it empty to see validation messages, then post a valid one. It appears as *Pending approval*.
6. Open **http://admin.localhost:5173** (Docker: http://admin.localhost:8080) and log in as **admin**. Open **Listings**, preview the new listing and **Approve** it.
7. Back as **student1**, the new listing is visible. After applying, log in as **employer1**, open **Applicants**, and change the application status (UC-21).
8. Role check: while logged in as a student, open `/employer/listings`. You are redirected to the student area.

## Tests

```
cd backend
export TEST_DATABASE_URL=postgresql+psycopg://postgres@localhost:5432/skillbridge_test
export JWT_SECRET=a-test-secret-that-is-long-enough-32bytes!
pytest -q                           # 35 tests (add --cov=app for coverage)

cd ../frontend
npm test                            # 19 tests
npm run build                       # type check and production build
```

## Use cases: what works

Every use case marked Working below is implemented end to end (UI, API, database). Numbers match the Use Case Diagram and Section 4.

| ID | Use case | Status |
|----|----------|--------|
| UC-01 | Register Account | Working |
| UC-02 | Log In | Working |
| UC-03 | Log Out | Working |
| UC-04 | Verify Email Address | Not built (deferred); accounts are active immediately |
| UC-05 | Reset Password | Not built (deferred); login page says it is unavailable |
| UC-06 | Manage Student Profile | Working |
| UC-07 | Manage Skills | Working |
| UC-08 | Upload CV | Not built (deferred) |
| UC-09 | View Student Dashboard | Working |
| UC-10 | Browse and Search Opportunities | Working (filters, sort by best match, paging) |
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
| UC-22 | Send Status Notification | Not built (deferred); status changes work, no email is sent |
| UC-23 | View Employer Dashboard | Working (stretch) |
| UC-24 | Review Listings | Working |
| UC-25 | Approve Listing | Working |
| UC-26 | Remove Listing | Working |
| UC-27 | Manage User Accounts | Not built (deferred) |
| UC-28 | View Platform Statistics | Not built (deferred); admin home is the Listings page |

Known limits of this first version: accounts are active immediately (no email verification), no email is sent, and the system is designed for local use with a few dozen users.

## Project layout

```
docker-compose.yml           Runs database, API and web client together
.github/workflows/ci.yml     GitHub Actions: backend and frontend tests on every push
backend/    FastAPI app (app/routers, app/services/matching.py), Alembic migrations, tests
frontend/   React app (src/pages, src/components, src/api.ts), tests
docs/       Use case diagram and sequence diagrams (.puml sources and .png images)
scripts_e2e_walkthrough.py   Optional browser walkthrough (Playwright)
```
