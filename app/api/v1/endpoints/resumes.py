from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.middleware.rate_limit import rate_limit
from app.models.models import Resume, User
from app.schemas.schemas import ResumeOut
from app.services import resume_service

router = APIRouter(prefix="/resumes", tags=["resumes"])


@router.post("/upload", status_code=201, response_model=ResumeOut, dependencies=[Depends(rate_limit("upload", 20))])
def upload(file: UploadFile = File(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return resume_service.upload(db, user, file)


@router.get("", response_model=list[ResumeOut])
def list_resumes(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return list(db.scalars(select(Resume).where(Resume.user_id == user.id).order_by(Resume.created_at.desc())))


@router.get("/{resume_id}", response_model=ResumeOut)
def get_resume(resume_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return resume_service.get_owned(db, user, resume_id)


@router.get("/{resume_id}/download")
def download(resume_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    r = resume_service.get_owned(db, user, resume_id)
    return FileResponse(r.private_path, media_type="application/pdf", filename=r.filename)


@router.delete("/{resume_id}", status_code=204)
def delete_resume(resume_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    resume_service.delete_resume(db, user, resume_id)


@router.post("/{resume_id}/analyze")
def analyze(resume_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return resume_service.analyze(db, user, resume_id)
