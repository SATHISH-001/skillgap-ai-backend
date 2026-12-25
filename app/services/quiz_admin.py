"""Admin management of practice sets and mock tests in Firestore, including Excel import."""
import io
import uuid
import zipfile

from app.core.exceptions import AppError, not_found
from app.services.quiz_service import db

HEADERS = ["question", "option_a", "option_b", "option_c", "option_d", "answer", "explanation"]


def parse_excel(data: bytes) -> list[dict]:
    """Row 1 holds the headers above. answer is A, B, C or D."""
    from openpyxl import load_workbook

    try:
        rows = load_workbook(io.BytesIO(data), read_only=True).active.iter_rows(values_only=True)
        head = [str(c or "").strip().lower() for c in next(rows)]
    except (zipfile.BadZipFile, KeyError, OSError, StopIteration):
        raise AppError("INVALID_FILE", "Upload a valid .xlsx file.", 422)
    if any(h not in head for h in HEADERS[:6]):
        raise AppError("INVALID_FILE", "First row must be: " + ", ".join(HEADERS), 422)
    out = []
    for number, row in enumerate(rows, start=2):
        cell = {h: "" if v is None else str(v).strip() for h, v in zip(head, row)}
        if not any(cell.values()):
            continue
        options = [cell.get(f"option_{x}", "") for x in "abcd"]
        while options and not options[-1]:
            options.pop()
        letter = cell.get("answer", "").upper()
        index = "ABCD".find(letter) if len(letter) == 1 else -1
        if not cell.get("question") or len(options) < 2 or "" in options or not 0 <= index < len(options):
            raise AppError("INVALID_ROW", f"Row {number}: check the question, options and answer letter.", 422)
        out.append({"q": cell["question"], "options": options, "answer": index, "explanation": cell.get("explanation", "")})
        if len(out) > 100:
            raise AppError("INVALID_FILE", "A test can hold at most 100 questions.", 422)
    return out


def list_sets() -> list[dict]:
    return [{"id": d.id, "kind": "practice", **d.to_dict()} for d in db().collection("practice_sets").stream()]


def save_set(set_id: str | None, data: dict) -> tuple[str, bool]:
    col = db().collection("practice_sets")
    if set_id and not col.document(set_id).get().to_dict():
        raise not_found("Test")
    new = not set_id
    set_id = set_id or uuid.uuid4().hex[:20]
    col.document(set_id).set(data)
    return set_id, new


def delete_set(set_id: str) -> None:
    db().collection("practice_sets").document(set_id).delete()
