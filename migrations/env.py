from alembic import context

from attendance_backend.db.session import engine
from attendance_backend.modules.accounts.models import Base

with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
