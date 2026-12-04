#!/usr/bin/env bash
# Install colab-drive-fetch + vm_worker.py and cross-brand SKILL.md, then verify with diff -u.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
SRC_CLI="$SCRIPT_DIR/colab_drive_fetch.py"
SRC_WORKER="$SCRIPT_DIR/vm_worker.py"
SRC_SKILL="$SCRIPT_DIR/SKILL.md"
SKILL_NAME="colab-drive-fetch"

for f in "$SRC_CLI" "$SRC_WORKER" "$SRC_SKILL"; do
  if [ ! -f "$f" ]; then
    echo "error: missing required file $f" >&2
    exit 1
  fi
done

LOCAL_BIN_DIR="${LOCAL_BIN_DIR:-$HOME/.local/bin}"
SHARE_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/colab-drive-fetch"
mkdir -p "$LOCAL_BIN_DIR" "$SHARE_DIR"

install -m 0755 "$SRC_CLI" "$SHARE_DIR/colab_drive_fetch.py"
install -m 0644 "$SRC_WORKER" "$SHARE_DIR/vm_worker.py"
ln -sfn "$SHARE_DIR/colab_drive_fetch.py" "$LOCAL_BIN_DIR/colab-drive-fetch"
echo "installed $LOCAL_BIN_DIR/colab-drive-fetch -> $SHARE_DIR/colab_drive_fetch.py"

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

diff -u "$SRC_CLI" "$SHARE_DIR/colab_drive_fetch.py"
diff -u "$SRC_WORKER" "$SHARE_DIR/vm_worker.py"
for dir in "${TARGETS[@]}"; do
  diff -u "$SRC_SKILL" "$dir/SKILL.md"
done
echo "verified: CLI, worker, and ${#TARGETS[@]} SKILL.md targets match source"
