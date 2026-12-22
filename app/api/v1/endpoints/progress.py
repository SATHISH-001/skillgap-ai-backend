from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.models.models import User
from app.services import progress_service

router = APIRouter(prefix="/progress", tags=["progress"])


@router.get("/dashboard")
def dashboard(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return progress_service.dashboard(db, user)


@router.get("/history")
def history(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return progress_service.history(db, user)
