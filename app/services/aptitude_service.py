"""Signs a SkillGap user in to the aptitude site with a Firebase custom token."""
from functools import lru_cache

from app.core.config import settings
from app.core.exceptions import AppError
from app.models.models import User


@lru_cache
def _firebase_app():
    import firebase_admin
    from firebase_admin import credentials

    cred = credentials.Certificate(settings.FIREBASE_SERVICE_ACCOUNT_FILE)
    return firebase_admin.initialize_app(cred, name="aptitude")


def _custom_token(email: str, name: str) -> str:
    from firebase_admin import auth, firestore

    app = _firebase_app()
    try:
        # An existing aptitude account with this email keeps its tests and results.
        uid = auth.get_user_by_email(email, app=app).uid
    except auth.UserNotFoundError:
        uid = auth.create_user(email=email, email_verified=True, display_name=name, app=app).uid
    profile = firestore.client(app).collection("users").document(uid).get()
    if profile.exists and profile.to_dict().get("role") == "ADMIN":
        raise AppError("FORBIDDEN", "Exam admins sign in on the aptitude site itself.", 403)
    return auth.create_custom_token(uid, app=app).decode()


def sign_in_url(user: User) -> str:
    if not (settings.APTITUDE_URL and settings.FIREBASE_SERVICE_ACCOUNT_FILE):
        raise AppError("APTITUDE_UNAVAILABLE", "The aptitude check isn't set up yet.", 503)
    # The token goes after '#', which browsers never send to a server.
    return f"{settings.APTITUDE_URL.rstrip('/')}/sso#token={_custom_token(user.email, user.name)}"
