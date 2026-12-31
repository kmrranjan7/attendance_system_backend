from datetime import UTC, datetime
from time import time
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from attendance_backend.core.config import settings
from attendance_backend.db.session import get_db

from .models import LoginSession, User
from .service import Credentials, allowed, authenticate

router = APIRouter(prefix="/auth", tags=["Authentication"])
key = settings.jwt_secret.get_secret_value()
bearer = HTTPBearer(auto_error=False)


def unauthorized():
    return HTTPException(
        401, "Invalid credentials or session", headers={"WWW-Authenticate": "Bearer"}
    )


def issue(db, user, expires, response):
    session = LoginSession(user_id=user.id, expires=expires)
    db.add(session)
    db.flush()

    def token(kind, expiry):
        return jwt.encode(
            {"sub": str(user.id), "sid": str(session.id), "type": kind, "exp": expiry},
            key,
            algorithm="HS256",
        )

    tokens = {
        "access_token": token("access", min(int(time()) + 900, expires)),
        "refresh_token": token("refresh", expires),
        "token_type": "bearer",
    }
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    return tokens


def resolve(db, credentials, kind):
    if not credentials:
        raise unauthorized()
    try:
        claims = jwt.decode(
            credentials.credentials,
            key,
            algorithms=["HS256"],
            options={"require": ["exp", "sub", "sid", "type"]},
        )
        sid = UUID(claims["sid"])
    except (jwt.InvalidTokenError, ValueError):
        raise unauthorized() from None
    session = db.get(LoginSession, sid)
    if (
        claims["type"] != kind
        or not session
        or session.expires <= time()
        or str(session.user_id) != claims["sub"]
    ):
        raise unauthorized()
    user = db.get(User, session.user_id)
    if not allowed(user):
        raise unauthorized()
    return user, session


def current_admin(
    db: Annotated[Session, Depends(get_db)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
):
    return resolve(db, credentials, "access")[0]


@router.post("/login")
def login(data: Credentials, response: Response, db: Annotated[Session, Depends(get_db)]):
    user = db.scalar(select(User).where(User.email == data.email))
    if not authenticate(user, data.password):
        raise unauthorized()
    user.last_login = datetime.now(UTC)
    return issue(db, user, int(time()) + 7 * 86400, response)


@router.get("/me")
def me(user: Annotated[User, Depends(current_admin)]):
    return {
        "id": user.id,
        "user_code": user.user_code,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
    }


@router.post("/refresh")
def refresh(
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
):
    user, session = resolve(db, credentials, "refresh")
    if db.execute(delete(LoginSession).where(LoginSession.id == session.id)).rowcount != 1:
        raise unauthorized()
    return issue(db, user, session.expires, response)


@router.post("/logout", status_code=204)
def logout(
    db: Annotated[Session, Depends(get_db)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
):
    _, session = resolve(db, credentials, "access")
    db.delete(session)
    db.commit()
