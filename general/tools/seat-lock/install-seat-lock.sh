#!/bin/bash
# Puts the seat-lock command on PATH (~/.local/bin/seat-lock -> this folder's seat_lock.py) and runs its self-test.
# The hooks that call it are installed per brand:
#   claude/hooks/seat-lock/install-claude-seat-lock-hook.sh
#   agy/hooks/seat-lock/install-agy-seat-lock-hook.sh
#   codex/hooks/seat-lock/install-codex-seat-lock-hook.sh   (the user runs this one: ~/.codex/hooks.json is guarded)
# Exit 0 installed and tested, 1 otherwise.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
ENGINE="$SCRIPT_DIR/seat_lock.py"
LOCAL_BIN="${LOCAL_BIN:-$HOME/.local/bin}"
PY=/usr/bin/python3
[ -x "$PY" ] || PY="$(command -v python3)"

[ -f "$ENGINE" ] && [ -f "$SCRIPT_DIR/seat-tiers.tsv" ] || { echo "missing seat_lock.py or seat-tiers.tsv in $SCRIPT_DIR" >&2; exit 1; }
chmod +x "$ENGINE"
mkdir -p "$LOCAL_BIN"
ln -sfn "$ENGINE" "$LOCAL_BIN/seat-lock"

"$PY" -I -B "$ENGINE" --selftest
"$LOCAL_BIN/seat-lock" --help >/dev/null
echo "installed: $LOCAL_BIN/seat-lock -> $ENGINE"
