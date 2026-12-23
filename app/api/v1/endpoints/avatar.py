import base64
from pathlib import Path

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.dependencies import get_current_user
from app.core.exceptions import AppError, not_found
from app.database.session import get_db
from app.models.models import Avatar, User

router = APIRouter(prefix="/users/me/avatar", tags=["users"])
MAX_BYTES = 2 * 1024 * 1024
TYPES = {b"\xff\xd8\xff": ("jpg", "image/jpeg"), b"\x89PNG": ("png", "image/png")}


def _dir() -> Path:
    d = Path(settings.STORAGE_DIR) / "avatars"
    d.mkdir(parents=True, exist_ok=True)
    return d


def remove_files(user_id: str) -> None:
    for f in _dir().glob(f"{user_id}.*"):
        f.unlink(missing_ok=True)


@router.post("", status_code=204)
async def upload(file: UploadFile = File(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _save(await file.read(MAX_BYTES + 1), user, db)


class PhotoIn(BaseModel):
    image: str = Field(max_length=3_000_000)  # base64


@router.post("/base64", status_code=204)
def upload_base64(body: PhotoIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Used by the app: plain JSON is more reliable than multipart on phones."""
    try:
        data = base64.b64decode(body.image, validate=True)
    except ValueError:
        raise AppError("IMAGE_INVALID", "Upload a JPEG, PNG or WebP image.", 422)
    _save(data, user, db)


def _save(data: bytes, user: User, db: Session) -> None:
    if len(data) > MAX_BYTES:
        raise AppError("IMAGE_TOO_LARGE", "Choose an image under 2 MB.", 413)
    kind = next((v for k, v in TYPES.items() if data.startswith(k)), None) or (("webp", "image/webp") if data[:4] == b"RIFF" and data[8:12] == b"WEBP" else None)
    if not kind:
        raise AppError("IMAGE_INVALID", "Upload a JPEG, PNG or WebP image.", 422)
    remove_files(user.id)
    name = f"{user.id}.{kind[0]}"  # server-chosen name; the uploaded filename is never used
    (_dir() / name).write_bytes(data)
    db.merge(Avatar(user_id=user.id, filename=name))
    db.commit()


@router.get("")
def download(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    a = db.get(Avatar, user.id)
    path = _dir() / a.filename if a else None
    if not path or not path.exists():
        raise not_found("Profile photo")
    return FileResponse(path, media_type={"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}[path.suffix[1:]], headers={"Cache-Control": "private, no-cache"})
