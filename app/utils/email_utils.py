import logging
import smtplib
from email.message import EmailMessage

from app.core.config import settings

log = logging.getLogger("skillgap.email")


def send_reset_email(email: str, code: str) -> None:
    """Sends the 6-digit reset code through the same mailer as sign-up codes."""
    send_otp_email(email, code)


def send_otp_email(email: str, code: str) -> None:
    if not settings.SMTP_HOST:
        if settings.DEBUG and settings.ENVIRONMENT != "production":
            log.warning("DEV ONLY registration code for %s: %s", email, code)
            return
        raise RuntimeError("SMTP is not configured")
    msg = EmailMessage()
    msg["Subject"] = "Your SkillGap AI verification code"
    msg["From"] = settings.SMTP_FROM or settings.SMTP_USER
    msg["To"] = email
    msg.set_content(f"Your code is {code}. It expires in {settings.OTP_EXPIRE_MINUTES} minutes.")
    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=20) as s:
        s.starttls()
        if settings.SMTP_USER:
            s.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        s.send_message(msg)
