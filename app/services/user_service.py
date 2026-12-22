import os

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.models.models import (Assessment, AssessmentAnswer, AssessmentAttempt, JobDescription, JobSkill, PasswordReset, Profile,
                               Progress, RefreshToken, Resume, Roadmap, RoadmapTopic, ChatMessage, Notification, SkillAnalysis, SkillGap, User, UserSkill, Career)
from app.schemas.schemas import ProfileUpdate


def update_profile(db: Session, user: User, body: ProfileUpdate) -> User:
    data = body.model_dump(exclude_unset=True)
    if "name" in data and data["name"]:
        user.name = data.pop("name").strip()
    else:
        data.pop("name", None)
    if user.profile is None:
        user.profile = Profile(interests=[])
    if data.get("target_career_id") and not db.get(Career, data["target_career_id"]):
        raise AppError("NOT_FOUND", "Career not found.", 404)
    for k, v in data.items():
        setattr(user.profile, k, v)
    db.commit()
    return user


def delete_account(db: Session, user: User) -> None:
    """Removes the user's data and private files (data-lifecycle requirement)."""
    uid = user.id
    from app.api.v1.endpoints.avatar import remove_files
    remove_files(uid)
    for r in db.scalars(select(Resume).where(Resume.user_id == uid)):
        try:
            os.remove(r.private_path)
        except OSError:
            pass
    attempts = select(AssessmentAttempt.id).where(AssessmentAttempt.user_id == uid)
    roadmaps = select(Roadmap.id).where(Roadmap.user_id == uid)
    analyses = select(SkillAnalysis.id).where(SkillAnalysis.user_id == uid)
    jobs = select(JobDescription.id).where(JobDescription.user_id == uid)
    db.execute(delete(Progress).where(Progress.user_id == uid))
    db.execute(delete(RoadmapTopic).where(RoadmapTopic.roadmap_id.in_(roadmaps)))
    db.execute(delete(Roadmap).where(Roadmap.user_id == uid))
    db.execute(delete(SkillGap).where(SkillGap.analysis_id.in_(analyses)))
    db.execute(delete(SkillAnalysis).where(SkillAnalysis.user_id == uid))
    db.execute(delete(AssessmentAnswer).where(AssessmentAnswer.attempt_id.in_(attempts)))
    db.execute(delete(AssessmentAttempt).where(AssessmentAttempt.user_id == uid))
    db.execute(delete(JobSkill).where(JobSkill.job_id.in_(jobs)))
    db.execute(delete(JobDescription).where(JobDescription.user_id == uid))
    for model in (Notification, ChatMessage, UserSkill, Resume, RefreshToken, PasswordReset, Profile):
        db.execute(delete(model).where(model.user_id == uid))
    db.delete(user)
    db.commit()
