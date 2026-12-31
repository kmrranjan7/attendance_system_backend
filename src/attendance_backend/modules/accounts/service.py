from uuid import uuid4

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from pydantic import BaseModel, EmailStr, Field, SecretStr, field_validator
from sqlalchemy.orm import Session

from .models import User

SUPER_ADMIN = "SUPER_ADMIN"
hasher = PasswordHasher()
dummy = hasher.hash("unused")


class Credentials(BaseModel):
    email: EmailStr
    password: SecretStr = Field(max_length=256)

    @field_validator("email")
    @classmethod
    def normalize(cls, value):
        return value.lower()


class AdminInput(Credentials):
    full_name: str = Field(min_length=1, max_length=128)
    mobile: str | None = Field(default=None, max_length=32)
    password: SecretStr = Field(min_length=15, max_length=256)


def create_admin(db: Session, data: AdminInput):
    # Reserve a unique value until MySQL assigns the ID within this transaction.
    user = User(
        user_code=uuid4().hex,
        email=data.email,
        full_name=data.full_name,
        mobile=data.mobile,
        password_hash=hasher.hash(data.password.get_secret_value()),
        role=SUPER_ADMIN,
    )
    db.add(user)
    db.flush()
    user.user_code = f"SA{user.id:04d}"
    db.commit()


def allowed(user: User | None):
    return user is not None and user.is_active and user.role == SUPER_ADMIN


def authenticate(user: User | None, password: SecretStr):
    try:
        hasher.verify(user.password_hash if user else dummy, password.get_secret_value())
    except VerifyMismatchError:
        return False
    return allowed(user)
