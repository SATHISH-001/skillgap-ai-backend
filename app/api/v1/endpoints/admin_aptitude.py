from typing import Literal

from fastapi import APIRouter, Depends, File, UploadFile
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dependencies import require_admin
from app.core.exceptions import AppError
from app.database.session import get_db
from app.models.models import AuditLog, Notification, User
from app.services import quiz_admin as svc

router = APIRouter(prefix="/admin/aptitude", tags=["admin"], dependencies=[Depends(require_admin)])


class Question(BaseModel):
    q: str = Field(min_length=1, max_length=1000)
    options: list[str] = Field(min_length=2, max_length=6)
    answer: int = Field(ge=0)
    explanation: str = Field(default="", max_length=1000)

    @model_validator(mode="after")
    def valid_key(self):
        if self.answer >= len(self.options) or not all(o.strip() for o in self.options):
            raise ValueError("Fill every option and pick a valid answer.")
        return self


class TestSet(BaseModel):
    kind: Literal["practice", "mock"]
    category: str = Field(min_length=1, max_length=60)
    topic: str = Field(min_length=1, max_length=80)
    minutes: int = Field(ge=1, le=180)
    questions: list[Question] = Field(min_length=1, max_length=100)


def _audit(db: Session, admin: User, action: str, detail: str):
    db.add(AuditLog(admin_id=admin.id, action=action, detail=detail[:300]))


@router.get("/sets")
def sets():
    return svc.list_sets()


@router.post("/excel")
def excel(file: UploadFile = File(...)):
    data = file.file.read(2_000_001)
    if len(data) > 2_000_000:
        raise AppError("FILE_TOO_LARGE", "Keep the file under 2 MB.", 413)
    return svc.parse_excel(data)


def _save(set_id: str | None, body: TestSet, me: User, db: Session):
    set_id, new = svc.save_set(set_id, body.model_dump())
    if new:
        students = db.scalars(select(User.id).where(User.role == "student", User.is_active.is_(True))).all()
        title = "New mock test" if body.kind == "mock" else "New practice test"
        db.add_all(Notification(user_id=i, title=title, body=f"{body.topic} is now available.") for i in students)
    _audit(db, me, "aptitude.save", body.topic)
    db.commit()
    return {"id": set_id}


@router.post("/sets", status_code=201)
def create(body: TestSet, me: User = Depends(require_admin), db: Session = Depends(get_db)):
    return _save(None, body, me, db)


@router.put("/sets/{set_id}")
def update(set_id: str, body: TestSet, me: User = Depends(require_admin), db: Session = Depends(get_db)):
    return _save(set_id, body, me, db)


@router.delete("/sets/{set_id}")
def delete(set_id: str, me: User = Depends(require_admin), db: Session = Depends(get_db)):
    svc.delete_set(set_id)
    _audit(db, me, "aptitude.delete", set_id)
    db.commit()
    return {"deleted": True}
