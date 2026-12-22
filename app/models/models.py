"""All tables. Primary keys are UUID strings (portable across PostgreSQL and SQLite)."""
import uuid
from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.security import utcnow
from app.database.base import Base


def uid() -> str:
    return str(uuid.uuid4())


def pk() -> Mapped[str]:
    return mapped_column(String(36), primary_key=True, default=uid)


def fk(table: str, nullable: bool = False, index: bool = True) -> Mapped[str]:
    return mapped_column(String(36), ForeignKey(f"{table}.id", ondelete="CASCADE" if not nullable else "SET NULL"), nullable=nullable, index=index)


def created() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), default=utcnow)


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = pk()
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="student")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = created()
    profile: Mapped["Profile"] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")


class Profile(Base):
    __tablename__ = "profiles"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    education: Mapped[str | None] = mapped_column(String(200), nullable=True)
    experience: Mapped[str | None] = mapped_column(Text, nullable=True)
    hours_per_week: Mapped[int] = mapped_column(Integer, default=8)
    interests: Mapped[list] = mapped_column(JSON, default=list)
    target_career_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("careers.id", ondelete="SET NULL"), nullable=True)
    user: Mapped[User] = relationship(back_populates="profile")


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = fk("users")
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = created()


class EmailOtp(Base):
    __tablename__ = "email_otps"
    email: Mapped[str] = mapped_column(String(254), primary_key=True)
    code_hash: Mapped[str] = mapped_column(String(64))
    attempts: Mapped[int] = mapped_column(default=0)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class PasswordReset(Base):
    __tablename__ = "password_resets"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = fk("users")
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Resume(Base):
    __tablename__ = "resumes"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = fk("users")
    filename: Mapped[str] = mapped_column(String(255))
    private_path: Mapped[str] = mapped_column(String(500))
    extracted_text: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="uploaded")  # uploaded | no_text | analyzed
    created_at: Mapped[datetime] = created()


class Skill(Base):
    __tablename__ = "skills"
    id: Mapped[str] = pk()
    canonical_name: Mapped[str] = mapped_column(String(100), unique=True)
    category: Mapped[str] = mapped_column(String(50), default="general")
    aliases: Mapped[list] = mapped_column(JSON, default=list)
    prerequisites: Mapped[list] = mapped_column(JSON, default=list)  # canonical names
    topics: Mapped[list] = mapped_column(JSON, default=list)
    practical_task: Mapped[str | None] = mapped_column(String(300), nullable=True)


class UserSkill(Base):
    """source: declared (user-confirmed from resume/manual) | assessment | not_learned"""
    __tablename__ = "user_skills"
    __table_args__ = (UniqueConstraint("user_id", "skill_id", "source"),)
    id: Mapped[str] = pk()
    user_id: Mapped[str] = fk("users")
    skill_id: Mapped[str] = fk("skills")
    source: Mapped[str] = mapped_column(String(20))
    proficiency: Mapped[float | None] = mapped_column(Float, nullable=True)
    evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class Career(Base):
    __tablename__ = "careers"
    id: Mapped[str] = pk()
    title: Mapped[str] = mapped_column(String(120), unique=True)
    description: Mapped[str] = mapped_column(Text, default="")


class CareerSkill(Base):
    __tablename__ = "career_skills"
    __table_args__ = (UniqueConstraint("career_id", "skill_id"),)
    id: Mapped[str] = pk()
    career_id: Mapped[str] = fk("careers")
    skill_id: Mapped[str] = fk("skills")
    required_level: Mapped[float] = mapped_column(Float)
    weight: Mapped[float] = mapped_column(Float)


class JobDescription(Base):
    __tablename__ = "job_descriptions"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = fk("users")
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = created()


class JobSkill(Base):
    __tablename__ = "job_skills"
    id: Mapped[str] = pk()
    job_id: Mapped[str] = fk("job_descriptions")
    skill_id: Mapped[str] = fk("skills")
    required_level: Mapped[float] = mapped_column(Float)
    weight: Mapped[float] = mapped_column(Float)
    required: Mapped[bool] = mapped_column(Boolean, default=True)
    evidence: Mapped[str | None] = mapped_column(Text, nullable=True)


class Assessment(Base):
    __tablename__ = "assessments"
    id: Mapped[str] = pk()
    skill_id: Mapped[str] = fk("skills")
    title: Mapped[str] = mapped_column(String(200))
    difficulty: Mapped[int] = mapped_column(Integer, default=1)
    version: Mapped[int] = mapped_column(Integer, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Question(Base):
    __tablename__ = "questions"
    id: Mapped[str] = pk()
    assessment_id: Mapped[str] = fk("assessments")
    prompt: Mapped[str] = mapped_column(Text)
    options: Mapped[list] = mapped_column(JSON)
    correct_index: Mapped[int] = mapped_column(Integer)  # never serialised to clients before submission
    topic: Mapped[str] = mapped_column(String(100), default="General")
    difficulty: Mapped[int] = mapped_column(Integer, default=1)
    explanation: Mapped[str] = mapped_column(Text, default="")
    reviewed: Mapped[bool] = mapped_column(Boolean, default=False)  # human-review flag for AI-drafted items


class AssessmentAttempt(Base):
    __tablename__ = "assessment_attempts"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = fk("users")
    assessment_id: Mapped[str] = fk("assessments")
    version: Mapped[int] = mapped_column(Integer)
    question_ids: Mapped[list] = mapped_column(JSON)  # frozen at start
    status: Mapped[str] = mapped_column(String(20), default="in_progress")
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    started_at: Mapped[datetime] = created()
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AssessmentAnswer(Base):
    __tablename__ = "assessment_answers"
    __table_args__ = (UniqueConstraint("attempt_id", "question_id"),)
    id: Mapped[str] = pk()
    attempt_id: Mapped[str] = fk("assessment_attempts")
    question_id: Mapped[str] = fk("questions")
    selected_index: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_correct: Mapped[bool] = mapped_column(Boolean, default=False)
    score: Mapped[float] = mapped_column(Float, default=0)


class SkillAnalysis(Base):
    __tablename__ = "skill_analyses"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = fk("users")
    career_id: Mapped[str | None] = fk("careers", nullable=True)
    job_id: Mapped[str | None] = fk("job_descriptions", nullable=True)
    target_title: Mapped[str] = mapped_column(String(200))
    readiness: Mapped[float | None] = mapped_column(Float, nullable=True)
    coverage: Mapped[float] = mapped_column(Float)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = created()


class SkillGap(Base):
    __tablename__ = "skill_gaps"
    id: Mapped[str] = pk()
    analysis_id: Mapped[str] = fk("skill_analyses")
    skill_id: Mapped[str] = fk("skills")
    required_level: Mapped[float] = mapped_column(Float)
    assessed: Mapped[float | None] = mapped_column(Float, nullable=True)
    weight: Mapped[float] = mapped_column(Float)
    gap: Mapped[float | None] = mapped_column(Float, nullable=True)
    weighted_shortfall: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(20))
    evidence_source: Mapped[str] = mapped_column(String(60))
    priority: Mapped[int] = mapped_column(Integer)


