#!/usr/bin/env python3
"""
REST / OpenAPI Smoke Demo Generator for demo-video-creator (v1.2).
Generates curl terminal scenes and Swagger /docs browser steps from an OpenAPI JSON spec.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List


def generate_from_openapi(spec: Dict[str, Any], base_url: str, max_endpoints: int = 6) -> Dict[str, Any]:
    paths = spec.get("paths") or {}
    cli_scenes: List[Dict[str, Any]] = []
    browser_steps: List[Dict[str, Any]] = [
        {"action": "goto", "url": f"{base_url.rstrip('/')}/docs", "caption": "OpenAPI / Swagger Documentation", "waitMs": 1800, "screenshotName": "api-docs.png"}
    ]

    for route, methods in paths.items():
        if not isinstance(methods, dict):
            continue
        for method, meta in methods.items():
            m_upper = method.upper()
            if m_upper not in ("GET", "POST", "PUT", "DELETE", "PATCH"):
                continue
            summary = (meta or {}).get("summary") or f"{m_upper} {route}"
            url = f"{base_url.rstrip('/')}{route}"
            cmd = f'curl -sS -X {m_upper} "{url}"' if m_upper == "GET" else f'curl -sS -X {m_upper} -H "Content-Type: application/json" -d "{{}}" "{url}"'
            cli_scenes.append({
                "id": f"api-{m_upper.lower()}-{route.strip('/').replace('/', '-') or 'root'}",
                "category": "api",
                "title": summary[:40],
                "command": cmd,
                "summary": summary,
            })
            if len(cli_scenes) >= max_endpoints:
                break
        if len(cli_scenes) >= max_endpoints:
            break

    return {"scenes": cli_scenes, "browser_steps": browser_steps}


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate demo scenes from an OpenAPI JSON spec.")
    parser.add_argument("--openapi", required=True, help="Path to openapi.json")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000", help="Running API base URL")
    parser.add_argument("--output-dir", required=True, help="Directory to write api_scenes.json and api_browser_steps.json")
    parser.add_argument("--max-endpoints", type=int, default=6, help="Maximum endpoints to include")
    args = parser.parse_args()

    spec = json.loads(Path(args.openapi).read_text(encoding="utf-8"))
    generated = generate_from_openapi(spec, base_url=args.base_url, max_endpoints=args.max_endpoints)

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    scenes_path = out_dir / "api_scenes.json"
    steps_path = out_dir / "api_browser_steps.json"
    scenes_path.write_text(json.dumps({"scenes": generated["scenes"]}, indent=2), encoding="utf-8")
    steps_path.write_text(json.dumps(generated["browser_steps"], indent=2), encoding="utf-8")
    print(f"Generated {len(generated['scenes'])} API scene(s) at {scenes_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
