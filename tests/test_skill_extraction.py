from sqlalchemy import select

from app.ai.job_analyzer import analyze_job
from app.ai.skill_extractor import extract_skills
from app.models.models import Skill


def names(found):
    return {f.skill.canonical_name for f in found}


def test_alias_normalisation_and_boundaries(db_session):
    with db_session() as db:
        skills = list(db.scalars(select(Skill)))
    text = "Built REST APIs with springboot and ReactJS. Used PostgreSQL, Dockerfile, Node.js. Contact: me@x.com 98765 43210"
    got = names(extract_skills(text, skills, allow_fuzzy=False))
    assert {"Spring Boot", "React", "SQL", "Docker", "REST APIs"} <= got
    assert "JavaScript" not in got  # 'Node.js' must not match a 'js' alias


def test_evidence_is_redacted(db_session):
    with db_session() as db:
        skills = list(db.scalars(select(Skill)))
    f = extract_skills("Python developer, email me@x.com or +91 98765 43210", skills, allow_fuzzy=False)[0]
    assert "me@x.com" not in f.evidence and "98765" not in f.evidence


def test_fuzzy_match_is_low_confidence(db_session):
    with db_session() as db:
        skills = list(db.scalars(select(Skill)))
    f = [x for x in extract_skills("I know Javascrip and kubernetes", skills) if x.skill.canonical_name == "JavaScript"]
    assert f and f[0].confidence < 0.7


def test_job_required_vs_preferred(db_session):
    with db_session() as db:
        skills = list(db.scalars(select(Skill)))
    jd = "Requirements\nStrong Java experience\nSpring Boot knowledge\nNice to have\nAWS exposure\nDocker\n"
    res = {j.skill.canonical_name: j for j in analyze_job(jd, skills)}
    assert res["Java"].required and res["Java"].required_level == 80
    assert not res["AWS"].required and not res["Docker"].required
