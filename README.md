<div align="center">

# 🎬 Demo Video Creator

**An interactive, cross-IDE Agent Skill for turning any CLI or Web repository into a reproducible `.webm` demo video.**

[![License: AGPL v3](https://img.shields.io/badge/License-AGPLv3-blue.svg)](./LICENSE)
[![Works With: Antigravity | Claude Code | Windsurf | Cursor](https://img.shields.io/badge/IDEs-Antigravity%20%7C%20Claude%20Code%20%7C%20Windsurf%20%7C%20Cursor-emerald.svg)](#cross-ide-installation)
[![Powered by Playwright](https://img.shields.io/badge/Recorder-Playwright-45ba4b.svg)](https://playwright.dev/)

*Created with the help of **[aimiddleware.io](https://aimiddleware.io)** and **Gemini 4 Hydrogen**.*

</div>

---

## ✨ Features

- **🔍 Universal Repository Scanner (`scripts/scan_repo.py`)**
  Detects **Python** (`FastAPI`, `Flask`, `Django`, `Streamlit`, `Gradio`, `Typer`/`Click`), **Node/Web** (`Vite`, `Next.js`, `Astro`, `Playwright`), **Go** (`go.mod`, `cmd/*`), **Rust** (`Cargo.toml`, `Tauri`), **JVM** (`pom.xml`, `build.gradle`), **OpenAPI** specs, **Electron** apps, and **monorepo sub-apps**, auto-drafting `browser_steps_draft`.
- **🔒 Secret Redaction, Interactive Stdin & Progress Bars (`scripts/capture_cli_logs.py`)**
  Feeds per-scene `"stdin"` prompts & `"env"` vars, collapses `\r` progress-bar frames cleanly, and automatically masks Bearer tokens, API keys (`sk-`, `hf_`, `AKIA`), and database passwords with `***REDACTED***`.
- **🔌 REST / OpenAPI Smoke Demo Generator (`scripts/api_smoke_scenes.py`)**
  Turns any `openapi.json` into `curl` terminal scenes + Swagger `/docs` browser steps for backend-only repos.
- **📊 Slide Deck Upload & Rendering (`scripts/prepare_slides.py` & `assets/slide_player.html`)**
  Upload `.pptx`, `.pdf`, `.md`, or slide images (no LibreOffice needed) and interleave them as `--slide-placement intro|outro|only` in your demo video.
- **📱 Multi-Screen & Aspect Ratio Presets (`--screen` / `--viewport`)**
  Generate videos tailored for any screen: `desktop-hd` (`1920×1080`), `desktop-compact` (`1280×800`), `square` (`1080×1080`), `mobile-portrait` (`720×1280`), or custom `WIDTHxHEIGHT`.
- **🎥 6 Recording Modes + Captions & Chapters (`scripts/record_demo.mjs`)**
  Supports `--mode terminal`, `--mode browser`, `--mode both`, `--mode slides`, `--mode spec`, and `--mode electron`, plus floating `--captions`, `.chapters.vtt` / `.chapters.txt`, and `--export-mp4` / `--export-gif`.
- **🧪 Live DOM Analysis, Permissions & Error Reporting (`scripts/analyze_dom.mjs` & `--dom-report`)**
  Inspects live inputs, selects, buttons, and routes before recording, grants browser permissions automatically (`--permissions`, fake media streams, auto-accepted dialogs), flags ambiguous flows for user confirmation, supports `fill`/`select`/`check`/`press`/`waitForText` form interactions, and logs any `console.error`, `pageerror`, HTTP `>=400`, selector, or overflow issues into `.dom_report.json` + `.dom_report.md`.
- **🏷️ Bottom-Right `aimiddleware.io/tools` Watermark & Parallel Skill Agents**
  Overlays `aimiddleware.io/tools` in the bottom-right corner of every generated video (`--watermark-text` to customize, `--no-watermark` to disable) and orchestrates parallel sub-agents across the bundled skills in `./skills/`.
- **⚙️ GitHub Actions Automation (`templates/update-demo.yml`)**
  Drop-in CI workflow to auto-refresh demo videos and `.vtt` chapters on push.
- **🧩 Cross-IDE Ready**
  Follows the open Agent Skills standard (`SKILL.md`) so it runs seamlessly in **Antigravity**, **Claude Code**, **Windsurf**, **Cursor**, and any other skill-capable IDE.

---

## 🚀 Cross-IDE Installation

### Windows (PowerShell)
```powershell
git clone <repo-url> demo-video-creator
cd demo-video-creator
npm install
.\install.ps1
```

### macOS / Linux (Bash)
```bash
git clone <repo-url> demo-video-creator
cd demo-video-creator
npm install
./install.sh
```

`install.ps1` / `install.sh` installs or symlinks `demo-video-creator` into:
- `~/.agents/skills/demo-video-creator` (**Antigravity**)
- `~/.claude/skills/demo-video-creator` (**Claude Code**)
- `~/.codeium/windsurf/skills/demo-video-creator` (**Windsurf**)
- `~/.cursor/skills/demo-video-creator` (**Cursor**)

---

## 🛠️ Usage

```bash
# 1. Scan a local directory or GitHub repository URL
python scripts/scan_repo.py --target https://github.com/your-org/your-app --output ./out/scan_report.json

# 2. Capture authentic CLI logs for confirmed scenes
python scripts/capture_cli_logs.py --scenes ./out/scenes.json --cwd /path/to/app --output ./out/scenes_recorded.json

# 3. Record scrolling terminal demo video (3s pause before each scroll)
node scripts/record_demo.mjs --mode terminal --scenes ./out/scenes_recorded.json --scroll-pause-ms 3000 --out-video ./out/demo.webm --screenshots-dir ./out/screenshots

# 4. Record live web browser demo video
node scripts/record_demo.mjs --mode browser --url http://localhost:5173 --steps ./out/browser_steps.json --scroll-pause-ms 3000 --out-video ./out/web-demo.webm
```

---

## 🎥 Demos of [aimiddleware.io](https://aimiddleware.io)

Included in [`demos/aimiddleware-io/`](./demos/aimiddleware-io/) is a complete 15-scene terminal recording generated with this workflow:
- **Full 15-Scene Terminal Demo Video**: [`demos/aimiddleware-io/aimiddleware-cli-demo.webm`](./demos/aimiddleware-io/aimiddleware-cli-demo.webm)
- [![Watch the demo](./demos/aimiddleware-io/cli-cloud-templates.png)](https://github.com/skhy-ai/demo-video-creator/blob/master/demos/aimiddleware-io/aimiddleware-cli.webm)

- **Scene Manifest**: [`demos/aimiddleware-io/scenes.json`](./demos/aimiddleware-io/scenes.json)
- **Highlights**:
  - Hardware-Tier Onboarding & Multi-Option Ontology LLM Setup
  - Large-Model Cloud Sizing, Terraform/CloudFormation/IAM Role & Doubleword Template Generation ([`cli-cloud-templates.png`](./demos/aimiddleware-io/cli-cloud-templates.png))
  - Odoo CRM MCP → Retail/E-Commerce TrustGraph Ontology ([`cli-odoo-ontology.png`](./demos/aimiddleware-io/cli-odoo-ontology.png))
  - Scanned PDF & `.eml` Invoice Receipt Identification ([`cli-odoo-receipts.png`](./demos/aimiddleware-io/cli-odoo-receipts.png))

| Cloud Sizing & IAM Templates | Odoo CRM Ontology | Receipt PDF & Email ID |
| :---: | :---: | :---: |
| ![Cloud Templates](./demos/aimiddleware-io/cli-cloud-templates.png) | ![Odoo Ontology](./demos/aimiddleware-io/cli-odoo-ontology.png) | ![Receipt ID](./demos/aimiddleware-io/cli-odoo-receipts.png) |

---

## 📦 Bundled Companion Skills (Zero External Skill Dependencies)

All companion skills triggered during code, document, and DOM error analysis are packaged directly inside [`skills/`](./skills/) so no external skill installation is required:
- [`browser-testing-with-devtools`](./skills/browser-testing-with-devtools/SKILL.md) — Live Chrome DevTools DOM/network inspection
- [`debugging-and-error-recovery`](./skills/debugging-and-error-recovery/SKILL.md) — Root-cause debugging for DOM/runtime errors
- [`frontend-ui-engineering`](./skills/frontend-ui-engineering/SKILL.md) — Accessibility, unlabeled inputs, and responsive layout fixes
- [`performance-optimization`](./skills/performance-optimization/SKILL.md) — Core Web Vitals & route load optimization
- [`test-driven-development`](./skills/test-driven-development/SKILL.md) — Adding Playwright E2E coverage when missing

---

## 📂 Repository Structure

```text
demo-video-creator/
├── SKILL.md                  # Cross-IDE Agent Skill specification & interactive workflow
├── README.md                 # Documentation & aimiddleware.io demos
├── LICENSE                   # GNU AGPL-3.0
├── package.json              # Playwright dependency & npm scripts
├── install.ps1 / install.sh  # Cross-IDE skill installers
├── assets/
│   ├── terminal_player.html  # Responsive ANSI scrolling terminal renderer
│   └── slide_player.html     # Responsive product slide deck renderer
├── scripts/
│   ├── scan_repo.py          # Universal repo scanner (Python/Node/Go/Rust/JVM/OpenAPI)
│   ├── analyze_dom.mjs       # Live DOM analyzer & ambiguity detector
│   ├── prepare_slides.py     # .pptx / .pdf / .md / image slide preparer
│   ├── capture_cli_logs.py   # Real CLI stdout/stdin/redaction capturer
│   ├── api_smoke_scenes.py   # OpenAPI -> curl & Swagger demo generator
│   └── record_demo.mjs       # 6-mode Playwright recorder + DOM error reporter
├── skills/                   # Self-contained bundled companion skills
├── templates/                # Reusable GitHub Actions workflow (update-demo.yml)
├── demos/aimiddleware-io/    # Recorded aimiddleware.io demo videos, scenes & screenshots
├── docs/decisions/           # Architecture Decision Records
└── tasks/                    # Implementation plans & task breakdowns
```

---

## 🙏 Credits & License

- **Credits**: Created with the help of **[aimiddleware.io](https://aimiddleware.io)** and **Gemini 4 Hydrogen**.
- **License**: [GNU Affero General Public License v3.0 (AGPL-3.0)](./LICENSE).
