"""Pytest fixtures for ExamForge with automatic X-CSRF-Token support."""

from __future__ import annotations

import pytest

from app import create_app
from models import Attempt, ErrorEntry, Exam, Note, Question, Response, db


class CSRFClient:
    """Thin wrapper around FlaskClient that sends X-CSRF-Token on mutating requests."""

    def __init__(self, inner):
        self._c = inner
        self._csrf = None

    def _ensure_csrf(self):
        if not self._csrf:
            r = self._c.get("/api/auth/me")
            self._csrf = (r.get_json() or {}).get("csrf_token", "")

    def get(self, *args, **kwargs):
        return self._c.get(*args, **kwargs)

    def _mutate(self, method, *args, **kwargs):
        self._ensure_csrf()
        headers = dict(kwargs.pop("headers", {}) or {})
        headers.setdefault("X-CSRF-Token", self._csrf)
        return getattr(self._c, method)(*args, headers=headers, **kwargs)

    def post(self, *args, **kwargs):
        return self._mutate("post", *args, **kwargs)

    def put(self, *args, **kwargs):
        return self._mutate("put", *args, **kwargs)

    def patch(self, *args, **kwargs):
        return self._mutate("patch", *args, **kwargs)

    def delete(self, *args, **kwargs):
        return self._mutate("delete", *args, **kwargs)

    @property
    def raw(self):
        return self._c


@pytest.fixture()
def app(tmp_path):
    db_file = tmp_path / "test.db"
    upload_dir = tmp_path / "uploads"
    cache_dir = tmp_path / "cache"
    backup_dir = tmp_path / "backups"
    for d in (upload_dir, cache_dir, backup_dir):
        d.mkdir(parents=True, exist_ok=True)

    flask_app = create_app(
        {
            "TESTING": True,
            "INVITE_CODE": "TESTINVITE",
            "ADMIN_USERNAME": "admin_user",
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file}",
            "UPLOAD_FOLDER": str(upload_dir),
            "CACHE_FOLDER": str(cache_dir),
            "BACKUP_FOLDER": str(backup_dir),
            "DB_FILE_PATH": str(db_file),
        }
    )
    with flask_app.app_context():
        db.create_all()
    yield flask_app
    with flask_app.app_context():
        db.session.remove()


@pytest.fixture()
def anon_client(app):
    return CSRFClient(app.test_client())


@pytest.fixture()
def client(app):
    c = CSRFClient(app.test_client())
    res = c.post(
        "/api/auth/register",
        json={"username": "testuser", "password": "secret1234", "invite_code": "TESTINVITE"},
    )
    assert res.status_code == 201
    with app.app_context():
        ErrorEntry.query.delete()
        Response.query.delete()
        Attempt.query.delete()
        Note.query.delete()
        Question.query.delete()
        Exam.query.delete()
        db.session.commit()
    return c
