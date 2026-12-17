"""UC-08 Upload CV (FR-10): PDF only, 5 MB at most, replaces the earlier file, private to the student and
the employers they applied to."""
from conftest import login, register
from test_api_flow import approved_listing

PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


def upload(client, headers, data=PDF, name="Mariam Adel CV.pdf", ctype="application/pdf"):
    return client.put("/api/students/me/cv", files={"file": (name, data, ctype)}, headers=headers)


def test_upload_replace_and_remove(client, student):
    assert client.get("/api/students/me", headers=student).json()["cv"] is None
    r = upload(client, student)
    assert r.status_code == 200, r.text
    assert r.json()["filename"] == "Mariam Adel CV.pdf" and r.json()["size"] == len(PDF)
    assert client.get("/api/students/me", headers=student).json()["cv"]["filename"] == "Mariam Adel CV.pdf"

    f = client.get("/api/students/me/cv", headers=student)
    assert f.status_code == 200 and f.content == PDF
    assert f.headers["content-type"] == "application/pdf" and f.headers["x-content-type-options"] == "nosniff"

    newer = PDF + b"% second version\n"
    assert upload(client, student, newer, name="C:\\Users\\me\\cv-2026").json()["filename"] == "cv-2026.pdf"
    assert client.get("/api/students/me/cv", headers=student).content == newer   # replaced, not added

    assert client.delete("/api/students/me/cv", headers=student).status_code == 204
    assert client.get("/api/students/me/cv", headers=student).status_code == 404
    assert client.delete("/api/students/me/cv", headers=student).status_code == 404


def test_upload_rules(client, student, employer):
    assert upload(client, student, b"").status_code == 400
    r = upload(client, student, b"PK\x03\x04 a word file", name="cv.docx")
    assert r.status_code == 400 and r.json()["detail"] == "Only PDF files can be uploaded"
    assert upload(client, student, b"<html>%PDF-</html>", name="cv.pdf").status_code == 400   # name alone is not enough
    big = PDF + b"0" * (5 * 1024 * 1024)
    r = upload(client, student, big)
    assert r.status_code == 400 and "5 MB" in r.json()["detail"]
    assert upload(client, employer).status_code == 403
    assert client.put("/api/students/me/cv", files={"file": ("cv.pdf", PDF, "application/pdf")}).status_code == 401


def test_only_the_employers_applied_to_can_open_it(client, employer, student, admin):
    upload(client, student)
    oid = approved_listing(client, employer, admin)
    app_id = client.post("/api/applications", json={"opportunity_id": oid}, headers=student).json()["id"]

    row = client.get(f"/api/opportunities/{oid}/applications", headers=employer).json()[0]
    assert row["has_cv"] is True
    r = client.get(f"/api/applications/{app_id}/cv", headers=employer)
    assert r.status_code == 200 and r.content == PDF
    assert client.get(f"/api/applications/{app_id}/cv", headers=student).status_code == 200

    register(client, "employer", "other@test.com", "Other", company="Other Co")
    assert client.get(f"/api/applications/{app_id}/cv", headers=login(client, "other@test.com")).status_code == 404
    register(client, "student", "nosy@test.com", "Nosy")
    assert client.get(f"/api/applications/{app_id}/cv", headers=login(client, "nosy@test.com")).status_code == 404

    client.delete("/api/students/me/cv", headers=student)
    assert client.get(f"/api/opportunities/{oid}/applications", headers=employer).json()[0]["has_cv"] is False
    r = client.get(f"/api/applications/{app_id}/cv", headers=employer)
    assert r.status_code == 404 and r.json()["detail"] == "This applicant has not uploaded a CV"


def test_cv_is_not_in_the_public_portfolio(client, student):
    upload(client, student)
    slug = client.put("/api/portfolio/visibility", json={"public": True}, headers=student).json()["portfolio_slug"]
    pub = client.get(f"/api/portfolio/public/{slug}").json()
    assert "cv" not in pub and "%PDF" not in str(pub)
