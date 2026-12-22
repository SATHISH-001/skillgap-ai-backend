import random

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppError, not_found
from app.core.security import utcnow
from app.models.models import (ArchivedQuestion, Notification, Assessment, AssessmentAnswer, AssessmentAttempt, Question, Skill, User, UserSkill)
from app.schemas.schemas import SubmitIn

MAX_QUESTIONS = 10
DIFFICULTY_WEIGHT = {1: 1.0, 2: 2.0, 3: 3.0}


def generate(db: Session, skill_id: str) -> dict:
    skill = db.get(Skill, skill_id)
    if not skill:
        raise not_found("Skill")
    a = db.scalar(select(Assessment).where(Assessment.skill_id == skill_id, Assessment.is_active.is_(True)).order_by(Assessment.version.desc()))
    if not a:
        raise AppError("NO_ASSESSMENT", f"There is no assessment for {skill.canonical_name} yet.", 404)
    count = len(_questions(db, a.id))
    if count == 0:
        raise AppError("NO_ASSESSMENT", f"There is no assessment for {skill.canonical_name} yet.", 404)
    return {"assessment_id": a.id, "skill_id": skill_id, "title": a.title, "question_count": min(count, MAX_QUESTIONS), "version": a.version}


def _questions(db: Session, assessment_id: str) -> list[Question]:
    q = select(Question).where(Question.assessment_id == assessment_id).order_by(Question.id)
    q = q.where(Question.id.not_in(select(ArchivedQuestion.question_id)))
    if settings.REQUIRE_REVIEWED_QUESTIONS:
        q = q.where(Question.reviewed.is_(True))
    return list(db.scalars(q))


def _public(q: Question) -> dict:
    return {"id": q.id, "prompt": q.prompt, "options": q.options, "topic": q.topic, "difficulty": q.difficulty}


def list_questions(db: Session, assessment_id: str) -> list[dict]:
    if not db.get(Assessment, assessment_id):
        raise not_found("Assessment")
    return [_public(q) for q in _questions(db, assessment_id)[:MAX_QUESTIONS]]


def start(db: Session, user: User, assessment_id: str) -> dict:
    a = db.get(Assessment, assessment_id)
    if not a or not a.is_active:
        raise not_found("Assessment")
    skill = db.get(Skill, a.skill_id)
    # Idempotent: resume the open attempt instead of creating a second one.
    attempt = db.scalar(select(AssessmentAttempt).where(AssessmentAttempt.user_id == user.id, AssessmentAttempt.assessment_id == a.id,
                                                        AssessmentAttempt.status == "in_progress"))
    if not attempt:
        qs = _questions(db, a.id)
        random.shuffle(qs)
        attempt = AssessmentAttempt(user_id=user.id, assessment_id=a.id, version=a.version, question_ids=[q.id for q in qs[:MAX_QUESTIONS]])
        db.add(attempt)
        db.commit()
    qmap = {q.id: q for q in db.scalars(select(Question).where(Question.id.in_(attempt.question_ids)))}
    return {"attempt_id": attempt.id, "assessment_id": a.id, "skill_id": skill.id, "skill_name": skill.canonical_name,
            "title": a.title, "version": attempt.version, "questions": [_public(qmap[i]) for i in attempt.question_ids]}


def _owned_attempt(db: Session, user: User, attempt_id: str) -> AssessmentAttempt:
    at = db.get(AssessmentAttempt, attempt_id)
    if not at or at.user_id != user.id:
        raise not_found("Attempt")
    return at


def submit(db: Session, user: User, attempt_id: str, body: SubmitIn) -> dict:
    at = _owned_attempt(db, user, attempt_id)
    if at.status == "submitted":           # idempotent: repeat submissions return the stored result
        return result(db, user, attempt_id)
    frozen = set(at.question_ids)
    selected: dict[str, int | None] = {}
    for ans in body.answers:
        if ans.question_id not in frozen:
            raise AppError("INVALID_ANSWER", "An answer refers to a question that isn't part of this attempt.", 400)
        selected[ans.question_id] = ans.selected_index

    qmap = {q.id: q for q in db.scalars(select(Question).where(Question.id.in_(at.question_ids)))}
    earned = possible = 0.0
    for qid in at.question_ids:
        q = qmap[qid]
        w = DIFFICULTY_WEIGHT.get(q.difficulty, 1.0)
        sel = selected.get(qid)
        if sel is not None and not 0 <= sel < len(q.options):
            raise AppError("INVALID_ANSWER", "An answer is out of range.", 400)
        ok = sel is not None and sel == q.correct_index
        possible += w
        earned += w if ok else 0
        db.add(AssessmentAnswer(attempt_id=at.id, question_id=qid, selected_index=sel, is_correct=ok, score=w if ok else 0))
    score = round(100 * earned / possible, 1) if possible else 0.0
    at.status, at.score, at.completed_at = "submitted", score, utcnow()

    a = db.get(Assessment, at.assessment_id)
    row = db.scalar(select(UserSkill).where(UserSkill.user_id == user.id, UserSkill.skill_id == a.skill_id, UserSkill.source == "assessment"))
    if row:
        row.proficiency = score
    else:
        db.add(UserSkill(user_id=user.id, skill_id=a.skill_id, source="assessment", proficiency=score))
    name = db.get(Skill, a.skill_id).canonical_name
    verdict = "Good score, keep it up." if score >= 60 else "Low score. Review the topics and try again."
    db.add(Notification(user_id=user.id, title=f"{name[:70]} assessment: {score:.0f}%", body=verdict))
    db.commit()
    return result(db, user, attempt_id)


def result(db: Session, user: User, attempt_id: str) -> dict:
    at = _owned_attempt(db, user, attempt_id)
    if at.status != "submitted":           # answer keys are never exposed before submission
        raise AppError("NOT_SUBMITTED", "Submit the assessment to see your result.", 409)
    a = db.get(Assessment, at.assessment_id)
    skill = db.get(Skill, a.skill_id)
    qmap = {q.id: q for q in db.scalars(select(Question).where(Question.id.in_(at.question_ids)))}
    ans = {x.question_id: x for x in db.scalars(select(AssessmentAnswer).where(AssessmentAnswer.attempt_id == at.id))}
    topics: dict[str, dict] = {}
    feedback = []
    for qid in at.question_ids:
        q, x = qmap[qid], ans.get(qid)
        t = topics.setdefault(q.topic, {"topic": q.topic, "correct": 0, "total": 0})
        t["total"] += 1
        t["correct"] += 1 if x and x.is_correct else 0
        feedback.append({"question_id": qid, "prompt": q.prompt, "options": q.options, "selected": x.selected_index if x else None,
                         "correct_index": q.correct_index, "explanation": q.explanation})
    return {"attempt_id": at.id, "skill_id": skill.id, "skill_name": skill.canonical_name, "score": at.score,
            "correct": sum(t["correct"] for t in topics.values()), "total": len(at.question_ids),
            "topics": list(topics.values()), "feedback": feedback, "completed_at": at.completed_at}


def history(db: Session, user: User) -> list[dict]:
    rows = db.execute(select(AssessmentAttempt, Assessment, Skill)
                      .join(Assessment, Assessment.id == AssessmentAttempt.assessment_id).join(Skill, Skill.id == Assessment.skill_id)
                      .where(AssessmentAttempt.user_id == user.id, AssessmentAttempt.status == "submitted")
                      .order_by(AssessmentAttempt.completed_at.desc())).all()
    return [{"attempt_id": at.id, "skill_id": s.id, "skill_name": s.canonical_name, "score": at.score, "completed_at": at.completed_at}
            for at, _, s in rows]
