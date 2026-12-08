"""Guard against accidental feature loss: verifies every control from ui_inventory_before.json remains reachable within 2 interactions."""

from __future__ import annotations

import json
import re
import tempfile
import threading
from pathlib import Path

import pytest
from werkzeug.serving import make_server

from tools.ui_inventory_runner import DOM_METRICS_JS, _launch_browser, seed_inventory_app

pw = pytest.importorskip("playwright.sync_api")

ROOT = Path(__file__).resolve().parent.parent
BEFORE_INV_PATH = ROOT / "docs" / "ui_inventory_before.json"
RENAMES_PATH = ROOT / "docs" / "ui_inventory_renames.json"


def _norm(s: str) -> str:
    txt = re.sub(r"\s+", " ", (s or "").strip().lower())
    txt = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", "<date>", txt)
    txt = re.sub(r"\bsubmit unlocks in \d+:\d+\b", "submit unlocks timer", txt)
    return txt


def _load_rename_map() -> dict[tuple[str, str], str]:
    if not RENAMES_PATH.exists():
        return {}
    raw = json.loads(RENAMES_PATH.read_text(encoding="utf-8"))
    mapping: dict[tuple[str, str], str] = {}
    for entry in raw.get("renames", []):
        old_name = _norm(entry.get("old_name", ""))
        new_name = _norm(entry.get("new_name", ""))
        stage = str(entry.get("stage", "*"))
        reason = str(entry.get("reason", "")).strip()
        assert reason, f"Rename entry missing reason: {entry}"
        mapping[(stage, old_name)] = new_name
    return mapping


def _reveal_all(page, also_click_tabs: list[str] | None = None) -> list[dict]:
    """Open disclosures/sheets/menus (<=2 interactions) and collect all reachable interactive controls."""
    collected = []
    collected.extend(page.evaluate(DOM_METRICS_JS)["items"])

    def _close_open_sheet():
        try:
            close_btn = page.locator("button[aria-label='Close panel']")
            if close_btn.count() and close_btn.first.is_visible():
                close_btn.first.click(timeout=800)
                page.wait_for_timeout(120)
        except Exception:
            pass

    def _scan_current_view():
        nonlocal collected
        collected.extend(page.evaluate(DOM_METRICS_JS)["items"])

        # Open native <details> & focus prompt inputs that auto-expand compact composers
        page.evaluate("""() => {
          document.querySelectorAll('details:not([open])').forEach((d) => { d.open = true; });
        }""")
        for focus_sel in ("#arenaQuickNoteTitle",):
            loc = page.locator(focus_sel)
            if loc.count() and loc.first.is_visible():
                try:
                    loc.first.focus()
                    page.wait_for_timeout(120)
                    collected.extend(page.evaluate(DOM_METRICS_JS)["items"])
                except Exception:
                    pass

        # Click inline disclosures (remain open inside page)
        for sel in (
            "button:has-text('More options')",
            "button:has-text('Tags, linked mistakes')",
            "button:has-text('Export & print')",
            "[data-bs-toggle='collapse'].collapsed",
        ):
            loc = page.locator(sel)
            for i in range(min(loc.count(), 4)):
                try:
                    btn = loc.nth(i)
                    if btn.is_visible():
                        btn.click(timeout=900)
                        page.wait_for_timeout(120)
                        collected.extend(page.evaluate(DOM_METRICS_JS)["items"])
                except Exception:
                    pass

        # Expand accordion groups and compact mistake rows so per-item controls are revealed
        for sel in (".ef-accordion-btn[aria-expanded='false']", ".ef-err-expand-btn[aria-expanded='false']"):
            for _ in range(4):
                try:
                    loc = page.locator(sel)
                    if not loc.count() or not loc.first.is_visible():
                        break
                    loc.first.click(timeout=900)
                    page.wait_for_timeout(120)
                except Exception:
                    break
        collected.extend(page.evaluate(DOM_METRICS_JS)["items"])

        # Click popovers / row menus (collect while open, then toggle closed)
        for sel in (".ef-row-menu-btn", "button[aria-label='More page actions']"):
            loc = page.locator(sel)
            for i in range(min(loc.count(), 2)):
                try:
                    btn = loc.nth(i)
                    if btn.is_visible():
                        btn.click(timeout=900)
                        page.wait_for_timeout(120)
                        collected.extend(page.evaluate(DOM_METRICS_JS)["items"])
                        btn.click(timeout=900)
                        page.wait_for_timeout(80)
                except Exception:
                    pass

        # Click sheet triggers (open dialog, scan items inside dialog, close dialog)
        sheet_triggers = [
            "button[aria-label$='Change planned date']",
            "button:has-text('Manage Routines')",
            "#arenaOpenAddSubjBtn",
            "#arenaOpenAddGoalBtn",
            "button[aria-label^='Open details for']",
            "#arenaManageAffBtn",
            "#arenaOpenAddVisionBtn",
            "#arenaNotesFilterBtn",
            "button:has-text('Filters')",
            "button:has-text('Page Setup')",
            "button:has-text('More')",
        ]
        for sel in sheet_triggers:
            loc = page.locator(sel)
            for i in range(min(loc.count(), 2)):
                try:
                    btn = loc.nth(i)
                    if btn.is_visible():
                        btn.click(timeout=900)
                        page.wait_for_timeout(150)
                        collected.extend(page.evaluate(DOM_METRICS_JS)["items"])
                        # Also expand any disclosure inside the open sheet
                        sub_disclosures = page.locator(".ef-sheet-panel .ef-disclosure-trigger")
                        for j in range(sub_disclosures.count()):
                            try:
                                if sub_disclosures.nth(j).is_visible():
                                    sub_disclosures.nth(j).click(timeout=600)
                                    page.wait_for_timeout(100)
                            except Exception:
                                pass
                        collected.extend(page.evaluate(DOM_METRICS_JS)["items"])
                        _close_open_sheet()
                except Exception:
                    _close_open_sheet()

    _scan_current_view()

    for tab_name in also_click_tabs or []:
        try:
            tab = page.get_by_role("tab", name=tab_name)
            if tab.count() and tab.first.is_visible():
                tab.first.click(timeout=1500)
                page.wait_for_timeout(600)
                _scan_current_view()
        except Exception:
            pass

    return collected


