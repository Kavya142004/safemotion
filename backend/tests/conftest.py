"""Tests run against a real MySQL database, created and migrated here."""

import os
import uuid
from collections.abc import Callable, Iterator

import pymysql
import pytest
from sqlalchemy.engine import make_url

TEST_URL = os.environ.get(
    "TEST_DATABASE_URL", "mysql+pymysql://root:mysql@127.0.0.1:3306/safemotion_test"
)
os.environ["DATABASE_URL"] = TEST_URL
os.environ["JWT_SECRET"] = "test-only-secret-with-more-than-32-characters"
os.environ["ENVIRONMENT"] = "test"
os.environ["LOG_LEVEL"] = "WARNING"
os.environ["WATCH_CAMERAS"] = "false"  # the tests start the cameras themselves
os.environ["LOGIN_RATE_PER_MINUTE"] = "1000"

from alembic.config import Config
from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy.orm import Session

from alembic import command
from app.core.cache import cache
from app.db.models import Base, User
from app.db.session import get_sessionmaker
from app.main import create_app

PASSWORD = "correct-horse-battery"


@pytest.fixture(scope="session", autouse=True)
def database() -> None:
    url = make_url(TEST_URL)
    login = {"host": url.host, "port": url.port, "user": url.username, "password": url.password}
    with pymysql.connect(**login) as connection, connection.cursor() as cursor:
        cursor.execute(f"DROP DATABASE IF EXISTS `{url.database}`")
        cursor.execute(f"CREATE DATABASE `{url.database}`")
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture(autouse=True)
def clean_tables() -> Iterator[None]:
    yield
    cache.memory.clear()
    with get_sessionmaker()() as db:
        for table in reversed(Base.metadata.sorted_tables):  # children first
            db.execute(table.delete())
        db.commit()


@pytest.fixture
def db() -> Iterator[Session]:
    with get_sessionmaker()() as session:
        yield session


class Account:
    """A signed-in user with the same call style as FlaskClient."""

    def __init__(self, client: FlaskClient, email: str) -> None:
        body = client.post(
            "/api/v1/auth/register",
            json={"email": email, "full_name": email.split("@")[0].title() + " User",
                  "password": PASSWORD},
        )  # fmt: skip
        assert body.status_code == 201, body.text
        self.client, self.email = client, email
        self.id = uuid.UUID(body.json["user"]["id"])
        self.headers = {"Authorization": f"Bearer {body.json['access_token']}"}

    def request(self, method: str, path: str, **kwargs):
        return self.client.open(f"/api/v1{path}", method=method, headers=self.headers, **kwargs)

    def get(self, path: str, **kwargs):
        return self.request("GET", path, **kwargs)

    def post(self, path: str, **kwargs):
        return self.request("POST", path, **kwargs)

    def patch(self, path: str, **kwargs):
        return self.request("PATCH", path, **kwargs)

    def put(self, path: str, **kwargs):
        return self.request("PUT", path, **kwargs)

    def delete(self, path: str, **kwargs):
        return self.request("DELETE", path, **kwargs)


@pytest.fixture(scope="session")
def app(database) -> Flask:
    return create_app()


@pytest.fixture
def client(app: Flask) -> FlaskClient:
    return app.test_client()


@pytest.fixture
def make_account(client: FlaskClient, db: Session) -> Callable[..., Account]:
    def make(email: str = "asha@example.com", role: str | None = None, **fields) -> Account:
        account = Account(client, email)
        if role or fields:
            user = db.get(User, account.id)
            if role:
                user.role = role
            for name, value in fields.items():
                setattr(user, name, value)
            db.commit()
        return account

    return make


@pytest.fixture
def user(make_account) -> Account:
    return make_account()


@pytest.fixture
def admin(make_account) -> Account:
    return make_account("admin@example.com", role="admin")
