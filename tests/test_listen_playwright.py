"""Playwright + axe-core E2E tests for Listen TTS Studio (Parts 1, 3, 4)."""

from __future__ import annotations

from datetime import datetime, timezone
import os
from pathlib import Path
import threading

import pytest
from werkzeug.serving import make_server

from app import create_app
from models import Attempt, Exam, Question, Response, User, db

pw = pytest.importorskip("playwright.sync_api")
axe_mod = pytest.importorskip("axe_playwright_python.sync_playwright")

ROOT = Path(__file__).resolve().parent.parent
SCREENSHOT_DIR = ROOT / "audit_report" / "screenshots_prompt23"

FAKE_SPEECH_INIT_JS = """
(() => {
  const fakeVoices = [
    { name: "Microsoft Neerja Online (Natural) - English (India)", lang: "en-IN", voiceURI: "ms-neerja-online", localService: false, default: false },
    { name: "Veena", lang: "en-IN", voiceURI: "apple-veena", localService: true, default: false },
    { name: "Rishi", lang: "en-IN", voiceURI: "apple-rishi", localService: true, default: true },
    { name: "Lekha", lang: "hi-IN", voiceURI: "apple-lekha", localService: true, default: false },
    { name: "Google US English", lang: "en-US", voiceURI: "google-us", localService: false, default: false }
  ];

  window.__fakeSpoken = [];
  window.__fakeSpeechState = { speaking: false, paused: false, activeTimer: null, listeners: [] };

  class FakeUtterance {
    constructor(text) {
      this.text = String(text || "");
      this.lang = "en-US";
      this.voice = null;
      this.rate = 1;
      this.pitch = 1;
      this.volume = 1;
      this.onstart = null;
      this.onend = null;
      this.onerror = null;
      this.onboundary = null;
      this.onpause = null;
      this.onresume = null;
    }
  }
  window.SpeechSynthesisUtterance = FakeUtterance;

  const synth = {
    get speaking() { return window.__fakeSpeechState.speaking; },
    get paused() { return window.__fakeSpeechState.paused; },
    get pending() { return false; },
    getVoices() { return fakeVoices; },
    addEventListener(type, fn) {
      if (type === "voiceschanged") window.__fakeSpeechState.listeners.push(fn);
    },
    removeEventListener(type, fn) {
      window.__fakeSpeechState.listeners = window.__fakeSpeechState.listeners.filter((x) => x !== fn);
    },
    speak(utt) {
      clearTimeout(window.__fakeSpeechState.activeTimer);
      window.__fakeSpeechState.speaking = true;
      window.__fakeSpeechState.paused = false;
      window.__fakeSpoken.push({
        text: utt.text,
        lang: utt.lang,
        voice: utt.voice ? utt.voice.name : null,
        localService: utt.voice ? utt.voice.localService : null,
        rate: utt.rate,
        pitch: utt.pitch,
        volume: utt.volume,
      });
      setTimeout(() => {
        try { utt.onstart && utt.onstart({ utterance: utt }); } catch {}
        try {
          if (utt.text && utt.text.length >= 4 && utt.onboundary) {
            utt.onboundary({ name: "word", charIndex: 0, charLength: Math.min(5, utt.text.length) });
          }
        } catch {}
      }, 10);
      window.__fakeSpeechState.activeTimer = setTimeout(() => {
        if (!window.__fakeSpeechState.paused && window.__fakeSpeechState.speaking) {
          window.__fakeSpeechState.speaking = false;
          try { utt.onend && utt.onend({ utterance: utt }); } catch {}
        }
      }, 140);
    },
    pause() {
      window.__fakeSpeechState.paused = true;
      clearTimeout(window.__fakeSpeechState.activeTimer);
    },
    resume() {
      window.__fakeSpeechState.paused = false;
      window.__fakeSpeechState.speaking = true;
    },
    cancel() {
      clearTimeout(window.__fakeSpeechState.activeTimer);
      window.__fakeSpeechState.speaking = false;
      window.__fakeSpeechState.paused = false;
    }
  };
  Object.defineProperty(window, "speechSynthesis", { value: synth, configurable: true });
})();
"""


