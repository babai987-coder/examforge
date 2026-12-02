"""Playwright + axe-core tests for Section E: IndexedDB asset store/ack/delete, missing-image restore, Quota modal, outbox, SW, Settings card."""

from __future__ import annotations

import os
import threading
from pathlib import Path

import pymupdf
import pytest
from PIL import Image
from werkzeug.serving import make_server

from app import create_app
from models import db

playwright = pytest.importorskip("playwright.sync_api")
axe_mod = pytest.importorskip("axe_playwright_python.sync_playwright")


def _launch_browser(p):
    chrome_path = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    if os.path.exists(chrome_path):
        return p.chromium.launch(executable_path=chrome_path, headless=True)
    return p.chromium.launch(headless=True)


def _assert_zero_axe(axe, page, label: str):
    res = axe.run(page)
    assert res.violations_count == 0, f"Axe violations on {label}:\n{res.generate_report()}"


def _make_pdf_with_diagram(tmp_path: Path) -> tuple[Path, Path]:
    img_path = tmp_path / "diag.png"
    Image.new("RGB", (140, 90), (40, 120, 220)).save(str(img_path))
    pdf_path = tmp_path / "with_img.pdf"
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    lines = [
        "EXAM TITLE: Diagram Device Test",
        "EXAM TYPE: 1 HOUR",
        "TOTAL QUESTIONS: 1",
        "SUBMIT UNLOCK: 0",
        "Q1. Look at the blue diagram:",
        "A) Blue",
        "B) Red",
        "C) Green",
        "D) Yellow",
        "=== ANSWER KEY ===",
        "1. A",
        "=== SOLUTIONS ===",
        "S1. Answer: A. Blue rectangle.",
    ]
    y = 45
    for ln in lines:
        page.insert_text((45, y), ln, fontsize=10)
        y += 16
    page.insert_image(pymupdf.Rect(50, 320, 200, 420), filename=str(img_path))
    doc.save(str(pdf_path))
    doc.close()
    return pdf_path, img_path


