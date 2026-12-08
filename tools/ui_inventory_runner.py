"""Playwright UI Inventory & Baseline Metrics Runner for ExamForge Redesign (Prompt 21 Part 0)."""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

import bcrypt
import pymupdf
from werkzeug.serving import make_server

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402
from models import (  # noqa: E402
    ArenaAffirmation,
    ArenaDailyNote,
    ArenaGoal,
    ArenaMilestone,
    ArenaRoutine,
    ArenaSubject,
    ArenaTask,
    ArenaTimeLog,
    ArenaTopic,
    ArenaVisionItem,
    Attempt,
    ErrorEntry,
    Exam,
    Question,
    Response,
    Setting,
    User,
    db,
)


def _launch_browser(p):
    chrome_path = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    if os.path.exists(chrome_path):
        return p.chromium.launch(executable_path=chrome_path, headless=True)
    return p.chromium.launch(headless=True)


def _build_triage_pdf(path: Path) -> None:
    lines = [
        "EXAM TITLE: Inventory Triage Paper",
        "TOTAL QUESTIONS: 3",
        "SUBMIT UNLOCK: 0",
        "Q1. What is the capital of France?",
        "A) London",
        "B) Paris",
        "C) Rome",
        "D) Berlin",
        "Q2. [FORMAT ISSUE: Source scan slightly blurred]",
        "Which planet is the Red Planet?",
        "A) Venus",
        "B) Mars",
        "C) Jupiter",
        "D) Saturn",
        "Q3. Pick a prime number.",
        "A) 7",
        "[FORMAT ISSUE: Options B, C, and D obscured in source]",
        "=== ANSWER KEY ===",
        "2. B",
        "3. A",
        "4. C",
    ]
    doc = pymupdf.open()
    pg = doc.new_page(width=595, height=842)
    y = 44
    for line in lines:
        pg.insert_text((44, y), line, fontsize=10)
        y += 14
    doc.save(str(path))
    doc.close()


