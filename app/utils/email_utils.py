import logging

from app.core.config import settings

log = logging.getLogger("skillgap.email")


def send_reset_email(email: str, token: str) -> None:
    """Placeholder mailer. Wire SMTP/provider here. The token is only logged in debug mode."""
    if settings.DEBUG and settings.ENVIRONMENT != "production":
        log.warning("DEV ONLY password reset code for %s: %s", email, token)