def _launch_browser(p):
    chrome_path = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    if os.path.exists(chrome_path):
        return p.chromium.launch(executable_path=chrome_path, headless=True)
    return p.chromium.launch(headless=True)


def _assert_zero_axe(axe, page, label: str) -> None:
    res = axe.run(page)
    viols = res.response.get("violations", [])
    assert not viols, f"axe violations on {label}: {[(v['id'], (v.get('nodes') or [{}])[0].get('html', '')[:120], (v.get('nodes') or [{}])[0].get('failureSummary', '')) for v in viols]}"


def _make_live_app(tmp_path: Path):
    os.environ["INVITE_CODE"] = "TESTINVITE"
    db_file = tmp_path / "listen_pw.db"
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file}",
            "UPLOAD_FOLDER": str(upload_dir),
            "SECRET_KEY": "listen-playwright-secret-key",
            "INVITE_CODE": "TESTINVITE",
            "WTF_CSRF_ENABLED": True,
        }
    )
    server = make_server("127.0.0.1", 0, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return app, server, f"http://127.0.0.1:{server.server_port}"


def _register_and_login(page, base_url: str, username: str):
    page.goto(f"{base_url}/#/", wait_until="networkidle")
    page.wait_for_selector("#authUsername", timeout=10000)
    page.get_by_role("button", name="Sign Up").click()
    page.fill("#authUsername", username)
    page.fill("#authPassword", "StrongPass123!")
    if page.locator("#authInvite").is_visible():
        page.fill("#authInvite", "TESTINVITE")
    page.get_by_role("button", name="Create Account").click()
    page.wait_for_selector("button:has-text('Skip Tour')", timeout=12000)
    page.get_by_role("button", name="Skip Tour").click()
    page.wait_for_selector(".ef-modal-backdrop", state="detached", timeout=10000)


def test_listen_studio_full_e2e_desktop_mobile_handoffs_and_axe(tmp_path: Path):
    app, server, base_url = _make_live_app(tmp_path)
    axe = axe_mod.Axe()
    capture = os.environ.get("CAPTURE_LISTEN_SCREENSHOTS") == "1"
    if capture:
        SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)

    try:
        with pw.sync_playwright() as p:
            browser = _launch_browser(p)
            ctx = browser.new_context(
                viewport={"width": 1440, "height": 900},
                service_workers="block",
                permissions=["clipboard-read", "clipboard-write"],
            )
            ctx.add_init_script(FAKE_SPEECH_INIT_JS)
            page = ctx.new_page()
            _register_and_login(page, base_url, "listen_student")

            # Seed an attempt on 2026-12-22 for Day Summary -> Listen handoff
            with app.app_context():
                u = User.query.filter_by(username="listen_student").first()
                ex = Exam(user_id=u.id, title="Listen Seed Quiz", type="1h", duration_min=60)
                db.session.add(ex)
                db.session.flush()
                q1 = Question(
                    exam_id=ex.id,
                    number=1,
                    question_type="single_correct",
                    subject="Physics",
                    topic="Mechanics",
                    text="Newton second law?",
                    options_json='{"A":"F=ma","B":"F=mv"}',
                    correct_option="A",
                    explanation="Force equals mass times acceleration $F = ma$.",
                    takeaway="Always apply Newton's second law $F = ma$.",
                )
                db.session.add(q1)
                db.session.flush()
                d22 = datetime(2026, 12, 22, 10, 0, 0, tzinfo=timezone.utc).replace(tzinfo=None)
                att = Attempt(
                    user_id=u.id,
                    exam_id=ex.id,
                    started_at=d22,
                    submitted_at=d22,
                    local_date=d22.date(),
                    status="submitted",
                    score=-1.0,
                    max_score=4.0,
                    time_spent_sec=60,
                )
                db.session.add(att)
                db.session.flush()
                db.session.add(
                    Response(
                        user_id=u.id,
                        attempt_id=att.id,
                        question_id=q1.id,
                        chosen_option="B",
                        status="answered",
                        is_correct=False,
                    )
                )
                db.session.commit()

            # 1. Navigate via Sidebar "Listen"
            page.locator("aside .ef-nav-item:has-text('Listen')").click()
            page.wait_for_selector("#listenRoot", timeout=10000)
            page.wait_for_selector("#listenTextInput", timeout=10000)

            # 2. Load sample speech & inspect "What will be read" + Reading options
            page.click("#listenSampleBtn")
            page.wait_for_selector("#listen-seg-0", timeout=8000)
            page.click("#listenSpokenToggleBtn")
            page.wait_for_selector("#listenSpokenPreviewBox", timeout=5000)
            spoken_txt = page.locator("#listenSpokenPreviewBox").inner_text()
            assert "squared" in spoken_txt or "equals" in spoken_txt

            # Axe check Light Desktop (1440x900)
            _assert_zero_axe(axe, page, "Listen Desktop Light")
            if capture:
                page.screenshot(path=str(SCREENSHOT_DIR / "listen_desktop_light.png"), full_page=True)

            # Switch to Dark & check Axe
            page.evaluate("document.documentElement.setAttribute('data-bs-theme', 'dark')")
            page.wait_for_timeout(150)
            _assert_zero_axe(axe, page, "Listen Desktop Dark")
            if capture:
                page.screenshot(path=str(SCREENSHOT_DIR / "listen_desktop_dark.png"), full_page=True)
            page.evaluate("document.documentElement.setAttribute('data-bs-theme', 'light')")

            # 3. Play, live slider adjustments, Female vs Male switch, sentence tap-to-seek
            page.click("#listenPlayPauseBtn")
            page.wait_for_timeout(200)
            spoken_calls = page.evaluate("window.__fakeSpoken")
            assert len(spoken_calls) >= 1
            # With Offline voices only ON (default), Female selects local Veena, not Online Neerja
            assert spoken_calls[0]["voice"] == "Veena"
            assert spoken_calls[0]["localService"] is True

            # Pause & Stop
            if page.locator("#listenPlayPauseBtn").inner_text().strip() == "Pause":
                page.click("#listenPlayPauseBtn")
                page.wait_for_timeout(80)
            if page.locator("#listenStopBtn").is_enabled():
                page.click("#listenStopBtn")
                page.wait_for_timeout(80)

            # Switch to Male preset and change pitch & speed
            page.locator("#listenVoiceCardMale button:has-text('Use voice')").click()
            page.evaluate("""() => {
              const p = document.getElementById('pitch-male');
              const s = document.getElementById('speed-male');
              p.value = '0.9';
              p.dispatchEvent(new Event('input', { bubbles: true }));
              p.dispatchEvent(new Event('change', { bubbles: true }));
              s.value = '1.25';
              s.dispatchEvent(new Event('input', { bubbles: true }));
              s.dispatchEvent(new Event('change', { bubbles: true }));
            }""")
            page.evaluate("window.__fakeSpoken = []")
            page.click("#listen-seg-1")
            page.wait_for_timeout(150)
            male_calls = page.evaluate("window.__fakeSpoken")
            assert len(male_calls) >= 1
            assert male_calls[0]["voice"] == "Rishi"
            assert abs(male_calls[0]["pitch"] - 0.9) < 0.05
            assert abs(male_calls[0]["rate"] - 1.25) < 0.05
            page.click("#listenStopBtn")

            # Persistence after reload
            page.reload(wait_until="networkidle")
            page.wait_for_selector("#listenVoiceCardMale", timeout=10000)
            assert page.locator("#pitch-male").input_value() in ("0.9", "0.90")

            # Offline toggle OFF -> Online natural voice selected
            page.uncheck("#listenOfflineOnlyCheck")
            page.locator("#listenVoiceCardFemale button:has-text('Use voice')").click()
            page.wait_for_timeout(80)
            assert "Neerja" in page.locator("#listenVoiceCardFemale").inner_text()
            page.check("#listenOfflineOnlyCheck")

            # Sleep timer selection
            page.select_option("#listenSleepSelect", "5")
            page.wait_for_timeout(60)
            assert "5:00" in page.locator("#listenPlayerCard").inner_text() or "4:59" in page.locator("#listenPlayerCard").inner_text()
            page.select_option("#listenSleepSelect", "")

            # Voice Lab sheet + Copy device voice report
            page.click("#listenVoiceLabBtn")
            page.wait_for_selector("#copyVoiceReportBtn", timeout=5000)
            page.click("#copyVoiceReportBtn")
            page.locator("button[aria-label='Close panel']").first.click()
            page.wait_for_timeout(120)

            # Upload .md file via chooser
            sample_md = tmp_path / "study_clip.md"
            sample_md.write_text("# Uploaded Heading\nForce equals mass times acceleration.", encoding="utf-8")
            page.get_by_role("tab", name="Upload").click()
            page.set_input_files("#listenFileInput", str(sample_md))
            page.wait_for_timeout(150)
            assert "Force equals mass times acceleration" in page.locator("#listenReaderList").inner_text()

            # 4. Notes -> PDF "Listen" handoff
            page.goto(f"{base_url}/#/notes-pdf", wait_until="networkidle")
            page.wait_for_selector("#notesListenBtn", timeout=10000)
            page.evaluate("""() => {
              const ta = document.querySelector('#notesEditorTextarea, textarea');
              if (ta) {
                ta.value = '# Note Handoff\\nWork done equals $W = F d$.';
                ta.dispatchEvent(new Event('input', { bubbles: true }));
              }
            }""")
            page.wait_for_timeout(150)
            page.click("#notesListenBtn")
            page.wait_for_selector("#listenReaderList", timeout=10000)
            assert "Work done equals" in page.locator("#listenReaderList").inner_text()

            # 5. Day Summary -> Listen handoff
            page.goto(f"{base_url}/#/day/2026-12-22", wait_until="networkidle")
            page.wait_for_selector("#dayListenBtn", timeout=10000)
            page.click("#dayListenBtn")
            page.wait_for_selector("#listenReaderList", timeout=10000)
            assert "Newton" in page.locator("#listenReaderList").inner_text()

            # 6. Mobile (390x844) navigation via More sheet, sticky player, overflow & axe Light/Dark
            page.set_viewport_size({"width": 390, "height": 844})
            page.goto(f"{base_url}/#/", wait_until="networkidle")
            more_btn = page.locator("nav.ef-bottom-nav button:has-text('More')")
            more_btn.wait_for(state="visible", timeout=8000)
            more_btn.click()
            page.locator("#mobileMoreSheet a:has-text('Listen')").click()
            page.wait_for_selector("#listenPlayerCard", timeout=10000)
            page.click("#listenSampleBtn")
            page.wait_for_selector("#listen-seg-0", timeout=8000)
            page.wait_for_timeout(220)
            overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
            assert overflow <= 1, f"Mobile horizontal overflow: {overflow}px"
            player_box = page.locator("#listenPlayerCard").bounding_box()
            assert player_box and player_box["y"] > 500, f"Expected sticky bottom player bar on mobile, got {player_box}"
            _assert_zero_axe(axe, page, "Listen Mobile Light")
            if capture:
                page.screenshot(path=str(SCREENSHOT_DIR / "listen_mobile_light.png"), full_page=False)

            page.evaluate("document.documentElement.setAttribute('data-bs-theme', 'dark')")
            page.wait_for_timeout(150)
            _assert_zero_axe(axe, page, "Listen Mobile Dark")
            if capture:
                page.screenshot(path=str(SCREENSHOT_DIR / "listen_mobile_dark.png"), full_page=False)

            browser.close()
    finally:
        server.shutdown()
