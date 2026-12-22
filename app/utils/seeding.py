import random

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.models import Assessment, Career, CareerSkill, Question, Resource, Skill
from app.utils import seed_data as D


def seed_skills(db: Session) -> None:
    for name, (cat, aliases, prereqs, topics, task) in D.SKILLS.items():
        s = db.scalar(select(Skill).where(Skill.canonical_name == name)) or Skill(canonical_name=name)
        s.category, s.aliases, s.prerequisites, s.topics, s.practical_task = cat, aliases, prereqs, topics, task
        db.add(s)
    db.flush()
    ids = {s.canonical_name: s.id for s in db.scalars(select(Skill))}
    for skill, (title, url, diff, kind) in D.RESOURCES.items():
        if not db.scalar(select(Resource).where(Resource.skill_id == ids[skill], Resource.url == url)):
            db.add(Resource(skill_id=ids[skill], title=title, url=url, difficulty=diff, kind=kind, verified=False))
    db.commit()


def seed_careers(db: Session) -> None:
    ids = {s.canonical_name: s.id for s in db.scalars(select(Skill))}
    for title, (desc, items) in D.CAREERS.items():
        c = db.scalar(select(Career).where(Career.title == title))
        if c:
            continue
        c = Career(title=title, description=desc)
        db.add(c)
        db.flush()
        for skill, level, weight in items:
            db.add(CareerSkill(career_id=c.id, skill_id=ids[skill], required_level=level, weight=weight))
    db.commit()


def seed_questions(db: Session) -> None:
    ids = {s.canonical_name: s.id for s in db.scalars(select(Skill))}
    for skill, qs in D.QUESTIONS.items():
        if db.scalar(select(Assessment).where(Assessment.skill_id == ids[skill])):
            continue
        a = Assessment(skill_id=ids[skill], title=f"{skill} fundamentals", version=1)
        db.add(a)
        db.flush()
        for prompt, options, topic, diff, expl in qs:
            correct = options[0]
            shuffled = options[:]
            random.Random(prompt).shuffle(shuffled)  # deterministic, so the answer position is not always first
            db.add(Question(assessment_id=a.id, prompt=prompt, options=shuffled, correct_index=shuffled.index(correct),
                            topic=topic, difficulty=diff, explanation=expl, reviewed=False))
    db.commit()


def seed_all(db: Session) -> None:
    seed_skills(db)
    seed_careers(db)
    seed_questions(db)


def ensure_seeded(db: Session) -> bool:
    """Seed an empty database so resume extraction has a skill catalogue. Returns True if it seeded."""
    if db.scalar(select(Skill.id).limit(1)) is None:
        seed_all(db)
        return True
    return False
