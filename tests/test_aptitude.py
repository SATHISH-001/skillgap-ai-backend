from app.core.config import settings
from app.services import aptitude_service


def test_sso_requires_sign_in(client):
    assert client.post("/api/v1/aptitude/sso").status_code == 401


def test_sso_url(monkeypatch):
    monkeypatch.setattr(settings, "APTITUDE_URL", "https://exam.example/")
    monkeypatch.setattr(settings, "FIREBASE_SERVICE_ACCOUNT_FILE", "sa.json")
    monkeypatch.setattr(aptitude_service, "_custom_token", lambda email, name: "tok")
    user = type("U", (), {"email": "a@b.co", "name": "A"})()
    assert aptitude_service.sign_in_url(user) == "https://exam.example/sso#token=tok"
