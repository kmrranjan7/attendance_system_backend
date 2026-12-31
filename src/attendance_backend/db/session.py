from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from attendance_backend.core.config import settings

engine = create_engine(settings.database_url, pool_pre_ping=True)


def get_db():
    with Session(engine) as db:
        yield db
