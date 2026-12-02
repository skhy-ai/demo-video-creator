#!/usr/bin/env python3
"""
Universal Repository Scanner for demo-video-creator (v1.2).
Scans a local directory or GitHub URL (--depth 1) across ecosystems:
- Python (pyproject.toml, FastAPI, Flask, Django, Streamlit, Gradio, Typer/Click)
- Node/Web (Vite, Next.js, Astro, CRA, Electron, Playwright specs)
- Go (go.mod, cmd/*), Rust (Cargo.toml, Tauri), JVM (pom.xml, build.gradle)
- OpenAPI/Swagger specs, Makefile/Justfile, Docker Compose, and Monorepo sub-apps
Outputs scan_report.json (plus an editable browser_steps_draft list).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


IGNORE_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".next", ".output", "target"}


def resolve_target(target: str) -> Tuple[Path, bool]:
    """Returns (local_path, is_temp_clone)."""
    if target.startswith(("http://", "https://", "git@")):
        tmp_dir = Path(tempfile.mkdtemp(prefix="demo_scan_"))
        res = subprocess.run(
            ["git", "clone", "--depth", "1", target, str(tmp_dir)],
            capture_output=True,
            text=True,
        )
        if res.returncode != 0:
            shutil.rmtree(tmp_dir, ignore_errors=True)
            raise RuntimeError(f"git clone failed for {target}: {res.stderr.strip()}")
        return tmp_dir, True
    p = Path(target).expanduser().resolve()
    if not p.exists():
        raise FileNotFoundError(f"Target path does not exist: {p}")
    return p, False


def _parse_pyproject_scripts(text: str) -> List[str]:
    try:
        import tomllib
        data = tomllib.loads(text)
        return list(((data.get("project") or {}).get("scripts") or {}).keys())
    except Exception:
        m = re.search(r"\[project\.scripts\](.*?)(?:\n\[|\Z)", text, re.DOTALL)
        if not m:
            return []
        return re.findall(r"^\s*([A-Za-z0-9_.-]+)\s*=", m.group(1), re.MULTILINE)


def _detect_web_port(scripts: Dict[str, str], root: Path) -> int:
    joined = " ".join(scripts.values()).lower()
    port_match = re.search(r"--port(?:=|\s+)(\d{2,5})", joined)
    if port_match:
        return int(port_match.group(1))
    if "vite" in joined:
        return 5173
    if "astro" in joined:
        return 4321
    if "next" in joined or "react-scripts" in joined:
        return 3000
    vite_cfg = root / "vite.config.ts"
    if vite_cfg.exists():
        m = re.search(r"port\s*:\s*(\d{2,5})", vite_cfg.read_text(encoding="utf-8", errors="ignore"))
        if m:
            return int(m.group(1))
    return 5173


def _extract_playwright_steps(spec_path: Path, rel_path: str) -> List[Dict[str, str]]:
    text = spec_path.read_text(encoding="utf-8", errors="ignore")
    steps: List[Dict[str, str]] = []
    for m in re.finditer(r"page\.(goto|click|fill)\((['\"`])(.*?)\2", text):
        steps.append({"spec": rel_path, "action": m.group(1), "target": m.group(3).strip()})
        if len(steps) >= 12:
            break
    return steps


def _extract_routes_and_forms(root: Path) -> Dict[str, Any]:
    """Extracts React/Next/Vue route paths and form field hints from source files."""
    routes: set[str] = set()
    form_hints: List[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in IGNORE_DIRS]
        for fname in filenames:
            if not fname.endswith((".tsx", ".ts", ".jsx", ".js", ".vue", ".html")):
                continue
            fpath = Path(dirpath) / fname
            text = fpath.read_text(encoding="utf-8", errors="ignore")
            for m in re.finditer(r"<Route[^>]+path\s*=\s*['\"]([^'\"]+)['\"]", text):
                routes.add(m.group(1))
            for m in re.finditer(r"placeholder\s*=\s*['\"]([^'\"]{2,40})['\"]", text):
                if m.group(1) not in form_hints:
                    form_hints.append(m.group(1))
            if len(routes) >= 25 and len(form_hints) >= 20:
                break
    return {"discovered_routes": sorted(routes), "form_field_hints": form_hints[:20]}


def _draft_browser_steps(
    extracted: List[Dict[str, str]],
    base_url: Optional[str],
    frameworks: List[str],
    openapi_specs: List[str],
) -> List[Dict[str, Any]]:
    steps: List[Dict[str, Any]] = []
    for item in extracted[:8]:
        act = item.get("action")
        tgt = item.get("target", "")
        if act == "goto":
            url = tgt if tgt.startswith("http") else (f"{base_url.rstrip('/')}{tgt}" if base_url else tgt)
            steps.append({"action": "goto", "url": url, "caption": f"Navigate to {tgt}", "waitMs": 1400})
        elif act == "click":
            steps.append({"action": "click", "selector": tgt, "caption": f"Click {tgt}", "waitMs": 1200})
        elif act == "fill":
            steps.append({"action": "fill", "selector": tgt, "value": "demo", "caption": f"Fill {tgt}", "waitMs": 1000})
    if not steps and base_url:
        if "fastapi" in frameworks or openapi_specs:
            steps.append({"action": "goto", "url": f"{base_url.rstrip('/')}/docs", "caption": "Interactive OpenAPI / Swagger UI", "waitMs": 1800, "screenshotName": "swagger-docs.png"})
        else:
            steps.append({"action": "scroll", "y": 480, "caption": "Explore main interface", "waitMs": 1500, "screenshotName": "overview.png"})
    return steps


def list_tree(root: Path, max_depth: int = 2) -> List[str]:
    entries: List[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in IGNORE_DIRS)
        rel = Path(dirpath).relative_to(root)
        depth = 0 if str(rel) == "." else len(rel.parts)
        if depth > max_depth:
            dirnames[:] = []
            continue
        prefix = "" if str(rel) == "." else f"{rel.as_posix()}/"
        for d in dirnames:
            entries.append(f"{prefix}{d}/")
        for f in sorted(filenames):
            entries.append(f"{prefix}{f}")
        if len(entries) >= 250:
            break
    return entries


def scan_repo(root: Path, target_label: str) -> Dict[str, Any]:
    docs: List[str] = []
    playwright_configs: List[str] = []
    playwright_specs: List[str] = []
    extracted_steps: List[Dict[str, str]] = []
    cli_entrypoints: List[Dict[str, Any]] = []
    web_scripts: Dict[str, str] = {}
    ecosystems: set[str] = set()
    frameworks: set[str] = set()
    openapi_specs: List[str] = []
    electron_entries: List[str] = []
    build_files: List[str] = []
    sub_apps: List[str] = []
    detected_port: Optional[int] = None

    for monorepo_dir in ("packages", "apps", "services"):
        mdir = root / monorepo_dir
        if mdir.is_dir():
            for child in sorted(mdir.iterdir()):
                if child.is_dir() and not child.name.startswith("."):
                    sub_apps.append(f"{monorepo_dir}/{child.name}")

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in IGNORE_DIRS]
        for fname in filenames:
            fpath = Path(dirpath) / fname
            rel = fpath.relative_to(root).as_posix()
            lower = fname.lower()

            if lower.startswith("readme") or (rel.startswith("docs/") and lower.endswith(".md")):
                docs.append(rel)
            if lower.startswith("playwright.config"):
                playwright_configs.append(rel)
            if lower.endswith((".spec.ts", ".spec.js", ".spec.mjs")):
                playwright_specs.append(rel)
                extracted_steps.extend(_extract_playwright_steps(fpath, rel))
            if lower in ("openapi.json", "openapi.yaml", "openapi.yml", "swagger.json"):
                openapi_specs.append(rel)
                frameworks.add("openapi")
            if lower in ("makefile", "justfile", "docker-compose.yml", "docker-compose.yaml", "compose.yaml"):
                build_files.append(rel)

            if fname == "go.mod":
                ecosystems.add("go")
                if (fpath.parent / "cmd").is_dir():
                    for cmd_dir in sorted((fpath.parent / "cmd").iterdir()):
                        if cmd_dir.is_dir():
                            cli_entrypoints.append({"source": rel, "type": "go_cmd", "commands": [f"go run ./cmd/{cmd_dir.name}"]})
            elif fname == "Cargo.toml":
                ecosystems.add("rust")
                txt = fpath.read_text(encoding="utf-8", errors="ignore")
                if "tauri" in txt.lower():
                    frameworks.add("tauri")
                elif "[[bin]]" in txt or (fpath.parent / "src" / "main.rs").exists():
                    cli_entrypoints.append({"source": rel, "type": "rust_bin", "commands": ["cargo run -- --help"]})
            elif lower in ("pom.xml", "build.gradle", "build.gradle.kts"):
                ecosystems.add("jvm")
            elif fname == "manage.py":
                ecosystems.add("python")
                frameworks.add("django")
                detected_port = detected_port or 8000
                web_scripts[f"{rel}:runserver"] = "python manage.py runserver"

            if fname == "package.json":
                ecosystems.add("node")
                try:
                    pkg = json.loads(fpath.read_text(encoding="utf-8", errors="ignore"))
                    deps = {**(pkg.get("dependencies") or {}), **(pkg.get("devDependencies") or {})}
                    if "electron" in deps and pkg.get("main"):
                        frameworks.add("electron")
                        electron_entries.append(str((fpath.parent / pkg["main"]).relative_to(root).as_posix()))
                    scripts = pkg.get("scripts") or {}
                    relevant = {k: str(scripts[k]) for k in ("dev", "start", "preview", "build") if k in scripts}
                    for k, v in relevant.items():
                        web_scripts[f"{rel}:{k}"] = v
                    if relevant and detected_port is None:
                        detected_port = _detect_web_port(relevant, fpath.parent)
                    if isinstance(pkg.get("bin"), (str, dict)):
                        cli_entrypoints.append({"source": rel, "type": "node_bin", "commands": pkg["bin"]})
                except Exception:
                    pass

            if fname in ("pyproject.toml", "requirements.txt"):
                ecosystems.add("python")
                text = fpath.read_text(encoding="utf-8", errors="ignore")
                low_text = text.lower()
                for fw, port in (("fastapi", 8000), ("streamlit", 8501), ("gradio", 7860), ("flask", 5000)):
                    if fw in low_text:
                        frameworks.add(fw)
                        detected_port = detected_port or port
                if "typer" in low_text or "click" in low_text:
                    frameworks.add("python_cli")
                if fname == "pyproject.toml":
                    cmds = _parse_pyproject_scripts(text)
                    if cmds:
                        cli_entrypoints.append({"source": rel, "type": "python_console_scripts", "commands": cmds})

    has_cli = bool(cli_entrypoints) or (root / "cli.py").exists() or "python_cli" in frameworks
    has_web = bool(web_scripts) or bool(playwright_specs) or bool(openapi_specs) or bool(
        frameworks & {"fastapi", "flask", "django", "streamlit", "gradio", "electron", "tauri"}
    )
    if has_cli and has_web:
        app_type = "hybrid"
    elif has_cli:
        app_type = "cli"
    elif "electron" in frameworks or "tauri" in frameworks:
        app_type = "desktop"
    elif has_web:
        app_type = "web"
    elif openapi_specs:
        app_type = "api"
    else:
        app_type = "unknown"

    proposed_scenes: List[Dict[str, Any]] = []
    if has_cli:
        first_cmd = None
        for entry in cli_entrypoints:
            cmds = entry.get("commands")
            if isinstance(cmds, list) and cmds:
                c = cmds[0]
                first_cmd = c if "--help" in c else f"{c} --help"
                break
        proposed_scenes.append({
            "id": "cli-help",
            "category": "cli",
            "title": "CLI Help & Commands",
            "command": first_cmd or ("python -m cli --help" if (root / "cli.py").exists() else "--help"),
            "summary": "Overview of available CLI subcommands.",
        })

    base_url = f"http://localhost:{detected_port or 5173}" if has_web else None
    if has_web:
        proposed_scenes.append({
            "id": "web-home",
            "category": "web",
            "title": "Web / API Walkthrough",
            "url": f"{base_url}/docs" if ("fastapi" in frameworks or openapi_specs) and not web_scripts else base_url,
            "summary": "Main application or interactive OpenAPI documentation view.",
        })

    browser_steps_draft = _draft_browser_steps(
        extracted_steps,
        base_url=base_url,
        frameworks=sorted(frameworks),
        openapi_specs=openapi_specs,
    )

    code_hints = _extract_routes_and_forms(root)

    return {
        "target": target_label,
        "local_root": str(root),
        "app_type": app_type,
        "ecosystems": sorted(ecosystems),
        "frameworks": sorted(frameworks),
        "detected_web_port": detected_port,
        "discovered_routes": code_hints["discovered_routes"],
        "form_field_hints": code_hints["form_field_hints"],
        "sub_apps": sub_apps,
        "directory_tree": list_tree(root, max_depth=2),
        "docs": sorted(docs),
        "build_files": sorted(build_files),
        "cli_entrypoints": cli_entrypoints,
        "web_scripts": web_scripts,
        "openapi_specs": sorted(openapi_specs),
        "electron_entries": sorted(electron_entries),
        "playwright_configs": sorted(playwright_configs),
        "playwright_specs": sorted(playwright_specs),
        "extracted_playwright_steps": extracted_steps[:30],
        "browser_steps_draft": browser_steps_draft,
        "proposed_scenes": proposed_scenes,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Scan a local repo or GitHub URL for demo video generation.")
    parser.add_argument("--target", required=True, help="Local directory path or GitHub repository URL")
    parser.add_argument("--output", required=True, help="Path to write scan_report.json")
    parser.add_argument("--keep-clone", action="store_true", help="Keep cloned GitHub temp directory instead of cleaning up")
    args = parser.parse_args()

    local_root, is_temp = resolve_target(args.target)
    try:
        report = scan_repo(local_root, args.target)
        if is_temp and not args.keep_clone:
            report["temp_clone_cleaned"] = True
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"Scan complete ({report['app_type']}, ecosystems={','.join(report['ecosystems']) or 'none'}). Report written to: {out_path}")
    finally:
        if is_temp and not args.keep_clone:
            shutil.rmtree(local_root, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
