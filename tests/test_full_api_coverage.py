"""Comprehensive API endpoint coverage tests for ExamForge."""

from __future__ import annotations

import time
import pymupdf


def _make_pdf_bytes(tmp_path, name: str, text: str) -> str:
    p = tmp_path / name
    doc = pymupdf.open()
    page = doc.new_page()
    y = 50
    for line in text.splitlines():
        page.insert_text((45, y), line, fontsize=11)
        y += 16
    doc.save(str(p))
    doc.close()
    return str(p)


def test_full_api_lifecycle_and_endpoints(client, tmp_path):
    # 1. Settings GET & PUT
    s_get = client.get("/api/settings")
    assert s_get.status_code == 200
    s_put = client.put("/api/settings", json={"daily_goal_questions": "40", "theme": "dark"})
    assert s_put.status_code == 200
    assert s_put.get_json()["settings"]["daily_goal_questions"] == "40"

    # 2. PDF Import via POST /api/import
    q_pdf = _make_pdf_bytes(
        tmp_path,
        "quiz.pdf",
        "1. Speed of sound in air?\nA) 343 m/s\nB) 100 m/s\nC) 500 m/s\nD) 1000 m/s\n"
        "2. Chemical symbol for Gold?\nA) Ag\nB) Au\nC) Fe\nD) Cu",
    )
    with open(q_pdf, "rb") as fh:
        imp_res = client.post(
            "/api/import",
            data={"source": "pdf", "exam_type": "2h", "file": (fh, "quiz.pdf")},
            content_type="multipart/form-data",
        )
    assert imp_res.status_code == 202
    job_id = imp_res.get_json()["job_id"]
    imp_data = None
    for _ in range(100):
        st = client.get(f"/api/import/status/{job_id}").get_json()
        if st["status"] == "completed":
            imp_data = st["result"]
            break
        time.sleep(0.05)
    assert imp_data is not None
    assert len(imp_data["questions"]) == 2
    assert len(imp_data["page_images"]) == 1

    # 3. Publish Exam & Exams CRUD (GET list, GET single, PATCH)
    pub_res = client.post(
        "/api/exams/publish",
        json={
            "title": "API Coverage 2h Test",
            "type": "2h",
            "duration_min": 120,
            "marks_correct": 4.0,
            "marks_negative": 1.0,
            "submit_unlock_minutes": 0,
            "questions": imp_data["questions"],
        },
    )
    assert pub_res.status_code == 201
    exam = pub_res.get_json()["exam"]
    exam_id = exam["id"]
    qs = exam["questions"]

    list_res = client.get("/api/exams?type=2h")
    assert list_res.status_code == 200
    assert any(e["id"] == exam_id for e in list_res.get_json()["exams"])

    get_res = client.get(f"/api/exams/{exam_id}")
    assert get_res.status_code == 200
    assert get_res.get_json()["exam"]["title"] == "API Coverage 2h Test"

    patch_res = client.patch(f"/api/exams/{exam_id}", json={"title": "Renamed 2h Test"})
    assert patch_res.status_code == 200
    assert patch_res.get_json()["exam"]["title"] == "Renamed 2h Test"

    # 4. Start Attempt, Resume Attempt, Autosave, Submit
    start1 = client.post(f"/api/exams/{exam_id}/attempts", json={}).get_json()
    assert start1["resumed"] is False
    att_id = start1["attempt_id"]

    start2 = client.post(f"/api/exams/{exam_id}/attempts", json={}).get_json()
    assert start2["resumed"] is True
    assert start2["attempt_id"] == att_id

    auto_res = client.post(
        f"/api/attempts/{att_id}/autosave",
        json={
            "remaining_sec": 7100,
            "time_spent_sec": 100,
            "tab_switches": 1,
            "responses": [
                {"question_id": qs[0]["id"], "chosen_option": "A", "marked": True, "status": "answered_marked", "time_spent_sec": 45, "rev": 1},
                {"question_id": qs[1]["id"], "chosen_option": "A", "marked": False, "status": "answered", "time_spent_sec": 55, "rev": 1},
            ],
        },
    )
    assert auto_res.status_code == 200
    assert auto_res.get_json()["saved"] is True

    sub_res = client.post(f"/api/attempts/{att_id}/submit", json={})
    assert sub_res.status_code == 200

    # List attempts
    atts_res = client.get("/api/attempts")
    assert atts_res.status_code == 200
    assert any(a["id"] == att_id for a in atts_res.get_json()["attempts"])

    # 5. Upload Answer Key PDF & Solutions PDF
    ak_pdf = _make_pdf_bytes(tmp_path, "ak.pdf", "1. A\n2. B")
    with open(ak_pdf, "rb") as fh:
        ak_res = client.post(
            f"/api/exams/{exam_id}/answer-key",
            data={"file": (fh, "ak.pdf")},
            content_type="multipart/form-data",
        )
    assert ak_res.status_code == 200
    assert ak_res.get_json()["updated_questions"] == 2

    sol_pdf = _make_pdf_bytes(tmp_path, "sol.pdf", "Solution 1: 343 m/s at 20C.\nSolution 2: Au is gold.")
    with open(sol_pdf, "rb") as fh:
        sol_res = client.post(
            f"/api/exams/{exam_id}/solutions",
            data={"file": (fh, "sol.pdf")},
            content_type="multipart/form-data",
        )
    assert sol_res.status_code == 200
    assert sol_res.get_json()["mapped_count"] == 2

    # 6. Question PATCH (note, star, subject/topic) & Global Search
    q_patch = client.patch(
        f"/api/questions/{qs[1]['id']}",
        json={"starred": True, "note": "Remember Au = Aurum", "subject": "Chemistry", "topic": "Elements"},
    )
    assert q_patch.status_code == 200
    assert q_patch.get_json()["question"]["starred"] is True

    search_res = client.get("/api/search?q=Aurum")
    assert search_res.status_code == 200
    assert len(search_res.get_json()["results"]) == 1

    # 7. Analytics Summary & Deep Attempt Analysis
    sum_res = client.get("/api/analytics/summary?type=2h")
    assert sum_res.status_code == 200
    assert sum_res.get_json()["hero"]["tests_taken"] == 1

    deep_res = client.get(f"/api/analytics/attempt/{att_id}")
    assert deep_res.status_code == 200
    assert len(deep_res.get_json()["questions"]) == 2

    # 8. Error Notebook filtering & PATCH
    err_list = client.get("/api/errors?type=2h").get_json()["errors"]
    assert len(err_list) == 1
    err_id = err_list[0]["id"]
    err_patch = client.patch(
        f"/api/errors/{err_id}",
        json={"reason_tag": "Silly mistake", "status": "Revised", "note": "Confused Ag and Au"},
    )
    assert err_patch.status_code == 200
    assert err_patch.get_json()["error_entry"]["reason_tag"] == "Silly mistake"

    # 9. Backup Export & Import (JSON format)
    exp_res = client.get("/api/backup/export?format=json")
    assert exp_res.status_code == 200
    backup_json = exp_res.get_json()
    assert len(backup_json["exams"]) >= 1

    imp_bkp = client.post("/api/backup/import", json=backup_json)
    assert imp_bkp.status_code == 200
    assert "imported_exams" in imp_bkp.get_json()

    # 10. Delete Exam
    del_res = client.delete(f"/api/exams/{exam_id}")
    assert del_res.status_code == 200
    assert del_res.get_json()["deleted"] is True
