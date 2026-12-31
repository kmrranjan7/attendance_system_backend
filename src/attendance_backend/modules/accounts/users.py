from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from attendance_backend.db.session import get_db

from .models import User
from .router import current_admin

router = APIRouter(
    prefix="/super-admin", tags=["Super Admin"], dependencies=[Depends(current_admin)]
)


class UserSummary(BaseModel):
    id: int
    user_code: str
    full_name: str
    email: str
    mobile: str | None
    role: str
    is_active: bool
    last_login: datetime | None

    @field_validator("last_login")
    @classmethod
    def as_utc(cls, value: datetime | None) -> datetime | None:
        # MySQL returns UTC DATETIME values without timezone information.
        if value is not None and value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value


@router.get("/users", summary="List all users", response_model=list[UserSummary])
def list_users(response: Response, db: Annotated[Session, Depends(get_db)]):
    """Return active and inactive accounts across all roles in ascending ID order."""
    response.headers["Cache-Control"] = "no-store"
    statement = select(
        User.id,
        User.user_code,
        User.full_name,
        User.email,
        User.mobile,
        User.role,
        User.is_active,
        User.last_login,
    ).order_by(User.id)
    return db.execute(statement).mappings().all()
