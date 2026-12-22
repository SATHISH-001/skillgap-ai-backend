import os

from fastapi import UploadFile
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.ai.skill_extractor import extract_skills
from app.core.config import settings
from app.core.exceptions import AppError, not_found
from app.models.models import Resume, Skill, User, UserSkill
from app.utils.file_validator import safe_filename, storage_name, validate_pdf_bytes
from app.utils.pdf_utils import extract_text


def upload(db: Session, user: User, file: UploadFile) -> Resume:
    limit = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    data = file.file.read(limit + 1)
    validate_pdf_bytes(data)
    folder = os.path.join(settings.STORAGE_DIR, "resumes", user.id)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, storage_name())
    with open(path, "wb") as fh:
        fh.write(data)
    try:
        text = extract_text(path)
    except AppError:
        os.remove(path)
        raise
    resume = Resume(user_id=user.id, filename=safe_filename(file.filename), private_path=path, extracted_text=text,
                    status="uploaded" if text else "no_text")
    db.add(resume)
    db.commit()
    return resume


def get_owned(db: Session, user: User, resume_id: str) -> Resume:
    r = db.get(Resume, resume_id)
    if not r or r.user_id != user.id:
        raise not_found("Resume")
    return r


def delete_resume(db: Session, user: User, resume_id: str) -> None:
    r = get_owned(db, user, resume_id)
    try:
        os.remove(r.private_path)
    except OSError:
        pass
    db.delete(r)
    db.commit()


def analyze(db: Session, user: User, resume_id: str) -> dict:
    r = get_owned(db, user, resume_id)
    skills = list(db.scalars(select(Skill)))
    if not skills:
        raise AppError("CATALOGUE_EMPTY", "The skill catalogue is empty. Ask an admin to run the seed script, then try again.", 503)
    found = extract_skills(r.extracted_text, skills) if r.extracted_text else []
    if r.extracted_text:
        r.status = "analyzed"
        db.commit()
    return {"resume_id": r.id, "text_length": len(r.extracted_text), "catalogue_size": len(skills), "skills": [
        {"skill_id": f.skill.id, "name": f.skill.canonical_name, "evidence": f.evidence, "confidence": f.confidence, "status": "unverified"}
        for f in found]}


# ---- the user's own skill list ----
def my_skills(db: Session, user: User) -> list[dict]:
    rows = db.execute(select(UserSkill, Skill).join(Skill, Skill.id == UserSkill.skill_id).where(UserSkill.user_id == user.id)).all()
    by: dict[str, dict] = {}
    for us, sk in rows:
        d = by.setdefault(sk.id, {"skill_id": sk.id, "name": sk.canonical_name, "category": sk.category, "sources": [],
                                  "status": "unverified", "proficiency": None, "evidence": None})
        d["sources"].append(us.source)
        if us.source == "assessment":
            d["status"], d["proficiency"] = "assessed", us.proficiency
        elif us.source == "not_learned" and d["status"] != "assessed":
            d["status"] = "not_learned"
    return sorted(by.values(), key=lambda d: d["name"])


def set_declared(db: Session, user: User, skill_ids: list[str]) -> list[dict]:
    valid = set(db.scalars(select(Skill.id).where(Skill.id.in_(skill_ids)))) if skill_ids else set()
    db.execute(delete(UserSkill).where(UserSkill.user_id == user.id, UserSkill.source == "declared"))
    if valid:
        db.execute(delete(UserSkill).where(UserSkill.user_id == user.id, UserSkill.source == "not_learned", UserSkill.skill_id.in_(valid)))
    for sid in valid:
        db.add(UserSkill(user_id=user.id, skill_id=sid, source="declared"))
    db.commit()
    return my_skills(db, user)


def mark_not_learned(db: Session, user: User, skill_id: str) -> None:
    if not db.get(Skill, skill_id):
        raise not_found("Skill")
    db.execute(delete(UserSkill).where(UserSkill.user_id == user.id, UserSkill.skill_id == skill_id, UserSkill.source == "declared"))
    exists = db.scalar(select(UserSkill).where(UserSkill.user_id == user.id, UserSkill.skill_id == skill_id, UserSkill.source == "not_learned"))
    if not exists:
        db.add(UserSkill(user_id=user.id, skill_id=skill_id, source="not_learned"))
    db.commit()
