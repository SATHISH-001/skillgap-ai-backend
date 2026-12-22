from app.models.models import User

from .conftest import register


def test_audit_user_detail_and_gaps(client, auth, db_session):
    assert client.get("/api/v1/admin/audit-logs", headers=auth).status_code == 403
    with db_session() as db:
        db.query(User).one().role = "admin"
        db.commit()
    register(client, email="b@example.com")
    with db_session() as db:
        other = db.query(User).filter_by(email="b@example.com").one().id
    assert client.patch(f"/api/v1/admin/users/{other}?active=false", headers=auth).status_code == 200
    assert client.get("/api/v1/admin/audit-logs", headers=auth).json()[0]["action"] == "user.disable"
    assert client.get(f"/api/v1/admin/users/{other}", headers=auth).json()["email"] == "b@example.com"
    assert client.get("/api/v1/admin/analytics/skill-gaps", headers=auth).json() == []
    events = client.get("/api/v1/admin/activity", headers=auth).json()
    assert [e["event_type"] for e in events["items"]].count("USER_REGISTERED") == 2
    assert client.get("/api/v1/admin/dashboard/summary", headers=auth).json()["Suspended students"] == 1
    assert client.get("/api/v1/admin/ai/usage", headers=auth).json()["Errors"] == 0


def test_content_and_reports(client, auth, db_session):
    with db_session() as db:
        db.query(User).one().role = "admin"
        db.commit()
    sid = client.post("/api/v1/admin/skills", headers=auth, json={"canonical_name": "Zig", "category": "lang"}).json()["id"]
    edit = {"canonical_name": "Zig 1", "category": "lang"}
    assert client.put(f"/api/v1/admin/skills/{sid}", headers=auth, json=edit).status_code == 200
    assert client.delete(f"/api/v1/admin/skills/{sid}", headers=auth).status_code == 204
    for name in ("careers", "assessments", "roadmaps", "resumes", "skill-gaps"):
        assert client.get(f"/api/v1/admin/reports/export?report={name}", headers=auth).status_code == 200
    assert client.get("/api/v1/admin/question-bank", headers=auth).status_code == 200
