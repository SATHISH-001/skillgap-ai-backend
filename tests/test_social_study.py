from datetime import date

from app.models.models import ReminderSetting
from app.services import study_plan_service

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20


def test_avatar_upload_validates_and_serves(client, auth):
    assert client.get("/api/v1/users/me/avatar", headers=auth).status_code == 404
    assert client.post("/api/v1/users/me/avatar", headers=auth, files={"file": ("a.png", b"not an image", "image/png")}).status_code == 422
    assert client.post("/api/v1/users/me/avatar", headers=auth, files={"file": ("a.png", PNG, "image/png")}).status_code == 204
    r = client.get("/api/v1/users/me/avatar", headers=auth)
    assert r.status_code == 200 and r.content == PNG


def test_plan_and_reminders_without_roadmap(client, auth, db_session):
    assert client.get("/api/v1/study/plan", headers=auth).json() == {"plan": None}
    assert client.put("/api/v1/study/reminders", headers=auth, json={"enabled": True}).json() == {"enabled": True}
    with db_session() as db:
        assert db.query(ReminderSetting).one().enabled
        assert study_plan_service.run_reminders(db, date(2026, 12, 22)) == 0
