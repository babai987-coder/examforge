"""Tests for Section F: versioned v2 backup manifests (user + admin ZIP) and full round-trip restore."""

from __future__ import annotations

import hashlib
import io
import json
import zipfile

from models import Asset, Attempt, ErrorEntry, Exam, Question, Response, User, db


def test_user_backup_manifest_v2_and_roundtrip_500char_and_device_assets(client, app):
    """Exported user backup includes manifest.json v2, 500-char typed answers, overrides, and device asset metadata."""
    me = client.get("/api/auth/me").get_json()["user"]
    uid = me["id"]

    with app.app_context():
        exam = Exam(
            user_id=uid,
            title="Manifest V2 Typed Mock",
            type="1h",
            duration_min=60,
            marks_correct=4.0,
            marks_negative=1.0,
            submit_unlock_minutes=5,
            source="pdf",
        )
        exam.marks_by_type = {"tita": {"correct": 5.0, "negative": 0.0}, "fill_blank": {"correct": 6.0, "negative": 1.0}}
        db.session.add(exam)
        db.session.flush()

        q1 = Question(
            exam_id=exam.id,
            number=1,
            question_type="tita",
            answer_kind="text",
            correct_option="Thermodynamic equilibrium",
            accepted_answers=[["Thermodynamic equilibrium", "Equilibrium"]],
            marks_correct=5.0,
            marks_negative=0.0,
            subject="Physics",
            topic="Thermo",
            text="Define state with no net heat flow.",
            image_path=f"{uid}/job99/q1_diagram.webp",
        )
        q1.audit_log = [{"actor": me["username"], "action": "accept_alternative", "at": "2026-12-01T00:00:00"}]
        db.session.add(q1)
        db.session.flush()

        digest = hashlib.sha256(b"fake-webp-bytes").hexdigest()
        asset = Asset(
            user_id=uid,
            exam_id=exam.id,
            question_id=q1.id,
            kind="diagram",
            asset_key=f"dev_{digest[:16]}",
            sha256=digest,
            mime_type="image/webp",
            byte_size=15,
            rel_path=f"{uid}/job99/q1_diagram.webp",
            storage="device",
        )
        db.session.add(asset)

        long_ans = "A" * 500
        att = Attempt(
            user_id=uid,
            exam_id=exam.id,
            status="submitted",
            score=5.0,
            max_score=5.0,
            time_spent_sec=120,
            remaining_sec=3480,
        )
        db.session.add(att)
        db.session.flush()
        resp = Response(
            user_id=uid,
            attempt_id=att.id,
            question_id=q1.id,
            chosen_option=long_ans,
            status="answered",
            is_correct=True,
            override_correct=True,
        )
        db.session.add(resp)
        db.session.commit()

    res = client.get("/api/backup/export")
    assert res.status_code == 200
    zf = zipfile.ZipFile(io.BytesIO(res.data))
    names = zf.namelist()
    assert "manifest.json" in names
    assert "backup.json" in names

    manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
    assert manifest["manifest_version"] == 2
    assert manifest["schema_revision"] == "c4d8f20e9b11"
    assert manifest["counts"]["exams"] >= 1
    assert manifest["counts"]["assets"] == 1

    backup_json = json.loads(zf.read("backup.json").decode("utf-8"))
    assert backup_json["manifest"]["manifest_version"] == 2
    assert backup_json["attempts"][0]["responses"][0]["chosen_option"] == "A" * 500
    assert backup_json["attempts"][0]["responses"][0]["override_correct"] is True
    assert backup_json["assets"][0]["storage"] == "device"
    assert backup_json["assets"][0]["asset_key"] == f"dev_{digest[:16]}"

    # Delete original exam + assets, then re-import and verify roundtrip
    with app.app_context():
        Response.query.filter_by(user_id=uid).delete()
        ErrorEntry.query.filter_by(user_id=uid).delete()
        Attempt.query.filter_by(user_id=uid).delete()
        Asset.query.filter_by(user_id=uid).delete()
        for ex in Exam.query.filter_by(user_id=uid, title="Manifest V2 Typed Mock").all():
            Question.query.filter_by(exam_id=ex.id).delete()
            db.session.delete(ex)
        db.session.commit()

    imp = client.post(
        "/api/backup/import",
        data={"file": (io.BytesIO(res.data), "examforge_backup.zip")},
        content_type="multipart/form-data",
    )
    assert imp.status_code == 200
    assert imp.get_json()["imported_exams"] >= 1

    with app.app_context():
        restored_ex = Exam.query.filter_by(user_id=uid, title="Manifest V2 Typed Mock").first()
        assert restored_ex is not None
        assert restored_ex.submit_unlock_minutes == 5
        assert restored_ex.marks_by_type["tita"]["correct"] == 5.0
        restored_q = Question.query.filter_by(exam_id=restored_ex.id, number=1).first()
        assert restored_q.question_type == "tita"
        assert restored_q.audit_log[0]["action"] == "accept_alternative"
        restored_resp = Response.query.filter_by(user_id=uid, question_id=restored_q.id).first()
        assert restored_resp.chosen_option == "A" * 500
        assert restored_resp.override_correct is True
        restored_asset = Asset.query.filter_by(user_id=uid, question_id=restored_q.id).first()
        assert restored_asset is not None
        assert restored_asset.storage == "device"
        assert restored_asset.asset_key == f"dev_{digest[:16]}"
        assert restored_asset.sha256 == digest
        q_dict = restored_q.to_dict()
        assert q_dict["image_storage"] == "device"
        assert q_dict["image_asset_key"] == f"dev_{digest[:16]}"


