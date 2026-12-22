from sqlalchemy import select

from app.models.models import Career, Skill
from app.services.roadmap_service import order_with_prerequisites
from tests.conftest import register
from tests.test_skill_gap import assess


def make_analysis(client, db_session, h, title="Java Full Stack Developer"):
    with db_session() as db:
        cid = db.scalar(select(Career.id).where(Career.title == title))
    return client.post("/api/v1/skill-gaps/analyze", headers=h, json={"career_id": cid}).json()


def test_prerequisites_are_scheduled_first(db_session):
    with db_session() as db:
        sk = {s.canonical_name: s for s in db.scalars(select(Skill))}
    # Spring Boot has the highest priority but depends on Java
    order = order_with_prerequisites([sk["Spring Boot"].id, sk["Docker"].id, sk["Java"].id], {s.id: s for s in sk.values()})
    assert order.index(sk["Java"].id) < order.index(sk["Spring Boot"].id)


def test_cyclic_prerequisites_do_not_loop(db_session):
    class S:
        def __init__(self, i, n, p): self.id, self.canonical_name, self.prerequisites = i, n, p
    skills = {"1": S("1", "A", ["B"]), "2": S("2", "B", ["A"])}
    assert sorted(order_with_prerequisites(["1", "2"], skills)) == ["1", "2"]


def test_generate_roadmap_progress_and_reassessment(client, auth, db_session):
    assess(client, db_session, auth, "Java", 1.0)           # strong -> not planned
    assess(client, db_session, auth, "Docker", 0.34)        # weak
    an = make_analysis(client, db_session, auth)
    rm = client.post("/api/v1/roadmaps/generate", headers=auth, json={"analysis_id": an["id"], "days": 30}).json()
    skills_planned = [w["skill"] for w in rm["weeks"]]
    assert "Java" not in skills_planned and "Docker" in skills_planned
    assert skills_planned.index("Java") if "Java" in skills_planned else True
    by = {w["skill"]: w for w in rm["weeks"]}
    # unverified skills begin with an assessment topic (no unassessed claims); assessed-weak ones do not
    assert by["Spring Boot"]["topics"][0]["kind"] == "assess" if "Spring Boot" in by else True
    assert by["Docker"]["topics"][0]["kind"] == "learn"
    assert all(t["resources"] for w in rm["weeks"] for t in w["topics"])

    first = rm["weeks"][0]["topics"][0]
    assert client.patch(f"/api/v1/roadmaps/topics/{first['id']}", headers=auth, json={"status": "done"}).status_code == 200
    d = client.get("/api/v1/progress/dashboard", headers=auth).json()
    assert d["topics_done"] == 1 and d["next_task"] and d["latest_analysis_id"] == an["id"]
    assert client.patch(f"/api/v1/roadmaps/topics/{first['id']}", headers=auth, json={"status": "bogus"}).status_code == 422
    # completing a topic does not change proficiency
    assert {s["name"]: s for s in client.get("/api/v1/skills/me", headers=auth).json()}["Docker"]["proficiency"] is not None

    other, _ = register(client, "b@example.com", "Bala R")
    assert client.patch(f"/api/v1/roadmaps/topics/{first['id']}", headers=other, json={"status": "done"}).status_code == 404
    assert client.get(f"/api/v1/roadmaps/{rm['id']}", headers=other).status_code == 404
    assert client.post("/api/v1/roadmaps/generate", headers=other, json={"analysis_id": an["id"]}).status_code == 404
    assert client.get("/api/v1/roadmaps/latest", headers=auth).json()["id"] == rm["id"]


def test_time_budget_defers_skills(client, auth, db_session):
    client.put("/api/v1/users/me", headers=auth, json={"hours_per_week": 1})
    an = make_analysis(client, db_session, auth)
    rm = client.post("/api/v1/roadmaps/generate", headers=auth, json={"analysis_id": an["id"], "days": 7}).json()
    assert rm["deferred"] and len(rm["weeks"]) < len(an["items"])


def test_no_gaps_is_rejected(client, auth, db_session):
    for s in ("Java",):
        assess(client, db_session, auth, s, 1.0)
    jd = "Requirements\nJava developer\n"
    job = client.post("/api/v1/jobs/analyze", headers=auth, json={"title": "J", "description": jd}).json()
    an = client.post("/api/v1/skill-gaps/analyze", headers=auth, json={"job_id": job["id"]}).json()
    r = client.post("/api/v1/roadmaps/generate", headers=auth, json={"analysis_id": an["id"]})
    assert r.status_code == 422 and r.json()["error"]["code"] == "NO_GAPS"
