import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import jwt
from fastapi import APIRouter, Header, HTTPException, Request

from backend.schemas import ErrorResponse, LoginRequest, LoginResponse
from backend.security import login_rate_limiter
from backend.state import USERS_DB, audit_logger

_env_secret = os.environ.get("GARUDASENSE_JWT_SECRET", "").strip()
if _env_secret:
    JWT_SECRET = _env_secret
else:
    JWT_SECRET = "GARUDASENSE_DEV_FALLBACK_INSECURE_SECRET_DO_NOT_USE_IN_PROD"
    _msg = "GARUDASENSE_JWT_SECRET is not set; using development fallback JWT secret. Set GARUDASENSE_JWT_SECRET in production."
    logging.getLogger(__name__).warning(_msg)
    audit_logger.warning("SECURITY_CONFIG %s", _msg)

JWT_ALGORITHM = "HS256"

router = APIRouter(tags=["Auth"])


def create_access_token(data: dict, expires_delta: timedelta = timedelta(hours=12)) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + expires_delta
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, JWT_SECRET, algorithm=JWT_ALGORITHM)


def get_current_user(authorization: Optional[str] = Header(None)) -> Dict[str, Any]:
    if not authorization:
        if os.environ.get("GARUDASENSE_REQUIRE_AUTH") == "1":
            raise HTTPException(status_code=401, detail="Authentication required")
        return USERS_DB["operator"]
    try:
        scheme, token = authorization.split(None, 1)
        if scheme.lower() != "bearer":
            raise HTTPException(status_code=401, detail="Invalid authorization scheme; Bearer token required")
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        username = payload.get("sub")
        if username in USERS_DB:
            return USERS_DB[username]
        raise HTTPException(status_code=401, detail="Unknown token subject")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired bearer token") from exc


@router.post(
    "/api/v1/auth/login",
    response_model=LoginResponse,
    responses={401: {"model": ErrorResponse}, 429: {"model": ErrorResponse}},
    summary="Authenticate TGICCC Operator / Supervisor / FSL Auditor",
)
def login(request: Request, req: LoginRequest):
    login_rate_limiter.check(request)
    user = USERS_DB.get(req.username)
    if not user or user["password"] != req.password:
        raise HTTPException(status_code=401, detail="Invalid tactical credentials")
    token = create_access_token({"sub": user["username"], "role": user["role"]})
    audit_logger.info("AUTH_LOGIN username=%s role=%s", user["username"], user["role"])
    return {
        "status": "authenticated",
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "username": user["username"],
            "role": user["role"],
            "full_name": user["full_name"],
            "designation": user["designation"],
            "station": user["station"],
        },
    }
