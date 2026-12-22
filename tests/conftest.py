import os

os.environ["RATE_LIMIT_ENABLED"] = "false"
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["STORAGE_DIR"] = "/tmp/skillgap_test_storage"
# Never let a developer's real .env leak into tests (environment variables override .env).
for _name in ("GOOGLE_CLIENT_IDS", "GITHUB_CLIENT_ID", "GITHUB_CLIENT_SECRET", "GITHUB_REDIRECT_URI", "GEMINI_API_KEY"):
    os.environ[_name] = ""
os.environ["CORS_ORIGINS"] = "http://localhost:8081"
os.environ["ENVIRONMENT"] = "development"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.base import Base
from app.database.session import get_db
from app.main import app
from app.models import models  # noqa: F401
from app.utils.seeding import seed_all


@pytest.fixture()
def db_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with Session() as s:
        seed_all(s)
    yield Session
    engine.dispose()


@pytest.fixture()
def client(db_session):
    def _db():
        with db_session() as s:
            yield s
    app.dependency_overrides[get_db] = _db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def request_otp(client, email):
    from app.services import auth_service
    sent = {}
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(auth_service, "send_otp_email", lambda e, c: sent.update(code=c))
        client.post("/api/v1/auth/register/otp", json={"email": email})
    return sent.get("code", "000000")


def register(client, email="a@example.com", name="Asha K"):
    otp = request_otp(client, email)
    r = client.post("/api/v1/auth/register", json={"name": name, "email": email, "password": "Passw0rdX", "otp": otp})
    assert r.status_code == 201, r.text
    d = r.json()
    return {"Authorization": f"Bearer {d['access_token']}"}, d


@pytest.fixture()
def auth(client):
    return register(client)[0]
