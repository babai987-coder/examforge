"""Tests for multi-user auth, invite codes, admin actions, storage limits, and data isolation."""

from __future__ import annotations

import pymupdf
from models import User
from tests.conftest import CSRFClient


def _make_pdf(path, text="1. Sample?\nA) 1  B) 2  C) 3  D) 4"):
    doc = pymupdf.open()
    p = doc.new_page()
    p.insert_text((45, 50), text, fontsize=11)
    doc.save(str(path))
    doc.close()


def test_invite_code_auth_bcrypt_and_admin_bootstrap(app, anon_client):
    assert anon_client.get("/api/exams").status_code == 401

    # Wrong invite code rejected
    bad = anon_client.post(
        "/api/auth/register",
        json={"username": "bob", "password": "password123", "invite_code": "WRONG"},
    )
    assert bad.status_code == 403

    # First user is NOT admin unless username == ADMIN_USERNAME
    c_first = CSRFClient(app.test_client())
    ok_first = c_first.post(
        "/api/auth/register",
        json={"username": "bob", "password": "password123", "invite_code": "TESTINVITE"},
    )
    assert ok_first.status_code == 201
    assert ok_first.get_json()["user"]["is_admin"] is False

    # User matching ADMIN_USERNAME becomes admin; password hashed with bcrypt
    ok_admin = anon_client.post(
        "/api/auth/register",
        json={"username": "admin_user", "password": "adminpass123", "invite_code": "TESTINVITE"},
    )
    assert ok_admin.status_code == 201
    assert ok_admin.get_json()["user"]["is_admin"] is True

    with app.app_context():
        u = User.query.filter_by(username="admin_user").first()
        assert u.password_hash != "adminpass123"
        assert u.password_hash.startswith("$2")

    # Set & unlock runtime Admin PIN before calling PIN-protected admin routes
    import secrets as _sec

    rand_pin = f"{_sec.randbelow(900000) + 100000}"
    assert anon_client.post("/api/admin/pin/set", json={"new_pin": rand_pin, "account_password": "adminpass123"}).status_code == 200

    # Admin regenerates invite code
    regen = anon_client.post("/api/admin/invite-code/regenerate", json={})
    assert regen.status_code == 200
    new_code = regen.get_json()["invite_code"]
    assert new_code != "TESTINVITE"

    # Admin resets bob's password -> must_change_password = True
    bob_id = ok_first.get_json()["user"]["id"]
    reset = anon_client.post(f"/api/admin/users/{bob_id}/reset-password", json={})
    assert reset.status_code == 200
    temp_pw = reset.get_json()["temporary_password"]

    c_first.post("/api/auth/logout", json={})
    login_ok = c_first.post("/api/auth/login", json={"username": "bob", "password": temp_pw})
    assert login_ok.status_code == 200
    assert login_ok.get_json()["user"]["must_change_password"] is True

    # Bob changes password -> must_change_password cleared
    chg = c_first.post(
        "/api/auth/change-password",
        json={"current_password": temp_pw, "new_password": "newbobpass99"},
    )
    assert chg.status_code == 200
    assert chg.get_json()["user"]["must_change_password"] is False


def test_strict_per_user_data_isolation_two_users(app):
    client_a = CSRFClient(app.test_client())
    client_b = CSRFClient(app.test_client())

    client_a.post("/api/auth/register", json={"username": "user_a", "password": "passA1234", "invite_code": "TESTINVITE"})
    client_b.post("/api/auth/register", json={"username": "user_b", "password": "passB1234", "invite_code": "TESTINVITE"})

    pub = client_a.post(
        "/api/exams/publish",
        json={
            "title": "Alice Secret Mock",
            "type": "1h",
            "submit_unlock_minutes": 0,
            "questions": [
                {"number": 1, "text": "Secret Q?", "options": {"A": "1", "B": "2", "C": "3", "D": "4"}, "correct_option": "B"}
            ],
        },
    ).get_json()["exam"]
    a_exam_id = pub["id"]
    a_q_id = pub["questions"][0]["id"]
    a_att_id = client_a.post(f"/api/exams/{a_exam_id}/attempts", json={}).get_json()["attempt_id"]
    client_a.post(f"/api/attempts/{a_att_id}/submit", json={"responses": [{"question_id": a_q_id, "chosen_option": "A", "status": "answered"}]})

    b_exams = client_b.get("/api/exams").get_json()["exams"]
    assert all(e["id"] != a_exam_id for e in b_exams)
    assert client_b.get(f"/api/exams/{a_exam_id}").status_code == 404
    assert client_b.patch(f"/api/exams/{a_exam_id}", json={"title": "Hacked"}).status_code == 404
    assert client_b.delete(f"/api/exams/{a_exam_id}").status_code == 404
    assert client_b.get(f"/api/attempts/{a_att_id}").status_code == 404
    assert client_b.patch(f"/api/questions/{a_q_id}", json={"note": "Hacked"}).status_code == 404
    assert client_b.get("/api/search?q=Secret").get_json()["results"] == []


def test_per_user_storage_limit_enforced(app, tmp_path):
    app.config["STORAGE_QUOTA_BYTES"] = 500
    c = CSRFClient(app.test_client())
    c.post("/api/auth/register", json={"username": "quotagirl", "password": "pw123456", "invite_code": "TESTINVITE"})

    pdf_path = tmp_path / "over_quota.pdf"
    _make_pdf(pdf_path)
    with open(pdf_path, "rb") as fh:
        res = c.post("/api/import", data={"source": "pdf", "file": (fh, "over_quota.pdf")}, content_type="multipart/form-data")
    assert res.status_code == 413
    assert "empty trash" in res.get_json()["error"].lower()
