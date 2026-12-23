import logging
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Query
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.core.exceptions import AppError
from app.database.session import get_db
from app.middleware.rate_limit import rate_limit
from app.models.models import User
from app.schemas.schemas import AuthOut
from app.services import auth_service, oauth_service

router = APIRouter(prefix="/auth", tags=["auth"])
# Linking requires an existing session: it is the only way to attach a provider to an existing account.
account_router = APIRouter(prefix="/users/me/identities", tags=["auth"])
log = logging.getLogger("skillgap.oauth")

_PKCE = r"^[A-Za-z0-9\-._~]+$"


class GoogleIn(BaseModel):
    id_token: str = Field(min_length=20, max_length=4096)


class GitHubStartIn(BaseModel):
    return_uri: str = Field(max_length=300)
    code_challenge: str = Field(min_length=43, max_length=43, pattern=_PKCE)


class GitHubExchangeIn(BaseModel):
    code: str = Field(min_length=20, max_length=200)
    code_verifier: str = Field(min_length=43, max_length=128, pattern=_PKCE)


def _limit(name: str, n: int = 20):
    return [Depends(rate_limit(name, n))]


@router.post("/google/nonce", dependencies=_limit("google_nonce", 30))
def google_nonce(db: Session = Depends(get_db)):
    client_id = oauth_service.google_client_ids()[0]  # public value; the app uses it if its own .env has none
    return {"client_id": client_id, "nonce": oauth_service.issue(db, "google_nonce", oauth_service.NONCE_TTL)}


@router.post("/google", response_model=AuthOut, dependencies=_limit("oauth"))
def google(body: GoogleIn, db: Session = Depends(get_db)):
    return auth_service.oauth_login(db, oauth_service.verify_google(db, body.id_token))


@router.post("/github/start", dependencies=_limit("github_start"))
def github_start(body: GitHubStartIn, db: Session = Depends(get_db)):
    return {"authorization_url": oauth_service.github_authorization_url(db, body.return_uri, body.code_challenge)}


def _back(return_uri: str, **params: str) -> RedirectResponse:
    return RedirectResponse(f"{return_uri}?{urlencode(params)}", status_code=302,
                            headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})


@router.get("/github/callback", include_in_schema=False, dependencies=_limit("github_callback"))
def github_callback(state: str = Query("", max_length=200), code: str = Query("", max_length=200),
                    error: str = Query("", max_length=100), db: Session = Depends(get_db)):
    tx = oauth_service.consume(db, "github_state", state) if state else None
    if tx is None:
        # Without a valid state there is no trusted place to redirect to.
        return HTMLResponse("<h3>This sign-in link expired or was already used.</h3><p>Return to SkillGap AI and try again.</p>",
                            status_code=400, headers={"Cache-Control": "no-store"})
    if error or not code:
        return _back(tx["return_uri"], error="OAUTH_CANCELLED" if error == "access_denied" else "OAUTH_FAILED")
    try:
        who = oauth_service.fetch_github_identity(code, tx["verifier"])
    except AppError as e:
        return _back(tx["return_uri"], error=e.code)
    # Only a short-lived one-time code goes in the URL; it is useless without the app's PKCE verifier.
    exchange = oauth_service.issue(db, "github_exchange", oauth_service.EXCHANGE_TTL, {
        "subject": who.subject, "email": who.email, "name": who.name, "client_challenge": tx["client_challenge"]})
    return _back(tx["return_uri"], code=exchange)


def _redeem(db: Session, body: GitHubExchangeIn) -> oauth_service.Identity:
    data = oauth_service.consume(db, "github_exchange", body.code)
    if data is None or data["client_challenge"] != oauth_service.s256(body.code_verifier):
        raise AppError("OAUTH_CODE_INVALID", "This sign-in attempt expired or was already used. Try again.", 401)
    return oauth_service.Identity("github", data["subject"], data["email"], data["name"])


@router.post("/github/exchange", response_model=AuthOut, dependencies=_limit("oauth"))
def github_exchange(body: GitHubExchangeIn, db: Session = Depends(get_db)):
    return auth_service.oauth_login(db, _redeem(db, body))


@account_router.get("")
def identities(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"providers": auth_service.linked_providers(db, user)}


@account_router.post("/google", dependencies=_limit("link"))
def link_google(body: GoogleIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    auth_service.link_identity(db, user, oauth_service.verify_google(db, body.id_token))
    return {"providers": auth_service.linked_providers(db, user)}


@account_router.post("/github", dependencies=_limit("link"))
def link_github(body: GitHubExchangeIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    auth_service.link_identity(db, user, _redeem(db, body))
    return {"providers": auth_service.linked_providers(db, user)}
