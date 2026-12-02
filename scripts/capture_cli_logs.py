#!/usr/bin/env python3
"""
CLI Log Capturer for demo-video-creator (v1.2).
Executes each confirmed CLI scene command (supporting interactive stdin, per-scene env,
expected_exit_code, \r progress-bar collapsing, and automatic secret redaction),
and writes the enriched scenes JSON to --output.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List


SECRET_PATTERNS = [
    (re.compile(r"(Bearer\s+)[A-Za-z0-9._\-]{8,}", re.IGNORECASE), r"\1***REDACTED***"),
    (re.compile(r"\b(sk-[A-Za-z0-9_\-]{10,}|hf_[A-Za-z0-9]{10,}|ghp_[A-Za-z0-9]{10,}|AKIA[0-9A-Z]{16})\b"), "***REDACTED***"),
    (re.compile(r"([a-zA-Z][a-zA-Z0-9+.\-]*://[^:\s/@]+:)([^@\s/]+)(@)"), r"\1***REDACTED***\3"),
    (
        re.compile(
            r"(\b[A-Z0-9_]*(?:API_KEY|SECRET|TOKEN|PASSWORD|ACCESS_KEY)\b\s*[:=]\s*['\"]?)([^\s'\",;}{]{6,})",
            re.IGNORECASE,
        ),
        r"\1***REDACTED***",
    ),
]


def redact_secrets(text: str) -> str:
    """Masks common credential/token patterns in captured CLI output."""
    masked = text
    for pattern, repl in SECRET_PATTERNS:
        masked = pattern.sub(repl, masked)
    return masked


def collapse_carriage_returns(text: str) -> str:
    """Collapses terminal \\r progress-bar frames into clean final lines."""
    normalized = text.replace("\r\n", "\n")
    collapsed_lines: List[str] = []
    for line in normalized.split("\n"):
        if "\r" in line:
            parts = [p for p in line.split("\r") if p != ""]
            collapsed_lines.append(parts[-1] if parts else "")
        else:
            collapsed_lines.append(line)
    return "\n".join(collapsed_lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Capture real CLI command outputs for demo scenes.")
    parser.add_argument("--scenes", required=True, help="Input scenes JSON file")
    parser.add_argument("--cwd", required=True, help="Working directory to execute CLI commands in")
    parser.add_argument("--output", required=True, help="Output JSON file with captured logs")
    parser.add_argument("--timeout", type=int, default=60, help="Per-command timeout in seconds")
    parser.add_argument("--max-output-chars", type=int, default=12000, help="Max characters stored per scene output")
    parser.add_argument("--no-redact", action="store_true", help="Disable automatic secret redaction")
    args = parser.parse_args()

    raw = json.loads(Path(args.scenes).read_text(encoding="utf-8"))
    scenes: List[Dict[str, Any]] = raw.get("scenes", raw) if isinstance(raw, dict) else raw
    captured: List[Dict[str, Any]] = []

    for scene in scenes:
        cmd = scene.get("command", "").strip()
        if not cmd:
            captured.append(scene)
            continue

        stdin_data = scene.get("stdin")
        stdin_text = (
            "\n".join(str(x) for x in stdin_data) + "\n"
            if isinstance(stdin_data, list)
            else (str(stdin_data) if stdin_data else None)
        )
        env = os.environ.copy()
        if isinstance(scene.get("env"), dict):
            env.update({str(k): str(v) for k, v in scene["env"].items()})

        t0 = time.monotonic()
        res = subprocess.run(
            cmd,
            shell=True,
            cwd=args.cwd,
            env=env,
            input=stdin_text.encode("utf-8") if stdin_text is not None else None,
            capture_output=True,
            timeout=args.timeout,
        )
        duration_ms = int((time.monotonic() - t0) * 1000)
        stdout_str = (res.stdout or b"").decode("utf-8", errors="replace").strip()
        stderr_str = (res.stderr or b"").decode("utf-8", errors="replace").strip()
        combined = f"{stdout_str}\n{stderr_str}".strip() if stderr_str else stdout_str

        combined = collapse_carriage_returns(combined)
        if not args.no_redact:
            combined = redact_secrets(combined)

        if len(combined) > args.max_output_chars:
            omitted = len(combined) - args.max_output_chars
            combined = f"{combined[:args.max_output_chars]}\n[... truncated {omitted} chars ...]"

        expected_rc = scene.get("expected_exit_code")
        allow_nonzero = bool(scene.get("allow_nonzero", False))
        passed = (
            (res.returncode == expected_rc)
            if expected_rc is not None
            else (True if allow_nonzero else res.returncode == 0)
        )

        item = dict(scene)
        item["durationMs"] = duration_ms
        item["exitCode"] = res.returncode
        item["passed"] = passed
        item["output"] = combined
        captured.append(item)

    out_payload = {"capturedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "scenes": captured}
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out_payload, indent=2), encoding="utf-8")
    print(f"Captured {len(captured)} CLI scene(s). Written to: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
