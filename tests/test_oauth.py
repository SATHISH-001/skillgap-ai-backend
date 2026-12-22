"""OAuth tests with MOCKED providers: Google tokens are signed with a local RSA key and GitHub HTTP calls
are faked. They prove this server's logic, not that real Google/GitHub credentials are configured."""
import logging
from datetime import timedelta
from urllib.parse import parse_qs, urlparse

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from app.core.config import settings
from app.core.security import utcnow
from app.models.models import OAuthAccount, OAuthTransaction, User
from app.services import oauth_service
from tests.conftest import register

API = "/api/v1"
AUD = "web-client.apps.googleusercontent.com"
VERIFIER = "v" * 50
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
WEB = "http://localhost:8081/oauth/github"


class _Jwk:
    key = KEY.public_key()


@pytest.fixture(autouse=True)
def configured(monkeypatch):
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_IDS", AUD)
    monkeypatch.setattr(settings, "GITHUB_CLIENT_ID", "cid")
    monkeypatch.setattr(settings, "GITHUB_CLIENT_SECRET", "secret")
    monkeypatch.setattr(settings, "GITHUB_REDIRECT_URI", "https://api.example.test/api/v1/auth/github/callback")
    monkeypatch.setattr(oauth_service._google_keys, "get_signing_key_from_jwt", lambda t: _Jwk())


def google_token(client, key=KEY, **overrides):
    nonce = client.post(f"{API}/auth/google/nonce").json()["nonce"]
    now = utcnow()
    claims = {"iss": "https://accounts.google.com", "aud": AUD, "sub": "g-1", "email": "new@example.com",
              "email_verified": True, "name": "New Person", "nonce": nonce, "iat": now, "exp": now + timedelta(minutes=5)}
    claims.update(overrides)
    return jwt.encode({k: v for k, v in claims.items() if v is not None}, key, algorithm="RS256")


def google(client, **kw):
    return client.post(f"{API}/auth/google", json={"id_token": google_token(client, **kw)})


@pytest.fixture()
def github(monkeypatch):
    """Fake GitHub. Mutate the returned dict to simulate failures."""
    fake = {"token": {"access_token": "gho_secret"}, "user": {"id": 42, "login": "octo", "name": "Octo Cat"},
            "emails": [{"email": "octo@example.com", "primary": True, "verified": True}], "down": False, "sent": {}}

    def respond(url, body):
        if fake["down"]:
            raise httpx.ConnectError("down")
        return httpx.Response(200, json=body, request=httpx.Request("GET", url))

    def post(url, **kw):
        fake["sent"] = kw["data"]
        return respond(url, fake["token"])

    monkeypatch.setattr(oauth_service.httpx, "post", post)
    monkeypatch.setattr(oauth_service.httpx, "get", lambda url, **kw: respond(url, fake["emails" if url.endswith("emails") else "user"]))
    return fake


def start(client, return_uri=WEB, verifier=VERIFIER):
    r = client.post(f"{API}/auth/github/start", json={"return_uri": return_uri, "code_challenge": oauth_service.s256(verifier)})
    assert r.status_code == 200, r.text
    return {k: v[0] for k, v in parse_qs(urlparse(r.json()["authorization_url"]).query).items()}


def callback(client, **params):
    r = client.get(f"{API}/auth/github/callback", params=params, follow_redirects=False)
    q = parse_qs(urlparse(r.headers.get("location", "")).query)
    return r, {k: v[0] for k, v in q.items()}


def authorize(client, **kw):
    _, q = callback(client, state=start(client, **kw)["state"], code="gh-code-123")
    return q


def exchange(client, code, verifier=VERIFIER):
    return client.post(f"{API}/auth/github/exchange", json={"code": code, "code_verifier": verifier})


def err(r):
    return r.json()["error"]["code"]


# ---- Google ----

def test_google_new_then_returning_user_and_session(client, db_session):
    r = google(client)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["is_new_user"] and d["user"]["role"] == "student"
    h = {"Authorization": f"Bearer {d['access_token']}"}
    assert client.get(f"{API}/users/me", headers=h).json()["email"] == "new@example.com"
    again = google(client, email="changed@example.com").json()  # identity is `sub`, not email
    assert again["user"]["id"] == d["user"]["id"] and not again["is_new_user"]
    r1 = client.post(f"{API}/auth/refresh", json={"refresh_token": d["refresh_token"]})
    assert r1.status_code == 200
    client.post(f"{API}/auth/logout", json={"refresh_token": r1.json()["refresh_token"]})
    assert client.post(f"{API}/auth/refresh", json={"refresh_token": r1.json()["refresh_token"]}).status_code == 401
    with db_session() as db:
        assert db.query(OAuthAccount).count() == 1