def test_backup_rejects_future_manifest_and_accepts_legacy_v1(client):
    """Backup importer rejects manifest_version > 2 cleanly and still imports legacy v1 JSON without manifest.json."""
    bad_buf = io.BytesIO()
    with zipfile.ZipFile(bad_buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifest.json", json.dumps({"manifest_version": 99}))
        zf.writestr("backup.json", json.dumps({"exams": []}))
    bad_buf.seek(0)
    res_bad = client.post(
        "/api/backup/import",
        data={"file": (bad_buf, "future.zip")},
        content_type="multipart/form-data",
    )
    assert res_bad.status_code == 400

    # Legacy v1 ZIP (no manifest.json) works cleanly
    v1_buf = io.BytesIO()
    with zipfile.ZipFile(v1_buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            "backup.json",
            json.dumps(
                {
                    "exams": [
                        {
                            "id": 10,
                            "title": "Legacy V1 Exam",
                            "type": "1h",
                            "duration_min": 60,
                            "questions": [
                                {
                                    "id": 101,
                                    "number": 1,
                                    "question_type": "numerical",
                                    "text": "Compute 2+2",
                                    "correct_option": "4",
                                }
                            ],
                        }
                    ]
                }
            ),
        )
    v1_buf.seek(0)
    res_ok = client.post(
        "/api/backup/import",
        data={"file": (v1_buf, "legacy_v1.zip")},
        content_type="multipart/form-data",
    )
    assert res_ok.status_code == 200
    assert res_ok.get_json()["imported_exams"] == 1


def test_admin_full_backup_manifest_v2(client, app):
    """Admin full server backup ZIP includes manifest_version=2 and schema_revision."""
    import secrets
    from services.admin_pin import hash_pin, set_stored_pin_hash

    me = client.get("/api/auth/me").get_json()["user"]
    rand_pin = f"{secrets.randbelow(900000) + 100000}"
    with app.app_context():
        u = User.query.filter_by(id=me["id"]).first()
        u.is_admin = True
        db.session.commit()
        set_stored_pin_hash(hash_pin(rand_pin))

    assert client.post("/api/admin/pin/unlock", json={"pin": rand_pin}).status_code == 200
    res = client.get("/api/admin/backup/full")
    assert res.status_code == 200
    zf = zipfile.ZipFile(io.BytesIO(res.data))
    assert "manifest.json" in zf.namelist()
    manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
    assert manifest["manifest_version"] == 2
    assert manifest["schema_revision"] == "c4d8f20e9b11"
