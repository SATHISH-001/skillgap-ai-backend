from app.services import exam_admin


def test_marking_with_negative_marks():
    keys = {q: {"correctOptionId": "a", "marks": 2, "negativeMarks": 0.5} for q in ("1", "2", "3")}
    attempt = {"questionOrder": ["1", "2", "3"], "answers": {"1": {"selectedOptionId": "a"}, "2": {"selectedOptionId": "b"}}}
    r = exam_admin.score(attempt, {q: {} | {"category": "x"} for q in keys}, keys)
    assert (r["score"], r["correctCount"], r["wrongCount"], r["unansweredCount"]) == (1.5, 1, 1, 1)


def test_exam_admin_is_protected(client):
    assert client.get("/api/v1/admin/exams").status_code == 401
