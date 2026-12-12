#!/usr/bin/env bash
# Installs the `gcp-cpu-compute` skill identically across all supported AI brands
# (Claude Code, Codex, Antigravity/Gemini CLI, and shared ~/.agents/skills).
set -euo pipefail

SRC_DIR="$(cd "$(dirname "$0")" && pwd)"
SKILL_SRC="$SRC_DIR/SKILL.md"
CTL_SRC="$SRC_DIR/gcp-cpu-ctl.sh"
SKILL_NAME="gcp-cpu-compute"

if [ ! -f "$SKILL_SRC" ]; then
    echo "ERROR: missing $SKILL_SRC" >&2
    exit 1
fi
if [ ! -f "$CTL_SRC" ]; then
    echo "ERROR: missing $CTL_SRC" >&2
    exit 1
fi

chmod +x "$CTL_SRC"
bash -n "$CTL_SRC"
"$CTL_SRC" --selftest

if [ -d "$HOME/sw" ]; then
    CTL_DST="$HOME/sw/gcp-cpu-ctl.sh"
else
    mkdir -p "$HOME/.local/share/gcp-cpu-ctl"
    CTL_DST="$HOME/.local/share/gcp-cpu-ctl/gcp-cpu-ctl.sh"
fi
cp "$CTL_SRC" "$CTL_DST"
chmod 755 "$CTL_DST"
mkdir -p "$HOME/.local/bin"
ln -sf "$CTL_DST" "$HOME/.local/bin/gcp-cpu-ctl"
echo "installed: $HOME/.local/bin/gcp-cpu-ctl -> $CTL_DST"

TARGETS=(
    "${CLAUDE_HOME:-$HOME/.claude}/skills/$SKILL_NAME"
    "${CODEX_HOME:-$HOME/.codex}/skills/$SKILL_NAME"
    "${GEMINI_CONFIG_DIR:-$HOME/.gemini/config}/skills/$SKILL_NAME"
    "$HOME/.agents/skills/$SKILL_NAME"
)

for dir in "${TARGETS[@]}"; do
    mkdir -p "$dir"
    cp "$SKILL_SRC" "$dir/SKILL.md"
    echo "installed: $dir/SKILL.md"
done
