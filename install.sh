#!/usr/bin/env bash
# Installs demo-video-creator (lean runtime files only) into Antigravity, Claude Code, Windsurf, and Cursor skill directories.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGETS=(
  "$HOME/.agents/skills/demo-video-creator"
  "$HOME/.claude/skills/demo-video-creator"
  "$HOME/.codeium/windsurf/skills/demo-video-creator"
  "$HOME/.cursor/skills/demo-video-creator"
)

for target in "${TARGETS[@]}"; do
  rm -rf "$target"
  mkdir -p "$target"
  for item in SKILL.md README.md LICENSE package.json scripts assets templates skills; do
    if [ -e "$REPO_ROOT/$item" ]; then
      cp -r "$REPO_ROOT/$item" "$target/"
    fi
  done
  echo "[OK] Installed self-contained skill (with bundled skills) to $target"
done
