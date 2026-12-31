# School attendance API

Python 3.11+ and FastAPI. Only platform Super Admin authentication is implemented.
The single role column is temporary until school memberships are introduced.

## Local setup

From the repository root, install dependencies and initialize a new environment.
Keep the generated key stable and private. Changing it invalidates existing tokens.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
test -f .env || (umask 077 && python -c 'import secrets; print("JWT_SECRET="+secrets.token_hex(32))' > .env)
# Add DATABASE_URL to .env using .env.example before migrating.
alembic upgrade head
python -m attendance_backend.cli.create_superadmin
uvicorn attendance_backend.main:app --reload
```

MySQL requires a pre-existing attendance schema. URL-encode special characters in the password.
The CLI prompts for name, email, optional mobile and a password of 15–256 characters.
There is no public registration. Run pytest from the repository root for isolated SQLite tests.

## Authentication

Open http://127.0.0.1:8000/docs. POST /api/v1/auth/login with JSON fields
email and password. The response contains access_token, refresh_token and token_type.
Use Authorization: Bearer <token> on the following routes.

| Route | Token | Result |
| --- | --- | --- |
| GET /api/v1/auth/me | Access | Current account |
| POST /api/v1/auth/refresh | Refresh | Replace both tokens and revoke the old pair |
| POST /api/v1/auth/logout | Access | Revoke this session |

Access lasts up to 15 minutes. Sessions expire after seven days including refreshes.
Use HTTPS and configure login rate limiting before public deployment.

## User directory

GET /api/v1/super-admin/users requires a Super Admin access token. In Swagger
use Authorize with the access token from login. The response is an array of
all accounts ordered by ID. Last login is UTC or null.
