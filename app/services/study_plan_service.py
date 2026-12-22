import math
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.models import Notification, ReminderSetting, RoadmapTopic, User
from app.services import roadmap_service as rs


def _hours(t: RoadmapTopic) -> int:
    return (rs.HOURS_ASSESS if t.kind == "assess" else rs.HOURS_LEARN) + (rs.HOURS_PRACTICE if t.practical_task else 0)


def plan(db: Session, user: User, today: date | None = None) -> dict | None:
    """Learning hours left, finish estimate and today's focus, from the weekly hours the learner set."""
    rm = rs.latest(db, user)
    if not rm:
        return None
    todo = list(db.scalars(select(RoadmapTopic).where(RoadmapTopic.roadmap_id == rm.id, RoadmapTopic.status != "done").order_by(RoadmapTopic.sequence)))
    per_week = user.profile.hours_per_week if user.profile else 8
    per_day = per_week / 7
    remaining = sum(_hours(t) for t in todo)
    focus, got = [], 0.0
    for t in todo:
        if got >= per_day:
            break
        focus.append(t.topic)
        got += _hours(t)
    return {"hours_per_day": round(per_day, 1), "hours_per_week": per_week, "remaining_hours": remaining,
            "days_left": math.ceil(remaining / per_day) if remaining else 0,
            "finish_date": ((today or date.today()) + timedelta(days=math.ceil(remaining / per_day))).isoformat() if remaining else None,
            "today": focus}


def run_reminders(db: Session, today: date | None = None) -> int:
    """One in-app reminder per opted-in learner per day. Returns how many were sent."""
    day = (today or date.today()).isoformat()
    sent = 0
    for s in db.scalars(select(ReminderSetting).where(ReminderSetting.enabled.is_(True))):
        if s.last_sent_on == day:
            continue
        user = db.get(User, s.user_id)
        p = plan(db, user, today) if user and user.is_active else None
        if p and p["today"]:
            db.add(Notification(user_id=s.user_id, title=f"Today's learning: about {p['hours_per_day']} h"[:100],
                                body="Complete today's task: " + "; ".join(p["today"])))
            s.last_sent_on = day
            sent += 1
    db.commit()
    return sent
