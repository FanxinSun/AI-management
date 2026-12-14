#!/usr/bin/env bash
# Idempotently installs the cross-brand workflow-playbook skill across all AI agent brands on this machine
# (Claude Code, Codex, Antigravity agy, Gemini CLI, and shared ~/.agents/skills) and verifies with diff -u.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
SRC_SKILL="$SCRIPT_DIR/SKILL.md"
SKILL_NAME="workflow-playbook"

if [ ! -f "$SRC_SKILL" ]; then
  echo "error: missing required skill file $SRC_SKILL" >&2
  exit 1
fi

TARGETS=(
  "${CLAUDE_HOME:-$HOME/.claude}/skills/$SKILL_NAME"
  "${CODEX_HOME:-$HOME/.codex}/skills/$SKILL_NAME"
  "${AGY_CONFIG_HOME:-${GEMINI_CONFIG_DIR:-$HOME/.gemini/config}}/skills/$SKILL_NAME"
  "${GEMINI_HOME:-$HOME/.gemini}/skills/$SKILL_NAME"
  "${AGENTS_SKILLS_HOME:-$HOME/.agents/skills}/$SKILL_NAME"
)

for dir in "${TARGETS[@]}"; do
  mkdir -p "$dir"
  install -m 0644 "$SRC_SKILL" "$dir/SKILL.md"
  diff -u "$SRC_SKILL" "$dir/SKILL.md"
  echo "installed & verified: $dir/SKILL.md"
done

echo "verified: $SKILL_NAME installed across ${#TARGETS[@]} agent skill directories"
