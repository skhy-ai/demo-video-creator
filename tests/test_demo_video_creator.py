import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"


def test_scan_repo_universal_ecosystems_and_monorepo(tmp_path):
    repo = tmp_path / "polyglot_monorepo"
    (repo / "docs").mkdir(parents=True)
    (repo / "tests" / "e2e").mkdir(parents=True)
    (repo / "packages" / "desktop").mkdir(parents=True)
    (repo / "cmd" / "myctl").mkdir(parents=True)

    (repo / "README.md").write_text("# Polyglot\n", encoding="utf-8")
    (repo / "go.mod").write_text("module example.com/poly\n", encoding="utf-8")
    (repo / "Cargo.toml").write_text('[package]\nname="rcli"\n[[bin]]\nname="rcli"\n', encoding="utf-8")
    (repo / "pyproject.toml").write_text(
        '[project]\nname="pyapi"\ndependencies=["fastapi"]\n[project.scripts]\nsample-cli="app:main"\n',
        encoding="utf-8",
    )
    (repo / "openapi.json").write_text(
        json.dumps({"openapi": "3.0.0", "paths": {"/health": {"get": {"summary": "Health check"}}}}),
        encoding="utf-8",
    )
    (repo / "packages" / "desktop" / "package.json").write_text(
        json.dumps({"main": "main.js", "dependencies": {"electron": "^30.0.0"}, "scripts": {"dev": "vite --port 4199"}}),
        encoding="utf-8",
    )
    (repo / "tests" / "e2e" / "smoke.spec.ts").write_text(
        "await page.goto('http://localhost:4199');\nawait page.click('#go');\n",
        encoding="utf-8",
    )

    out_json = tmp_path / "scan_report.json"
    res = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "scan_repo.py"), "--target", str(repo), "--output", str(out_json)],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, res.stderr
    report = json.loads(out_json.read_text(encoding="utf-8"))
    assert report["app_type"] == "hybrid"
    assert {"go", "node", "python", "rust"}.issubset(set(report["ecosystems"]))
    assert {"electron", "fastapi", "openapi"}.issubset(set(report["frameworks"]))
    assert "packages/desktop" in report["sub_apps"]
    assert "packages/desktop/main.js" in report["electron_entries"]
    assert len(report["browser_steps_draft"]) >= 2


def test_capture_cli_logs_stdin_env_cr_collapse_and_redaction(tmp_path):
    script = tmp_path / "echo_all.py"
    script.write_text(
        "import os, sys\n"
        "name = sys.stdin.readline().strip()\n"
        "print(f'Hello {name} env={os.environ.get(\"DEMO_ENV\", \"\")}')\n"
        "print('Progress 10%\\rProgress 50%\\rProgress 100%')\n"
        "print('Authorization: Bearer super_secret_jwt_token_12345')\n"
        "print('OPENAI_API_KEY=sk-test1234567890abcdef')\n"
        "print('DB=postgresql://admin:MyS3cretPass@db.internal:5432/app')\n",
        encoding="utf-8",
    )
    scenes_in = tmp_path / "scenes.json"
    scenes_in.write_text(
        json.dumps({
            "scenes": [{
                "id": "secret-check",
                "title": "Secret & Progress Check",
                "command": f'"{sys.executable}" "{script}"',
                "stdin": ["Alice"],
                "env": {"DEMO_ENV": "staging"},
            }]
        }),
        encoding="utf-8",
    )

    redacted_out = tmp_path / "redacted.json"
    res = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "capture_cli_logs.py"), "--scenes", str(scenes_in), "--cwd", str(tmp_path), "--output", str(redacted_out)],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, res.stderr
    scene_res = json.loads(redacted_out.read_text(encoding="utf-8"))["scenes"][0]
    assert scene_res["passed"] is True
    out_text = scene_res["output"]
    assert "Hello Alice env=staging" in out_text
    assert "Progress 100%" in out_text and "Progress 10%" not in out_text
    assert "super_secret_jwt_token_12345" not in out_text
    assert "sk-test1234567890abcdef" not in out_text
    assert "MyS3cretPass" not in out_text


