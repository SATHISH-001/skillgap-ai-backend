"""Records allowlisted events in the same transaction as the change. No content is stored."""
from sqlalchemy import event, inspect
from sqlalchemy.orm import Session

from app.models import models as m

CREATED = {m.User: "USER_REGISTERED", m.Resume: "RESUME_UPLOADED", m.JobDescription: "JOB_ANALYZED",
           m.AssessmentAttempt: "ASSESSMENT_STARTED", m.SkillAnalysis: "SKILL_GAP_GENERATED",
           m.Roadmap: "ROADMAP_GENERATED", m.Progress: "TOPIC_COMPLETED", m.ChatMessage: "CHATBOT_USED"}


def record(session: Session, user_id: str, name: str, entity_id: str | None = None) -> None:
    session.connection().execute(m.ActivityLog.__table__.insert().values(user_id=user_id, event_type=name, entity_id=entity_id))


def _changed(obj, field):
    return inspect(obj).attrs[field].history.has_changes()


@event.listens_for(Session, "after_flush")
def _after_flush(session, _):
    for o in session.new:
        name = CREATED.get(type(o))
        if name and not (isinstance(o, m.ChatMessage) and o.role != "user"):
            record(session, o.id if isinstance(o, m.User) else o.user_id, name, o.id)
    for o in session.dirty:
        if isinstance(o, m.Resume) and _changed(o, "status") and o.status == "analyzed":
            record(session, o.user_id, "RESUME_ANALYZED", o.id)
        elif isinstance(o, m.AssessmentAttempt) and _changed(o, "completed_at") and o.completed_at:
            record(session, o.user_id, "ASSESSMENT_COMPLETED", o.id)
        elif isinstance(o, m.Profile) and _changed(o, "target_career_id") and o.target_career_id:
            record(session, o.user_id, "CAREER_SELECTED", o.target_career_id)
