from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.models import Roadmap, RoadmapTopic, Skill, User
from app.services import assessment_service, roadmap_service, skill_gap_service


def dashboard(db: Session, user: User) -> dict:
    an = skill_gap_service.latest(db, user)
    out = {"readiness": None, "coverage": None, "latest_analysis_id": None, "target_title": None, "priority_gaps": [],
           "topics_done": 0, "topics_total": 0, "next_task": None}
    if an:
        full = skill_gap_service.analysis_out(db, an)
        out.update(readiness=an.readiness, coverage=an.coverage, latest_analysis_id=an.id, target_title=an.target_title,
                   priority_gaps=[i for i in full["items"] if i["status"] != "strong"][:3])
    rm = roadmap_service.latest(db, user)
    if rm:
        topics = db.execute(select(RoadmapTopic, Skill).join(Skill, Skill.id == RoadmapTopic.skill_id)
                            .where(RoadmapTopic.roadmap_id == rm.id).order_by(RoadmapTopic.sequence)).all()
        out["topics_total"] = len(topics)
        out["topics_done"] = sum(1 for t, _ in topics if t.status == "done")
        nxt = next(((t, s) for t, s in topics if t.status != "done"), None)
        if nxt:
            out["next_task"] = {"topic_id": nxt[0].id, "topic": nxt[0].topic, "skill": nxt[1].canonical_name}
    return out


def history(db: Session, user: User) -> dict:
    return {"assessments": assessment_service.history(db, user), "analyses": skill_gap_service.history(db, user)}
