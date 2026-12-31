import os
import secrets

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["JWT_SECRET"] = secrets.token_hex(32)

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from attendance_backend.db import session
from attendance_backend.main import app
from attendance_backend.modules.accounts.models import User
from attendance_backend.modules.accounts.service import AdminInput, create_admin

url = "/api/v1/auth/"
data = {"email": "Owner@example.com", "password": secrets.token_urlsafe(24)}


@pytest.fixture
def client(tmp_path, monkeypatch):
    engine = session.create_engine(f"sqlite:///{tmp_path}/test.db")
    monkeypatch.setattr(session, "engine", engine)
    command.upgrade(Config("alembic.ini"), "head")
    with Session(engine) as db:
        create_admin(db, AdminInput(**data, full_name="Owner"))
    with TestClient(app) as client:
        yield client
    engine.dispose()


def headers(token):
    return {"Authorization": "Bearer " + token}


def test_session(client):
    tokens = client.post(url + "login", json=data).json()
    access = headers(tokens["access_token"])
    refresh = headers(tokens["refresh_token"])
    user = client.get(url + "me", headers=access).json()
    assert (user["id"], user["user_code"]) == (1, "SA0001")
    assert user["email"] == "owner@example.com" and "password_hash" not in user
    assert client.get(url + "me", headers=refresh).status_code == 401
    assert client.post(url + "refresh", headers=access).status_code == 401
    new = client.post(url + "refresh", headers=refresh).json()
    assert client.post(url + "refresh", headers=refresh).status_code == 401
    assert client.get(url + "me", headers=access).status_code == 401
    access = headers(new["access_token"])
    assert client.post(url + "logout", headers=access).status_code == 204
    assert client.get(url + "me", headers=access).status_code == 401
    assert client.post(url + "refresh", headers=headers(new["refresh_token"])).status_code == 401


@pytest.mark.parametrize("field,value", [("role", "TEACHER"), ("is_active", False)])
def test_revoke(client, field, value):
    access = headers(client.post(url + "login", json=data).json()["access_token"])
    with Session(session.engine) as db:
        setattr(db.scalar(select(User)), field, value)
        db.commit()
    assert client.get(url + "me", headers=access).status_code == 401
    assert client.post(url + "login", json=data).status_code == 401


def test_invalid(client):
    assert client.post(url + "login", json=dict(data, password="bad")).status_code == 401
    assert (
        client.post(url + "login", json=dict(data, email="unknown@example.com")).status_code == 401
    )
    assert client.get(url + "me").status_code == 401
    assert client.get(url + "me", headers=headers("bad")).status_code == 401
    assert (
        data["password"] not in client.post(url + "login", json={"password": data["password"]}).text
    )


def test_cli(client, monkeypatch):
    from attendance_backend.cli import create_superadmin as cli

    monkeypatch.setattr(cli, "engine", session.engine)
    answers = iter(["New Owner", "new@example.com", ""] * 2)
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    monkeypatch.setattr(cli, "getpass", lambda _: data["password"])
    cli.main()
    with pytest.raises(SystemExit, match="duplicate"):
        cli.main()
    assert client.post(url + "login", json=dict(data, email="new@example.com")).status_code == 200


def test_second_admin(client):
    with Session(session.engine) as db:
        create_admin(
            db,
            AdminInput(email="second@example.com", password=data["password"], full_name="Second"),
        )
        assert db.get(User, 2).user_code == "SA0002"


def test_list_users(client):
    path = "/api/v1/super-admin/users"
    assert client.get(path).status_code == 401
    tokens = client.post(url + "login", json=data).json()
    access = headers(tokens["access_token"])
    assert client.get(path, headers=headers(tokens["refresh_token"])).status_code == 401
    with Session(session.engine) as db:
        db.add(
            User(
                user_code="TR0001",
                full_name="Teacher",
                email="teacher@example.com",
                mobile="+12025550103",
                role="TEACHER",
                is_active=False,
                password_hash="unused",
            )
        )
        db.commit()
    result = client.get(path, headers=access)
    assert result.status_code == 200
    assert result.headers["cache-control"] == "no-store"
    owner, teacher = result.json()
    assert owner["id"] == 1 and owner["last_login"].endswith("Z")
    assert teacher == {
        "id": 2,
        "user_code": "TR0001",
        "full_name": "Teacher",
        "email": "teacher@example.com",
        "mobile": "+12025550103",
        "role": "TEACHER",
        "is_active": False,
        "last_login": None,
    }
    with Session(session.engine) as db:
        db.get(User, 1).role = "TEACHER"
        db.commit()
    assert client.get(path, headers=access).status_code == 401
