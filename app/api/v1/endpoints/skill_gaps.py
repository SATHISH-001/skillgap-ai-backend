from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.models.models import User
from app.schemas.schemas import AnalyzeIn
from app.services import skill_gap_service as svc

router = APIRouter(prefix="/skill-gaps", tags=["skill-gaps"])


@router.post("/analyze", status_code=201)
def analyze(body: AnalyzeIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.analyze(db, user, body.career_id, body.job_id)


@router.get("/latest")
def latest(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    an = svc.latest(db, user)
    return svc.analysis_out(db, an) if an else None


@router.get("/history")
def history(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.history(db, user)


@router.get("/{analysis_id}")
def get_one(analysis_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.analysis_out(db, svc.get_owned(db, user, analysis_id))
