import sqlalchemy as sa
from alembic import op

revision = "002_user_codes"
down_revision = "001_accounts"


def upgrade():
    db = op.get_bind()
    users = sa.Table("users", sa.MetaData(), autoload_with=db)
    sessions = sa.Table("login_sessions", sa.MetaData(), autoload_with=db)
    number = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
    target = op.create_table(
        "users_new",
        sa.Column("id", number, primary_key=True, autoincrement=True),
        sa.Column("user_code", sa.String(32), nullable=False, unique=True),
        sa.Column("email", sa.String(320), nullable=False, unique=True),
        sa.Column("full_name", sa.String(128), nullable=False),
        sa.Column("mobile", sa.String(32)),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(32), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("last_login", sa.DateTime(timezone=True)),
    )
    new_sessions = op.create_table(
        "sessions_new",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", number, sa.ForeignKey("users_new.id"), nullable=False),
        sa.Column("expires", sa.Integer(), nullable=False),
    )
    if db.dialect.name == "sqlite":
        op.drop_index("ix_login_sessions_user_id", table_name="login_sessions")
    op.create_index("ix_login_sessions_user_id", "sessions_new", ["user_id"])
    prefixes = {
        "SUPER_ADMIN": "SA",
        "SCHOOL_ADMIN": "AD",
        "TEACHER": "TR",
        "STUDENT": "ST",
        "PARENT": "PR",
        "PRINCIPAL": "PC",
        "STAFF": "SF",
    }
    for i, row in enumerate(db.execute(sa.select(users).order_by(users.c.id)).mappings(), 1):
        values = dict(row)
        values.update(id=i, user_code=f"{prefixes[row['role']]}{i:04d}")
        db.execute(target.insert().values(**values))
    links = sessions.join(users, users.c.id == sessions.c.user_id).join(
        target, users.c.email == target.c.email
    )
    db.execute(
        new_sessions.insert().from_select(
            ["id", "user_id", "expires"],
            sa.select(sessions.c.id, target.c.id, sessions.c.expires).select_from(links),
        )
    )
    for old, new in [(users, target), (sessions, new_sessions)]:
        if db.scalar(sa.select(sa.func.count()).select_from(old)) != db.scalar(
            sa.select(sa.func.count()).select_from(new)
        ):
            raise RuntimeError("Incomplete ID migration")
    if db.dialect.name == "mysql":
        op.execute(
            "RENAME TABLE login_sessions TO sessions_old, users TO users_old, users_new TO users, sessions_new TO login_sessions"
        )
        op.drop_table("sessions_old")
        op.drop_table("users_old")
    else:
        op.drop_table("login_sessions")
        op.drop_table("users")
        op.rename_table("users_new", "users")
        op.rename_table("sessions_new", "login_sessions")


def downgrade():
    raise RuntimeError("Restore the pre-migration backup to recover original UUIDs")
