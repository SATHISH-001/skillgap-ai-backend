import pymupdf as fitz

from tests.conftest import register


def make_pdf(text: str) -> bytes:
    doc = fitz.open()
    doc.new_page().insert_text((72, 72), text)
    return doc.tobytes()


def upload(client, h, data, name="cv.pdf"):
    return client.post("/api/v1/resumes/upload", headers=h, files={"file": (name, data, "application/pdf")})


def test_upload_analyze_confirm_and_isolation(client, auth):
    r = upload(client, auth, make_pdf("Skills: Python, FastAPI, Docker and Git"))
    assert r.status_code == 201
    rid = r.json()["id"]
    found = client.post(f"/api/v1/resumes/{rid}/analyze", headers=auth).json()["skills"]
    names = {s["name"] for s in found}
    assert {"Python", "FastAPI", "Docker", "Git"} <= names and all(s["status"] == "unverified" for s in found)

    ids = [s["skill_id"] for s in found]
    mine = client.put("/api/v1/skills/me/declared", headers=auth, json={"skill_ids": ids}).json()
    assert all(s["status"] == "unverified" and s["proficiency"] is None for s in mine)

    other, _ = register(client, "b@example.com", "Bala R")
    assert client.get(f"/api/v1/resumes/{rid}", headers=other).status_code == 404
    assert client.post(f"/api/v1/resumes/{rid}/analyze", headers=other).status_code == 404
    assert client.delete(f"/api/v1/resumes/{rid}", headers=other).status_code == 404
    assert client.delete(f"/api/v1/resumes/{rid}", headers=auth).status_code == 204


def test_rejects_non_pdf_and_oversize(client, auth, monkeypatch):
    assert upload(client, auth, b"not a pdf at all").status_code == 400
    assert upload(client, auth, b"%PDF-1.4 garbage").status_code == 400
    from app.core.config import settings
    monkeypatch.setattr(settings, "MAX_UPLOAD_SIZE_MB", 0)
    assert upload(client, auth, make_pdf("hello")).json()["error"]["code"] == "RESUME_INVALID"


def test_unsafe_filename_is_sanitised(client, auth):
    r = upload(client, auth, make_pdf("Python"), name="../../etc/passwd")
    assert r.status_code == 201 and "/" not in r.json()["filename"] and r.json()["filename"].endswith(".pdf")


def test_realistic_resume_extracts_many_skills(client, auth):
    text = ("TECHNICAL SKILLS\n• Languages: Java, C++, Python, JavaScript\n• Frameworks: Spring Boot, Node.js, MongoDB\n"
            "• Tools: Git, Docker, MySQL\nPROJECTS\nBuilt a shop using React.js and REST API")
    rid = upload(client, auth, make_pdf(text)).json()["id"]
    d = client.post(f"/api/v1/resumes/{rid}/analyze", headers=auth).json()
    names = {s["name"] for s in d["skills"]}
    assert {"Java", "C++", "Python", "JavaScript", "Spring Boot", "Node.js", "MongoDB", "Git", "Docker", "SQL", "React", "REST APIs"} <= names
    assert d["text_length"] > 0 and d["catalogue_size"] > 16


def test_empty_catalogue_gives_clear_error_and_autoseed(client, auth, db_session):
    from sqlalchemy import delete
    from app.models.models import Skill, Career, CareerSkill, Assessment, Question, Resource
    from app.utils.seeding import ensure_seeded
    rid = upload(client, auth, make_pdf("Python and Docker")).json()["id"]
    with db_session() as db:
        for m in (Question, Assessment, Resource, CareerSkill, Career, Skill):
            db.execute(delete(m))
        db.commit()
    r = client.post(f"/api/v1/resumes/{rid}/analyze", headers=auth)
    assert r.status_code == 503 and r.json()["error"]["code"] == "CATALOGUE_EMPTY"
    with db_session() as db:
        assert ensure_seeded(db) is True and ensure_seeded(db) is False
    assert client.post(f"/api/v1/resumes/{rid}/analyze", headers=auth).json()["skills"]
