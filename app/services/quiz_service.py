"""Aptitude practice stored in Firestore. Answer keys stay on the server until submission."""
import hashlib
import random
import time
import uuid
from datetime import datetime, timedelta, timezone

from app.core.config import settings
from app.core.exceptions import AppError, not_found


def db():
    if not settings.FIREBASE_SERVICE_ACCOUNT_FILE:
        raise AppError("APTITUDE_UNAVAILABLE", "Aptitude practice isn't set up yet.", 503)
    from firebase_admin import firestore

    from app.services.aptitude_service import _firebase_app

    return firestore.client(_firebase_app())


def sets() -> list[dict]:
    out = []
    for doc in db().collection("practice_sets").stream():
        s = doc.to_dict()
        out.append({"id": doc.id, "kind": s.get("kind", "practice"), "category": s["category"], "topic": s["topic"],
                    "minutes": s["minutes"], "count": len(s["questions"])})
    return sorted(out, key=lambda s: (s["category"], s["topic"]))


def _load(attempt_id: str, user_id: str):
    ref = db().collection("practice_attempts").document(attempt_id)
    a = ref.get().to_dict()
    if not a or a["user_id"] != user_id:
        raise not_found("Attempt")
    if not a["result"] and time.time() > a["deadline"] + 5:
        a["result"] = _grade(a)
        ref.update({"result": a["result"]})
    return ref, a


def _grade(a: dict) -> dict:
    total = len(a["questions"])
    correct = sum(a["answers"].get(str(i)) == q["answer"] for i, q in enumerate(a["questions"]))
    answered = len(a["answers"])
    return {"correct": correct, "incorrect": answered - correct, "unanswered": total - answered,
            "accuracy": round(100 * correct / total)}


def _view(attempt_id: str, a: dict) -> dict:
    done = bool(a["result"])
    questions = [q if done else {"q": q["q"], "options": q["options"], "topic": q.get("topic")} for q in a["questions"]]
    return {"id": attempt_id, "topic": a["topic"], "questions": questions, "answers": a["answers"],
            "seconds_left": max(0, int(a["deadline"] - time.time())), "result": a["result"]}


def history(user_id: str) -> list[dict]:
    docs = db().collection("practice_attempts").where("user_id", "==", user_id).stream()
    rows = sorted(((d.id, d.to_dict()) for d in docs), key=lambda r: -r[1]["started"])
    out = []
    for i, a in rows[:50]:
        result = a["result"] or (_grade(a) if time.time() > a["deadline"] else None)
        stats: dict = {}
        for n, q in enumerate(a["questions"] if result else []):
            c = stats.setdefault(q.get("category") or "Other", [0, 0])
            c[0] += a["answers"].get(str(n)) == q["answer"]
            c[1] += 1
        out.append({"id": i, "topic": a["topic"], "started": a["started"], "result": result, "stats": stats})
    return out


def _tag(s: dict) -> list[dict]:
    return [{**q, "category": s["category"], "topic": s["topic"]} for q in s["questions"]]


def _build(client, user_id: str, set_id: str) -> tuple[str, dict]:
    """Returns the stored set id and its title, time limit and questions."""
    if set_id == "saved":
        items = _saved(client, user_id)[1]
        return set_id, {"topic": "Saved questions", "minutes": 10, "questions": [v for v in items.values()][:30]}
    if set_id == "daily" or set_id in MOCKS:
        day = datetime.now(timezone(timedelta(hours=5, minutes=30))).date().isoformat()
        title, count, minutes, category = MOCKS.get(set_id, ("Daily challenge", 10, 10, None))
        pool = [q for d in sorted(client.collection("practice_sets").stream(), key=lambda d: d.id)
                if d.to_dict().get("kind") != "mock" and category in (None, d.to_dict()["category"]) for q in _tag(d.to_dict())]
        rng = random.Random(day) if set_id == "daily" else random.Random()
        stored = f"daily-{day}" if set_id == "daily" else set_id
        return stored, {"topic": title, "minutes": minutes, "questions": rng.sample(pool, min(count, len(pool)))}
    s = client.collection("practice_sets").document(set_id).get().to_dict()
    return set_id, s and {**s, "questions": _tag(s)}


def _saved(client, user_id: str):
    ref = client.collection("practice_saved").document(user_id)
    return ref, (ref.get().to_dict() or {}).get("items", {})


def saved(user_id: str) -> list[dict]:
    return [{"key": k, "topic": v["topic"], "q": v["q"]} for k, v in _saved(db(), user_id)[1].items()]


def save(user_id: str, attempt_id: str, index: int, on: bool) -> dict:
    a = _load(attempt_id, user_id)[1]
    if index >= len(a["questions"]):
        raise not_found("Question")
    q = a["questions"][index]
    ref, items = _saved(db(), user_id)
    key = hashlib.sha1(q["q"].encode()).hexdigest()[:16]
    if on:
        items[key] = {"category": "", "topic": a["topic"], **q}
    else:
        items.pop(key, None)
    ref.set({"items": items})
    return {"saved": on}


def start(user_id: str, set_id: str) -> dict:
    client = db()
    set_id, s = _build(client, user_id, set_id)
    if not s or not s["questions"]:
        raise not_found("Question set")
    # One open attempt per set: starting again resumes it.
    for d in client.collection("practice_attempts").where("user_id", "==", user_id).stream():
        a = d.to_dict()
        if a["set_id"] == set_id and not a["result"] and time.time() < a["deadline"]:
            return _view(d.id, a)
    now = time.time()
    a = {"user_id": user_id, "set_id": set_id, "topic": s["topic"], "questions": s["questions"],
         "answers": {}, "started": now, "deadline": now + 60 * s["minutes"], "result": None}
    attempt_id = uuid.uuid4().hex
    client.collection("practice_attempts").document(attempt_id).set(a)
    return _view(attempt_id, a)


def get(user_id: str, attempt_id: str) -> dict:
    return _view(attempt_id, _load(attempt_id, user_id)[1])


def answer(user_id: str, attempt_id: str, index: int, choice: int) -> dict:
    ref, a = _load(attempt_id, user_id)
    if a["result"]:
        raise AppError("ATTEMPT_CLOSED", "This attempt is already submitted.", 409)
    if index >= len(a["questions"]) or choice >= len(a["questions"][index]["options"]):
        raise AppError("INVALID_ANSWER", "That option doesn't exist.", 422)
    ref.update({f"answers.`{index}`": choice})
    return {"saved": True}


def submit(user_id: str, attempt_id: str) -> dict:
    ref, a = _load(attempt_id, user_id)
    if not a["result"]:
        a["result"] = _grade(a)
        ref.update({"result": a["result"]})
    return _view(attempt_id, a)
