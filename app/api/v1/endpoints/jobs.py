from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.models.models import User
from app.schemas.schemas import JobIn
from app.services import job_service

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.post("/analyze", status_code=201)
def analyze(body: JobIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return job_service.analyze(db, user, body.title, body.description)
