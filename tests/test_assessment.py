from sqlalchemy import select

from app.models.models import Question, Skill
from tests.conftest import register


def skill_id(db_session, name):
    with db_session() as db:
        return db.scalar(select(Skill.id).where(Skill.canonical_name == name))


def begin(client, h, sid):
    a = client.post("/api/v1/assessments/generate", headers=h, json={"skill_id": sid}).json()
    return client.post(f"/api/v1/assessments/{a['assessment_id']}/start", headers=h).json(), a


def correct_map(db_session, qids):
    with db_session() as db:
        return {q.id: q.correct_index for q in db.scalars(select(Question).where(Question.id.in_(qids)))}


def test_questions_never_contain_answer_keys(client, auth, db_session):
    start, a = begin(client, auth, skill_id(db_session, "Java"))
    assert all("correct_index" not in q and "explanation" not in q for q in start["questions"])
    listed = client.get(f"/api/v1/assessments/{a['assessment_id']}/questions", headers=auth).json()
    assert listed and all(set(q) == {"id", "prompt", "options", "topic", "difficulty"} for q in listed)
    # result is not available before submission
    assert client.get(f"/api/v1/assessments/attempts/{start['attempt_id']}/result", headers=auth).status_code == 409


def test_start_is_idempotent_and_submit_scores_server_side(client, auth, db_session):
    sid = skill_id(db_session, "Python")
    s1, a = begin(client, auth, sid)
    s2 = client.post(f"/api/v1/assessments/{a['assessment_id']}/start", headers=auth).json()
    assert s1["attempt_id"] == s2["attempt_id"] and [q["id"] for q in s1["questions"]] == [q["id"] for q in s2["questions"]]

    keys = correct_map(db_session, [q["id"] for q in s1["questions"]])
    answers = [{"question_id": q, "selected_index": k} for q, k in keys.items()]
    r = client.post(f"/api/v1/assessments/attempts/{s1['attempt_id']}/submit", headers=auth, json={"answers": answers})
    assert r.status_code == 200 and r.json()["score"] == 100 and r.json()["correct"] == r.json()["total"]
    # duplicate submission returns the same final result; cannot be changed
    wrong = [{"question_id": q, "selected_index": (k + 1) % 4} for q, k in keys.items()]
    again = client.post(f"/api/v1/assessments/attempts/{s1['attempt_id']}/submit", headers=auth, json={"answers": wrong}).json()
    assert again["score"] == 100
    skills = {s["name"]: s for s in client.get("/api/v1/skills/me", headers=auth).json()}
    assert skills["Python"]["status"] == "assessed" and skills["Python"]["proficiency"] == 100


def test_rejects_foreign_question_and_other_users_attempt(client, auth, db_session):
    s, _ = begin(client, auth, skill_id(db_session, "Git"))
    bad = client.post(f"/api/v1/assessments/attempts/{s['attempt_id']}/submit", headers=auth, json={"answers": [{"question_id": "nope", "selected_index": 0}]})
    assert bad.status_code == 400
    other, _ = register(client, "b@example.com", "Bala R")
    assert client.post(f"/api/v1/assessments/attempts/{s['attempt_id']}/submit", headers=other, json={"answers": []}).status_code == 404
    assert client.get(f"/api/v1/assessments/attempts/{s['attempt_id']}/result", headers=other).status_code == 404


def test_reassessment_updates_level_and_history(client, auth, db_session):
    sid = skill_id(db_session, "SQL")
    for pick_correct in (False, True):
        s, _ = begin(client, auth, sid)
        keys = correct_map(db_session, [q["id"] for q in s["questions"]])
        ans = [{"question_id": q, "selected_index": k if pick_correct else None} for q, k in keys.items()]
        client.post(f"/api/v1/assessments/attempts/{s['attempt_id']}/submit", headers=auth, json={"answers": ans})
    hist = client.get("/api/v1/assessments/history", headers=auth).json()
    assert sorted(h["score"] for h in hist) == [0, 100]
    assert {s["name"]: s for s in client.get("/api/v1/skills/me", headers=auth).json()}["SQL"]["proficiency"] == 100
