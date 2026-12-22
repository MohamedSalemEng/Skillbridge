"""Defect D-02, found by TC-30: a database outage must be answered as JSON like every other error (NFR-R2)."""
from sqlalchemy.exc import OperationalError

from app.db import get_db
from app.main import app


def test_database_outage_is_a_json_503(client):
    def down():
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))
    app.dependency_overrides[get_db] = down
    try:
        r = client.get("/api/opportunities", headers={"Authorization": "Bearer x"})
    finally:
        app.dependency_overrides.pop(get_db)
    assert r.status_code == 503 and "Nothing was saved" in r.json()["detail"]
    assert "connection refused" not in r.text       # no internal details reach the client