class Roadmap(Base):
    __tablename__ = "roadmaps"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = fk("users")
    analysis_id: Mapped[str] = fk("skill_analyses")  # source analysis
    title: Mapped[str] = mapped_column(String(200))
    duration_days: Mapped[int] = mapped_column(Integer)
    hours_per_week: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="active")
    deferred: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = created()


class RoadmapTopic(Base):
    __tablename__ = "roadmap_topics"
    id: Mapped[str] = pk()
    roadmap_id: Mapped[str] = fk("roadmaps")
    skill_id: Mapped[str] = fk("skills")
    topic: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(10), default="learn")  # learn | assess | practice
    sequence: Mapped[int] = mapped_column(Integer)
    week_start: Mapped[int] = mapped_column(Integer)
    week_end: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="todo")
    practical_task: Mapped[str | None] = mapped_column(String(300), nullable=True)


class Resource(Base):
    __tablename__ = "resources"
    id: Mapped[str] = pk()
    skill_id: Mapped[str] = fk("skills")
    title: Mapped[str] = mapped_column(String(200))
    url: Mapped[str] = mapped_column(String(500))
    difficulty: Mapped[str] = mapped_column(String(20), default="beginner")
    kind: Mapped[str] = mapped_column(String(20), default="docs")
    verified: Mapped[bool] = mapped_column(Boolean, default=False)


class Progress(Base):
    __tablename__ = "progress"
    __table_args__ = (UniqueConstraint("user_id", "topic_id"),)
    id: Mapped[str] = pk()
    user_id: Mapped[str] = fk("users")
    topic_id: Mapped[str] = fk("roadmap_topics")
    completed_at: Mapped[datetime] = created()


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = fk("users")
    role: Mapped[str] = mapped_column(String(10))  # user | assistant
    message: Mapped[str] = mapped_column(Text)
    sources: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = created()


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = fk("users")
    title: Mapped[str] = mapped_column(String(100))
    body: Mapped[str] = mapped_column(Text)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = created()


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[str] = pk()
    admin_id: Mapped[str] = fk("users")
    action: Mapped[str] = mapped_column(String(50))
    detail: Mapped[str] = mapped_column(String(300))
    created_at: Mapped[datetime] = created()


class ActivityLog(Base):
    __tablename__ = "activity_logs"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = fk("users")
    event_type: Mapped[str] = mapped_column(String(40), index=True)
    entity_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = created()


class AIUsageLog(Base):
    __tablename__ = "ai_usage_logs"
    id: Mapped[str] = pk()
    feature: Mapped[str] = mapped_column(String(40))
    model_name: Mapped[str] = mapped_column(String(80))
    input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latency_ms: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(10))
    error_code: Mapped[str | None] = mapped_column(String(60), nullable=True)
    created_at: Mapped[datetime] = created()


class ArchivedQuestion(Base):
    """Kept for past attempt results; never served or reviewed again."""
    __tablename__ = "archived_questions"
    question_id: Mapped[str] = mapped_column(String(36), ForeignKey("questions.id", ondelete="CASCADE"), primary_key=True)
    created_at: Mapped[datetime] = created()


class OAuthAccount(Base):
    __tablename__ = "oauth_accounts"
    __table_args__ = (UniqueConstraint("provider", "subject"),)
    id: Mapped[str] = pk()
    provider: Mapped[str] = mapped_column(String(10))
    subject: Mapped[str] = mapped_column(String(100))
    user_id: Mapped[str] = fk("users")
    email: Mapped[str | None] = mapped_column(String(254), nullable=True)  # provider email at last sign-in
    created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class OAuthTransaction(Base):
    """Hashed, expiring, single-use values: Google nonces, GitHub state and callback exchange codes."""
    __tablename__ = "oauth_transactions"
    id: Mapped[str] = pk()
    kind: Mapped[str] = mapped_column(String(20))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class Avatar(Base):
    __tablename__ = "avatars"
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    filename: Mapped[str] = mapped_column(String(60))
    updated_at: Mapped[datetime] = created()


class ReminderSetting(Base):
    __tablename__ = "reminder_settings"
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    last_sent_on: Mapped[str | None] = mapped_column(String(10), nullable=True)