def seed_inventory_app(tmp_dir: Path):
    os.environ["INVITE_CODE"] = "TESTINVITE"
    os.environ["SECRET_KEY"] = "ui-inventory-secret-key"
    os.environ["PARSE_EXECUTOR"] = "inline"

    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_dir / 'inventory.db'}",
            "UPLOAD_FOLDER": str(tmp_dir / "uploads"),
            "BACKUP_TEMP_DIR": str(tmp_dir / "backups"),
            "RATELIMIT_ENABLED": False,
        }
    )

    pin_hash = bcrypt.hashpw(b"123456", bcrypt.gensalt(rounds=4)).decode("utf-8")
    pw_hash = bcrypt.hashpw(b"DemoPass123!", bcrypt.gensalt(rounds=4)).decode("utf-8")

    with app.app_context():
        admin = User(
            username="inv_admin",
            password_hash=pw_hash,
            is_admin=True,
            active=True,
            onboarding_done=True,
            timezone="Asia/Kolkata",
        )
        db.session.add(admin)
        db.session.flush()
        db.session.add(Setting(user_id=None, key="admin_pin_hash", value=pin_hash))

        ex = Exam(
            user_id=admin.id,
            title="Baseline Demo Mock",
            type="1h",
            duration_min=60,
            marks_correct=4.0,
            marks_negative=1.0,
        )
        db.session.add(ex)
        db.session.flush()

        q1 = Question(
            exam_id=ex.id,
            number=1,
            question_type="single_correct",
            subject="Physics",
            topic="Optics",
            topic_path="Physics / Optics / Mirrors",
            text="Focal length of a concave mirror with radius 20 cm?",
            options_json='{"A":"5 cm","B":"10 cm","C":"20 cm","D":"40 cm"}',
            correct_option="B",
            explanation="f = R / 2 = 10 cm.",
            marks_correct=4.0,
            marks_negative=1.0,
        )
        q2 = Question(
            exam_id=ex.id,
            number=2,
            question_type="tita",
            subject="Mathematics",
            topic="Algebra",
            topic_path="Math / Algebra / Quadratics",
            text="Compute 6 * 7.",
            options_json="{}",
            correct_option="42",
            accepted_answers_json='["42"]',
            answer_kind="number",
            explanation="6 * 7 = 42.",
            marks_correct=4.0,
            marks_negative=0.0,
        )
        q3 = Question(
            exam_id=ex.id,
            number=3,
            question_type="single_correct",
            subject="Chemistry",
            topic="Thermodynamics",
            text="Entropy change of a reversible adiabatic process?",
            options_json='{"A":"0","B":"Positive","C":"Negative","D":"Undefined"}',
            correct_option="A",
            marks_correct=4.0,
            marks_negative=1.0,
        )
        db.session.add_all([q1, q2, q3])
        db.session.flush()

        now = datetime.now(timezone.utc)
        sub_att = Attempt(
            user_id=admin.id,
            exam_id=ex.id,
            started_at=now - timedelta(hours=1),
            submitted_at=now - timedelta(minutes=20),
            ends_at=now,
            status="submitted",
            score=4.0,
            max_score=12.0,
            remaining_sec=0,
        )
        act_att = Attempt(
            user_id=admin.id,
            exam_id=ex.id,
            started_at=now - timedelta(minutes=5),
            ends_at=now + timedelta(minutes=55),
            status="in_progress",
            max_score=12.0,
            remaining_sec=3300,
        )
        db.session.add_all([sub_att, act_att])
        db.session.flush()

        db.session.add_all([
            Response(user_id=admin.id, attempt_id=sub_att.id, question_id=q1.id, chosen_option="B", status="answered", is_correct=True, marks_awarded=4.0, time_spent_sec=35),
            Response(user_id=admin.id, attempt_id=sub_att.id, question_id=q2.id, answer_text="41", status="answered", is_correct=False, marks_awarded=0.0, time_spent_sec=45),
            Response(user_id=admin.id, attempt_id=sub_att.id, question_id=q3.id, chosen_option=None, status="not_visited", is_correct=False, marks_awarded=0.0, time_spent_sec=0),
            Response(user_id=admin.id, attempt_id=act_att.id, question_id=q1.id, chosen_option="B", status="answered", time_spent_sec=20),
            Response(user_id=admin.id, attempt_id=act_att.id, question_id=q2.id, status="not_visited", time_spent_sec=0),
            Response(user_id=admin.id, attempt_id=act_att.id, question_id=q3.id, status="not_visited", time_spent_sec=0),
        ])
        db.session.add_all([
            ErrorEntry(user_id=admin.id, question_id=q2.id, attempt_id=sub_att.id, last_attempt_id=sub_att.id, miss_count=1, exam_type="1h", reason_tag="Calculation error", status="Unresolved"),
            ErrorEntry(user_id=admin.id, question_id=q3.id, attempt_id=sub_att.id, last_attempt_id=sub_att.id, miss_count=1, exam_type="1h", reason_tag="Time pressure", status="Revised"),
        ])

        today_str = now.date().isoformat()
        yesterday_str = (now.date() - timedelta(days=1)).isoformat()
        subj = ArenaSubject(user_id=admin.id, name="Physics", color="#0072B2")
        db.session.add(subj)
        db.session.flush()
        tp = ArenaTopic(user_id=admin.id, subject_id=subj.id, name="Ray Optics", status="in_progress", confidence=3)
        db.session.add(tp)
        db.session.flush()
        rt = ArenaRoutine(user_id=admin.id, title="Daily Formula Drill", recurrence="daily", subject_id=subj.id, est_minutes=25, active=True)
        db.session.add(rt)
        db.session.flush()
        tk = ArenaTask(user_id=admin.id, title="Revise Snell Law problems", date=today_str, subject_id=subj.id, topic_id=tp.id, est_minutes=30, priority=1, status="todo")
        tk2 = ArenaTask(user_id=admin.id, title="Yesterday leftover drill", date=yesterday_str, subject_id=subj.id, status="todo")
        db.session.add_all([tk, tk2])
        db.session.flush()
        db.session.add(ArenaTimeLog(user_id=admin.id, subject_id=subj.id, task_id=tk.id, source="timer", started_at=now - timedelta(minutes=30), ended_at=now, duration_sec=1800, local_date=today_str))

        g = ArenaGoal(user_id=admin.id, title="Hit 80% Physics accuracy", why="Build confidence", metric_type="accuracy_pct", target_value=80.0, current_value=50.0, target_date=(now.date() + timedelta(days=14)).isoformat(), status="active")
        db.session.add(g)
        db.session.flush()
        db.session.add(ArenaMilestone(user_id=admin.id, goal_id=g.id, title="Complete 5 Optics mocks", done=False))
        db.session.add(ArenaAffirmation(user_id=admin.id, text="I verify formulas calmly and check units.", pinned=True, active=True, repeat_count=3))
        db.session.add(ArenaVisionItem(user_id=admin.id, title="Consistent Daily Focus", caption="Steady effort beats panic"))
        db.session.add(ArenaDailyNote(user_id=admin.id, local_date=today_str, title="Optics check-in", content_md="Checked **$1/f = 1/v - 1/u$** cleanly.", mood=4, energy=4, tags_json='["optics","revision"]'))
        db.session.commit()

        meta = {
            "exam_id": ex.id,
            "submitted_attempt_id": sub_att.id,
            "active_attempt_id": act_att.id,
        }

    triage_pdf = tmp_dir / "triage_paper.pdf"
    _build_triage_pdf(triage_pdf)
    return app, meta, triage_pdf


