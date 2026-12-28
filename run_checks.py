"""Single quality-gate command: runs pytest, 10-PDF corpus, and JS global-scope verification."""

from __future__ import annotations

import subprocess
import sys


def main() -> int:
    checks = [
        ("Ruff Lint Check", [sys.executable, "-m", "ruff", "check", "."]),
        ("Pytest Suite (Unit, API, Reliability, 10-PDF Corpus & Playwright E2E)", [sys.executable, "-m", "pytest", "-v"]),
        (
            "Frontend JS Global-Scope & Syntax Check",
            [
                "node",
                "-e",
                (
                    'const fs=require("fs"),vm=require("vm");'
                    'const files=["static/js/api.js","static/js/localdb.js","static/js/store.js","static/components/EfModal.js",'
                    '"static/components/EfPinModal.js","static/components/EfAsset.js","static/components/EfUi.js","static/components/EfRich.js","static/components/FormatPanel.js","static/components/DashboardView.js","static/components/TakeTestView.js",'
                    '"static/components/ExamRunnerView.js","static/components/EfSolutionQuestionCard.js","static/components/SolutionAttemptView.js","static/components/SolutionsView.js",'
                    '"static/components/EfErrorQuestionCard.js","static/components/ErrorAttemptView.js","static/components/ErrorNotebookView.js","static/components/DayReviewView.js","static/components/ArenaView.js","static/components/ArenaManifestTab.js","static/components/ArenaAnalysisTab.js","static/components/HelpView.js","static/components/SettingsView.js",'
                    '"static/components/NotFoundView.js","static/components/AdminView.js",'
                    '"static/js/notes_pipeline.js","static/components/NotesPdfView.js",'
                    '"static/js/speech_pipeline.js","static/js/voice_catalog.js","static/js/tts_engine.js","static/components/ListenView.js",'
                    '"static/js/router.js","static/js/app.js"];'
                    'const ctx=vm.createContext({window:{matchMedia:()=>({matches:false,addEventListener:()=>{}}),addEventListener:()=>{},dispatchEvent:()=>{}},'
                    'document:{documentElement:{setAttribute:()=>{},classList:{add:()=>{},remove:()=>{}}}},localStorage:{getItem:()=>null,setItem:()=>{}},'
                    'Vue:{reactive:(o)=>o,computed:(f)=>f,ref:(v)=>({value:v}),watch:()=>{},defineAsyncComponent:(f)=>f,createApp:()=>({component:()=>{},use:()=>{},mount:()=>{}}),onMounted:()=>{},onBeforeUnmount:()=>{},onUnmounted:()=>{},nextTick:()=>Promise.resolve()},'
                    'VueRouter:{createRouter:()=>({beforeEach:()=>{},afterEach:()=>{},onError:()=>{}}),createWebHashHistory:()=>({}),useRoute:()=>({meta:{}}),useRouter:()=>({push:()=>{}})},'
                    'fetch:()=>Promise.resolve({ok:true,headers:{get:()=>"application/json"},json:()=>({})}),setTimeout:()=>{},clearTimeout:()=>{},setInterval:()=>{},clearInterval:()=>{}});'
                    'for(const f of files) vm.runInContext(fs.readFileSync(f,"utf8"),ctx,{filename:f});'
                    'console.log("All " + files.length + " JS files verified.");'
                ),
            ],
        ),
        ("NotesPipeline Node Unit Tests", ["node", "--test", "tests/notes_pipeline.test.mjs"]),
        ("Listen SpeechPipeline & TtsEngine Node Tests", ["node", "--test", "tests/speech_pipeline.test.mjs", "tests/tts_engine.test.mjs"]),
    ]

    all_ok = True
    for label, cmd in checks:
        print(f"\n=== {label} ===")
        proc = subprocess.run(cmd)
        if proc.returncode != 0:
            all_ok = False
            print(f"[FAIL] {label}")
        else:
            print(f"[PASS] {label}")

    print("\n" + ("ALL CHECKS PASSED" if all_ok else "SOME CHECKS FAILED"))
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