def test_api_smoke_generator_and_hybrid_captions_chapters(tmp_path):
    openapi = tmp_path / "openapi.json"
    openapi.write_text(
        json.dumps({"openapi": "3.0.0", "paths": {"/items": {"get": {"summary": "List items"}}}}),
        encoding="utf-8",
    )
    api_out = tmp_path / "api_demo"
    r_api = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "api_smoke_scenes.py"), "--openapi", str(openapi), "--base-url", "http://127.0.0.1:18924", "--output-dir", str(api_out)],
        capture_output=True,
        text=True,
    )
    assert r_api.returncode == 0, r_api.stderr
    assert (api_out / "api_scenes.json").exists()
    assert (api_out / "api_browser_steps.json").exists()

    scenes_json = tmp_path / "scenes_ansi.json"
    scenes_json.write_text(
        json.dumps({
            "scenes": [{
                "id": "ansi-scene",
                "title": "ANSI Terminal Step",
                "summary": "Verify ANSI rendering",
                "command": "echo ok",
                "output": "\x1b[32m[PASS]\x1b[0m \x1b[1mReady\x1b[0m\nLine 2",
            }]
        }),
        encoding="utf-8",
    )
    web_dir = tmp_path / "www"
    web_dir.mkdir()
    (web_dir / "index.html").write_text(
        "<html><body><button id='btn' onclick=\"this.textContent='Clicked!'\">Run Demo</button></body></html>",
        encoding="utf-8",
    )
    steps_json = tmp_path / "steps.json"
    steps_json.write_text(
        json.dumps([{"action": "click", "selector": "#btn", "caption": "Click Demo Button", "waitMs": 300, "screenshotName": "clicked.png"}]),
        encoding="utf-8",
    )

    hybrid_video = tmp_path / "out" / "hybrid.webm"
    shots = tmp_path / "shots"
    r_both = subprocess.run(
        [
            "node",
            str(SCRIPTS_DIR / "record_demo.mjs"),
            "--mode", "both",
            "--scenes", str(scenes_json),
            "--start-cmd", f'"{sys.executable}" -m http.server 18924 --directory "{web_dir}"',
            "--url", "http://127.0.0.1:18924",
            "--steps", str(steps_json),
            "--captions",
            "--scroll-pause-ms", "100",
            "--out-video", str(hybrid_video),
            "--screenshots-dir", str(shots),
        ],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
    )
    assert r_both.returncode == 0, r_both.stderr
    assert hybrid_video.exists() and hybrid_video.stat().st_size > 1000
    assert (tmp_path / "out" / "hybrid.chapters.vtt").exists()
    assert (tmp_path / "out" / "hybrid.chapters.txt").exists()
    assert (shots / "ansi-scene.png").exists()
    assert (shots / "clicked.png").exists()


def test_prepare_slides_pptx_md_and_mobile_screen_preset(tmp_path):
    import zipfile

    # Build minimal valid .pptx fixture
    pptx_path = tmp_path / "deck.pptx"
    slide1_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
        'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
        '<p:cSld><p:spTree><p:sp><p:txBody>'
        '<a:p><a:r><a:t>AI Middleware Product Deck</a:t></a:r></a:p>'
        '<a:p><a:r><a:t>Local-first LLM routing</a:t></a:r></a:p>'
        '</p:txBody></p:sp></p:spTree></p:cSld></p:sld>'
    )
    with zipfile.ZipFile(pptx_path, "w") as zf:
        zf.writestr("ppt/slides/slide1.xml", slide1_xml)

    md_path = tmp_path / "extra.md"
    md_path.write_text("# Architecture\n- FastAPI + DataC\n---\n# Savings\n- 90% Lower Cloud Cost\n", encoding="utf-8")

    slides_json = tmp_path / "slides.json"
    r_prep = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "prepare_slides.py"), "--input", str(pptx_path), str(md_path), "--output", str(slides_json), "--duration-ms", "600"],
        capture_output=True,
        text=True,
    )
    assert r_prep.returncode == 0, r_prep.stderr
    manifest = json.loads(slides_json.read_text(encoding="utf-8"))
    assert manifest["slideCount"] == 3
    assert manifest["slides"][0]["title"] == "AI Middleware Product Deck"

    scenes_json = tmp_path / "scenes.json"
    scenes_json.write_text(json.dumps({"scenes": [{"id": "s1", "title": "CLI", "command": "echo hi", "output": "hi"}]}), encoding="utf-8")

    mobile_video = tmp_path / "out" / "mobile.webm"
    shots = tmp_path / "shots_mobile"
    r_rec = subprocess.run(
        [
            "node",
            str(SCRIPTS_DIR / "record_demo.mjs"),
            "--mode", "terminal",
            "--screen", "mobile-portrait",
            "--slides", str(slides_json),
            "--slide-placement", "intro",
            "--scenes", str(scenes_json),
            "--captions",
            "--scroll-pause-ms", "100",
            "--out-video", str(mobile_video),
            "--screenshots-dir", str(shots),
        ],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
    )
    assert r_rec.returncode == 0, r_rec.stderr
    assert mobile_video.exists() and mobile_video.stat().st_size > 1000
    assert (shots / "slide-1.png").exists()
    assert (shots / "s1.png").exists()


