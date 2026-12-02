---
name: demo-video-creator
description: >-
  Interactive demo video creator for CLI and Web applications. Scans a local
  directory or GitHub URL to inspect directory structure, docs, and existing
  Playwright scripts, confirms scenes and custom Playwright steps with the user,
  captures real CLI logs or live browser execution, and records scrolling
  terminal or browser .webm demo videos. Compatible with Antigravity, Claude
  Code, Windsurf, and Cursor.
---

# Demo Video Creator

## Overview

`demo-video-creator` turns any **CLI application**, **Web application**, or **hybrid repository** into a polished, reproducible `.webm` demo video and screenshot set — without manual screen recording.

1. **Scan**: Inspects a local directory or clones a GitHub URL (`--depth 1`) to map directory structure, documentation (`README.md`, `docs/`), CLI entrypoints, web dev commands, and existing Playwright specs (`*.spec.ts`, `*.spec.js`, `playwright.config.*`).
2. **Confirm**: Presents the scan summary and proposed scene list to the user, lets them choose `terminal`, `browser`, or `both`, edit/reorder scenes, set scroll-pause timing (default `3000ms`), and add extra Playwright steps before recording.
3. **Capture & Record**:
   - **CLI Mode**: Executes confirmed CLI commands via `scripts/capture_cli_logs.py` to capture real stdout/exit codes/timings, then records a pure scrolling terminal application video using `assets/terminal_player.html` + `scripts/record_demo.mjs`.
   - **Browser Mode**: Launches/attaches to the web app URL, runs confirmed Playwright actions or existing specs, and records a `.webm` browser walkthrough.

## Dependencies

- `browser-testing-with-devtools` (optional, for live browser verification in IDEs with Chrome DevTools MCP)
- Python 3.10+ (stdlib only for `scan_repo.py` and `capture_cli_logs.py`)
- Node.js 18+ and `playwright` (`npm install playwright`)

## Quick Start

```bash
# 1. Scan a local repo or GitHub URL (Python/Node/Go/Rust/JVM/OpenAPI/Electron/Monorepos)
python scripts/scan_repo.py --target /path/to/repo --output ./demo-out/scan_report.json

# 2. Capture real CLI logs (supports stdin, per-scene env, \r progress collapsing, secret redaction)
python scripts/capture_cli_logs.py --scenes ./demo-out/scenes.json --cwd /path/to/repo --output ./demo-out/scenes_recorded.json

# 2b. Optional: Prepare uploaded product slides (.pptx, .pdf, .md, images)
python scripts/prepare_slides.py --input /path/to/deck.pptx --output ./demo-out/slides.json

# 2c. Optional: Generate curl + Swagger UI scenes from an OpenAPI JSON spec
python scripts/api_smoke_scenes.py --openapi /path/to/openapi.json --base-url http://127.0.0.1:8000 --output-dir ./demo-out

# 3. Record terminal, browser, hybrid (--mode both), slides, spec, or electron for any screen preset
node scripts/record_demo.mjs --mode terminal --screen desktop-hd --slides ./demo-out/slides.json --slide-placement intro --scenes ./demo-out/scenes_recorded.json --captions --scroll-pause-ms 3000 --out-video ./demo-out/demo.webm
node scripts/record_demo.mjs --mode both --screen mobile-portrait --scenes ./demo-out/scenes_recorded.json --start-cmd "npm run dev -- --port 5173" --url http://localhost:5173 --steps ./demo-out/browser_steps.json --captions --out-video ./demo-out/mobile-demo.webm --export-mp4
node scripts/record_demo.mjs --mode spec --spec tests/e2e/smoke.spec.ts --out-video ./demo-out/spec-demo.webm
node scripts/record_demo.mjs --mode electron --electron-entry ./dist/main.js --steps ./demo-out/electron_steps.json --out-video ./demo-out/desktop-demo.webm
```

## Interactive Workflow

### Step 1: Scan Target Repository
Ask the user for a **local directory path** or **GitHub URL**, then run:
```bash
python scripts/scan_repo.py --target "<path-or-github-url>" --output "./demo-out/scan_report.json"
```
Read `./demo-out/scan_report.json` to inspect:
- `app_type`: `"cli"`, `"web"`, `"hybrid"`, or `"unknown"`
- `docs`: discovered `README.md` and `docs/*.md`
- `cli_entrypoints`: Python `[project.scripts]`, Node `bin`, etc.
- `web_scripts`: `package.json` `dev`/`preview` scripts
- `playwright_specs`: existing `*.spec.ts` / `*.spec.js` files

### Step 2: Confirm Scenes & Playwright Steps (Interactive Gate)
Before recording anything, present the scan findings to the user and confirm:
1. **Recording mode**: `terminal` (CLI), `browser` (Web), or `both`.
2. **Scene list & order**: Proposed commands (for CLI) or routes/selectors/actions (for Web).
3. **Scroll pause & pacing**: Default `3000ms` pause before each scroll step on long terminal outputs.
4. **Additional Playwright scripts/steps**: Ask if they want to reuse an existing Playwright spec or add custom `click` / `fill` / `wait` / `scroll` / `screenshot` steps in `browser_steps.json`.

### Step 3: Capture Real Logs (CLI) or Prepare App Server (Web)
- For CLI scenes, run `scripts/capture_cli_logs.py` so the video renders **authentic** command outputs and timings.
- For Web scenes, ensure the dev/preview server is running on `--url`.

### Step 4: Record Video & Screenshots
Run `scripts/record_demo.mjs` in `--mode terminal` or `--mode browser` (or both).

### Step 5: Verify & Deliver Artifacts
Confirm the `.webm` file size is non-zero, check generated PNG screenshots, and provide clickable links to all output files.
