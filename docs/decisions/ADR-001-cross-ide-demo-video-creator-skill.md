# ADR-001: Cross-IDE Demo Video Creator Skill Architecture

## Status
Accepted

## Date
2026-12-02

## Context
Creating high-signal product demo videos for CLI applications and web applications typically requires ad-hoc terminal recording or brittle manual screen captures. We needed a reusable, interactive Agent Skill that works across IDEs (Antigravity, Claude Code, Windsurf, Cursor) and supports both local repositories and GitHub URLs.

## Decision
1. **Standard Agent Skills Layout (`SKILL.md` + `scripts/` + `assets/`)**:
   - Use Python 3 stdlib (`scripts/scan_repo.py`, `scripts/capture_cli_logs.py`) and Node + Playwright (`scripts/record_demo.mjs`, `assets/terminal_player.html`) so any IDE agent can execute the workflow without bespoke IDE plugins.
2. **Interactive Scan-First & Scene-Confirmation Gate**:
   - Always scan the repository (structure, docs, CLI entrypoints, web servers, existing Playwright specs) and output `scan_report.json` before recording.
   - Require explicit user confirmation of the mode (`terminal`, `browser`, or `both`), scene order, scroll-pause timing (default `3000ms`), and any additional Playwright steps before recording.
3. **Generalized Terminal & Browser Recording**:
   - For CLI apps, capture real command logs into `scenes.json` and render them in a scrollable terminal player (`assets/terminal_player.html`) with configurable pauses before each scroll.
   - For Web apps, drive a live browser URL or existing/generated Playwright step script with `recordVideo` enabled.
4. **Licensing & Attribution**:
   - Licensed under GNU AGPL-3.0 (`LICENSE`), created with the help of `aimiddleware.io` and Gemini 4 Hydrogen.
