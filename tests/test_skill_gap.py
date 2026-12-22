from sqlalchemy import select

from app.models.models import Career, Question, Skill
from tests.conftest import register


def career_id(db_session, title):
    with db_session() as db:
        return db.scalar(select(Career.id).where(Career.title == title))


def assess(client, db_session, h, skill, fraction):
    """Take an assessment answering `fraction` of questions correctly."""
    with db_session() as db:
        sid = db.scalar(select(Skill.id).where(Skill.canonical_name == skill))
    a = client.post("/api/v1/assessments/generate", headers=h, json={"skill_id": sid}).json()
    s = client.post(f"/api/v1/assessments/{a['assessment_id']}/start", headers=h).json()
    with db_session() as db:
        keys = {q.id: q.correct_index for q in db.scalars(select(Question).where(Question.id.in_([x["id"] for x in s["questions"]])))}
    n_right = round(len(keys) * fraction)
    ans = [{"question_id": q, "selected_index": k if i < n_right else (k + 1) % 4} for i, (q, k) in enumerate(keys.items())]
    return client.post(f"/api/v1/assessments/attempts/{s['attempt_id']}/submit", headers=h, json={"answers": ans}).json()


def test_unassessed_analysis_has_no_readiness(client, auth, db_session):
    cid = career_id(db_session, "Java Full Stack Developer")
    a = client.post("/api/v1/skill-gaps/analyze", headers=auth, json={"career_id": cid}).json()
    assert a["readiness"] is None and a["coverage"] == 0
    assert {i["status"] for i in a["items"]} == {"unverified"}


def test_partial_assessment_and_declared_skills(client, auth, db_session):
    cid = career_id(db_session, "Python Backend Developer")
    with db_session() as db:
        git = db.scalar(select(Skill.id).where(Skill.canonical_name == "Git"))
        docker = db.scalar(select(Skill.id).where(Skill.canonical_name == "Docker"))
    client.put("/api/v1/skills/me/declared", headers=auth, json={"skill_ids": [git]})
    client.post("/api/v1/skills/me/not-learned", headers=auth, json={"skill_id": docker})
    assess(client, db_session, auth, "Python", 1.0)
    a = client.post("/api/v1/skill-gaps/analyze", headers=auth, json={"career_id": cid}).json()
    by = {i["name"]: i for i in a["items"]}
    assert by["Python"]["status"] == "strong" and by["Python"]["assessed"] == 100
    assert by["Git"]["status"] == "unverified" and by["Git"]["evidence_source"].startswith("self-declared")
    assert by["Docker"]["status"] == "missing" and by["Docker"]["evidence_source"] == "confirmed not learned"
    assert a["coverage"] == 25 and a["readiness"] == 100   # Python weight 25 of 100; readiness only on assessed skills


def test_latest_history_and_authorization(client, auth, db_session):
    cid = career_id(db_session, "DevOps Engineer")
    assert client.get("/api/v1/skill-gaps/latest", headers=auth).json() is None
    a = client.post("/api/v1/skill-gaps/analyze", headers=auth, json={"career_id": cid}).json()
    assert client.get("/api/v1/skill-gaps/latest", headers=auth).json()["id"] == a["id"]
    assert len(client.get("/api/v1/skill-gaps/history", headers=auth).json()) == 1
    other, _ = register(client, "b@example.com", "Bala R")
    assert client.get(f"/api/v1/skill-gaps/{a['id']}", headers=other).status_code == 404
    assert client.post("/api/v1/skill-gaps/analyze", headers=auth, json={}).status_code == 422


def test_job_description_flow(client, auth):
    jd = "Requirements\nStrong Python and FastAPI experience\nSQL knowledge\nNice to have\nDocker exposure\n"
    job = client.post("/api/v1/jobs/analyze", headers=auth, json={"title": "Backend Dev", "description": jd}).json()
    assert {s["name"] for s in job["skills"]} == {"Python", "FastAPI", "SQL", "Docker"}
    a = client.post("/api/v1/skill-gaps/analyze", headers=auth, json={"job_id": job["id"]}).json()
    assert a["target_type"] == "job" and len(a["items"]) == 4
    other, _ = register(client, "b@example.com", "Bala R")
    assert client.post("/api/v1/skill-gaps/analyze", headers=other, json={"job_id": job["id"]}).status_code == 404