DOM_METRICS_JS = """() => {
  const isVisible = (el) => {
    const st = getComputedStyle(el);
    if (st.display === 'none' || st.visibility === 'hidden' || parseFloat(st.opacity) === 0) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  };
  const getAccName = (el) => {
    const al = el.getAttribute('aria-label');
    if (al && al.trim()) return al.trim();
    const alb = el.getAttribute('aria-labelledby');
    if (alb) {
      const refEl = document.getElementById(alb);
      if (refEl && refEl.innerText.trim()) return refEl.innerText.trim();
    }
    if (el.id) {
      const lbl = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
      if (lbl && lbl.innerText.trim()) return lbl.innerText.trim();
    }
    const parentLbl = el.closest('label');
    if (parentLbl && parentLbl.innerText.trim()) return parentLbl.innerText.trim();
    const txt = (el.innerText || el.textContent || el.value || el.getAttribute('placeholder') || el.getAttribute('title') || '').replace(/\\s+/g, ' ').trim();
    return txt.slice(0, 120);
  };
  const inferRole = (el) => {
    const r = el.getAttribute('role');
    if (r) return r;
    const tag = el.tagName.toLowerCase();
    if (tag === 'a' && el.hasAttribute('href')) return 'link';
    if (tag === 'button' || tag === 'summary') return 'button';
    if (tag === 'select') return 'combobox';
    if (tag === 'textarea') return 'textbox';
    if (tag === 'input') {
      const tp = (el.getAttribute('type') || 'text').toLowerCase();
      if (tp === 'checkbox') return 'checkbox';
      if (tp === 'radio') return 'radio';
      if (tp === 'submit' || tp === 'button') return 'button';
      return 'textbox';
    }
    return tag;
  };
  const mainEl = document.querySelector('main') || document.body;
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const interactive = Array.from(document.querySelectorAll('a[href], button, input, select, textarea, summary, [role="button"], [role="tab"], [role="menuitem"], [role="checkbox"], [role="switch"], [role="radio"]'));

  const items = [];
  let controlsAboveFold = 0;
  let smallTouchTargets = 0;
  let accentFilledTotal = 0;

  for (const el of interactive) {
    if (!isVisible(el)) continue;
    const rect = el.getBoundingClientRect();
    const inNavOrHeader = Boolean(el.closest('header.ef-header, aside.ef-sidebar, nav.ef-bottom-nav, .ef-mobile-bar'));
    const role = inferRole(el);
    const name = getAccName(el);
    items.push({
      role,
      name,
      tag: el.tagName.toLowerCase(),
      type: el.getAttribute('type') || '',
      testid: el.getAttribute('data-testid') || '',
      in_nav: inNavOrHeader,
    });
    if (!inNavOrHeader && rect.top < vh && rect.bottom > 0) {
      controlsAboveFold += 1;
    }
    if (vw <= 430 && (rect.width < 44 || rect.height < 44)) {
      smallTouchTargets += 1;
    }
    const bg = getComputedStyle(el).backgroundColor || '';
    const cls = String(el.className || '');
    if (cls.includes('btn-primary') || cls.includes('btn-ef-primary') || (cls.includes('active') && cls.includes('ef-nav-item'))) {
      accentFilledTotal += 1;
    }
  }

  let formFieldsPerCardMax = 0;
  let accentButtonsPerCardMax = 0;
  for (const card of document.querySelectorAll('.ef-card, section')) {
    if (!isVisible(card)) continue;
    const fields = Array.from(card.querySelectorAll('input, select, textarea')).filter(isVisible).length;
    if (fields > formFieldsPerCardMax) formFieldsPerCardMax = fields;
    const accBtns = Array.from(card.querySelectorAll('button, a.btn')).filter((b) => {
      if (!isVisible(b)) return false;
      const c = String(b.className || '');
      return c.includes('btn-primary') || c.includes('btn-ef-primary');
    }).length;
    if (accBtns > accentButtonsPerCardMax) accentButtonsPerCardMax = accBtns;
  }

  const fontSizes = new Set();
  const spacings = new Set();
  const radii = new Set();
  let minFontSize = 999;
  const allEls = document.querySelectorAll('*');
  for (let i = 0; i < Math.min(allEls.length, 1500); i++) {
    const el = allEls[i];
    if (!isVisible(el)) continue;
    const st = getComputedStyle(el);
    const fs = parseFloat(st.fontSize);
    if (fs > 0) {
      fontSizes.add(Math.round(fs * 10) / 10);
      if (el.childNodes.length && Array.from(el.childNodes).some((n) => n.nodeType === 3 && n.textContent.trim())) {
        if (fs < minFontSize) minFontSize = fs;
      }
    }
    const padTop = parseFloat(st.paddingTop);
    if (padTop > 0) spacings.add(Math.round(padTop));
    const br = st.borderRadius;
    if (br && br !== '0px') radii.add(br);
  }

  const contentWrap = document.querySelector('.ef-content, main, #app > div');
  const contentWidth = contentWrap ? Math.round(contentWrap.getBoundingClientRect().width) : vw;
  const h1Count = Array.from(document.querySelectorAll('h1')).filter(isVisible).length;

  return {
    items,
    metrics: {
      controls_above_fold: controlsAboveFold,
      form_fields_per_card_max: formFieldsPerCardMax,
      accent_buttons_per_card_max: accentButtonsPerCardMax,
      accent_filled_total: accentFilledTotal,
      total_dom_nodes: allEls.length,
      distinct_font_sizes: Array.from(fontSizes).sort((a, b) => a - b),
      min_font_size_px: minFontSize === 999 ? 0 : Math.round(minFontSize * 10) / 10,
      body_font_size_px: parseFloat(getComputedStyle(document.body).fontSize) || 0,
      distinct_spacings_count: spacings.size,
      distinct_radii_count: radii.size,
      content_width_px: contentWidth,
      small_touch_targets_count: smallTouchTargets,
      h1_count: h1Count,
    },
  };
}"""


