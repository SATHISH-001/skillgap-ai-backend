import re

from sqlalchemy import select

from app.models.models import Resource
from tests.conftest import register
from tests.test_roadmap import make_analysis
from tests.test_skill_gap import assess


def ask(client, h, text):
    r = client.post("/api/v1/chatbot/message", headers=h, json={"message": text})
    assert r.status_code == 200, r.text
    return r.json()


def test_requires_auth_and_validates(client, auth):
    assert client.post("/api/v1/chatbot/message", json={"message": "hi"}).status_code == 401
    assert client.post("/api/v1/chatbot/message", headers=auth, json={"message": ""}).status_code == 422
    assert client.post("/api/v1/chatbot/message", headers=auth, json={"message": "x" * 1001}).status_code == 422


def test_greeting_and_unknown_do_not_invent(client, auth):
    assert "learning assistant" in ask(client, auth, "hello")["message"]
    r = ask(client, auth, "who won the cricket world cup?")
    assert "can't answer that" in r["message"] and r["sources"] == [] and r["suggestions"]


def test_no_analysis_yet(client, auth):
    assert "haven't run a skill analysis" in ask(client, auth, "what are my weak skills?")["message"]
    assert "target role" in ask(client, auth, "what should I learn next?")["message"]


def test_gaps_readiness_and_next_use_real_data(client, auth, db_session):
    assess(client, db_session, auth, "Java", 1.0)
    make_analysis(client, db_session, auth)
    gaps = ask(client, auth, "How is my readiness?")["message"]
    assert "readiness is 100%" in gaps and "unverified, not scored as zero" in gaps and "Top priorities" in gaps
    nxt = ask(client, auth, "What should I learn next?")["message"]
    assert "don't have a roadmap" in nxt
    an = client.get("/api/v1/skill-gaps/latest", headers=auth).json()
    client.post("/api/v1/roadmaps/generate", headers=auth, json={"analysis_id": an["id"]})
    assert "next roadmap task" in ask(client, auth, "what should I learn next?")["message"]
    assert "Weeks" in ask(client, auth, "show my roadmap")["message"] or "Week 1" in ask(client, auth, "show my roadmap")["message"]


def test_links_come_only_from_the_resource_table(client, auth, db_session):
    r = ask(client, auth, "Give me resources for Docker and Python")
    assert r["sources"]
    with db_session() as db:
        known = set(db.scalars(select(Resource.url)))
    assert {s["url"] for s in r["sources"]} <= known
    assert not re.search(r"https?://", r["message"])


def test_skill_overview_prereq_and_retrieval(client, auth):
    o = ask(client, auth, "How do I learn Spring Boot?")
    assert "Prerequisites: Java" in o["message"] and "REST controllers" in o["message"]
    assert "Before Spring Boot, learn: Java" in ask(client, auth, "what should I know before Spring Boot?")["message"]
    assert "Spring Boot" in ask(client, auth, "explain dependency injection")["message"]
    assert "Practice for Docker" in ask(client, auth, "project ideas for Docker")["message"]


def test_history_persists_clears_and_is_private(client, auth):
    ask(client, auth, "hi")
    h = client.get("/api/v1/chatbot/history", headers=auth).json()
    assert [m["role"] for m in h] == ["user", "assistant"]
    other, _ = register(client, "b@example.com", "Bala R")
    assert client.get("/api/v1/chatbot/history", headers=other).json() == []
    assert client.delete("/api/v1/chatbot/history", headers=auth).status_code == 204
    assert client.get("/api/v1/chatbot/history", headers=auth).json() == []


def test_gemini_is_optional_and_guarded(client, auth, monkeypatch):
    from app.ai import gemini_client
    monkeypatch.setattr(gemini_client, "is_configured", lambda: True)
    monkeypatch.setattr(gemini_client, "generate", lambda facts, q: "Try this course https://evil.example/x")  # invented link
    assert "evil.example" not in ask(client, auth, "resources for Docker")["message"]
    monkeypatch.setattr(gemini_client, "generate", lambda facts, q: None)  # provider failure -> fallback
    assert "curated resources" in ask(client, auth, "resources for Docker")["message"]
    monkeypatch.setattr(gemini_client, "generate", lambda facts, q: "Docker is worth learning step by step.")
    assert ask(client, auth, "resources for Docker")["message"] == "Docker is worth learning step by step."
