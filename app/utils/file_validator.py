import os
import re
import uuid

from app.core.config import settings
from app.core.exceptions import AppError

RESUME_INVALID = "Upload a readable PDF within the size limit."


def safe_filename(name: str | None) -> str:
    base = os.path.basename((name or "resume.pdf").replace("\\", "/"))
    base = re.sub(r"[^A-Za-z0-9._ -]", "_", base)[:120] or "resume.pdf"
    return base if base.lower().endswith(".pdf") else base + ".pdf"


def validate_pdf_bytes(data: bytes) -> None:
    limit = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if not data or len(data) > limit or not data.startswith(b"%PDF-"):
        raise AppError("RESUME_INVALID", RESUME_INVALID, 400)


def storage_name() -> str:
    return f"{uuid.uuid4().hex}.pdf"
