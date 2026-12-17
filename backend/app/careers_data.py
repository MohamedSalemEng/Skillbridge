"""Curated career paths for the learning roadmap (FR-35). Seeded by app.seed; safe to run again.

Each career lists its skills in three stages (1 Foundations, 2 Core, 3 Advanced) with the level a junior
should reach (1 Beginner, 2 Intermediate, 3 Advanced, 4 Expert), and one practice project per stage
that demonstrates that stage's skills.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Career, CareerSkill, ProjectIdea, Skill

# Skills the careers need that the original skill list did not have.
EXTRA_SKILLS = [
    "C", "Embedded C", "Microcontrollers", "RTOS", "Electronics", "Communication Protocols (UART, SPI, I2C)",
    "Debugging (JTAG)", "Statistics", "Deep Learning", "Data Visualization", "Test Automation",
    "API Testing", "CI/CD", "System Design",
]

CAREERS = [
    {
        "name": "Embedded Systems Engineer",
        "description": "Designs the software that runs on microcontrollers in cars, medical devices and IoT products.",
        "stages": {
            1: [("C", 3), ("Electronics", 2), ("Git", 2), ("Linux", 2)],
            2: [("Embedded C", 3), ("Microcontrollers", 3), ("Communication Protocols (UART, SPI, I2C)", 2)],
            3: [("RTOS", 2), ("Debugging (JTAG)", 2), ("C++", 2), ("Testing", 2)],
        },
        "projects": {
            1: ("Command-line sensor logger", "Write a C program on Linux that reads simulated sensor values, filters noise with a moving average and logs them to a file. Keep it in Git with clear commits."),
            2: ("Bare-metal temperature monitor", "Read a temperature sensor over I2C on an Arduino or STM32 board, show the value on an LCD over SPI, and send alerts over UART."),
            3: ("Multi-task data logger on FreeRTOS", "Run sensor reading, display and SD-card logging as separate RTOS tasks with queues; find and fix a timing bug with a JTAG debugger and add unit tests."),
        },
    },
    {
        "name": "Backend Developer",
        "description": "Builds the APIs, databases and services behind web and mobile apps.",
        "stages": {
            1: [("Python", 3), ("SQL", 2), ("Git", 2), ("Linux", 1)],
            2: [("REST APIs", 3), ("FastAPI", 2), ("PostgreSQL", 2), ("Testing", 2)],
            3: [("Docker", 2), ("CI/CD", 2), ("System Design", 2), ("Cloud (AWS)", 1)],
        },
        "projects": {
            1: ("Personal expense tracker (CLI)", "A Python command-line app that stores expenses in SQLite and prints monthly totals with SQL queries."),
            2: ("Bookings REST API", "A FastAPI + PostgreSQL API for booking rooms with authentication, validation, and pytest tests for every endpoint."),
            3: ("Deployed API with a pipeline", "Containerise the bookings API with Docker, add a GitHub Actions pipeline that runs tests, and deploy it to a free cloud tier."),
        },
    },
    {
        "name": "Frontend Developer",
        "description": "Builds the screens users see and interact with in the browser.",
        "stages": {
            1: [("HTML", 3), ("CSS", 3), ("JavaScript", 2), ("Git", 2)],
            2: [("React", 3), ("TypeScript", 2), ("Tailwind CSS", 2), ("REST APIs", 2)],
            3: [("Testing", 2), ("UI/UX Design", 2), ("Figma", 2)],
        },
        "projects": {
            1: ("Responsive portfolio page", "A personal page in plain HTML, CSS and JavaScript that works from phone to desktop, published with GitHub Pages."),
            2: ("Weather dashboard in React", "A React + TypeScript app that calls a public weather API, with search, loading and error states, styled with Tailwind."),
            3: ("Designed and tested to-do app", "Design the screens in Figma first, then build them in React with component tests for the main flows."),
        },
    },
    {
        "name": "Data Analyst",
        "description": "Turns raw data into charts, reports and decisions.",
        "stages": {
            1: [("Excel", 3), ("SQL", 2), ("Statistics", 2)],
            2: [("Python", 2), ("Pandas", 3), ("Data Visualization", 2), ("Data Analysis", 3)],
            3: [("Power BI", 3), ("Communication", 3), ("Machine Learning", 1)],
        },
        "projects": {
            1: ("Sales spreadsheet report", "Clean a public sales dataset in Excel, then answer five business questions with SQL queries and pivot tables."),
            2: ("Exploratory analysis notebook", "Analyse a public dataset with Pandas, find three insights and support each with a clear chart."),
            3: ("Interactive Power BI dashboard", "Build a dashboard with filters and KPIs and present the findings to a non-technical audience in five minutes."),
        },
    },
    {
        "name": "Machine Learning Engineer",
        "description": "Trains models and puts them into products.",
        "stages": {
            1: [("Python", 3), ("Statistics", 2), ("Pandas", 2), ("Git", 2)],
            2: [("Machine Learning", 3), ("Data Analysis", 2), ("Data Visualization", 2)],
            3: [("Deep Learning", 2), ("Docker", 2), ("REST APIs", 2)],
        },
        "projects": {
            1: ("Data cleaning pipeline", "Load, clean and summarise a messy public dataset with Pandas, with a short report of what was fixed."),
            2: ("House price predictor", "Train and compare three regression models with scikit-learn, explain the best one with charts."),
            3: ("Model served as an API", "Train an image classifier, wrap it in a FastAPI endpoint and ship it in a Docker container."),
        },
    },
    {
        "name": "QA Engineer",
        "description": "Makes sure software works by planning, automating and running tests.",
        "stages": {
            1: [("Testing", 3), ("Problem Solving", 2), ("Technical Writing", 2)],
            2: [("Test Automation", 2), ("API Testing", 3), ("Python", 2), ("SQL", 1)],
            3: [("CI/CD", 2), ("Agile", 2), ("Git", 2)],
        },
        "projects": {
            1: ("Test plan for a real website", "Write a test plan and 30 test cases for a public website, run them and file clear bug reports."),
            2: ("Automated API test suite", "Automate tests for a public REST API with Python and pytest, covering success and error cases."),
            3: ("Tests in a pipeline", "Run the automated suite on every push with GitHub Actions and publish a test report."),
        },
    },
]


def seed_careers(db: Session) -> None:
    skills = {s.name: s for s in db.scalars(select(Skill))}
    needed = set(EXTRA_SKILLS) | {n for c in CAREERS for items in c["stages"].values() for n, _ in items}
    for name in sorted(needed):
        if name not in skills:
            skills[name] = Skill(name=name)
            db.add(skills[name])
    db.flush()

    existing = set(db.scalars(select(Career.name)))
    for c in CAREERS:
        if c["name"] in existing:
            continue
        career = Career(name=c["name"], description=c["description"])
        for stage, items in c["stages"].items():
            for skill_name, level in items:
                career.skills.append(CareerSkill(skill_id=skills[skill_name].id, stage=stage, target_level=level))
        for stage, (title, description) in c["projects"].items():
            career.projects.append(ProjectIdea(stage=stage, title=title, description=description))
        db.add(career)
    db.flush()
