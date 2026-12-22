from datetime import date, datetime, time, timedelta, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.dependencies import require_admin
from app.core.exceptions import AppError, not_found
from app.core.security import utcnow
from app.database.session import get_db
from app.models.models import Assessment, AssessmentAttempt, ActivityLog, AIUsageLog, ArchivedQuestion, AuditLog, Progress, RefreshToken, RoadmapTopic, SkillAnalysis, SkillGap, Career, CareerSkill, ChatMessage, Notification, Question, Resume, Roadmap, Skill, User
from app.schemas.schemas import AssessmentIn, CareerIn, QuestionIn, SkillIn

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


def _audit(db: Session, admin: User, action: str, detail: str):
    db.add(AuditLog(admin_id=admin.id, action=action, detail=detail[:300]))


@router.get("/users")
def users(skip: int = 0, limit: int = 50, db: Session = Depends(get_db)):
    limit = min(max(limit, 1), 200)
    return [{"id": u.id, "name": u.name, "email": u.email, "role": u.role, "is_active": u.is_active, "created_at": u.created_at}
            for u in db.scalars(select(User).order_by(User.created_at).offset(max(skip, 0)).limit(limit))]


def _commit(db: Session):
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AppError("CONFLICT", "That item already exists.", 409)


@router.post("/skills", status_code=201)
def create_skill(body: SkillIn, db: Session = Depends(get_db)):
    s = Skill(**body.model_dump())
    db.add(s)
    _commit(db)
    return {"id": s.id}


@router.post("/careers", status_code=201)
def create_career(body: CareerIn, db: Session = Depends(get_db)):
    c = Career(title=body.title, description=body.description)
    db.add(c)
    db.flush()
    for cs in body.skills:
        if not db.get(Skill, cs.skill_id):
            db.rollback()
            raise not_found("Skill")
        db.add(CareerSkill(career_id=c.id, **cs.model_dump()))
    _commit(db)
    return {"id": c.id}


@router.post("/assessments", status_code=201)
def create_assessment(body: AssessmentIn, db: Session = Depends(get_db)):
    if not db.get(Skill, body.skill_id):
        raise not_found("Skill")
    a = Assessment(skill_id=body.skill_id, title=body.title)
    db.add(a)
    db.commit()
    return {"id": a.id}


@router.post("/questions", status_code=201)
def create_question(body: QuestionIn, db: Session = Depends(get_db)):
    if not db.get(Assessment, body.assessment_id):
        raise not_found("Assessment")
    if body.correct_index >= len(body.options):
        raise AppError("VALIDATION_ERROR", "correct_index is outside the options.", 422)
    q = Question(**body.model_dump(), reviewed=True)  # created by an admin = reviewed
    db.add(q)
    db.commit()
    return {"id": q.id}


@router.get("/stats")
def stats(db: Session = Depends(get_db)):
    def n(model, *where):
        return db.scalar(select(func.count()).select_from(model).where(*where))
    return {"Users": n(User), "Resumes": n(Resume), "Assessment attempts": n(AssessmentAttempt), "Roadmaps": n(Roadmap),
            "Chat questions": n(ChatMessage, ChatMessage.role == "user"), "Questions to review": n(Question, Question.reviewed.is_(False))}


@router.patch("/users/{user_id}")
def set_active(user_id: str, active: bool, me: User = Depends(require_admin), db: Session = Depends(get_db)):
    u = db.get(User, user_id)
    if not u:
        raise not_found("User")
    if u.id == me.id:
        raise AppError("VALIDATION_ERROR", "You can't disable your own account.", 422)
    u.is_active = active
    if not active:  # end existing sessions on suspension
        db.execute(update(RefreshToken).where(RefreshToken.user_id == u.id, RefreshToken.revoked_at.is_(None)).values(revoked_at=utcnow()))
    _audit(db, me, "user.enable" if active else "user.disable", u.email)
    db.commit()
    return {"id": u.id, "is_active": u.is_active}


@router.get("/questions")
def pending_questions(db: Session = Depends(get_db)):
    rows = db.scalars(select(Question).where(Question.reviewed.is_(False), Question.id.not_in(select(ArchivedQuestion.question_id))).limit(50))
    return [{"id": q.id, "prompt": q.prompt, "options": q.options, "correct_index": q.correct_index, "topic": q.topic} for q in rows]


@router.post("/questions/{question_id}/approve", status_code=204)
def approve(question_id: str, db: Session = Depends(get_db)):
    q = db.get(Question, question_id)
    if not q:
        raise not_found("Question")
    q.reviewed = True
    db.commit()


