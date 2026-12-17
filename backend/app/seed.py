"""Demo and reference data. Run with:  python -m app.seed

Creates the shared skill list (needed by the app) and, for the demonstration only,
an administrator, two employers, two students and some listings and applications.
Safe to run more than once. All demo accounts use the password SEED_PASSWORD from the environment.
"""
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .config import get_settings
from .db import SessionLocal
from .enums import ApplicationStatus, InterviewMode, InterviewStatus, ListingStatus, OpportunityType, Role
from .careers_data import seed_careers
from .models import (
    Interview,
    InterviewEvent,
    InterviewSlot,
    Notification,
    PerformanceFeedback,
    Review,
    Career,
    Certificate,
    Experience,
    LearningGoal,
    PortfolioProject,
    SkillLevelChange,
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
     "Become a backend engineer", "Web development, databases",
     [("Python", 3), ("SQL", 2), ("Git", 2), ("REST APIs", 2)]),
    ("student2@skillbridge-demo.com", "Youssef Samir", "Ain Shams University", "Information Systems", 2026,
     "Work in data analytics", "Data, dashboards", [("Excel", 3), ("SQL", 2), ("Power BI", 2)]),
]

# title, type, location, duration, employer index, days until deadline, status, [(skill, weight[, minimum level])]
LISTINGS = [
    ("Backend Developer Intern", OpportunityType.internship, "Cairo", "3 months", 0, 40, ListingStatus.approved,
     [("Python", 5, 3), ("FastAPI", 4, 2), ("SQL", 4, 2), ("Git", 2), ("Docker", 1)]),
    ("Frontend Developer Intern", OpportunityType.internship, "Remote", "2 months", 0, 30, ListingStatus.approved,
     [("React", 5), ("TypeScript", 4), ("HTML", 2), ("CSS", 2), ("Tailwind CSS", 2)]),
    ("Data Analyst Intern", OpportunityType.internship, "Alexandria", "3 months", 1, 25, ListingStatus.approved,
     [("SQL", 5, 3), ("Excel", 3, 2), ("Power BI", 4, 2), ("Data Analysis", 4)]),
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
    seed_careers(db)  # career roadmaps (FR-35); adds the extra skills they need

    def get_or_create_user(email: str, name: str, role: Role) -> tuple[User, bool]:
        user = db.scalar(select(User).where(User.email == email))
        if user:
            if user.email_verified_at is None:  # demo accounts are always verified (FR-05)
                user.email_verified_at = func.now()
            return user, False
        user = User(email=email, full_name=name, role=role, password_hash=pw_hash, email_verified_at=func.now())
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
            for s, level in skill_names:
                db.add(StudentSkill(student_id=user.id, skill_id=skills[s].id, level=level))
                db.add(SkillLevelChange(student_id=user.id, skill_id=skills[s].id, level=level))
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
                skills=[OpportunitySkill(skill_id=skills[r[0]].id, weight=r[1], min_level=r[2] if len(r) > 2 else 1)
                        for r in req],
            )
            db.add(opp)
            created_opps.append(opp)
        db.flush()
        # A few applications so the employer screens have data in the demo.
        db.add(Application(student_id=students[0].id, opportunity_id=created_opps[0].id, status=ApplicationStatus.under_review))
        db.add(Application(student_id=students[1].id, opportunity_id=created_opps[0].id, status=ApplicationStatus.pending))
        db.add(Application(student_id=students[1].id, opportunity_id=created_opps[2].id, status=ApplicationStatus.shortlisted))

        # Finished placements for the workplace-review demo (FR-30):
        # student1 can review the Frontend internship now (accepted 45 days ago, the 30-day wait is over);
        # student2 already reviewed two finished projects, so both companies show a rating.
        def accepted(student, opp, days_ago):
            a = Application(student_id=student.id, opportunity_id=opp.id, status=ApplicationStatus.accepted,
                            created_at=now - timedelta(days=days_ago + 10),  # applied 10 days before acceptance
                            accepted_at=now - timedelta(days=days_ago))
            db.add(a)
            return a

        accepted(students[0], created_opps[1], 45)
        qa = accepted(students[1], created_opps[4], 40)      # 1 month project, finished 10 days ago
        ml = accepted(students[1], created_opps[3], 50)      # 6 weeks project, finished 8 days ago
        db.flush()
        db.add(Review(application_id=qa.id, employer_id=created_opps[4].employer_id, rating=4, would_recommend=True,
                      comment="Clear test plans and a mentor who reviewed my bug reports every day. "
                              "The project was short but I learned a lot about writing good test cases."))
        db.add(Review(application_id=ml.id, employer_id=created_opps[3].employer_id, rating=5, would_recommend=True,
                      comment="Real data, weekly feedback and a final presentation to the team. "
                              "Best project I have worked on so far."))

    _demo_growth(db, students[0], skills)
    _demo_hiring(db, students)
    db.commit()


