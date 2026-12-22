import math

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppError, not_found
from app.models.models import Progress, Resource, Roadmap, RoadmapTopic, Skill, SkillGap, User
from app.services import skill_gap_service

HOURS_LEARN, HOURS_ASSESS, HOURS_PRACTICE = 3, 1, 4


def order_with_prerequisites(skill_ids_in_priority: list[str], skills: dict[str, Skill]) -> list[str]:
    """Priority order, but a gap skill's prerequisites (that are also gaps) are always scheduled first."""
    by_name = {s.canonical_name: s.id for s in skills.values()}
    gap_set, done, out = set(skill_ids_in_priority), set(), []

    def visit(sid: str, stack: tuple = ()):
        if sid in done or sid in stack:        # `stack` guards against cyclic prerequisite data
            return
        for pname in skills[sid].prerequisites or []:
            pid = by_name.get(pname)
            if pid in gap_set:
                visit(pid, stack + (sid,))
        done.add(sid)
        out.append(sid)

    for sid in skill_ids_in_priority:
        visit(sid)
    return out


def generate(db: Session, user: User, analysis_id: str, days: int) -> dict:
    an = skill_gap_service.get_owned(db, user, analysis_id)
    gaps = db.execute(select(SkillGap).where(SkillGap.analysis_id == an.id, SkillGap.status != "strong").order_by(SkillGap.priority)).scalars().all()
    if not gaps:
        raise AppError("NO_GAPS", "No skill gaps to plan for. Assess more skills or choose a harder target.", 422)
    skills = {s.id: s for s in db.scalars(select(Skill).where(Skill.id.in_([g.skill_id for g in gaps])))}
    # Prerequisite skills outside the gap set are not added: the plan only covers what the analysis found.
    # Pull in prerequisites that are in the *analysis* but strong? They need no work, so they are skipped.
    status = {g.skill_id: g.status for g in gaps}
    order = order_with_prerequisites([g.skill_id for g in gaps], skills)

    hpw = user.profile.hours_per_week if user.profile else 8
    capacity = days / 7 * hpw
    rm = Roadmap(user_id=user.id, analysis_id=an.id, title=an.target_title, duration_days=days, hours_per_week=hpw, deferred=[])
    db.add(rm)
    db.flush()

    cum, seq, deferred = 0.0, 0, []
    for sid in order:
        sk = skills[sid]
        topics = [("assess", f"Take the {sk.canonical_name} assessment")] if status[sid] == "unverified" else []
        topics += [("learn", t) for t in (sk.topics or [f"{sk.canonical_name} fundamentals"])]
        hours = sum(HOURS_ASSESS if k == "assess" else HOURS_LEARN for k, _ in topics) + (HOURS_PRACTICE if sk.practical_task else 0)
        if cum >= capacity and seq > 0:
            deferred.append(sk.canonical_name)
            continue
        start = int(cum // hpw) + 1
        cum += hours
        end = max(start, math.ceil(cum / hpw))
        for n, (kind, text) in enumerate(topics):
            seq += 1
            db.add(RoadmapTopic(roadmap_id=rm.id, skill_id=sid, topic=text, kind=kind, sequence=seq, week_start=start, week_end=end,
                                practical_task=sk.practical_task if n == 0 else None))
    rm.deferred = deferred
    db.commit()
    return roadmap_out(db, rm)


def _resources_for(db: Session, skill_ids: list[str]) -> dict[str, list[dict]]:
    q = select(Resource).where(Resource.skill_id.in_(skill_ids))
    if settings.REQUIRE_VERIFIED_RESOURCES:
        q = q.where(Resource.verified.is_(True))
    out: dict[str, list[dict]] = {}
    for r in db.scalars(q):
        out.setdefault(r.skill_id, []).append(resource_out(r))
    return out


def resource_out(r: Resource) -> dict:
    return {"id": r.id, "skill_id": r.skill_id, "title": r.title, "url": r.url, "difficulty": r.difficulty, "kind": r.kind}


def roadmap_out(db: Session, rm: Roadmap) -> dict:
    topics = db.execute(select(RoadmapTopic, Skill).join(Skill, Skill.id == RoadmapTopic.skill_id)
                        .where(RoadmapTopic.roadmap_id == rm.id).order_by(RoadmapTopic.sequence)).all()
    res = _resources_for(db, list({t.skill_id for t, _ in topics}))
    weeks: dict[str, dict] = {}
    for t, s in topics:
        w = weeks.setdefault(s.id, {"week_start": t.week_start, "week_end": t.week_end, "skill_id": s.id, "skill": s.canonical_name,
                                    "practical_task": None, "topics": []})
        w["practical_task"] = w["practical_task"] or t.practical_task
        w["topics"].append({"id": t.id, "topic": t.topic, "status": t.status, "kind": t.kind, "resources": res.get(s.id, [])[:4]})
    return {"id": rm.id, "title": rm.title, "duration_days": rm.duration_days, "hours_per_week": rm.hours_per_week,
            "created_at": rm.created_at, "weeks": list(weeks.values()), "deferred": rm.deferred or []}


def latest(db: Session, user: User) -> Roadmap | None:
    return db.scalar(select(Roadmap).where(Roadmap.user_id == user.id).order_by(Roadmap.created_at.desc()))


def get_owned(db: Session, user: User, roadmap_id: str) -> Roadmap:
    rm = db.get(Roadmap, roadmap_id)
    if not rm or rm.user_id != user.id:
        raise not_found("Roadmap")
    return rm


def set_topic_status(db: Session, user: User, topic_id: str, status: str) -> dict:
    t = db.get(RoadmapTopic, topic_id)
    if not t:
        raise not_found("Topic")
    get_owned(db, user, t.roadmap_id)  # ownership check (404 for other users' topics)
    t.status = status
    existing = db.scalar(select(Progress).where(Progress.user_id == user.id, Progress.topic_id == t.id))
    if status == "done" and not existing:
        db.add(Progress(user_id=user.id, topic_id=t.id))
    elif status != "done" and existing:
        db.execute(delete(Progress).where(Progress.id == existing.id))
    db.commit()
    # Completing a topic records progress only; proficiency changes only through reassessment.
    return {"id": t.id, "status": t.status}


def list_resources(db: Session, skill_id: str | None) -> list[dict]:
    q = select(Resource).order_by(Resource.difficulty, Resource.title)
    if skill_id:
        q = q.where(Resource.skill_id == skill_id)
    if settings.REQUIRE_VERIFIED_RESOURCES:
        q = q.where(Resource.verified.is_(True))
    return [resource_out(r) for r in db.scalars(q)]