class NotificationIn(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    body: str = Field(min_length=1, max_length=500)


@router.post("/notifications", status_code=201)
def send_notification(body: NotificationIn, me: User = Depends(require_admin), db: Session = Depends(get_db)):
    ids = db.scalars(select(User.id).where(User.role == "student", User.is_active.is_(True))).all()
    db.add_all(Notification(user_id=i, **body.model_dump()) for i in ids)
    _audit(db, me, "notification.send", f"{body.title} ({len(ids)} students)")
    db.commit()
    return {"sent": len(ids)}


@router.get("/users/{user_id}")
def user_detail(user_id: str, db: Session = Depends(get_db)):
    u = db.get(User, user_id)
    if not u:
        raise not_found("User")

    def n(model):
        return db.scalar(select(func.count()).select_from(model).where(model.user_id == u.id))
    return {"id": u.id, "name": u.name, "email": u.email,
            "counts": {"Resumes": n(Resume), "Assessment attempts": n(AssessmentAttempt), "Roadmaps": n(Roadmap)}}


@router.get("/audit-logs")
def audit_logs(skip: int = 0, limit: int = 50, db: Session = Depends(get_db)):
    q = (select(AuditLog, User.email).join(User, User.id == AuditLog.admin_id)
         .order_by(AuditLog.created_at.desc()).offset(max(skip, 0)).limit(min(max(limit, 1), 200)))
    return [{"id": a.id, "admin": email, "action": a.action, "detail": a.detail, "created_at": a.created_at}
            for a, email in db.execute(q)]


@router.get("/analytics/skill-gaps")
def skill_gap_analytics(db: Session = Depends(get_db)):
    """Learners below target / assessed learners, from each learner's latest result per skill."""
    q = (select(SkillAnalysis.user_id, Skill.canonical_name, SkillGap.assessed, SkillGap.required_level)
         .join(SkillGap, SkillGap.analysis_id == SkillAnalysis.id).join(Skill, Skill.id == SkillGap.skill_id)
         .where(SkillGap.assessed.is_not(None)).order_by(SkillAnalysis.created_at))
    latest = {(user, skill): assessed < target for user, skill, assessed, target in db.execute(q)}
    totals: dict[str, list[int]] = {}
    for (_, skill), below in latest.items():
        t = totals.setdefault(skill, [0, 0])
        t[0] += below
        t[1] += 1
    rows = [{"skill": k, "below": b, "assessed": n, "percent": round(100 * b / n)} for k, (b, n) in totals.items() if b]
    return sorted(rows, key=lambda r: (-r["percent"], -r["assessed"]))[:10]


@router.get("/dashboard/summary")
def summary(days: int = 30, db: Session = Depends(get_db)):
    def n(model, *where):
        return db.scalar(select(func.count()).select_from(model).where(*where))
    since = utcnow() - timedelta(days=min(max(days, 1), 365))
    active = db.scalar(select(func.count(func.distinct(ActivityLog.user_id))).join(User, User.id == ActivityLog.user_id)
                       .where(User.role == "student", ActivityLog.created_at >= since))
    return {"Registered students": n(User, User.role == "student"),
            "Suspended students": n(User, User.role == "student", User.is_active.is_(False)),
            f"Active students ({days} days)": active,
            "Resumes uploaded": n(Resume), "Resumes analyzed": n(Resume, Resume.status == "analyzed"),
            "Assessments started": n(AssessmentAttempt),
            "Assessments completed": n(AssessmentAttempt, AssessmentAttempt.completed_at.is_not(None)),
            "Roadmap topics completed": f"{n(Progress)} of {n(RoadmapTopic)}",
            "Questions to review": n(Question, Question.reviewed.is_(False))}


@router.get("/activity")
def activity(page: int = 1, page_size: int = 25, event_type: str = "", date_from: date | None = None,
             date_to: date | None = None, db: Session = Depends(get_db)):
    where = []
    if event_type:
        where.append(ActivityLog.event_type == event_type)
    if date_from:
        where.append(ActivityLog.created_at >= datetime.combine(date_from, time.min, timezone.utc))
    if date_to:
        where.append(ActivityLog.created_at <= datetime.combine(date_to, time.max, timezone.utc))
    size = min(max(page_size, 1), 100)
    q = (select(ActivityLog, User.email).join(User, User.id == ActivityLog.user_id).where(*where)
         .order_by(ActivityLog.created_at.desc()).offset((max(page, 1) - 1) * size).limit(size))
    return {"total": db.scalar(select(func.count()).select_from(ActivityLog).where(*where)),
            "items": [{"id": a.id, "email": e, "event_type": a.event_type, "created_at": a.created_at} for a, e in db.execute(q)]}


@router.get("/ai/usage")
def ai_usage(db: Session = Depends(get_db)):
    rows = db.scalars(select(AIUsageLog).order_by(AIUsageLog.created_at.desc()).limit(1000)).all()
    ms = sorted(r.latency_ms for r in rows)

    def pct(p):
        return ms[max(0, -(-len(ms) * p // 100) - 1)] if ms else None
    return {"Calls (latest 1000)": len(rows), "Errors": sum(r.status == "error" for r in rows),
            "p50 latency (ms)": pct(50), "p95 latency (ms)": pct(95),
            "Input tokens reported": sum(r.input_tokens or 0 for r in rows),
            "Output tokens reported": sum(r.output_tokens or 0 for r in rows)}
