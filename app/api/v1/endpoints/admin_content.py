import csv
import io

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1.endpoints.admin import _audit, _commit, skill_gap_analytics
from app.core.dependencies import require_admin
from app.core.exceptions import AppError, not_found
from app.database.session import get_db
from app.middleware.rate_limit import rate_limit
from app.models import models as m
from app.schemas.schemas import LoginIn
from app.services import auth_service

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])
login_router = APIRouter(prefix="/admin/auth", tags=["admin"])


@login_router.post("/login", dependencies=[Depends(rate_limit("login", 10))])
def admin_login(body: LoginIn, db: Session = Depends(get_db)):
    r = auth_service.login(db, body.email, body.password)
    if r["user"].role != "admin":
        auth_service.logout(db, r["refresh_token"])
        raise AppError("FORBIDDEN", "This account is not an admin.", 403)
    return {"access_token": r["access_token"], "refresh_token": r["refresh_token"], "user": {"role": "admin"}}


class SkillEdit(BaseModel):
    canonical_name: str = Field(min_length=1, max_length=100)
    category: str = Field(min_length=1, max_length=50)


class CareerEdit(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    description: str = ""


class ResourceEdit(BaseModel):
    skill_id: str
    title: str = Field(min_length=1, max_length=200)
    url: str = Field(pattern=r"^https?://", max_length=500)
    difficulty: str = Field(default="beginner", max_length=20)


class QuestionEdit(BaseModel):
    prompt: str = Field(min_length=5)
    options: list[str] = Field(min_length=2, max_length=6)
    correct_index: int = Field(ge=0)
    topic: str = Field(default="General", max_length=100)


KINDS = {"skills": (m.Skill, SkillEdit), "careers": (m.Career, CareerEdit),
         "resources": (m.Resource, ResourceEdit), "questions": (m.Question, QuestionEdit)}
# Deleting one of these would cascade into student history or other content.
SKILL_USES = (m.CareerSkill, m.UserSkill, m.JobSkill, m.Assessment, m.SkillGap, m.RoadmapTopic, m.Resource)


def _count(db, model, *where):
    return db.scalar(select(func.count()).select_from(model).where(*where))


def _routes(kind, model, schema):
    def rows(db: Session = Depends(get_db)):
        q = select(model)
        if model is m.Question:
            q = q.where(model.id.not_in(select(m.ArchivedQuestion.question_id)))
        fields = ["id", *schema.model_fields]
        return [{f: getattr(x, f) for f in fields} for x in db.scalars(q.limit(500))]

    def update(item_id: str, body: schema, me: m.User = Depends(require_admin), db: Session = Depends(get_db)):
        x = db.get(model, item_id)
        if not x:
            raise not_found("Item")
        if model is m.Question:
            if body.correct_index >= len(body.options):
                raise AppError("VALIDATION_ERROR", "correct_index is outside the options.", 422)
            if _count(db, m.ArchivedQuestion, m.ArchivedQuestion.question_id == x.id):
                raise not_found("Item")
            if _count(db, m.AssessmentAnswer, m.AssessmentAnswer.question_id == x.id):  # new version
                old, x = x, m.Question(assessment_id=x.assessment_id, difficulty=x.difficulty,
                                       explanation=x.explanation, reviewed=x.reviewed)
                old.reviewed = False
                db.add_all([x, m.ArchivedQuestion(question_id=old.id)])
        if model is m.Resource and not db.get(m.Skill, body.skill_id):
            raise not_found("Skill")
        for k, v in body.model_dump().items():
            setattr(x, k, v)
        _audit(db, me, f"{kind}.update", item_id)
        _commit(db)
        return {"id": x.id}

    def remove(item_id: str, me: m.User = Depends(require_admin), db: Session = Depends(get_db)):
        x = db.get(model, item_id)
        if not x:
            raise not_found("Item")
        if model is m.Question:  # archive, never delete
            x.reviewed = False
            db.merge(m.ArchivedQuestion(question_id=x.id))
        else:
            used = (model is m.Skill and any(_count(db, u, u.skill_id == x.id) for u in SKILL_USES)) or (
                model is m.Career and (_count(db, m.SkillAnalysis, m.SkillAnalysis.career_id == x.id)
                                       or _count(db, m.Profile, m.Profile.target_career_id == x.id)))
            if used:
                raise AppError("IN_USE", "This item is in use, so it can't be deleted.", 409)
            db.delete(x)
        _audit(db, me, f"{kind}.remove", item_id)
        _commit(db)

    router.add_api_route("/question-bank" if kind == "questions" else f"/{kind}", rows, methods=["GET"])
    router.add_api_route(f"/{kind}/{{item_id}}", update, methods=["PUT"])
    router.add_api_route(f"/{kind}/{{item_id}}", remove, methods=["DELETE"], status_code=204)


# "/questions" already lists the review queue, so the full bank is listed at "/question-bank".
for name, (model_, schema_) in KINDS.items():
    _routes(name, model_, schema_)


@router.post("/resources", status_code=201)
def create_resource(body: ResourceEdit, me: m.User = Depends(require_admin), db: Session = Depends(get_db)):
    if not db.get(m.Skill, body.skill_id):
        raise not_found("Skill")
    x = m.Resource(**body.model_dump(), verified=True)
    db.add(x)
    _audit(db, me, "resources.create", body.title)
    _commit(db)
    return {"id": x.id}


def _report(name: str, db: Session) -> list[dict]:
    if name == "skill-gaps":
        return skill_gap_analytics(db)
    if name == "careers":
        q = (select(m.Career.title, func.count(m.Profile.id)).join(m.Profile, m.Profile.target_career_id == m.Career.id)
             .group_by(m.Career.id, m.Career.title))
        return [{"career": t, "students": n} for t, n in db.execute(q)]
    if name == "assessments":
        q = (select(m.Assessment.title, func.count(m.AssessmentAttempt.id), func.count(m.AssessmentAttempt.completed_at),
                    func.avg(m.AssessmentAttempt.score))
             .join(m.AssessmentAttempt, m.AssessmentAttempt.assessment_id == m.Assessment.id)
             .group_by(m.Assessment.id, m.Assessment.title))
        return [{"assessment": t, "started": s, "completed": c, "average_score": None if a is None else round(a, 1)}
                for t, s, c, a in db.execute(q)]
    if name == "roadmaps":
        return [{"topics": _count(db, m.RoadmapTopic), "completed": _count(db, m.Progress), "roadmaps": _count(db, m.Roadmap)}]
    if name == "resumes":
        q = select(m.Resume.status, func.count()).group_by(m.Resume.status)
        return [{"status": s, "resumes": n} for s, n in db.execute(q)]
    raise not_found("Report")


@router.get("/analytics/{name}")
def analytics(name: str, db: Session = Depends(get_db)):
    return _report(name, db)


@router.get("/reports/export")
def export(report: str, db: Session = Depends(get_db)):
    rows, out = _report(report, db), io.StringIO()
    if rows:
        w = csv.DictWriter(out, fieldnames=list(rows[0]))
        w.writeheader()
        # prefix formula characters so spreadsheets treat them as text
        w.writerows({k: f"'{v}" if str(v).startswith(("=", "+", "-", "@")) else v for k, v in r.items()} for r in rows)
    return Response(out.getvalue(), media_type="text/csv")