@pytest.mark.parametrize("claims", [
    {"aud": "someone-else"}, {"iss": "https://evil.example"}, {"exp": utcnow() - timedelta(hours=1)}, {"sub": None},
])
def test_google_rejects_bad_claims(client, claims):
    r = google(client, **claims)
    assert r.status_code == 401 and err(r) == "OAUTH_FAILED"


def test_google_rejects_forged_signature_and_garbage(client, monkeypatch):
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    assert err(google(client, key=other)) == "OAUTH_FAILED"
    hs = jwt.encode({"sub": "1", "aud": AUD}, "k" * 40, algorithm="HS256")
    assert err(client.post(f"{API}/auth/google", json={"id_token": hs})) == "OAUTH_FAILED"
    monkeypatch.undo()
    assert client.post(f"{API}/auth/google", json={"id_token": "x" * 30}).status_code in (401, 503)


def test_google_replay_missing_nonce_and_unverified_email(client, db_session):
    token = google_token(client)
    assert client.post(f"{API}/auth/google", json={"id_token": token}).status_code == 200
    assert err(client.post(f"{API}/auth/google", json={"id_token": token})) == "OAUTH_REPLAY"
    assert err(google(client, nonce=None)) == "OAUTH_REPLAY"
    assert err(google(client, nonce="never-issued")) == "OAUTH_REPLAY"
    assert err(google(client, sub="g-2", email_verified=False)) == "OAUTH_EMAIL_UNVERIFIED"
    assert err(google(client, sub="g-3", email=None)) == "OAUTH_EMAIL_UNVERIFIED"
    with db_session() as db:
        assert db.query(User).filter(User.email == "new@example.com").count() == 1


def test_google_keys_unavailable(client, monkeypatch):
    def down(_):
        raise jwt.PyJWKClientConnectionError("down")
    token = google_token(client)
    monkeypatch.setattr(oauth_service._google_keys, "get_signing_key_from_jwt", down)
    assert client.post(f"{API}/auth/google", json={"id_token": token}).status_code == 503


def test_providers_not_configured(client, monkeypatch):
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_IDS", "")
    monkeypatch.setattr(settings, "GITHUB_REDIRECT_URI", "skillgap://oauth/github")  # the old, wrong style
    assert client.post(f"{API}/auth/google/nonce").status_code == 503
    body = {"return_uri": WEB, "code_challenge": "a" * 43}
    assert client.post(f"{API}/auth/github/start", json=body).status_code == 503


# ---- account rules ----

def test_matching_email_is_not_linked_silently_then_links_explicitly(client, db_session):
    h, d = register(client, email="new@example.com")
    with db_session() as db:
        u = db.get(User, d["user"]["id"])
        u.role, before = "admin", u.password_hash
        db.commit()
    r = google(client)
    assert r.status_code == 409 and err(r) == "ACCOUNT_EXISTS"
    assert client.post(f"{API}/users/me/identities/google", json={"id_token": google_token(client)}).status_code == 401
    r = client.post(f"{API}/users/me/identities/google", headers=h, json={"id_token": google_token(client)})
    assert r.json() == {"providers": ["google"]}
    signed = google(client).json()
    assert signed["user"]["id"] == d["user"]["id"] and signed["user"]["role"] == "admin"
    with db_session() as db:
        assert db.get(User, d["user"]["id"]).password_hash == before and db.query(User).count() == 1
    assert client.post(f"{API}/auth/login", json={"email": "new@example.com", "password": "Passw0rdX"}).status_code == 200


def test_identity_cannot_be_taken_or_doubled(client):
    google(client)
    h, _ = register(client, email="other@example.com")
    link = lambda **kw: client.post(f"{API}/users/me/identities/google", headers=h, json={"id_token": google_token(client, **kw)})
    assert err(link()) == "IDENTITY_IN_USE"
    assert link(sub="g-9").status_code == 200
    assert err(link(sub="g-10")) == "PROVIDER_ALREADY_LINKED"


def test_disabled_account_cannot_sign_in(client, db_session):
    uid = google(client).json()["user"]["id"]
    with db_session() as db:
        db.get(User, uid).is_active = False
        db.commit()
    assert err(google(client)) == "ACCOUNT_DISABLED"


# ---- GitHub ----

