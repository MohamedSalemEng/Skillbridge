"""UC-27 Manage User Accounts and UC-28 View Platform Statistics (FR-19)."""
from conftest import login, register
from test_api_flow import approved_listing


def users(client, admin, **params):
    r = client.get("/api/admin/users", params=params, headers=admin)
    assert r.status_code == 200, r.text
    return r.json()


def test_list_search_and_filter(client, admin, student, employer):
    register(client, "student", "new@test.com", "Nadia New", verify=False)
    all_users = users(client, admin)
    assert all_users["total"] == 4 and all_users["items"][0]["email"] == "new@test.com"     # newest first
    assert [u["email"] for u in users(client, admin, q="acme")["items"]] == ["emp@test.com"]  # company name
    assert [u["email"] for u in users(client, admin, q="NADIA")["items"]] == ["new@test.com"]
    assert {u["email"] for u in users(client, admin, role="student")["items"]} == {"stu@test.com", "new@test.com"}
    assert [u["email"] for u in users(client, admin, status="unverified")["items"]] == ["new@test.com"]
    assert users(client, admin, q="nobody-like-this")["total"] == 0
    emp = users(client, admin, role="employer")["items"][0]
    assert emp["company_name"] == "Acme" and emp["is_active"] and emp["email_verified"]
    assert client.get("/api/admin/users", params={"role": "boss"}, headers=admin).status_code == 400
    assert client.get("/api/admin/users", headers=student).status_code == 403


def test_suspend_reactivate_delete(client, admin, student, employer):
    stu_id = client.get("/api/auth/me", headers=student).json()["id"]
    r = client.post(f"/api/admin/users/{stu_id}/suspend", headers=admin)
    assert r.status_code == 200 and r.json()["is_active"] is False
    assert client.get("/api/students/me", headers=student).status_code == 401           # open session ends at once
    r = client.post("/api/auth/login", json={"email": "stu@test.com", "password": "Passw0rd!"})
    assert r.status_code == 403 and r.json()["detail"] == "This account is suspended"     # UC-02 flow 3b
    assert users(client, admin, status="suspended")["total"] == 1

    assert client.post(f"/api/admin/users/{stu_id}/reactivate", headers=admin).json()["is_active"] is True
    student = login(client, "stu@test.com")

    oid = approved_listing(client, employer, admin)
    client.post("/api/applications", json={"opportunity_id": oid}, headers=student)
    emp_id = client.get("/api/auth/me", headers=employer).json()["id"]
    assert client.delete(f"/api/admin/users/{emp_id}", headers=admin).status_code == 204
    assert client.get(f"/api/opportunities/{oid}", headers=student).status_code == 404     # their listing went too
    assert client.get("/api/applications/me", headers=student).json() == []
    assert client.delete(f"/api/admin/users/{emp_id}", headers=admin).status_code == 404   # flow 6a


def test_admins_are_protected(client, admin):
    me = client.get("/api/auth/me", headers=admin).json()["id"]
    for action in ("suspend", "reactivate"):
        r = client.post(f"/api/admin/users/{me}/{action}", headers=admin)
        assert r.status_code == 403 and r.json()["detail"] == "Administrator accounts cannot be changed here"
    assert client.delete(f"/api/admin/users/{me}", headers=admin).status_code == 403


def test_platform_statistics(client, admin, student, employer):
    approved_listing(client, employer, admin)
    approved_listing(client, employer, admin, title="Second")
    from test_api_flow import listing_body
    client.post("/api/opportunities", json=listing_body(client, employer, title="Waiting"), headers=employer)
    r = client.get("/api/admin/stats", headers=admin)
    assert r.status_code == 200
    s = r.json()
    assert (s["students"], s["employers"], s["pending_listings"], s["approved_listings"]) == (1, 1, 1, 2)
    assert s["new_users_30_days"] == 3 and s["suspended_users"] == 0 and s["unverified_users"] == 0
    assert s["applications"] == 0 and set(s["applications_by_status"]) == {"pending", "under_review", "shortlisted", "accepted", "rejected"}
    assert client.get("/api/admin/stats", headers=employer).status_code == 403
