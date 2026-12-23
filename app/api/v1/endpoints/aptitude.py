from fastapi import APIRouter, Depends

from app.core.dependencies import get_current_user
from app.middleware.rate_limit import rate_limit
from app.models.models import User
from app.services import aptitude_service

router = APIRouter(prefix="/aptitude", tags=["aptitude"])


@router.post("/sso", dependencies=[Depends(rate_limit("aptitude_sso", 10))])
def sso(user: User = Depends(get_current_user)):
    return {"url": aptitude_service.sign_in_url(user)}
