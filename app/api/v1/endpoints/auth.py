from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.middleware.rate_limit import rate_limit
from app.schemas.schemas import AuthOut, ForgotIn, LoginIn, RefreshIn, RegisterIn, ResetIn
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=201, response_model=AuthOut, dependencies=[Depends(rate_limit("register", 10))])
def register(body: RegisterIn, db: Session = Depends(get_db)):
    return auth_service.register(db, body.name, body.email, body.password)


@router.post("/login", response_model=AuthOut, dependencies=[Depends(rate_limit("login", 10))])
def login(body: LoginIn, db: Session = Depends(get_db)):
    return auth_service.login(db, body.email, body.password)


@router.post("/refresh", response_model=AuthOut, dependencies=[Depends(rate_limit("refresh", 30))])
def refresh(body: RefreshIn, db: Session = Depends(get_db)):
    return auth_service.refresh(db, body.refresh_token)


@router.post("/logout", status_code=204)
def logout(body: RefreshIn, db: Session = Depends(get_db)):
    auth_service.logout(db, body.refresh_token)


@router.post("/forgot-password", status_code=202, dependencies=[Depends(rate_limit("forgot", 5))])
def forgot(body: ForgotIn, db: Session = Depends(get_db)):
    auth_service.forgot_password(db, body.email)
    return {"message": "If that email is registered, a reset code is on its way."}


@router.post("/reset-password", dependencies=[Depends(rate_limit("reset", 10))])
def reset(body: ResetIn, db: Session = Depends(get_db)):
    auth_service.reset_password(db, body.token, body.new_password)
    return {"message": "Password updated."}
