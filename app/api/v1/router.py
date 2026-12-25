from fastapi import APIRouter

from app.api.v1.endpoints import (admin, admin_content, avatar, oauth, study, admin_aptitude, admin_exams, aptitude, assessments, auth, careers, chatbot, jobs, notifications, progress, resources, resumes, roadmaps,
                                  skill_gaps, skills, users)

api_router = APIRouter()
for m in (auth, users, resumes, skills, careers, jobs, assessments, skill_gaps, roadmaps, resources, progress, chatbot, notifications, admin, admin_content, avatar, oauth, study, aptitude, admin_aptitude, admin_exams):
    api_router.include_router(m.router)
api_router.include_router(admin_content.login_router)
api_router.include_router(oauth.account_router)
