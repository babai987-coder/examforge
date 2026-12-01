"""Tests covering all 9 hardening requirements (ownership, traversal, cache, rate limit, CSRF, headers, validation)."""

from __future__ import annotations

import os
import time
from datetime import timedelta
from pathlib import Path

import pymupdf
import pytest

from app import create_app
from models import ParseJob, db, utcnow
from services.importers import pdf_importer
from services.job_manager import run_ttl_and_trash_cleanup
from tests.conftest import CSRFClient


def _make_pdf(path, text="1. Test Q?\nA) 1  B) 2  C) 3  D) 4"):
    doc = pymupdf.open()
    doc.new_page().insert_text((45, 50), text, fontsize=11)
    doc.save(str(path))
    doc.close()


def _poll_job(c, job_id):
    for _ in range(100):
        r = c.get(f"/api/import/status/{job_id}")
        if r.status_code == 200 and r.get_json()["status"] == "completed":
            return r.get_json()["result"]
        time.sleep(0.05)
    raise AssertionError("Job did not complete")


def test_upload_ownership_traversal_and_symlinks(app, tmp_path):
    ca = CSRFClient(app.test_client())
    cb = CSRFClient(app.test_client())
    ua = ca.post("/api/auth/register", json={"username": "alice_up", "password": "password12", "invite_code": "TESTINVITE"}).get_json()["user"]
    cb.post("/api/auth/register", json={"username": "bob_up", "password": "password12", "invite_code": "TESTINVITE"})

    pdf_p = tmp_path / "a.pdf"
    _make_pdf(pdf_p)
    with open(pdf_p, "rb") as fh:
        imp = ca.post("/api/import", data={"source": "pdf", "file": (fh, "a.pdf")}, content_type="multipart/form-data").get_json()
    res = _poll_job(ca, imp["job_id"])
    page_img = res["page_images"][0]
    assert page_img.startswith(f"{ua['id']}/")

    # User A can fetch with private Cache-Control
    ok_get = ca.get(f"/uploads/{page_img}")
    assert ok_get.status_code == 200
    assert "private" in ok_get.headers.get("Cache-Control", "")

    # User B cannot fetch or crop User A's file, nor see User A's job status
    assert cb.get(f"/uploads/{page_img}").status_code == 403
    assert cb.get(f"/api/import/status/{imp['job_id']}").status_code == 404
    assert cb.post("/api/import/crop", json={"page_image_path": page_img, "x": 0.1, "y": 0.1, "w": 0.3, "h": 0.3}).status_code == 400

    # Path traversal and absolute paths rejected
    assert ca.post("/api/import/crop", json={"page_image_path": "../secret.png", "x": 0.1, "y": 0.1, "w": 0.3, "h": 0.3}).status_code == 400
    assert ca.post("/api/import/crop", json={"page_image_path": "/etc/passwd", "x": 0.1, "y": 0.1, "w": 0.3, "h": 0.3}).status_code == 400

    # Symlink outside user upload directory rejected
    outside = tmp_path / "outside.png"
    outside.write_bytes(b"fake")
    sym = Path(app.config["UPLOAD_FOLDER"]) / str(ua["id"]) / "evil_link.png"
    sym.parent.mkdir(parents=True, exist_ok=True)
    os.symlink(outside, sym)
    assert ca.post("/api/import/crop", json={"page_image_path": f"{ua['id']}/evil_link.png", "x": 0.1, "y": 0.1, "w": 0.3, "h": 0.3}).status_code == 400

    # SSE endpoint is removed
    assert ca.get(f"/api/import/stream/{imp['job_id']}").status_code == 404


