# ADR-002: Universal Application Coverage, Spec Replay, Captions, and CI Automation

## Status
Accepted

## Date
2026-12-02

## Context
`demo-video-creator` v1.1 covers Node/Python CLI apps and standard web dev servers, but developers also build Go/Rust/JVM CLIs, Python FastAPI/Flask/Django/Streamlit/Gradio apps, REST/OpenAPI backends, Electron/Tauri desktop apps, and monorepos with multiple sub-applications.

## Decision
1. **Universal Ecosystem & Monorepo Detection (`scripts/scan_repo.py`)**:
   - Detect Go (`go.mod`, `cmd/`), Rust (`Cargo.toml`, `[[bin]]`), Java/JVM (`pom.xml`, `build.gradle*`), Python frameworks (`fastapi`, `flask`, `django`/`manage.py`, `streamlit`, `gradio`, `typer`/`click`), OpenAPI/Swagger specs (`openapi.json`, `openapi.yaml`), Electron/Tauri desktop apps (`electron`, `src-tauri/Cargo.toml`), `Makefile`/`docker-compose.yml`, and monorepo sub-apps (`packages/*`, `apps/*`).
   - Emit an editable `browser_steps.json` draft alongside `proposed_scenes` in `scan_report.json`.
2. **Streaming CLI Fidelity (`scripts/capture_cli_logs.py`)**:
   - Collapse `\r` carriage-return progress frames (`tqdm`, download bars) to clean final/milestone lines.
   - Support per-scene `env` overrides and `allow_nonzero` / `expected_exit_code`.
3. **Universal Recorder (`scripts/record_demo.mjs`)**:
   - Add `--spec <file.spec.ts>` to execute an existing Playwright spec with `video: 'on'` and collect its `.webm` + screenshots.
   - Add `--electron-entry <main.js>` via Playwright `_electron.launch(...)` with `recordVideo` (plus renderer URL fallback).
   - Add `--captions` floating chapter/step overlay in browser & terminal modes, plus automatic `chapters.vtt` and `chapters.txt` timestamp export.
   - Add REST/OpenAPI smoke-demo generator (`scripts/api_smoke_scenes.py`) for backend-only repos.
4. **CI Automation (`templates/update-demo.yml`)**:
   - Provide a reusable GitHub Actions workflow template to auto-refresh demo `.webm` & chapter artifacts on push.
