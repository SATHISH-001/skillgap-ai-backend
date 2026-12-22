from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.models.models import User
from app.services import career_service

router = APIRouter(prefix="/careers", tags=["careers"])


@router.get("")
def list_careers(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return career_service.list_careers(db)


@router.get("/{career_id}")
def get_career(career_id: str, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return career_service.get_career(db, career_id)


@router.get("/{career_id}/skills")
def skills(career_id: str, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return career_service.get_career(db, career_id)["skills"]
