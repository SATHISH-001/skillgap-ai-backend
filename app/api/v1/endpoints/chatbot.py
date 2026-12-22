from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.middleware.rate_limit import rate_limit
from app.models.models import User
from app.schemas.schemas import ChatIn
from app.services import chatbot_service

router = APIRouter(prefix="/chatbot", tags=["chatbot"])


@router.post("/message", dependencies=[Depends(rate_limit("chat", 30))])
def message(body: ChatIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return chatbot_service.answer(db, user, body.message)


@router.get("/history")
def history(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return chatbot_service.history(db, user)


@router.delete("/history", status_code=204)
def clear_history(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    chatbot_service.clear(db, user)
