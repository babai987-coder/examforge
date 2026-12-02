"""Tests for Section 12 reliability, security, timer, cache, crop, and soft-delete."""

from __future__ import annotations

import time
import pymupdf


def _make_pdf(path, text="1. Sample Q?\nA) 1  B) 2  C) 3  D) 4"):
    doc = pymupdf.open()
    p = doc.new_page()
    p.insert_text((45, 50), text, fontsize=11)
    doc.save(str(path))
    doc.close()


def test_health_diagnostics_pwa_and_security_headers(client):
    h = client.get("/health")
    assert h.status_code == 200
    assert h.get_json()["status"] == "ok"
    assert h.headers.get("X-Content-Type-Options") == "nosniff"
    assert h.headers.get("X-Frame-Options") == "DENY"
    assert "Content-Security-Policy" in h.headers

    diag = client.get("/api/diagnostics")
    assert diag.status_code == 200
    assert "version" in diag.get_json()

    assert client.get("/manifest.json").status_code == 200
    assert client.get("/sw.js").status_code == 200


def test_async_import_sha256_cache_and_manual_crop(client, tmp_path):
    pdf_path = tmp_path / "cached.pdf"
    _make_pdf(pdf_path)

    t0 = time.perf_counter()
    with open(pdf_path, "rb") as fh:
        res1 = client.post(
            "/api/import",
            data={"source": "pdf", "async": "1", "file": (fh, "cached.pdf")},
            content_type="multipart/form-data",
        )
    elapsed_ms = (time.perf_counter() - t0) * 1000
    assert res1.status_code == 202
    assert elapsed_ms < 300.0
    job_id = res1.get_json()["job_id"]

    # Poll until completed
    result = None
    for _ in range(50):
        st = client.get(f"/api/import/status/{job_id}").get_json()
        if st["status"] == "completed":
            result = st["result"]
            break
        time.sleep(0.05)
    assert result is not None
    assert len(result["questions"]) == 1
    assert result["validation_report"]["total_detected"] == 1

    # 10-PDF / async import + cache hit
    with open(pdf_path, "rb") as fh:
        res2 = client.post(
            "/api/import",
            data={"source": "pdf", "file": (fh, "cached.pdf")},
            content_type="multipart/form-data",
        )
    assert res2.status_code == 202
    assert res2.get_json()["cache_hit"] is True

    # Manual crop endpoint
    page_img = result["page_images"][0]
    crop_res = client.post(
        "/api/import/crop",
        json={"page_image_path": page_img, "x": 0.05, "y": 0.05, "w": 0.5, "h": 0.3},
    )
    assert crop_res.status_code == 200
    assert crop_res.get_json()["image_path"].endswith(".webp")


def test_server_timer_idempotent_submit_and_soft_delete_undo(client):
    pub = client.post(
        "/api/exams/publish",
        json={
            "title": "Timer & Undo Test",
            "type": "1h",
            "submit_unlock_minutes": 0,
            "questions": [
                {"number": 1, "text": "2+2?", "options": {"A": "3", "B": "4", "C": "5", "D": "6"}, "correct_option": "B"}
            ],
        },
    ).get_json()["exam"]
    eid = pub["id"]
    qid = pub["questions"][0]["id"]

    att_id = client.post(f"/api/exams/{eid}/attempts", json={}).get_json()["attempt_id"]
    att = client.get(f"/api/attempts/{att_id}").get_json()["attempt"]
    assert att["ends_at"] is not None
    assert att["remaining_sec"] > 3500

    # Submit twice (idempotent)
    s1 = client.post(f"/api/attempts/{att_id}/submit", json={"responses": [{"question_id": qid, "chosen_option": "B", "status": "answered"}]})
    s2 = client.post(f"/api/attempts/{att_id}/submit", json={"responses": [{"question_id": qid, "chosen_option": "A", "status": "answered"}]})
    assert s1.status_code == 200 and s2.status_code == 200
    assert s2.get_json()["attempt"]["score"] == 4.0

    # Soft delete + Undo restore
    del_res = client.delete(f"/api/exams/{eid}")
    assert del_res.status_code == 200 and del_res.get_json()["can_undo"] is True
    assert client.get(f"/api/exams/{eid}").status_code == 404

    res_restore = client.post(f"/api/exams/{eid}/restore", json={})
    assert res_restore.status_code == 200
    assert client.get(f"/api/exams/{eid}").status_code == 200


def test_pydantic_validation_returns_400(client):
    bad = client.post("/api/exams/publish", json={"title": "", "type": "9h", "questions": []})
    assert bad.status_code == 400
    body = bad.get_json()
    assert "fields" in body and len(body["fields"]) >= 1


def test_expired_attempt_auto_finalizes_in_background(client, app):
    from datetime import timedelta
    from models import Attempt, db, utcnow

    pub = client.post(
        "/api/exams/publish",
        json={
            "title": "Auto-Finalize Test",
            "type": "1h",
            "questions": [
                {"number": 1, "text": "1+1?", "options": {"A": "1", "B": "2", "C": "3", "D": "4"}, "correct_option": "B"}
            ],
        },
    ).get_json()["exam"]
    att_id = client.post(f"/api/exams/{pub['id']}/attempts", json={}).get_json()["attempt_id"]
    qid = pub["questions"][0]["id"]
    client.post(f"/api/attempts/{att_id}/autosave", json={"responses": [{"question_id": qid, "chosen_option": "B", "status": "answered", "rev": 1}]})

    # Simulate time passing beyond ends_at while user is away
    with app.app_context():
        att = db.session.get(Attempt, att_id)
        att.ends_at = utcnow() - timedelta(seconds=5)
        db.session.commit()

    # Fetching completed/attempts list auto-finalizes it
    atts = client.get("/api/attempts").get_json()["attempts"]
    found = next(a for a in atts if a["id"] == att_id)
    assert found["status"] == "submitted"
    assert found["score"] == 4.0


