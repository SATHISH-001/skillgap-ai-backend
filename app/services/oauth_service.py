"""Provider verification and short-lived single-use OAuth records. Account rules live in auth_service."""
import base64
import hashlib
import json
import logging
import secrets
from dataclasses import dataclass
from datetime import timedelta
from urllib.parse import urlencode

import httpx
import jwt
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppError
from app.core.security import aware, hash_token, utcnow
from app.models.models import OAuthTransaction

log = logging.getLogger("skillgap.oauth")

GOOGLE_ISSUERS = ["https://accounts.google.com", "accounts.google.com"]
_google_keys = jwt.PyJWKClient("https://www.googleapis.com/oauth2/v3/certs", cache_keys=True, lifespan=3600, timeout=10)

NONCE_TTL = timedelta(minutes=10)
STATE_TTL = timedelta(minutes=10)
EXCHANGE_TTL = timedelta(minutes=2)


@dataclass
class Identity:
    provider: str
    subject: str
    email: str  # verified by the provider
    name: str


def failed() -> AppError:
    return AppError("OAUTH_FAILED", "Sign-in with this provider failed. Please try again.", 401)


def unavailable() -> AppError:
    return AppError("PROVIDER_UNAVAILABLE", "The sign-in provider is not responding. Try again shortly.", 503)


def not_configured(name: str) -> AppError:
    return AppError("OAUTH_NOT_CONFIGURED", f"{name} sign-in is not set up on this server.", 503)


def s256(value: str) -> str:
    """RFC 7636 S256 transform."""
    return base64.urlsafe_b64encode(hashlib.sha256(value.encode()).digest()).rstrip(b"=").decode()


# ---- single-use records -------------------------------------------------------------------------

def issue(db: Session, kind: str, ttl: timedelta, data: dict | None = None) -> str:
    raw = secrets.token_urlsafe(32)
    db.execute(delete(OAuthTransaction).where(OAuthTransaction.expires_at < utcnow()))
    db.add(OAuthTransaction(kind=kind, token_hash=hash_token(raw), data=data or {}, expires_at=utcnow() + ttl))
    db.commit()
    return raw


def consume(db: Session, kind: str, raw: str) -> dict | None:
    """Returns the record's data exactly once; None when unknown, expired or already used."""
    row = db.scalar(select(OAuthTransaction).where(OAuthTransaction.kind == kind, OAuthTransaction.token_hash == hash_token(raw)))
    if row is None:
        return None
    data, expired = dict(row.data), aware(row.expires_at) < utcnow()
    # The delete's row count makes this atomic: of two concurrent requests only one sees 1.
    won = db.execute(delete(OAuthTransaction).where(OAuthTransaction.id == row.id)).rowcount == 1
    db.commit()
    return data if won and not expired else None


# ---- Google -------------------------------------------------------------------------------------

def google_client_ids() -> list[str]:
    ids = [i.strip() for i in settings.GOOGLE_CLIENT_IDS.split(",") if i.strip()]
    if not ids:
        raise not_configured("Google")
    return ids


def verify_google(db: Session, id_token: str) -> Identity:
    ids = google_client_ids()
    try:
        key = _google_keys.get_signing_key_from_jwt(id_token).key
    except jwt.PyJWKClientConnectionError:
        raise unavailable()
    except jwt.PyJWTError:
        raise failed()
    try:
        claims = jwt.decode(id_token, key, algorithms=["RS256"], audience=ids, issuer=GOOGLE_ISSUERS, leeway=30,
                            options={"require": ["exp", "iat", "iss", "aud", "sub"]})
    except jwt.PyJWTError as e:
        log.info("Google ID token rejected: %s", type(e).__name__)
        raise failed()
    nonce = claims.get("nonce")
    if not isinstance(nonce, str) or consume(db, "google_nonce", nonce) is None:
        raise AppError("OAUTH_REPLAY", "This sign-in attempt expired or was already used. Try again.", 401)
    if claims.get("email_verified") not in (True, "true") or not claims.get("email"):
        raise AppError("OAUTH_EMAIL_UNVERIFIED", "Your Google account has no verified email address.", 401)
    return Identity("google", str(claims["sub"]), claims["email"], claims.get("name") or "")


# ---- GitHub -------------------------------------------------------------------------------------

def github_configured() -> None:
    uri = settings.GITHUB_REDIRECT_URI
    ok_uri = uri.startswith(("https://", "http://localhost", "http://127.0.0.1")) and uri.endswith("/auth/github/callback")
    if not (settings.GITHUB_CLIENT_ID and settings.GITHUB_CLIENT_SECRET and ok_uri):
        if settings.GITHUB_CLIENT_ID and not ok_uri:
            log.warning("GITHUB_REDIRECT_URI must be this backend's https://.../api/v1/auth/github/callback URL")
        raise not_configured("GitHub")


def github_authorization_url(db: Session, return_uri: str, client_challenge: str) -> str:
    github_configured()
    # Exact match against a server-side allowlist: the client can never choose an arbitrary redirect.
    if return_uri not in [u.strip() for u in settings.OAUTH_RETURN_URIS.split(",") if u.strip()]:
        raise AppError("INVALID_REDIRECT_URI", "This app's return address is not allowed by the server.", 400)
    verifier = secrets.token_urlsafe(64)
    state = issue(db, "github_state", STATE_TTL,
                  {"return_uri": return_uri, "client_challenge": client_challenge, "verifier": verifier})
    return "https://github.com/login/oauth/authorize?" + urlencode({
        "client_id": settings.GITHUB_CLIENT_ID, "redirect_uri": settings.GITHUB_REDIRECT_URI,
        "scope": "read:user user:email", "state": state,
        "code_challenge": s256(verifier), "code_challenge_method": "S256"})


def fetch_github_identity(code: str, verifier: str) -> Identity:
    try:
        r = httpx.post("https://github.com/login/oauth/access_token", headers={"Accept": "application/json"}, timeout=10,
                       data={"client_id": settings.GITHUB_CLIENT_ID, "client_secret": settings.GITHUB_CLIENT_SECRET,
                             "code": code, "redirect_uri": settings.GITHUB_REDIRECT_URI, "code_verifier": verifier})
        r.raise_for_status()
        token = r.json()
        if token.get("error") == "bad_verification_code":
            raise AppError("OAUTH_CODE_INVALID", "The GitHub authorization expired or was already used.", 401)
        if not token.get("access_token"):
            log.warning("GitHub token exchange refused: %s", json.dumps(str(token.get("error", "unknown"))[:60]))
            raise failed()
        headers = {"Authorization": f"Bearer {token['access_token']}", "Accept": "application/vnd.github+json"}
        u = httpx.get("https://api.github.com/user", headers=headers, timeout=10)
        u.raise_for_status()
        e = httpx.get("https://api.github.com/user/emails", headers=headers, timeout=10)
        e.raise_for_status()
        user, emails = u.json(), e.json()
        email = next((x["email"] for x in emails if x.get("primary") and x.get("verified")), None)
        if not email:
            raise AppError("OAUTH_EMAIL_UNVERIFIED", "Verify your primary email on GitHub, then try again.", 401)
        if not user.get("id"):
            raise failed()
        return Identity("github", str(user["id"]), email, user.get("name") or user.get("login") or "")
    except httpx.HTTPError:
        raise unavailable()
    except (ValueError, KeyError, TypeError, AttributeError):
        raise failed()