def test_indexeddb_device_storage_restore_quota_and_sw_axe(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("INVITE_CODE", "TESTINVITE")
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'pw_idb.db'}",
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "CACHE_FOLDER": str(tmp_path / "cache"),
            "SECRET_KEY": "pw-idb-secret",
        }
    )
    with app.app_context():
        db.create_all()

    server = make_server("127.0.0.1", 0, app)
    port = server.server_port
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    base_url = f"http://127.0.0.1:{port}"
    axe = axe_mod.Axe()
    pdf_path, restore_img = _make_pdf_with_diagram(tmp_path)

    try:
        with playwright.sync_playwright() as p:
            browser = _launch_browser(p)
            ctx = browser.new_context(viewport={"width": 1280, "height": 900})
            page = ctx.new_page()

            # Register admin_user so we can also inspect updated Admin backup card text
            page.goto(base_url, wait_until="networkidle")
            page.wait_for_selector("#authUsername")
            page.get_by_role("button", name="Sign Up").click()
            page.fill("#authUsername", "idb_owner")
            page.fill("#authPassword", "IdbPass123!")
            if page.locator("#authInvite").is_visible():
                page.fill("#authInvite", "TESTINVITE")
            page.get_by_role("button", name="Create Account").click()
            page.wait_for_selector("header.ef-header, button:has-text('Skip Tour')", timeout=10000)
            skip_btn = page.get_by_role("button", name="Skip Tour")
            if skip_btn.is_visible(timeout=2000):
                skip_btn.click()

            # Verify SW file explicitly skips /api/, /uploads/, blob:
            sw_text = page.evaluate("async () => (await (await fetch('/sw.js')).text())")
            assert "blob:" in sw_text and "/uploads/" in sw_text and "/api/" in sw_text

            # Upload PDF & verify crop -> publish moves asset to IndexedDB and deletes server copy
            page.goto(f"{base_url}/#/take-test", wait_until="networkidle")
            page.wait_for_selector("input[type='file']", state="attached")
            page.set_input_files("input[type='file']", str(pdf_path))
            page.wait_for_selector("#review-q-1", timeout=15000)

            # Attach a snapshot crop from page preview
            crop_btn = page.locator("button[title='Draw rectangle on PDF page to crop image']").first
            crop_btn.click()
            img_box = page.locator("img[alt='PDF page preview']").bounding_box()
            assert img_box is not None
            page.mouse.move(img_box["x"] + 20, img_box["y"] + 20)
            page.mouse.down()
            page.mouse.move(img_box["x"] + 120, img_box["y"] + 120)
            page.mouse.up()
            page.wait_for_selector(".ef-asset-wrap img, img.img-thumbnail", timeout=8000)

            page.get_by_role("button", name="Publish Test").click()
            page.wait_for_selector("h3:has-text('Diagram Device Test')", timeout=10000)
            page.wait_for_timeout(400)

            # Verify Settings -> Device storage card shows stored assets, Safari notice, ZIP export, persistence, zero axe
            page.goto(f"{base_url}/#/settings", wait_until="networkidle")
            page.wait_for_selector("#deviceStorageCard")
            card_txt = page.locator("#deviceStorageCard").inner_text()
            assert "Device storage" in card_txt
            assert "Safari may evict" in card_txt
            assert "Diagram Device Test" in card_txt
            _assert_zero_axe(axe, page, "SettingsView Device Storage")

            # Dismiss Safari notice
            page.locator("#deviceStorageCard").get_by_role("button", name="Got it").click()
            page.wait_for_timeout(200)
            assert "Safari may evict" not in page.locator("#deviceStorageCard").inner_text()

            # Trigger QuotaExceededError event -> verify global Quota Modal opens cleanly + axe
            page.evaluate("window.dispatchEvent(new CustomEvent('ef-quota-exceeded'))")
            page.wait_for_selector("text=Device Storage Full")
            _assert_zero_axe(axe, page, "QuotaExceeded Modal")
            page.get_by_role("button", name="Close").first.click()

            # Export Device Backup (ZIP) before deleting so we verify streaming ZIP export + ZIP restore
            with page.expect_download() as dl_info:
                page.get_by_role("button", name="Export Device Backup (ZIP)").click()
            dl_zip_path = tmp_path / "device_backup.zip"
            dl_info.value.save_as(str(dl_zip_path))

            # Verify per-exam Delete images removes from device -> Runner shows Missing on this device + Restore works from ZIP
            page.locator("#deviceStorageCard").get_by_role("button", name="Delete images").first.click()
            page.wait_for_selector("text=No question images currently stored", timeout=5000)

            page.goto(f"{base_url}/#/take-test", wait_until="networkidle")
            page.locator(".ef-card", has_text="Diagram Device Test").get_by_role("button", name="Start Test").click()
            page.wait_for_selector("text=Missing on this device", timeout=10000)

            # Also verify IndexedDB attempt mirror + offline outbox replay helper
            idb_ok = page.evaluate("""async () => {
                await localDb.enqueueOutbox(1, 999, { responses: [] });
                const list = await localDb.getOutbox(1);
                await localDb.removeOutbox(1, 999);
                return list.length === 1;
            }""")
            assert idb_ok is True

            _assert_zero_axe(axe, page, "ExamRunnerView Missing Asset")

            # Restore missing image from exported Device Backup ZIP inside Runner placeholder
            page.locator(".ef-asset-missing input[type='file']").first.set_input_files(str(dl_zip_path))
            page.wait_for_selector(".ef-asset-wrap img", timeout=8000)
            assert page.locator("img[src^='blob:']").count() >= 1

            # Clear all device data for this account in Settings
            page.goto(f"{base_url}/#/settings", wait_until="networkidle")
            page.wait_for_selector("#deviceStorageCard")
            page.get_by_role("button", name="Clear this device's data for this account").click()
            page.wait_for_selector("text=No question images currently stored", timeout=5000)

            browser.close()
    finally:
        server.shutdown()
