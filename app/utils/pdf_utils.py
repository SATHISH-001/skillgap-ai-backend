import re
import unicodedata

import pymupdf as fitz  # PyMuPDF

from app.core.exceptions import AppError
from app.utils.file_validator import RESUME_INVALID

MAX_PAGES = 20
MAX_CHARS = 200_000


def extract_text(path: str) -> str:
    """Parse a stored PDF. Text only: no scripts or embedded files are executed."""
    try:
        with fitz.open(path) as doc:
            if doc.is_encrypted or doc.page_count > MAX_PAGES:
                raise AppError("RESUME_INVALID", RESUME_INVALID, 400)
            text = "\n".join(page.get_text("text", sort=True) for page in doc)
    except AppError:
        raise
    except Exception:
        raise AppError("RESUME_INVALID", RESUME_INVALID, 400)
    return clean_text(text)[:MAX_CHARS]


def clean_text(text: str) -> str:
    """Normalise ligatures (ﬁ -> fi), odd spaces, zero-width characters and soft hyphens so skill names match."""
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"[\u200b\u200c\u200d\u2060\ufeff\u00ad]", "", text)
    text = text.replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()
