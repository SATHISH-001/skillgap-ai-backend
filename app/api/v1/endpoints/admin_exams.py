from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.endpoints.admin_aptitude import Question
from app.core.dependencies import require_admin
from app.database.session import get_db
from app.models.models import AuditLog, User
from app.services import exam_admin as svc

router = APIRouter(prefix="/admin/exams", tags=["admin"], dependencies=[Depends(require_admin)])


class ExamQuestion(Question):
    id: str = Field(default="", pattern=r"^[A-Za-z0-9_-]{0,60}$")
    marks: float = Field(default=1, gt=0, le=100)
    negativeMarks: float = Field(default=0, ge=0, le=100)


class Eligibility(BaseModel):
    departments: list[str] = []
    years: list[str] = []
    registerNumbers: list[str] = []


class Exam(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=1000)
    durationMinutes: int = Field(ge=1, le=300)
    status: Literal["DRAFT", "PUBLISHED"] = "DRAFT"
    testCode: str = Field(default="", pattern=r"^[A-Za-z0-9]{0,12}$")
    eligibility: Eligibility = Eligibility()
    maxAttempts: int = Field(default=1, ge=1, le=10)
    showCorrectAnswers: bool = False
    randomizeQuestions: bool = False
    randomizeOptions: bool = False
    questions: list[ExamQuestion] = Field(min_length=1, max_length=100)


def _audit(db: Session, admin: User, action: str, detail: str):
    db.add(AuditLog(admin_id=admin.id, action=action, detail=detail[:300]))
    db.commit()


@router.get("")
def exams():
    return svc.list_exams()


@router.post("", status_code=201)
def create(body: Exam, me: User = Depends(require_admin), db: Session = Depends(get_db)):
    test_id = svc.save_exam(None, body.model_dump())
    _audit(db, me, "exam.create", body.title)
    return {"id": test_id}


@router.put("/{test_id}")
def update(test_id: str, body: Exam, me: User = Depends(require_admin), db: Session = Depends(get_db)):
    svc.save_exam(test_id, body.model_dump())
    _audit(db, me, "exam.update", body.title)
    return {"id": test_id}


@router.delete("/{test_id}")
def delete(test_id: str, me: User = Depends(require_admin), db: Session = Depends(get_db)):
    svc.delete_exam(test_id)
    _audit(db, me, "exam.delete", test_id)
    return {"deleted": True}


@router.post("/{test_id}/publish")
def publish(test_id: str, on: bool = True, me: User = Depends(require_admin), db: Session = Depends(get_db)):
    count = svc.publish(test_id, on)
    _audit(db, me, "exam.publish" if on else "exam.unpublish", test_id)
    return {"results": count}


class Candidate(BaseModel):
    displayName: str = Field(min_length=1, max_length=100)
    registerNumber: str = Field(min_length=1, max_length=40)
    department: str = Field(max_length=60)
    year: str = Field(max_length=20)
    disabled: bool = False


class Review(BaseModel):
    approve: bool
    extraMinutes: int = Field(default=0, ge=0, le=120)


@router.get("/monitor/live")
def monitor():
    return svc.monitor()


@router.post("/monitor/resume/{request_id}")
def review(request_id: str, body: Review, me: User = Depends(require_admin), db: Session = Depends(get_db)):
    svc.review_resume(request_id, body.approve, body.extraMinutes, me.id)
    _audit(db, me, "exam.resume_approve" if body.approve else "exam.resume_reject", request_id)
    return {"ok": True}


@router.get("/students/list")
def students():
    return svc.students()


@router.put("/students/{uid}")
def student(uid: str, body: Candidate, me: User = Depends(require_admin), db: Session = Depends(get_db)):
    svc.update_student(uid, body.model_dump())
    _audit(db, me, "exam.student_update", f"{uid} disabled={body.disabled}")
    return {"ok": True}