def test_cache_version_invalidation_and_isolated_paths(app, tmp_path, monkeypatch):
    ca = CSRFClient(app.test_client())
    cb = CSRFClient(app.test_client())
    ca.post("/api/auth/register", json={"username": "c_user1", "password": "password12", "invite_code": "TESTINVITE"})
    cb.post("/api/auth/register", json={"username": "c_user2", "password": "password12", "invite_code": "TESTINVITE"})

    pdf_p = tmp_path / "same.pdf"
    _make_pdf(pdf_p)

    with open(pdf_p, "rb") as fh:
        j1 = ca.post("/api/import", data={"source": "pdf", "file": (fh, "same.pdf")}, content_type="multipart/form-data").get_json()
    r1 = _poll_job(ca, j1["job_id"])

    # Same user re-upload hits cache and copies into a new job dir
    with open(pdf_p, "rb") as fh:
        j2 = ca.post("/api/import", data={"source": "pdf", "file": (fh, "same.pdf")}, content_type="multipart/form-data").get_json()
    assert j2["cache_hit"] is True
    assert j2["result"]["page_images"][0] != r1["page_images"][0]

    # Different user does NOT share image paths or cache
    with open(pdf_p, "rb") as fh:
        j3 = cb.post("/api/import", data={"source": "pdf", "file": (fh, "same.pdf")}, content_type="multipart/form-data").get_json()
    assert j3["cache_hit"] is False

    # Version bump invalidates cache
    monkeypatch.setattr(pdf_importer, "PARSER_VERSION", "2.1")
    monkeypatch.setattr("services.job_manager.PARSER_VERSION", "2.1")
    with open(pdf_p, "rb") as fh:
        j4 = ca.post("/api/import", data={"source": "pdf", "file": (fh, "same.pdf")}, content_type="multipart/form-data").get_json()
    assert j4["cache_hit"] is False


def test_csrf_rate_limit_secret_key_headers_and_validation(app, anon_client, tmp_path):
    # CSRF missing -> 403
    raw_c = app.test_client()
    raw_c.get("/api/auth/me")
    no_csrf = raw_c.post("/api/auth/login", json={"username": "x", "password": "y"})
    assert no_csrf.status_code == 403

    # Security headers present
    h = anon_client.get("/health")
    assert "frame-ancestors 'none'" in h.headers.get("Content-Security-Policy", "")
    assert h.headers.get("Referrer-Policy") == "same-origin"
    assert "camera=()" in h.headers.get("Permissions-Policy", "")

    # Password < 8 chars -> friendly per-field validation
    short_pw = anon_client.post("/api/auth/register", json={"username": "shorty", "password": "123", "invite_code": "TESTINVITE"})
    assert short_pw.status_code == 400
    assert "8 characters" in short_pw.get_json()["error"]

    # Rate limit: 5/min on login
    for i in range(5):
        r = anon_client.post("/api/auth/login", json={"username": "nobody", "password": "wrongpassword"})
        assert r.status_code == 401
    r6 = anon_client.post("/api/auth/login", json={"username": "nobody", "password": "wrongpassword"})
    assert r6.status_code == 429

    # Non-test mode fails startup if SECRET_KEY is missing/placeholder
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app({"TESTING": False, "SECRET_KEY": "dev-examforge-secret-change-in-prod"})


def test_validation_caps_empty_trash_and_cleanup(client, app, tmp_path):
    # Duplicate question numbers -> 400
    dup = client.post("/api/exams/publish", json={
        "title": "Dup Q", "type": "1h",
        "questions": [
            {"number": 1, "text": "Q1", "options": {"A": "1", "B": "2"}},
            {"number": 1, "text": "Q1b", "options": {"A": "1", "B": "2"}},
        ],
    })
    assert dup.status_code == 400

    # < 2 options on non-snapshot MCQ -> 400
    low_opt = client.post("/api/exams/publish", json={
        "title": "Low Opt", "type": "1h",
        "questions": [{"number": 1, "text": "Q1", "options": {"A": "Only one"}}],
    })
    assert low_opt.status_code == 400

    # Whitelist settings rejects unknown key? Pydantic ignores or validates types
    ok_pub = client.post("/api/exams/publish", json={
        "title": "Trash Me", "type": "1h",
        "questions": [{"number": 1, "text": "Q1", "options": {"A": "1", "B": "2"}}],
    }).get_json()["exam"]

    # Invalid answer key key/value -> 400
    bad_ak = client.post(f"/api/exams/{ok_pub['id']}/answer-key", json={"answers": {"abc": "Z"}})
    assert bad_ak.status_code == 400

    # Soft delete + Empty trash
    client.delete(f"/api/exams/{ok_pub['id']}")
    et = client.post("/api/exams/empty-trash", json={})
    assert et.status_code == 200 and et.get_json()["purged"] == 1

    # TTL cleanup removes >24h jobs
    with app.app_context():
        old_job = ParseJob(id="oldjob123", user_id=1, filename="old.pdf", sha256="abc", status="completed", updated_at=utcnow() - timedelta(hours=30))
        db.session.add(old_job)
        db.session.commit()
        stats = run_ttl_and_trash_cleanup(app.config["UPLOAD_FOLDER"], app.config["CACHE_FOLDER"])
        assert stats["removed_jobs"] == 1

