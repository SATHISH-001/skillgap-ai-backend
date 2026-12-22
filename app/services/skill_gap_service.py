from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError, not_found
from app.models.models import (Career, CareerSkill, JobDescription, JobSkill, Skill, SkillAnalysis, SkillGap, User, UserSkill)
from app.utils.scoring import GapInput, compute

ANALYSIS_VERSION = 1


def _evidence(db: Session, user_id: str) -> dict[str, dict]:
    ev: dict[str, dict] = {}
    for us in db.scalars(select(UserSkill).where(UserSkill.user_id == user_id)):
        d = ev.setdefault(us.skill_id, {"assessed": None, "declared": False, "not_learned": False})
        if us.source == "assessment":
            d["assessed"] = us.proficiency
        elif us.source == "declared":
            d["declared"] = True
        elif us.source == "not_learned":
            d["not_learned"] = True
    return ev


def analyze(db: Session, user: User, career_id: str | None, job_id: str | None) -> dict:
    if bool(career_id) == bool(job_id):
        raise AppError("VALIDATION_ERROR", "Provide either career_id or job_id.", 422)
    if career_id:
        career = db.get(Career, career_id)
        if not career:
            raise not_found("Career")
        title = career.title
        rows = db.execute(select(Skill, CareerSkill.required_level, CareerSkill.weight)
                          .join(CareerSkill, CareerSkill.skill_id == Skill.id).where(CareerSkill.career_id == career_id)).all()
    else:
        job = db.get(JobDescription, job_id)
        if not job or job.user_id != user.id:
            raise not_found("Job")
        title = job.title
        rows = db.execute(select(Skill, JobSkill.required_level, JobSkill.weight)
                          .join(JobSkill, JobSkill.skill_id == Skill.id).where(JobSkill.job_id == job_id)).all()
    if not rows:
        raise AppError("NO_SKILLS", "This target has no skills to analyse.", 422)

    ev = _evidence(db, user.id)
    inputs = [GapInput(s.id, s.canonical_name, req, w, **ev.get(s.id, {})) for s, req, w in rows]
    readiness, coverage, results = compute(inputs)

    an = SkillAnalysis(user_id=user.id, career_id=career_id, job_id=job_id, target_title=title,
                       readiness=None if readiness is None else round(readiness, 1), coverage=round(coverage, 1), version=ANALYSIS_VERSION)
    db.add(an)
    db.flush()
    for r in results:
        db.add(SkillGap(analysis_id=an.id, skill_id=r.skill_id, required_level=r.required_level, assessed=r.assessed, weight=r.weight,
                        gap=r.gap, weighted_shortfall=r.weighted_shortfall, status=r.status, evidence_source=r.evidence_source, priority=r.priority))
    db.commit()
    return analysis_out(db, an)


def analysis_out(db: Session, an: SkillAnalysis) -> dict:
    rows = db.execute(select(SkillGap, Skill).join(Skill, Skill.id == SkillGap.skill_id)
                      .where(SkillGap.analysis_id == an.id).order_by(SkillGap.priority)).all()
    rnd = lambda v: None if v is None else round(v, 1)  # noqa: E731
    return {"id": an.id, "target_type": "career" if an.career_id else "job", "target_id": an.career_id or an.job_id,
            "target_title": an.target_title, "readiness": an.readiness, "coverage": an.coverage, "version": an.version,
            "created_at": an.created_at,
            "items": [{"skill_id": s.id, "name": s.canonical_name, "required_level": g.required_level, "assessed": rnd(g.assessed),
                       "weight": g.weight, "gap": rnd(g.gap), "weighted_shortfall": rnd(g.weighted_shortfall), "status": g.status,
                       "evidence_source": g.evidence_source, "priority": g.priority} for g, s in rows]}


def latest(db: Session, user: User) -> SkillAnalysis | None:
    return db.scalar(select(SkillAnalysis).where(SkillAnalysis.user_id == user.id).order_by(SkillAnalysis.created_at.desc()))


def get_owned(db: Session, user: User, analysis_id: str) -> SkillAnalysis:
    an = db.get(SkillAnalysis, analysis_id)
    if not an or an.user_id != user.id:
        raise not_found("Analysis")
    return an


def history(db: Session, user: User) -> list[dict]:
    return [{"id": a.id, "target_title": a.target_title, "readiness": a.readiness, "coverage": a.coverage, "created_at": a.created_at}
            for a in db.scalars(select(SkillAnalysis).where(SkillAnalysis.user_id == user.id).order_by(SkillAnalysis.created_at.desc()))]
