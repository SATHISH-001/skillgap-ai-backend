from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppError
from app.core.security import (aware, create_access_token, hash_password, hash_token, new_opaque_token, utcnow,
                               verify_password)
from app.models.models import OAuthAccount, PasswordReset, Profile, RefreshToken, User
from app.services.activity_service import record
from app.services.oauth_service import Identity
from app.utils.email_utils import send_reset_email

# Verified against a throwaway hash so unknown emails take similar time as wrong passwords.
_DUMMY_HASH = hash_password("not-a-real-password-1")


def _issue(db: Session, user: User) -> dict:
    raw, hashed = new_opaque_token()
    db.add(RefreshToken(user_id=user.id, token_hash=hashed, expires_at=utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)))
    db.commit()
    return {"access_token": create_access_token(user.id, user.role), "refresh_token": raw, "user": user}


def register(db: Session, name: str, email: str, password: str) -> dict:
    email = email.lower().strip()
    if db.scalar(select(User).where(User.email == email)):
        raise AppError("EMAIL_TAKEN", "An account with this email already exists.", 409)
    user = User(name=name.strip(), email=email, password_hash=hash_password(password))
    user.profile = Profile(interests=[])
    db.add(user)
    db.commit()
    return _issue(db, user)


def login(db: Session, email: str, password: str) -> dict:
    user = db.scalar(select(User).where(User.email == email.lower().strip()))
    ok = verify_password(password, user.password_hash if user else _DUMMY_HASH)
    if not user or not ok or not user.is_active:
        raise AppError("INVALID_CREDENTIALS", "Email or password is incorrect.", 401)
    record(db, user.id, "USER_LOGIN")
    return _issue(db, user)


def _find_link(db: Session, who: Identity) -> OAuthAccount | None:
    link = db.scalar(select(OAuthAccount).where(OAuthAccount.provider == who.provider, OAuthAccount.subject == who.subject))
    if link and db.get(User, link.user_id) is None:  # orphan left by a database without FK cascades
        db.delete(link)
        db.flush()
        return None
    return link


def oauth_login(db: Session, who: Identity) -> dict:
    """Sign in by stable provider id. A matching email alone never grants access to an existing account."""
    email = who.email.lower().strip()
    link = _find_link(db, who)
    is_new = False
    if link:
        user = db.get(User, link.user_id)
    else:
        if db.scalar(select(User).where(User.email == email)):
            raise AppError("ACCOUNT_EXISTS", "An account with this email already exists. Sign in the way you did before, "
                           "then connect this provider in Settings.", 409)
        name = (who.name or email.split("@")[0]).strip()[:100]
        user = User(name=name if len(name) >= 2 else "Learner", email=email,
                    password_hash=hash_password(new_opaque_token()[0]))  # role defaults to "student"
        user.profile = Profile(interests=[])
        db.add(user)
        db.flush()
        link = OAuthAccount(provider=who.provider, subject=who.subject, user_id=user.id)
        db.add(link)
        is_new = True
    if not user.is_active:
        raise AppError("ACCOUNT_DISABLED", "This account is disabled.", 403)
    link.email, link.last_login_at = email, utcnow()
    record(db, user.id, "USER_LOGIN")
    try:
        session = _issue(db, user)
    except IntegrityError:  # two first-time sign-ins raced; the other one created the account
        db.rollback()
        raise AppError("OAUTH_FAILED", "Please try signing in again.", 409)
    return {**session, "is_new_user": is_new}


def link_identity(db: Session, user: User, who: Identity) -> None:
    """Attach a provider to the signed-in user. Never touches the password, email or role."""
    link = _find_link(db, who)
    if link and link.user_id != user.id:
        raise AppError("IDENTITY_IN_USE", "That provider account is already connected to another SkillGap AI account.", 409)
    if link:
        return
    if db.scalar(select(OAuthAccount).where(OAuthAccount.user_id == user.id, OAuthAccount.provider == who.provider)):
        raise AppError("PROVIDER_ALREADY_LINKED", "A different account from this provider is already connected.", 409)
    db.add(OAuthAccount(provider=who.provider, subject=who.subject, user_id=user.id, email=who.email.lower().strip()))
    db.commit()


def linked_providers(db: Session, user: User) -> list[str]:
    return sorted(set(db.scalars(select(OAuthAccount.provider).where(OAuthAccount.user_id == user.id))))


def refresh(db: Session, raw: str) -> dict:
    tok = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw)))
    invalid = AppError("INVALID_TOKEN", "Your session has expired. Sign in again.", 401)
    if tok is None:
        raise invalid
    if tok.revoked_at is not None:
        # A rotated token was replayed: assume theft and end every session for this user.
        db.execute(update(RefreshToken).where(RefreshToken.user_id == tok.user_id, RefreshToken.revoked_at.is_(None)).values(revoked_at=utcnow()))
        db.commit()
        raise invalid
    if aware(tok.expires_at) < utcnow():
        raise invalid
    tok.revoked_at = utcnow()
    user = db.get(User, tok.user_id)
    if not user or not user.is_active:
        db.commit()
        raise invalid
    return _issue(db, user)


def logout(db: Session, raw: str) -> None:
    tok = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw)))
    if tok and tok.revoked_at is None:
        tok.revoked_at = utcnow()
        record(db, tok.user_id, "USER_LOGOUT")
        db.commit()


def forgot_password(db: Session, email: str) -> None:
    """Always succeeds from the caller's view so accounts cannot be enumerated."""
    user = db.scalar(select(User).where(User.email == email.lower().strip()))
    if not user:
        return
    raw, hashed = new_opaque_token()
    db.add(PasswordReset(user_id=user.id, token_hash=hashed, expires_at=utcnow() + timedelta(minutes=settings.RESET_TOKEN_EXPIRE_MINUTES)))
    db.commit()
    send_reset_email(user.email, raw)


def reset_password(db: Session, raw: str, new_password: str) -> None:
    pr = db.scalar(select(PasswordReset).where(PasswordReset.token_hash == hash_token(raw)))
    if not pr or pr.used_at is not None or aware(pr.expires_at) < utcnow():
        raise AppError("INVALID_RESET_CODE", "This reset code is invalid or has expired.", 400)
    user = db.get(User, pr.user_id)
    user.password_hash = hash_password(new_password)
    pr.used_at = utcnow()
    db.execute(update(RefreshToken).where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None)).values(revoked_at=utcnow()))
    db.commit()
