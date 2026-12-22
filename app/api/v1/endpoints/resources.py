from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.models.models import User
from app.services import roadmap_service

router = APIRouter(prefix="/resources", tags=["resources"])


@router.get("")
def resources(skill_id: str | None = None, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return roadmap_service.list_resources(db, skill_id)