def _demo_growth(db: Session, student: User, skills: dict) -> None:
    """Part A demo data for student1, added once: Python grew over three months, a target career,
    a learning goal and a few CV items."""
    profile = db.get(StudentProfile, student.id)
    if profile is None or profile.career_id is not None:
        return
    now = datetime.now(timezone.utc)
    py = skills["Python"].id
    db.execute(delete(SkillLevelChange).where(SkillLevelChange.student_id == student.id, SkillLevelChange.skill_id == py))
    for level, days_ago in ((1, 120), (2, 60), (3, 12)):
        db.add(SkillLevelChange(student_id=student.id, skill_id=py, level=level, changed_at=now - timedelta(days=days_ago)))
    profile.career_id = db.scalar(select(Career.id).where(Career.name == "Backend Developer"))
    db.add(LearningGoal(student_id=student.id, skill_id=skills["FastAPI"].id, target_level=2,
                        target_date=date.today() + timedelta(days=30)))
    db.add(PortfolioProject(
        student_id=student.id, title="University course registration API",
        description="REST API for registering in courses, with login, waiting lists and a PostgreSQL database.",
        skills_used="Python, FastAPI, PostgreSQL, Git", link="https://github.com/example/course-api",
        start_date=date(2026, 3, 1), end_date=date(2026, 5, 30)))
    db.add(Certificate(student_id=student.id, name="SQL (Intermediate)", issuer="HackerRank",
                       issued_on=date(2026, 6, 10)))
    db.add(Experience(student_id=student.id, role="Teaching Assistant, Programming 1", organization="Cairo University",
                      start_date=date(2025, 10, 1), end_date=date(2026, 6, 30),
                      description="Ran weekly Python lab sessions for 40 first-year students and graded assignments."))


def _demo_hiring(db: Session, students: list[User]) -> None:
    """Part B demo data, added once: interview invitations on the Backend internship, and performance
    feedback for student2's finished Machine Learning project (shown on their portfolio)."""
    if db.scalar(select(Interview.id).limit(1)) is not None:
        return

    def application(student: User, title: str) -> Application | None:
        return db.scalar(
            select(Application).join(Opportunity, Opportunity.id == Application.opportunity_id)
            .where(Application.student_id == student.id, Opportunity.title == title)
        )

    def at(days: int, hour: int) -> datetime:
        d = date.today() + timedelta(days=days)
        return datetime(d.year, d.month, d.day, hour - 2, 0, tzinfo=timezone.utc)  # Cairo time (UTC+2)

    s1, s2 = students[0], students[1]
    a1 = application(s1, "Backend Developer Intern")
    if a1:  # student1 has three times to choose from
        i = Interview(application_id=a1.id, mode=InterviewMode.online, location="https://meet.google.com/abc-defg-hij",
                      duration_minutes=45, note="A technical chat about Python and SQL, then questions about the team.",
                      status=InterviewStatus.proposed,
                      slots=[InterviewSlot(starts_at=at(3, 11)), InterviewSlot(starts_at=at(4, 14)), InterviewSlot(starts_at=at(6, 10))],
                      events=[InterviewEvent(actor="employer", action="invited", detail="3 time slot(s) offered")])
        db.add(i)
        db.add(Notification(user_id=s1.id, text="NileTech Solutions invited you to an interview for Backend Developer Intern. Pick a time.",
                            link="/student/interviews"))
    a2 = application(s2, "Backend Developer Intern")
    if a2:  # student2 already confirmed a time
        db.add(Interview(application_id=a2.id, mode=InterviewMode.in_person, location="NileTech Solutions, 12 Tahrir St., Cairo",
                         duration_minutes=60, status=InterviewStatus.confirmed, scheduled_at=at(2, 13),
                         slots=[InterviewSlot(starts_at=at(2, 13)), InterviewSlot(starts_at=at(5, 13))],
                         events=[InterviewEvent(actor="employer", action="invited", detail="2 time slot(s) offered"),
                                 InterviewEvent(actor="student", action="confirmed", detail=at(2, 13).isoformat())]))
    ml = application(s2, "Machine Learning Project")
    if ml:
        db.add(PerformanceFeedback(
            application_id=ml.id, employer_id=ml.opportunity.employer_id, student_id=s2.id,
            rating=5, technical=4, communication=5, teamwork=5, reliability=5, would_rehire=True, visible=True,
            strengths="Cleaned a messy dataset on his own, explained every modelling choice clearly and "
                      "delivered each weekly milestone on time.",
            improvements="Could write more automated tests for the data pipeline.",
        ))
        db.add(Notification(user_id=s2.id, text="DataWave Analytics left feedback on your work in Machine Learning Project.",
                            link="/student/cv#feedback"))


if __name__ == "__main__":
    with SessionLocal() as session:
        run(session)
    print("Seed data ready.")
    print(f"Demo accounts (password from SEED_PASSWORD): {DEMO_ADMIN[0]}, "
          f"{DEMO_EMPLOYERS[0][0]}, {DEMO_STUDENTS[0][0]}")
