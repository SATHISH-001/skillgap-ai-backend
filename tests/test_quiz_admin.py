import io

import pytest
from openpyxl import Workbook

from app.core.exceptions import AppError
from app.services import quiz_admin


def book(*rows):
    wb = Workbook()
    for row in (quiz_admin.HEADERS, *rows):
        wb.active.append(list(row))
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def test_excel_rows_become_questions():
    q = quiz_admin.parse_excel(book(["2+2?", 3, 4, "", "", "b", "sum"]))
    assert q == [{"q": "2+2?", "options": ["3", "4"], "answer": 1, "explanation": "sum"}]


def test_bad_answer_is_rejected():
    with pytest.raises(AppError, match="Row 2"):
        quiz_admin.parse_excel(book(["2+2?", 3, 4, "", "", "D", ""]))


def test_admin_route_is_protected(client):
    assert client.get("/api/v1/admin/aptitude/sets").status_code == 401
