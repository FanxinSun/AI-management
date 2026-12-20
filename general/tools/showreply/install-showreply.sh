#!/usr/bin/env bash
# Install showreply binary and cross-brand SKILL.md, then verify with diff -u.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
SRC_BIN="$SCRIPT_DIR/showreply"
SRC_SKILL="$SCRIPT_DIR/SKILL.md"
SKILL_NAME="showreply"

if [ ! -f "$SRC_BIN" ] || [ ! -f "$SRC_SKILL" ]; then
  echo "error: missing showreply or SKILL.md in $SCRIPT_DIR" >&2
  exit 1
fi

LOCAL_BIN_DIR="${LOCAL_BIN_DIR:-$HOME/.local/bin}"
DST_BIN="$LOCAL_BIN_DIR/showreply"
mkdir -p "$LOCAL_BIN_DIR"
install -m 0755 "$SRC_BIN" "$DST_BIN"
echo "installed $DST_BIN"

TARGETS=(
  "${CLAUDE_HOME:-$HOME/.claude}/skills/$SKILL_NAME"
  "${CODEX_HOME:-$HOME/.codex}/skills/$SKILL_NAME"
  "${GEMINI_CONFIG_DIR:-$HOME/.gemini/config}/skills/$SKILL_NAME"
  "$HOME/.agents/skills/$SKILL_NAME"
)

for dir in "${TARGETS[@]}"; do
  mkdir -p "$dir"
  cp -f "$SRC_SKILL" "$dir/SKILL.md"
  echo "installed $dir/SKILL.md"
done

diff -u "$SRC_BIN" "$DST_BIN"
for dir in "${TARGETS[@]}"; do
  diff -u "$SRC_SKILL" "$dir/SKILL.md"
done
echo "verified: binary and ${#TARGETS[@]} SKILL.md targets match source"
