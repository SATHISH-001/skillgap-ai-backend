from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.models.models import ReminderSetting, User
from app.services import study_plan_service

router = APIRouter(prefix="/study", tags=["study"])


class ReminderIn(BaseModel):
    enabled: bool


@router.get("/plan")
def get_plan(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"plan": study_plan_service.plan(db, user)}


@router.get("/reminders")
def get_reminders(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = db.get(ReminderSetting, user.id)
    return {"enabled": bool(s and s.enabled)}


@router.put("/reminders")
def set_reminders(body: ReminderIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = db.get(ReminderSetting, user.id) or ReminderSetting(user_id=user.id)
    s.enabled = body.enabled
    db.add(s)
    db.commit()
    return {"enabled": s.enabled}
