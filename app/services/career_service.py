from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import not_found
from app.models.models import Career, CareerSkill, Skill


def list_careers(db: Session) -> list[dict]:
    counts = dict(db.execute(select(CareerSkill.career_id, func.count()).group_by(CareerSkill.career_id)).all())
    return [{"id": c.id, "title": c.title, "description": c.description, "skill_count": counts.get(c.id, 0)}
            for c in db.scalars(select(Career).order_by(Career.title))]


def career_skills(db: Session, career_id: str) -> list[dict]:
    rows = db.execute(select(CareerSkill, Skill).join(Skill, Skill.id == CareerSkill.skill_id)
                      .where(CareerSkill.career_id == career_id).order_by(CareerSkill.weight.desc())).all()
    return [{"skill_id": s.id, "name": s.canonical_name, "required_level": cs.required_level, "weight": cs.weight} for cs, s in rows]


def get_career(db: Session, career_id: str) -> dict:
    c = db.get(Career, career_id)
    if not c:
        raise not_found("Career")
    skills = career_skills(db, career_id)
    return {"id": c.id, "title": c.title, "description": c.description, "skill_count": len(skills), "skills": skills}
