from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.core.dependencies import get_current_user
from app.middleware.rate_limit import rate_limit
from app.models.models import User
from app.services import aptitude_service
from app.services import quiz_service as quiz

router = APIRouter(prefix="/aptitude", tags=["aptitude"])


@router.post("/sso", dependencies=[Depends(rate_limit("aptitude_sso", 10))])
def sso(user: User = Depends(get_current_user)):
    return {"url": aptitude_service.sign_in_url(user)}


class Start(BaseModel):
    set_id: str = Field(pattern=r"^[a-z0-9-]{1,40}$")


class Answer(BaseModel):
    index: int = Field(ge=0, le=99)
    choice: int = Field(ge=0, le=5)


@router.get("/sets")
def sets(user: User = Depends(get_current_user)):
    return quiz.sets()


@router.get("/attempts")
def history(user: User = Depends(get_current_user)):
    return quiz.history(user.id)


@router.post("/attempts")
def start(body: Start, user: User = Depends(get_current_user)):
    return quiz.start(user.id, body.set_id)


@router.get("/attempts/{attempt_id}")
def get(attempt_id: str, user: User = Depends(get_current_user)):
    return quiz.get(user.id, attempt_id)


@router.put("/attempts/{attempt_id}/answers")
def answer(attempt_id: str, body: Answer, user: User = Depends(get_current_user)):
    return quiz.answer(user.id, attempt_id, body.index, body.choice)


@router.post("/attempts/{attempt_id}/submit")
def submit(attempt_id: str, user: User = Depends(get_current_user)):
    return quiz.submit(user.id, attempt_id)


class Save(BaseModel):
    attempt_id: str = Field(pattern=r"^[a-f0-9]{32}$")
    index: int = Field(ge=0, le=99)
    saved: bool


@router.get("/saved")
def saved(user: User = Depends(get_current_user)):
    return quiz.saved(user.id)


@router.put("/saved")
def save(body: Save, user: User = Depends(get_current_user)):
    return quiz.save(user.id, body.attempt_id, body.index, body.saved)