def test_analyze_dom_form_filling_and_dom_error_report(tmp_path):
    web_dir = tmp_path / "form_app"
    web_dir.mkdir()
    (web_dir / "index.html").write_text(
        """
        <html><body>
          <form>
            <input id="email" name="email" type="email" placeholder="Email" />
            <select id="plan" name="plan"><option value="pro">Pro</option><option value="team">Team</option></select>
            <input id="agree" name="agree" type="checkbox" />
            <button id="submitBtn" type="button" onclick="document.body.dataset.submitted='1'; console.error('Intentional test DOM error');">Submit</button>
          </form>
        </body></html>
        """,
        encoding="utf-8",
    )

    dom_json = tmp_path / "dom_analysis.json"
    r_dom = subprocess.run(
        [
            "node",
            str(SCRIPTS_DIR / "analyze_dom.mjs"),
            "--start-cmd", f'"{sys.executable}" -m http.server 18925 --directory "{web_dir}"',
            "--url", "http://127.0.0.1:18925",
            "--output", str(dom_json),
        ],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
    )
    assert r_dom.returncode == 0, r_dom.stderr
    analysis = json.loads(dom_json.read_text(encoding="utf-8"))
    assert len(analysis["interactive"]["inputs"]) == 3
    assert len(analysis["suggestedSteps"]) >= 3

    steps_json = tmp_path / "form_steps.json"
    steps_json.write_text(
        json.dumps([
            {"action": "fill", "selector": "#email", "value": "alice@aimiddleware.io", "waitMs": 200},
            {"action": "select", "selector": "#plan", "value": "team", "waitMs": 200},
            {"action": "check", "selector": "#agree", "waitMs": 200},
            {"action": "click", "selector": "#submitBtn", "waitMs": 300},
            {"action": "click", "selector": "#non-existent-btn", "timeoutMs": 400, "waitMs": 100},
        ]),
        encoding="utf-8",
    )
    out_video = tmp_path / "out" / "form_demo.webm"
    dom_report = tmp_path / "out" / "dom_report.json"
    r_rec = subprocess.run(
        [
            "node",
            str(SCRIPTS_DIR / "record_demo.mjs"),
            "--mode", "browser",
            "--start-cmd", f'"{sys.executable}" -m http.server 18926 --directory "{web_dir}"',
            "--url", "http://127.0.0.1:18926",
            "--steps", str(steps_json),
            "--dom-report", str(dom_report),
            "--out-video", str(out_video),
        ],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
    )
    assert r_rec.returncode == 0, r_rec.stderr
    assert out_video.exists() and out_video.stat().st_size > 1000
    rep = json.loads(dom_report.read_text(encoding="utf-8"))
    assert rep["totalErrors"] >= 2
    assert any("Intentional test DOM error" in e["text"] for e in rep["consoleErrors"])
    assert len(rep["stepErrors"]) == 1
    assert (tmp_path / "out" / "dom_report.md").exists()


def test_watermark_text_and_browser_permissions_and_dialogs(tmp_path):
    assert not (REPO_ROOT / "assets" / "test-and-demo-icon.png").exists()

    web_dir = tmp_path / "perm_app"
    web_dir.mkdir()
    (web_dir / "index.html").write_text(
        """
        <html><body>
          <button id="permBtn" type="button" onclick="
            if (confirm('Allow demo action?')) {
              navigator.permissions.query({name:'notifications'}).then(r => {
                document.getElementById('status').textContent = 'perm:' + r.state;
              });
            }
          ">Check Permission</button>
          <div id="status">pending</div>
        </body></html>
        """,
        encoding="utf-8",
    )

    steps_json = tmp_path / "perm_steps.json"
    steps_json.write_text(
        json.dumps([
            {"action": "click", "selector": "#permBtn", "waitMs": 400},
            {"action": "waitForText", "value": "aimiddleware.io/tools", "timeoutMs": 3000, "waitMs": 100},
            {"action": "waitForText", "value": "perm:granted", "timeoutMs": 3000, "waitMs": 200, "screenshotName": "perm_ok.png"},
        ]),
        encoding="utf-8",
    )
    out_video = tmp_path / "out" / "perm_demo.webm"
    dom_report = tmp_path / "out" / "perm_dom.json"
    shots = tmp_path / "shots_perm"
    r_rec = subprocess.run(
        [
            "node",
            str(SCRIPTS_DIR / "record_demo.mjs"),
            "--mode", "browser",
            "--start-cmd", f'"{sys.executable}" -m http.server 18927 --directory "{web_dir}"',
            "--url", "http://127.0.0.1:18927",
            "--steps", str(steps_json),
            "--dom-report", str(dom_report),
            "--screenshots-dir", str(shots),
            "--out-video", str(out_video),
        ],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
    )
    assert r_rec.returncode == 0, r_rec.stderr
    assert out_video.exists() and out_video.stat().st_size > 1000
    assert (shots / "perm_ok.png").exists()
    rep = json.loads(dom_report.read_text(encoding="utf-8"))
    assert rep["totalErrors"] == 0
