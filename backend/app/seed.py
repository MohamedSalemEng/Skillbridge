"""Demo and reference data. Run with:  python -m app.seed

Creates the shared skill list (needed by the app) and, for the demonstration only,
an administrator, two employers, two students and some listings and applications.
Safe to run more than once. All demo accounts use the password SEED_PASSWORD from the environment.
"""
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .db import SessionLocal
from .enums import ApplicationStatus, ListingStatus, OpportunityType, Role
from .models import (
    Application,
    EmployerProfile,
    Opportunity,
    OpportunitySkill,
    Skill,
    StudentProfile,
    StudentSkill,
    User,
)
from .security import hash_password

SKILLS = [
    "Python", "JavaScript", "TypeScript", "Java", "C++", "C#", "SQL", "PostgreSQL", "MongoDB",
    "React", "Node.js", "FastAPI", "Django", "HTML", "CSS", "Tailwind CSS", "Git", "Docker",
    "Linux", "REST APIs", "Machine Learning", "Data Analysis", "Pandas", "Excel", "Power BI",
    "UI/UX Design", "Figma", "Testing", "Agile", "Communication", "Teamwork", "Problem Solving",
    "Project Management", "Cybersecurity", "Networking", "Cloud (AWS)", "Flutter", "Kotlin",
    "Technical Writing", "Digital Marketing",
]

DEMO_ADMIN = ("admin@skillbridge-demo.com", "Demo Admin")
DEMO_EMPLOYERS = [
    ("employer1@skillbridge-demo.com", "Laila Hassan", "NileTech Solutions", "Software", "Cairo"),
    ("employer2@skillbridge-demo.com", "Omar Fathy", "DataWave Analytics", "Data and AI", "Alexandria"),
]
DEMO_STUDENTS = [
    ("student1@skillbridge-demo.com", "Mariam Adel", "Cairo University", "Computer Science", 2027,
     "Become a backend engineer", "Web development, databases", ["Python", "SQL", "Git", "REST APIs"]),
    ("student2@skillbridge-demo.com", "Youssef Samir", "Ain Shams University", "Information Systems", 2026,
     "Work in data analytics", "Data, dashboards", ["Excel", "SQL", "Power BI"]),
]

# title, type, location, duration, employer index, days until deadline, status, [(skill, weight)]
LISTINGS = [
    ("Backend Developer Intern", OpportunityType.internship, "Cairo", "3 months", 0, 40, ListingStatus.approved,
     [("Python", 5), ("FastAPI", 4), ("SQL", 4), ("Git", 2), ("Docker", 1)]),
    ("Frontend Developer Intern", OpportunityType.internship, "Remote", "2 months", 0, 30, ListingStatus.approved,
     [("React", 5), ("TypeScript", 4), ("HTML", 2), ("CSS", 2), ("Tailwind CSS", 2)]),
    ("Data Analyst Intern", OpportunityType.internship, "Alexandria", "3 months", 1, 25, ListingStatus.approved,
     [("SQL", 5), ("Excel", 3), ("Power BI", 4), ("Data Analysis", 4)]),
    ("Machine Learning Project", OpportunityType.project, "Remote", "6 weeks", 1, 35, ListingStatus.approved,
     [("Python", 5), ("Machine Learning", 5), ("Pandas", 3), ("Git", 1)]),
    ("QA Testing Project", OpportunityType.project, "Cairo", "1 month", 0, 20, ListingStatus.approved,
     [("Testing", 5), ("Agile", 2), ("Communication", 2)]),
    ("Mobile App Intern", OpportunityType.internship, "Cairo", "3 months", 0, 45, ListingStatus.pending_approval,
     [("Flutter", 5), ("REST APIs", 3), ("Git", 2)]),
    ("Cloud Support Intern", OpportunityType.internship, "Remote", "2 months", 1, 15, ListingStatus.pending_approval,
     [("Cloud (AWS)", 5), ("Linux", 4), ("Networking", 3)]),
]


def run(db: Session) -> None:
    pw_hash = hash_password(get_settings().seed_password)

    skills = {s.name: s for s in db.scalars(select(Skill))}
    for name in SKILLS:
        if name not in skills:
            skills[name] = Skill(name=name)
            db.add(skills[name])
    db.flush()

    def get_or_create_user(email: str, name: str, role: Role) -> tuple[User, bool]:
        user = db.scalar(select(User).where(User.email == email))
        if user:
            return user, False
        user = User(email=email, full_name=name, role=role, password_hash=pw_hash)
        db.add(user)
        db.flush()
        return user, True

    get_or_create_user(DEMO_ADMIN[0], DEMO_ADMIN[1], Role.admin)

    employers = []
    for email, name, company, industry, location in DEMO_EMPLOYERS:
        user, created = get_or_create_user(email, name, Role.employer)
        if created:
            db.add(EmployerProfile(user_id=user.id, company_name=company, industry=industry, location=location))
        employers.append(user)

    students = []
    for email, name, uni, major, year, goals, interests, skill_names in DEMO_STUDENTS:
        user, created = get_or_create_user(email, name, Role.student)
        if created:
            db.add(
                StudentProfile(
                    user_id=user.id, university=uni, major=major, graduation_year=year,
                    career_goals=goals, interests=interests,
                )
            )
            db.flush()
            for s in skill_names:
                db.add(StudentSkill(student_id=user.id, skill_id=skills[s].id))
        students.append(user)
    db.flush()

    if db.scalar(select(Opportunity.id).limit(1)) is None:
        created_opps = []
        now = datetime.now(timezone.utc)
        for i, (title, typ, loc, duration, emp, days, status, req) in enumerate(LISTINGS):
            # Demo decisions are spread over the last hours so the admin's Approved tab has a clear order.
            reviewed = now - timedelta(hours=len(LISTINGS) - i) if status != ListingStatus.pending_approval else None
            opp = Opportunity(
                employer_id=employers[emp].id, title=title, type=typ, location=loc, duration=duration,
                description=(
                    f"{title} at {DEMO_EMPLOYERS[emp][2]}. You will work with an experienced team on real "
                    "tasks, learn on the job and present your results at the end of the program."
                ),
                deadline=date.today() + timedelta(days=days), positions=2, status=status, reviewed_at=reviewed,
                skills=[OpportunitySkill(skill_id=skills[n].id, weight=w) for n, w in req],
            )
            db.add(opp)
            created_opps.append(opp)
        db.flush()
        # A few applications so the employer screens have data in the demo.
        db.add(Application(student_id=students[0].id, opportunity_id=created_opps[0].id, status=ApplicationStatus.under_review))
        db.add(Application(student_id=students[1].id, opportunity_id=created_opps[0].id, status=ApplicationStatus.pending))
        db.add(Application(student_id=students[1].id, opportunity_id=created_opps[2].id, status=ApplicationStatus.shortlisted))

    db.commit()


if __name__ == "__main__":
    with SessionLocal() as session:
        run(session)
    print("Seed data ready.")
    print(f"Demo accounts (password from SEED_PASSWORD): {DEMO_ADMIN[0]}, "
          f"{DEMO_EMPLOYERS[0][0]}, {DEMO_STUDENTS[0][0]}")
