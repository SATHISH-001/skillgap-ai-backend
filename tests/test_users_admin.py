import pymupdf as fitz
from sqlalchemy import select

from app.core.security import hash_password
from app.models.models import Career, Profile, Resume, User
from tests.conftest import register


def test_profile_update_and_target_validation(client, auth, db_session):
    with db_session() as db:
        cid = db.scalar(select(Career.id))
    u = client.put("/api/v1/users/me", headers=auth, json={"education": "B.E. CSE", "hours_per_week": 12, "interests": ["DevOps"], "target_career_id": cid}).json()
    assert u["profile"]["hours_per_week"] == 12 and u["profile"]["target_career_id"] == cid
    assert client.put("/api/v1/users/me", headers=auth, json={"hours_per_week": 0}).status_code == 422
    assert client.put("/api/v1/users/me", headers=auth, json={"target_career_id": "missing"}).status_code == 404


def test_admin_endpoints_require_admin(client, auth, db_session):
    assert client.get("/api/v1/admin/users", headers=auth).status_code == 403
    with db_session() as db:
        a = User(name="Admin", email="admin@example.com", password_hash=hash_password("Passw0rdX"), role="admin")
        a.profile = Profile(interests=[])
        db.add(a)
        db.commit()
    tok = client.post("/api/v1/auth/login", json={"email": "admin@example.com", "password": "Passw0rdX"}).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    assert client.get("/api/v1/admin/users", headers=h).status_code == 200
    sid = client.post("/api/v1/admin/skills", headers=h, json={"canonical_name": "Elixir", "aliases": ["elixir"]}).json()["id"]
    assert client.post("/api/v1/admin/skills", headers=h, json={"canonical_name": "Elixir"}).status_code == 409
    aid = client.post("/api/v1/admin/assessments", headers=h, json={"skill_id": sid, "title": "Elixir basics"}).json()["id"]
    bad = client.post("/api/v1/admin/questions", headers=h, json={"assessment_id": aid, "prompt": "Pick one?", "options": ["a", "b"], "correct_index": 5})
    assert bad.status_code == 422
    assert client.post("/api/v1/admin/questions", headers=h, json={"assessment_id": aid, "prompt": "Pick one?", "options": ["a", "b"], "correct_index": 1}).status_code == 201


def test_delete_account_removes_everything(client, auth, db_session):
    doc = fitz.open(); doc.new_page().insert_text((72, 72), "Python"); data = doc.tobytes()
    client.post("/api/v1/resumes/upload", headers=auth, files={"file": ("cv.pdf", data, "application/pdf")})
    with db_session() as db:
        path = db.scalar(select(Resume.private_path))
    import os
    assert os.path.exists(path)
    assert client.delete("/api/v1/users/me", headers=auth).status_code == 204
    assert not os.path.exists(path)
    assert client.get("/api/v1/users/me", headers=auth).status_code == 401
    with db_session() as db:
        assert db.scalar(select(User).where(User.email == "a@example.com")) is None


def test_health_and_phase2_stubs(client, auth):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/api/v1/chatbot/history", headers=auth).status_code == 200
    assert client.get("/api/v1/notifications", headers=auth).json() == []
