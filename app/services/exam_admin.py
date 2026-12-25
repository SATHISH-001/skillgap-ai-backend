"""Monitored exams, stored in the same Firestore collections and shapes as the AptiSecure site."""
import secrets
import time
import uuid

from app.core.exceptions import AppError, not_found
from app.services.quiz_service import db

FIELDS = ("title", "description", "durationMinutes", "status", "testCode", "eligibility", "maxAttempts",
          "showCorrectAnswers", "randomizeQuestions", "randomizeOptions")


def _now() -> int:
    return int(time.time() * 1000)


def _docs(client, name: str) -> dict:
    return {d.id: d.to_dict() for d in client.collection(name).stream()}


def _attempts(client, test_id: str) -> list[dict]:
    return [d.to_dict() for d in client.collection("attempts").where("testId", "==", test_id).stream()]


def _test(client, test_id: str) -> dict:
    t = client.collection("tests").document(test_id).get().to_dict()
    if not t:
        raise not_found("Test")
    return t


def list_exams() -> list[dict]:
    client = db()
    bank, keys = _docs(client, "question_bank"), _docs(client, "answer_keys")
    counts: dict = {}
    for a in _docs(client, "attempts").values():
        counts[a.get("testId")] = counts.get(a.get("testId"), 0) + 1
    out = []
    for test_id, t in _docs(client, "tests").items():
        questions = []
        for qid in t.get("questionIds", []):
            q, k = bank.get(qid), keys.get(qid, {})
            if q:
                ids = [o["id"] for o in q["options"]]
                correct = k.get("correctOptionId")
                questions.append({"id": qid, "q": q.get("questionText", ""), "options": [o["text"] for o in q["options"]],
                                  "answer": ids.index(correct) if correct in ids else 0,
                                  "explanation": k.get("explanation", ""), "marks": k.get("marks", 1),
                                  "negativeMarks": k.get("negativeMarks", 0)})
        out.append({**{f: t[f] for f in FIELDS if f in t}, "id": test_id, "questions": questions,
                    "attempts": counts.get(test_id, 0), "resultPublished": bool(t.get("resultPublished"))})
    return out


def save_exam(test_id: str | None, data: dict) -> str:
    client = db()
    tests = client.collection("tests")
    old = _test(client, test_id) if test_id else {}
    test_id = test_id or f"test_{uuid.uuid4().hex[:12]}"
    questions = data.pop("questions")
    code = data["testCode"].upper() or old.get("testCode") or secrets.token_hex(3).upper()
    if any(d.id != test_id for d in tests.where("testCode", "==", code).stream()):
        raise AppError("CONFLICT", "Another test already uses that test code.", 409)
    update = {**data, "testCode": code, "id": test_id, "updatedAt": _now()}
    # Once students have attempted it, questions are frozen so their results stay correct.
    if not (old and _attempts(client, test_id)):
        batch, ids = client.batch(), []
        for q in questions:
            qid = q["id"] or f"q_{uuid.uuid4().hex[:12]}"
            previous = client.collection("question_bank").document(qid).get().to_dict() or {}
            option_ids = [o["id"] for o in previous.get("options", [])]
            option_ids += [f"opt_{uuid.uuid4().hex[:8]}" for _ in q["options"][len(option_ids):]]
            options = [{"id": i, "text": text} for i, text in zip(option_ids, q["options"])]
            batch.set(client.collection("question_bank").document(qid),
                      {"id": qid, "questionText": q["q"], "options": options, "marks": q["marks"],
                       "negativeMarks": q["negativeMarks"], "category": previous.get("category", "General")}, merge=True)
            batch.set(client.collection("answer_keys").document(qid),
                      {"id": qid, "correctOptionId": options[q["answer"]]["id"], "explanation": q["explanation"],
                       "marks": q["marks"], "negativeMarks": q["negativeMarks"]})
            ids.append(qid)
        batch.commit()
        update.update(questionIds=ids, totalQuestions=len(ids), totalMarks=sum(q["marks"] for q in questions))
    if not old:
        update.update(createdAt=_now(), resultPublished=False)
    tests.document(test_id).set(update, merge=True)
    return test_id


def delete_exam(test_id: str) -> None:
    client = db()
    if _attempts(client, test_id):
        raise AppError("CONFLICT", "Students have attempted this test. Set it to draft instead.", 409)
    client.collection("tests").document(test_id).delete()


def score(a: dict, questions: dict, keys: dict) -> dict:
    """Same marking rules as calculateResults on the AptiSecure site."""
    total_score, c, w, u, cats, review = 0, 0, 0, 0, {}, {}
    for qid in a["questionOrder"]:
        q, k = questions.get(qid), keys.get(qid)
        if not q or not k:
            continue
        cat = cats.setdefault(q.get("category", "General"), {"correct": 0, "wrong": 0, "total": 0, "score": 0})
        cat["total"] += 1
        review[qid] = {"correct": k["correctOptionId"], "explanation": k.get("explanation", "")}
        chosen = (a.get("answers", {}).get(qid) or {}).get("selectedOptionId")
        if not chosen:
            u += 1
            continue
        right = chosen == k["correctOptionId"]
        marks = k.get("marks", 0) if right else -k.get("negativeMarks", 0)
        c, w = c + right, w + (not right)
        total_score += marks
        cat["correct" if right else "wrong"] += 1
        cat["score"] += marks
    return {"score": round(total_score, 2), "correctCount": c, "wrongCount": w, "unansweredCount": u,
            "accuracy": round(100 * c / (c + w), 2) if c + w else 0, "categoryScores": cats, "review": review}