def capture_inventory(out_json: Path, screenshots_dir: Path | None = None, viewports_themes: list[tuple[str, int, int, str]] | None = None) -> dict:
    from playwright.sync_api import sync_playwright
    from axe_playwright_python.sync_playwright import Axe

    axe = Axe()
    combos = viewports_themes or [
        ("desktop_light", 1440, 900, "light"),
        ("desktop_dark", 1440, 900, "dark"),
        ("mobile_light", 390, 844, "light"),
        ("mobile_dark", 390, 844, "dark"),
    ]
    if screenshots_dir:
        screenshots_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="ef_ui_inv_") as td:
        app, meta, triage_pdf = seed_inventory_app(Path(td))
        server = make_server("127.0.0.1", 0, app, threaded=True)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base_url = f"http://127.0.0.1:{server.server_port}"

        stages_report: dict[str, dict] = {}
        try:
            with sync_playwright() as p:
                browser = _launch_browser(p)
                for combo_name, w, h, theme in combos:
                    ctx = browser.new_context(viewport={"width": w, "height": h}, service_workers="block")
                    page = ctx.new_page()
                    page.goto(base_url, wait_until="networkidle")
                    page.wait_for_selector("#authUsername")
                    page.fill("#authUsername", "inv_admin")
                    page.fill("#authPassword", "DemoPass123!")
                    page.locator("form button[type='submit']").click()
                    page.wait_for_selector("header.ef-header", timeout=15000)

                    # Set target theme cleanly
                    cur_theme = page.evaluate("() => document.documentElement.getAttribute('data-bs-theme') || 'light'")
                    if cur_theme != theme:
                        page.evaluate("store.toggleTheme()")
                        page.wait_for_timeout(200)

                    # Unlock Admin PIN once cleanly
                    page.evaluate("""async () => {
                        await api.post('/api/admin/pin/unlock', { pin: '123456' });
                        if (store.adminPin) store.adminPin.unlocked = true;
                    }""")

                    def record_stage(stage_id: str, screenshot_key: str | None = None):
                        page.wait_for_timeout(220)
                        data = page.evaluate(DOM_METRICS_JS)
                        axe_res = axe.run(page)
                        violations = axe_res.response.get("violations", [])
                        contrast_fails = sum(
                            len(v.get("nodes", []))
                            for v in violations
                            if v.get("id") == "color-contrast"
                        )
                        data["metrics"]["axe_violations_count"] = len(violations)
                        data["metrics"]["contrast_failures"] = contrast_fails
                        stages_report.setdefault(stage_id, {})[combo_name] = data
                        if screenshots_dir and screenshot_key:
                            page.screenshot(path=str(screenshots_dir / f"{screenshot_key}_{combo_name}.png"), full_page=False)

                    # 1. Dashboard
                    page.goto(f"{base_url}/#/", wait_until="networkidle")
                    page.wait_for_selector("#dashboardArenaCard, h1", timeout=10000)
                    record_stage("dashboard", "dashboard")

                    # 2. Take Test (idle, triage, alignment, review)
                    page.goto(f"{base_url}/#/take-test", wait_until="networkidle")
                    page.wait_for_selector("input[type='file']", state="attached", timeout=10000)
                    record_stage("take_test_idle", "take_test_idle")

                    page.set_input_files("input[type='file']", str(triage_pdf))
                    page.wait_for_selector("#lowConfTriageBanner", timeout=15000)
                    record_stage("take_test_triage", "take_test_triage")

                    # Resolve triage -> continue to alignment / full review
                    if page.locator("#review-q-3 .ef-triage-keep-btn").count():
                        page.locator("#review-q-3 .ef-triage-keep-btn").click()
                    if page.locator("#review-q-2 .ef-triage-fix-btn").count():
                        page.locator("#review-q-2 .ef-triage-fix-btn").click()
                    page.wait_for_timeout(200)
                    if page.locator("#alignSummaryBanner").count() == 0:
                        btn_cont = page.locator("button:has-text('Continue to')").first
                        if btn_cont.count() and btn_cont.is_visible():
                            btn_cont.click()
                            page.wait_for_timeout(200)
                    if page.locator("#alignSummaryBanner").count():
                        record_stage("take_test_alignment", "take_test_alignment")
                        cont2 = page.locator("button:has-text('Apply Alignment')").first
                        if cont2.count():
                            cont2.click()
                    page.wait_for_selector("#review-q-1", timeout=10000)
                    record_stage("take_test_review", "take_test_review")

                    # 3. Exam Runner
                    page.goto(f"{base_url}/#/exam/{meta['active_attempt_id']}", wait_until="networkidle")
                    page.wait_for_selector(".ef-option-card", timeout=10000)
                    record_stage("exam_runner", "exam_runner")

                    # 4. Result & Solutions
                    page.goto(f"{base_url}/#/solutions?attempt={meta['submitted_attempt_id']}", wait_until="networkidle")
                    page.wait_for_selector("h1", timeout=10000)
                    page.wait_for_timeout(250)
                    record_stage("solutions_result", "solutions")

                    # 5. Error Analysis
                    page.goto(f"{base_url}/#/errors", wait_until="networkidle")
                    page.wait_for_selector("h1", timeout=10000)
                    page.wait_for_timeout(250)
                    record_stage("errors", "errors")

                    # 6. My Arena (all 5 tabs)
                    page.goto(f"{base_url}/#/arena", wait_until="networkidle")
                    page.wait_for_selector("#arenaRoot", timeout=10000)
                    record_stage("arena_today", "arena_today")

                    for tab_name, st_id in [
                        ("Subjects", "arena_subjects"),
                        ("Week", "arena_week"),
                        ("Manifest", "arena_manifest"),
                        ("Notes", "arena_notes"),
                        ("Progress", "arena_analysis"),
                    ]:
                        tab_btn = page.get_by_role("tab", name=tab_name)
                        if tab_btn.count():
                            tab_btn.click()
                            page.wait_for_timeout(500)
                            record_stage(st_id, st_id)

                    # 7. Notes -> PDF
                    page.goto(f"{base_url}/#/notes-pdf", wait_until="networkidle")
                    page.wait_for_selector("#notesMdInput", timeout=10000)
                    record_stage("notes_pdf", "notes_pdf")

                    # 8. Help, Settings, Admin
                    page.goto(f"{base_url}/#/help", wait_until="networkidle")
                    page.wait_for_selector("h1", timeout=10000)
                    record_stage("help", "help")

                    page.goto(f"{base_url}/#/settings", wait_until="networkidle")
                    page.wait_for_selector("h1", timeout=10000)
                    record_stage("settings", "settings")

                    page.goto(f"{base_url}/#/admin", wait_until="networkidle")
                    page.wait_for_selector("h1", timeout=10000)
                    record_stage("admin", "admin")

                    ctx.close()
                browser.close()
        finally:
            server.shutdown()

    summary = {}
    for stage_id, per_combo in stages_report.items():
        dl = per_combo.get("desktop_light") or next(iter(per_combo.values()))
        ml = per_combo.get("mobile_light") or dl
        dd = per_combo.get("desktop_dark") or dl
        summary[stage_id] = {
            "desktop_light_metrics": dl["metrics"],
            "desktop_dark_metrics": dd["metrics"],
            "mobile_light_metrics": ml["metrics"],
        }

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "combos": [c[0] for c in combos],
        "summary": summary,
        "stages": stages_report,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(ROOT / "docs" / "ui_inventory_before.json"))
    parser.add_argument("--screenshots", default=str(ROOT / "deploy_report" / "design" / "before"))
    parser.add_argument("--fast", action="store_true", help="Desktop Light only (for quick reachability checks)")
    args = parser.parse_args()

    combos = [("desktop_light", 1440, 900, "light")] if args.fast else None
    sc_dir = Path(args.screenshots) if args.screenshots else None
    payload = capture_inventory(Path(args.out), sc_dir, combos)
    print(f"Captured {len(payload['stages'])} stages into {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
