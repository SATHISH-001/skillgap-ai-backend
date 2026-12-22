from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.models.models import Skill, User
from app.schemas.schemas import DeclaredIn, NotLearnedIn
from app.services import resume_service

router = APIRouter(prefix="/skills", tags=["skills"])


@router.get("")
def catalogue(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [{"id": s.id, "name": s.canonical_name, "category": s.category} for s in db.scalars(select(Skill).order_by(Skill.canonical_name))]


@router.get("/me")
def my_skills(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return resume_service.my_skills(db, user)


@router.put("/me/declared")
def set_declared(body: DeclaredIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return resume_service.set_declared(db, user, body.skill_ids)


@router.post("/me/not-learned", status_code=204)
def not_learned(body: NotLearnedIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    resume_service.mark_not_learned(db, user, body.skill_id)