def publish(test_id: str, on: bool) -> int:
    client = db()
    ref = client.collection("tests").document(test_id)
    t = _test(client, test_id)
    done = []
    if on:
        bank, keys = _docs(client, "question_bank"), _docs(client, "answer_keys")
        done = [a for a in _attempts(client, test_id) if a["status"] != "IN_PROGRESS"]
        for a in done:
            r = score(a, bank, keys)
            seconds = max(0, round((a["submittedAt"] - a["startedAt"]) / 1000))
            common = {"attemptId": a["id"], "candidateId": a["candidateId"], "testId": test_id,
                      "testTitle": t["title"], "testCode": t.get("testCode", ""), "score": r["score"],
                      "totalMarks": t.get("totalMarks", 0), "accuracy": r["accuracy"]}
            total = t.get("totalMarks", 0)
            ref.collection("board").document(a["id"]).set({
                **common, "name": a.get("candidateName", ""), "registerNumber": a.get("candidateRegisterNumber", ""),
                "department": a.get("candidateDepartment", ""), "year": a.get("candidateYear", ""),
                "pct": round(100 * r["score"] / total, 2) if total else 0, "timeTaken": seconds,
                "submittedAt": a["submittedAt"], "status": a["status"]})
            ref.collection("results").document(a["id"]).set({
                **common, **r, "review": r["review"] if t.get("showCorrectAnswers") else {},
                "timeTakenSeconds": seconds, "autoSubmitted": bool(a.get("autoSubmitted")),
                "submitReason": a.get("submitReason", "")})
    ref.update({"resultPublished": on, "resultPublishedAt": _now() if on else None,
                **({"resultsCalculatedAt": _now()} if on else {})})
    return len(done)


def monitor() -> dict:
    client = db()
    requests = [r for r in _docs(client, "resume_requests").values() if r.get("status") == "PENDING"]
    live = [{"id": a["id"], "name": a.get("candidateName", ""), "test": a.get("testTitle", ""),
             "answered": len(a.get("answers", {})), "total": len(a.get("questionOrder", [])),
             "network": a.get("networkStatus"), "violations": len(a.get("violationLog", []))}
            for a in _docs(client, "attempts").values() if a.get("status") == "IN_PROGRESS" and a["expiresAt"] > _now()]
    return {"requests": requests, "live": live}


def review_resume(request_id: str, approve: bool, extra: int, admin_id: str) -> None:
    client = db()
    ref = client.collection("resume_requests").document(request_id)
    r = ref.get().to_dict()
    if not r or r.get("status") != "PENDING":
        raise not_found("Pending request")
    t = _now()
    batch = client.batch()
    if approve:
        attempt = client.collection("attempts").document(r["attemptId"])
        a = attempt.get().to_dict()
        if not a or a["status"] == "IN_PROGRESS":
            raise AppError("CONFLICT", "This attempt can't be resumed.", 409)
        remaining = max(60000, a.get("remainingMs", 0) + extra * 60000)
        batch.update(attempt, {"status": "IN_PROGRESS", "submittedAt": None, "submitReason": None, "autoSubmitted": False,
                               "expiresAt": t + remaining, "startedAt": a["startedAt"] + t - (a.get("submittedAt") or t),
                               "resumeApproved": True, "resumeApprovedBy": admin_id, "resumeApprovedAt": t,
                               "resumeCount": a.get("resumeCount", 0) + 1})
    batch.update(ref, {"status": "APPROVED" if approve else "REJECTED", "reviewedAt": t, "reviewedBy": admin_id})
    batch.commit()


def students() -> list[dict]:
    from firebase_admin import auth

    from app.services.aptitude_service import _firebase_app

    client = db()
    disabled = {u.uid for u in auth.list_users(app=_firebase_app()).iterate_all() if u.disabled}
    return [{**{k: u.get(k, "") for k in ("email", "displayName", "registerNumber", "department", "year")},
             "uid": i, "disabled": i in disabled}
            for i, u in _docs(client, "users").items() if u.get("role") == "CANDIDATE"]


def update_student(uid: str, data: dict) -> None:
    from firebase_admin import auth

    from app.services.aptitude_service import _firebase_app

    ref = db().collection("users").document(uid)
    if (ref.get().to_dict() or {}).get("role") != "CANDIDATE":
        raise not_found("Student")
    auth.update_user(uid, disabled=data.pop("disabled"), app=_firebase_app())
    ref.update(data)
