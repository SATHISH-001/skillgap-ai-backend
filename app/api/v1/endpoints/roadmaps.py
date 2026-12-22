from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.models.models import Roadmap, User
from app.schemas.schemas import RoadmapIn, TopicStatusIn
from app.services import roadmap_service as svc

router = APIRouter(prefix="/roadmaps", tags=["roadmaps"])


@router.post("/generate", status_code=201)
def generate(body: RoadmapIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.generate(db, user, body.analysis_id, body.days)


@router.get("")
def list_roadmaps(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [{"id": r.id, "title": r.title, "duration_days": r.duration_days, "created_at": r.created_at}
            for r in db.scalars(select(Roadmap).where(Roadmap.user_id == user.id).order_by(Roadmap.created_at.desc()))]


@router.get("/latest")
def latest(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rm = svc.latest(db, user)
    return svc.roadmap_out(db, rm) if rm else None


@router.patch("/topics/{topic_id}")
def topic_status(topic_id: str, body: TopicStatusIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.set_topic_status(db, user, topic_id, body.status)


@router.get("/{roadmap_id}")
def get_one(roadmap_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.roadmap_out(db, svc.get_owned(db, user, roadmap_id))