def test_github_full_flow_uses_pkce_and_keeps_tokens_out_of_urls(client, github):
    params = start(client)
    assert params["code_challenge_method"] == "S256" and "secret" not in str(params)
    r, q = callback(client, state=params["state"], code="gh-code-123")
    assert r.status_code == 302 and r.headers["location"].startswith(WEB + "?") and set(q) == {"code"}
    assert "gho_secret" not in r.headers["location"]
    assert oauth_service.s256(github["sent"]["code_verifier"]) == params["code_challenge"]
    d = exchange(client, q["code"]).json()
    assert d["is_new_user"] and d["user"]["email"] == "octo@example.com" and d["user"]["role"] == "student"
    again = exchange(client, authorize(client, return_uri="skillgap://oauth/github")["code"]).json()
    assert again["user"]["id"] == d["user"]["id"] and not again["is_new_user"]


def test_github_state_mismatch_replay_and_expiry(client, github, db_session):
    assert callback(client, state="wrong", code="c")[0].status_code == 400
    assert callback(client, code="c")[0].status_code == 400
    state = start(client)["state"]
    assert callback(client, state=state, code="gh-code-123")[0].status_code == 302
    assert callback(client, state=state, code="gh-code-123")[0].status_code == 400
    state = start(client)["state"]
    with db_session() as db:
        db.query(OAuthTransaction).update({"expires_at": utcnow() - timedelta(seconds=1)})
        db.commit()
    assert callback(client, state=state, code="gh-code-123")[0].status_code == 400


def test_github_exchange_code_is_single_use_and_bound_to_the_app(client, github):
    code = authorize(client)["code"]
    assert err(exchange(client, code, "w" * 50)) == "OAUTH_CODE_INVALID"  # intercepted code, wrong verifier
    assert err(exchange(client, code)) == "OAUTH_CODE_INVALID"  # and it is burned
    code = authorize(client)["code"]
    assert exchange(client, code).status_code == 200
    assert err(exchange(client, code)) == "OAUTH_CODE_INVALID"


def test_github_cancel_bad_code_unverified_email_and_outage(client, github):
    _, q = callback(client, state=start(client)["state"], error="access_denied")
    assert q == {"error": "OAUTH_CANCELLED"}
    github["token"] = {"error": "bad_verification_code"}
    assert authorize(client) == {"error": "OAUTH_CODE_INVALID"}
    github["token"] = {"access_token": "t"}
    for emails in ([], [{"email": "x@example.com", "primary": True, "verified": False}]):
        github["emails"] = emails
        assert authorize(client) == {"error": "OAUTH_EMAIL_UNVERIFIED"}
    github["down"] = True
    assert authorize(client) == {"error": "PROVIDER_UNAVAILABLE"}


def test_github_email_match_needs_explicit_link(client, github):
    h, d = register(client, email="octo@example.com")
    assert err(exchange(client, authorize(client)["code"])) == "ACCOUNT_EXISTS"
    body = {"code": authorize(client)["code"], "code_verifier": VERIFIER}
    assert client.post(f"{API}/users/me/identities/github", headers=h, json=body).json() == {"providers": ["github"]}
    assert exchange(client, authorize(client)["code"]).json()["user"]["id"] == d["user"]["id"]


def test_redirect_allowlist(client):
    for bad in ("https://evil.example/oauth/github", WEB + "/../x", WEB + "?next=//evil"):
        r = client.post(f"{API}/auth/github/start", json={"return_uri": bad, "code_challenge": "a" * 43})
        assert err(r) == "INVALID_REDIRECT_URI"


# ---- CORS, tokens, logging ----

def test_cors_preflight(client):
    req = {"Origin": "http://localhost:8081", "Access-Control-Request-Method": "GET",
           "Access-Control-Request-Headers": "authorization,content-type,ngrok-skip-browser-warning"}
    r = client.options(f"{API}/users/me", headers=req)
    assert r.status_code == 200 and r.headers["access-control-allow-origin"] == "http://localhost:8081"
    assert "ngrok-skip-browser-warning" in r.headers["access-control-allow-headers"].lower()
    r = client.options(f"{API}/users/me", headers={**req, "Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in r.headers


def test_expired_access_token_is_rejected(client):
    _, d = register(client)
    token = jwt.encode({"sub": d["user"]["id"], "type": "access", "exp": utcnow() - timedelta(seconds=5)},
                       settings.JWT_SECRET_KEY, algorithm="HS256")
    assert client.get(f"{API}/users/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_access_log_redacts_callback_query():
    record = logging.LogRecord("uvicorn.access", 20, "", 0, '%s - "%s %s HTTP/%s" %d',
                               ("1.1.1.1", "GET", "/api/v1/auth/github/callback?code=abc&state=def", "1.1", 302), None)
    for f in logging.getLogger("uvicorn.access").filters:
        f.filter(record)
    assert "abc" not in record.getMessage() and "def" not in record.getMessage()
