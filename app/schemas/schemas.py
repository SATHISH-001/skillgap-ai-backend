import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---- auth ----
class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def _digit(cls, v: str) -> str:
        if not re.search(r"\d", v):
            raise ValueError("password needs a number")
        return v


class VerifiedRegisterIn(RegisterIn):
    otp: str = Field(pattern=r"^\d{6}$")


class OtpIn(BaseModel):
    email: EmailStr


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class RefreshIn(BaseModel):
    refresh_token: str


class ForgotIn(BaseModel):
    email: EmailStr


class ResetIn(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def _digit(cls, v: str) -> str:
        if not re.search(r"\d", v):
            raise ValueError("password needs a number")
        return v


class ProfileOut(ORM):
    education: str | None = None
    experience: str | None = None
    hours_per_week: int = 8
    interests: list[str] = []
    target_career_id: str | None = None


class UserOut(ORM):
    id: str
    name: str
    email: str
    role: str
    profile: ProfileOut | None = None


class AuthOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut
    is_new_user: bool = False


class ProfileUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    education: str | None = Field(default=None, max_length=200)
    experience: str | None = Field(default=None, max_length=4000)
    hours_per_week: int | None = Field(default=None, ge=1, le=60)
    interests: list[str] | None = Field(default=None, max_length=20)
    target_career_id: str | None = None


# ---- resumes / skills ----
class ResumeOut(ORM):
    id: str
    filename: str
    status: str
    created_at: datetime


class DeclaredIn(BaseModel):
    skill_ids: list[str] = Field(max_length=200)


class NotLearnedIn(BaseModel):
    skill_id: str


class JobIn(BaseModel):
    title: str = Field(default="Pasted job", max_length=200)
    description: str = Field(min_length=20, max_length=20000)


# ---- assessments ----
class GenerateIn(BaseModel):
    skill_id: str


class AnswerIn(BaseModel):
    question_id: str
    selected_index: int | None = Field(default=None, ge=0, le=9)


class SubmitIn(BaseModel):
    answers: list[AnswerIn] = Field(max_length=100)


class QuestionOut(BaseModel):  # intentionally has no answer key
    id: str
    prompt: str
    options: list[str]
    topic: str
    difficulty: int


# ---- gaps / roadmap ----
class AnalyzeIn(BaseModel):
    career_id: str | None = None
    job_id: str | None = None


class RoadmapIn(BaseModel):
    analysis_id: str
    days: int = Field(default=30, ge=7, le=180)


class TopicStatusIn(BaseModel):
    status: str = Field(pattern="^(todo|in_progress|done)$")


# ---- admin ----
class SkillIn(BaseModel):
    canonical_name: str = Field(min_length=1, max_length=100)
    category: str = "general"
    aliases: list[str] = []
    prerequisites: list[str] = []
    topics: list[str] = []
    practical_task: str | None = None


class CareerSkillIn(BaseModel):
    skill_id: str
    required_level: float = Field(gt=0, le=100)
    weight: float = Field(gt=0)


class CareerIn(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    description: str = ""
    skills: list[CareerSkillIn] = []


class AssessmentIn(BaseModel):
    skill_id: str
    title: str


class QuestionIn(BaseModel):
    assessment_id: str
    prompt: str = Field(min_length=5)
    options: list[str] = Field(min_length=2, max_length=6)
    correct_index: int = Field(ge=0)
    topic: str = "General"
    difficulty: int = Field(default=1, ge=1, le=3)
    explanation: str = ""


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