def test_every_baseline_control_is_still_reachable():
    """Fail with an explicit list if any baseline feature control disappeared without a documented rename."""
    if not BEFORE_INV_PATH.exists():
        pytest.skip("docs/ui_inventory_before.json not generated yet")

    before = json.loads(BEFORE_INV_PATH.read_text(encoding="utf-8"))
    stages = before.get("stages", {})
    renames = _load_rename_map()

    with tempfile.TemporaryDirectory(prefix="ef_reach_") as td:
        app, meta, triage_pdf = seed_inventory_app(Path(td))
        server = make_server("127.0.0.1", 0, app, threaded=True)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base_url = f"http://127.0.0.1:{server.server_port}"

        missing: list[str] = []
        try:
            with pw.sync_playwright() as p:
                browser = _launch_browser(p)
                ctx = browser.new_context(viewport={"width": 1440, "height": 900}, service_workers="block")
                page = ctx.new_page()
                page.goto(base_url, wait_until="networkidle")
                page.fill("#authUsername", "inv_admin")
                page.fill("#authPassword", "DemoPass123!")
                page.locator("form button[type='submit']").click()
                page.wait_for_selector("header.ef-header", timeout=15000)
                page.evaluate("""async () => {
                    await api.post('/api/admin/pin/unlock', { pin: '123456' });
                    if (store.adminPin) store.adminPin.unlocked = true;
                }""")

                stage_urls = {
                    "dashboard": (f"{base_url}/#/", []),
                    "take_test_idle": (f"{base_url}/#/take-test", []),
                    "exam_runner": (f"{base_url}/#/exam/{meta['active_attempt_id']}", []),
                    "solutions_result": (f"{base_url}/#/solutions?attempt={meta['submitted_attempt_id']}", []),
                    "errors": (f"{base_url}/#/errors", []),
                    "arena_today": (f"{base_url}/#/arena", []),
                    "arena_subjects": (f"{base_url}/#/arena", ["Subjects"]),
                    "arena_week": (f"{base_url}/#/arena", ["Week"]),
                    "arena_manifest": (f"{base_url}/#/arena", ["Manifest", "Notes"]),
                    "arena_analysis": (f"{base_url}/#/arena", ["Progress"]),
                    "notes_pdf": (f"{base_url}/#/notes-pdf", []),
                    "help": (f"{base_url}/#/help", []),
                    "settings": (f"{base_url}/#/settings", []),
                    "admin": (f"{base_url}/#/admin", []),
                }

                for st_id, (url, click_tabs) in stage_urls.items():
                    if st_id not in stages or "desktop_light" not in stages[st_id]:
                        continue
                    page.goto(url, wait_until="networkidle")
                    page.wait_for_selector("main h1, #arenaRoot, #notesMdInput", timeout=10000)
                    try:
                        page.wait_for_selector(".ef-skeleton", state="detached", timeout=5000)
                    except Exception:
                        pass
                    if st_id == "errors":
                        page.wait_for_selector(".ef-accordion-btn", timeout=8000)
                    page.wait_for_timeout(250)
                    now_items = _reveal_all(page, also_click_tabs=click_tabs)
                    now_names = {_norm(it["name"]) for it in now_items if _norm(it["name"])}
                    now_testids = {it["testid"] for it in now_items if it.get("testid")}

                    for old in stages[st_id]["desktop_light"]["items"]:
                        if old.get("in_nav"):
                            continue
                        old_n = _norm(old.get("name", ""))
                        old_tid = old.get("testid", "")
                        if not old_n and not old_tid:
                            continue
                        mapped = renames.get((st_id, old_n)) or renames.get(("*", old_n))
                        if mapped == "__removed_intentional__":
                            continue
                        if (old_n and old_n in now_names) or (old_tid and old_tid in now_testids):
                            continue
                        target_n = mapped or old_n
                        if target_n and target_n not in now_names and (not old_tid or old_tid not in now_testids):
                            missing.append(f"[{st_id}] role={old.get('role')} name={old.get('name')!r}")

                ctx.close()
                browser.close()
        finally:
            server.shutdown()

    assert not missing, f"Missing baseline UI controls ({len(missing)}):\n" + "\n".join(missing[:30])

