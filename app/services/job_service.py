from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.job_analyzer import analyze_job
from app.models.models import JobDescription, JobSkill, Skill, User


def analyze(db: Session, user: User, title: str, description: str) -> dict:
    skills = list(db.scalars(select(Skill)))
    found = analyze_job(description, skills)
    job = JobDescription(user_id=user.id, title=title.strip() or "Pasted job", description=description)
    db.add(job)
    db.flush()
    for f in found:
        db.add(JobSkill(job_id=job.id, skill_id=f.skill.id, required_level=f.required_level, weight=f.weight, required=f.required, evidence=f.evidence))
    db.commit()
    return {"id": job.id, "title": job.title, "skills": [
        {"skill_id": f.skill.id, "name": f.skill.canonical_name, "required_level": f.required_level, "required": f.required, "evidence": f.evidence}
        for f in found]}
