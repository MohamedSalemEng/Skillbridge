"""Scripted walkthrough of the main flows in a real browser (also takes screenshots)."""
import sys
from playwright.sync_api import sync_playwright, expect

BASE = "http://127.0.0.1:5173"
PW = "Demo12345!"
SHOTS = "/home/claude/shots"


def login(page, email):
    page.goto(f"{BASE}/login")
    page.get_by_label("Email").fill(email)
    page.get_by_label("Password").fill(PW)
    page.get_by_role("button", name="Log in").click()


with sync_playwright() as p:
    browser = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)

    page.goto(BASE)
    page.screenshot(path=f"{SHOTS}/01_landing.png")

    # ---- student: login, dashboard, browse, details, apply ----
    login(page, "student2@skillbridge-demo.com")
    expect(page.get_by_role("heading", name="Welcome, Youssef")).to_be_visible()
    page.screenshot(path=f"{SHOTS}/02_student_dashboard.png", full_page=True)

    page.get_by_role("link", name="Opportunities").first.click()
    expect(page.get_by_role("heading", name="Opportunities")).to_be_visible()
    page.get_by_label("Search").fill("python")
    page.get_by_role("button", name="Apply filters").click()
    expect(page.get_by_text("Machine Learning Project")).to_be_visible()
    page.screenshot(path=f"{SHOTS}/03_student_browse.png", full_page=True)

    page.get_by_role("link", name="Machine Learning Project").first.click()
    expect(page.get_by_role("button", name="Apply now")).to_be_enabled()
    page.screenshot(path=f"{SHOTS}/04_student_details.png", full_page=True)
    page.get_by_role("button", name="Apply now").click()
    expect(page.get_by_role("heading", name="My applications")).to_be_visible()
    expect(page.get_by_text("Machine Learning Project")).to_be_visible()
    page.screenshot(path=f"{SHOTS}/05_student_applications.png")

    # applying again is blocked in the UI
    page.get_by_role("link", name="View").first.click()
    expect(page.get_by_role("button", name="Already applied")).to_be_disabled()

    # ---- profile: add a skill ----
    page.get_by_role("link", name="Profile").first.click()
    page.get_by_label("Search skills").fill("Pandas")
    page.get_by_role("button", name="Add Pandas").click()
    expect(page.get_by_role("button", name="Remove Pandas")).to_be_visible()
    page.screenshot(path=f"{SHOTS}/06_student_profile.png", full_page=True)
    page.get_by_role("button", name="Log out").click()

    # ---- employer: post a listing ----
    login(page, "employer1@skillbridge-demo.com")
    page.get_by_role("link", name="Post opportunity").first.click()
    page.get_by_role("button", name="Submit for approval").click()
    expect(page.get_by_text("Title is required")).to_be_visible()  # validation feedback
    page.get_by_label("Title").fill("E2E Test Role")
    page.get_by_label("Location").fill("Cairo")
    page.get_by_label("Duration").fill("2 months")
    page.get_by_label("Application deadline").fill("2027-03-01")
    page.get_by_label("Description").fill("Created by the scripted walkthrough.")
    page.get_by_label("Search skills").fill("Pandas")
    page.get_by_role("button", name="Add Pandas").click()
    page.screenshot(path=f"{SHOTS}/07_employer_post.png", full_page=True)
    page.get_by_role("button", name="Submit for approval").click()
    expect(page.get_by_role("heading", name="My listings")).to_be_visible()
    expect(page.get_by_text("E2E Test Role")).to_be_visible()
    expect(page.get_by_text("Pending approval").first).to_be_visible()
    page.screenshot(path=f"{SHOTS}/08_employer_listings.png", full_page=True)

    # applicants + status change
    page.get_by_role("link", name="Applicants").first.click()
    expect(page.get_by_role("heading", name="Applicants")).to_be_visible()
    page.screenshot(path=f"{SHOTS}/09_employer_applicants.png", full_page=True)
    page.get_by_role("button", name="Log out").click()

    # ---- role guard: a student cannot open the employer area ----
    login(page, "student1@skillbridge-demo.com")
    expect(page.get_by_role("heading", name="Welcome, Mariam")).to_be_visible()
    page.goto(f"{BASE}/employer/listings")
    expect(page).to_have_url(f"{BASE}/student")
    page.get_by_role("button", name="Log out").click()

    # ---- admin: approve ----
    login(page, "admin@skillbridge-demo.com")
    expect(page.get_by_role("heading", name="Listing moderation")).to_be_visible()
    card = page.locator("section", has_text="E2E Test Role")
    card.get_by_role("button", name="Preview").click()
    page.screenshot(path=f"{SHOTS}/10_admin_listings.png", full_page=True)
    card.get_by_role("button", name="Approve").click()
    expect(page.get_by_text("approved. Students can now see it.")).to_be_visible()

    print("PAGE ERRORS:", errors if errors else "none")
    print("WALKTHROUGH OK")
    browser.close()
