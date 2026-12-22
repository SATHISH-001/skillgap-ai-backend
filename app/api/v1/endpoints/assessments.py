from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.models.models import User
from app.schemas.schemas import GenerateIn, QuestionOut, SubmitIn
from app.services import assessment_service as svc

router = APIRouter(prefix="/assessments", tags=["assessments"])


# Static paths are declared before /{assessment_id} routes.
@router.get("/history")
def history(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.history(db, user)


@router.post("/generate")
def generate(body: GenerateIn, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.generate(db, body.skill_id)


@router.post("/attempts/{attempt_id}/submit")
def submit(attempt_id: str, body: SubmitIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.submit(db, user, attempt_id, body)


@router.get("/attempts/{attempt_id}/result")
def result(attempt_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.result(db, user, attempt_id)


@router.post("/{assessment_id}/start", status_code=201)
def start(assessment_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.start(db, user, assessment_id)


@router.get("/{assessment_id}/questions", response_model=list[QuestionOut])
def questions(assessment_id: str, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.list_questions(db, assessment_id)
