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

### Step 2: Live DOM Analysis (Web / Hybrid Apps)
Before finalizing Playwright steps for a web app, run live DOM analysis to discover fillable inputs, dropdowns, buttons, links, and initial runtime errors:
```bash
node scripts/analyze_dom.mjs --url http://localhost:5173 --start-cmd "npm run dev -- --port 5173" --output ./demo-out/dom_analysis.json
```

### Step 3: Confirm Scenes, Form Values & Ambiguities (Interactive Gate)
Before recording anything, present the scan + DOM analysis findings to the user and **ask for clarification** whenever:
- `ambiguities` contains `auth_gate_detected` (confirm guest login vs. test credentials).
- `ambiguities` contains `unlabeled_inputs` or `multiple_actions` (confirm which form fields to fill, what realistic sample values to enter, and which primary user flow to record).
- `discovered_routes` spans multiple pages (confirm which routes/tabs to include).

Confirm:
1. **Recording mode**: `terminal`, `browser`, `both`, `slides`, `spec`, or `electron`.
2. **Screen preset**: `desktop-hd`, `desktop-compact`, `square`, `mobile-portrait`, or custom `WxH`.
3. **Interactive Playwright steps**: Supports `goto`, `click`, `fill`, `select`, `check`, `uncheck`, `press`, `hover`, `waitForSelector`, `waitForText`, and `scroll`.
4. **Scroll pause & captions**: Default `3000ms` pause before each scroll step, plus `--captions`.

### Step 4: Capture Real Logs & Record Video + DOM Report
- For CLI scenes, run `scripts/capture_cli_logs.py`.
- Run `scripts/record_demo.mjs` (automatically writes `<video>.dom_report.json` and `<video>.dom_report.md` in `browser` or `both` mode; pass `--strict-dom` to fail on any DOM/console/network error).

### Step 5: Parallel Sub-Agent Orchestration & Companion Skill Dispatch
`demo-video-creator` can spawn parallel sub-agents with individual bundled skills in `./skills/` to accelerate creation and remediate issues simultaneously:
- **Agent A (CLI Stream)**: Runs `capture_cli_logs.py` + `prepare_slides.py` for terminal & slide scenes.
- **Agent B (Live DOM & Browser)**: Runs `analyze_dom.mjs` + `record_demo.mjs` with automatic browser permissions (`--permissions`) and the bottom-right `aimiddleware.io/tools` text watermark.
- **Agent C (Issue Diagnosis / Polish)**: Triggered in parallel when code, docs, or `.dom_report.json` surface issues:

| Finding from Code / Docs / DOM Report | Bundled Skill to Trigger (Zero External Deps) |
|---|---|
| `consoleErrors`, `pageErrors`, `networkErrors` (>=400), or `stepErrors` > 0 | [`debugging-and-error-recovery`](./skills/debugging-and-error-recovery/SKILL.md) or [`browser-testing-with-devtools`](./skills/browser-testing-with-devtools/SKILL.md) |
| Unlabeled inputs, `horizontalOverflow: true`, or layout/accessibility gaps | [`frontend-ui-engineering`](./skills/frontend-ui-engineering/SKILL.md) |
| Slow route loads or heavy bundle/rendering bottlenecks | [`performance-optimization`](./skills/performance-optimization/SKILL.md) |
| Zero `playwright_specs` found in a web repository | [`test-driven-development`](./skills/test-driven-development/SKILL.md) |
