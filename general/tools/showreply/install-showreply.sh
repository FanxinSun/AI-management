#!/usr/bin/env bash
# Install showreply binary and cross-brand SKILL.md, then verify with diff -u.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
SRC_BIN="$SCRIPT_DIR/showreply"
SRC_SIDEBAR="$SCRIPT_DIR/../_wt_sidebar.py"
SRC_TAGS="$SCRIPT_DIR/../_bridge_tags.py"
SRC_SKILL="$SCRIPT_DIR/SKILL.md"
SKILL_NAME="showreply"

if [ ! -f "$SRC_SIDEBAR" ] || [ ! -f "$SRC_TAGS" ] || [ ! -f "$SRC_BIN" ] || [ ! -f "$SRC_SKILL" ]; then
  echo "error: missing _wt_sidebar.py, _bridge_tags.py, showreply or SKILL.md in $SCRIPT_DIR" >&2
  exit 1
fi

LOCAL_BIN_DIR="${LOCAL_BIN_DIR:-$HOME/.local/bin}"
DST_BIN="$LOCAL_BIN_DIR/showreply"
mkdir -p "$LOCAL_BIN_DIR"
install -m 0644 "$SRC_SIDEBAR" "$LOCAL_BIN_DIR/_wt_sidebar.py"
diff -u "$SRC_SIDEBAR" "$LOCAL_BIN_DIR/_wt_sidebar.py"
install -m 0644 "$SRC_TAGS" "$LOCAL_BIN_DIR/_bridge_tags.py"
diff -u "$SRC_TAGS" "$LOCAL_BIN_DIR/_bridge_tags.py"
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

if [ "${SHOWREPLY_SKIP_WT_PROFILE:-0}" = 1 ]; then
  echo "Windows Terminal profile unchanged"
  exit 0
fi

# Upsert hidden 22pt Windows Terminal sidebar profile ("Direct Answers") when settings.json exists.
SHOWREPLY_FONT_SIZE="${SHOWREPLY_FONT_SIZE:-22}"
python3 - "$SHOWREPLY_FONT_SIZE" <<'PY'
import glob
import json
import os
import shutil
import sys

font_size = int(sys.argv[1])
guid = "{b7b6c4a0-9e4e-4c6d-a1a7-5a0e7e5b0d01}"
paths = sorted(
    set(
        glob.glob("/mnt/c/Users/*/AppData/Local/Packages/Microsoft.WindowsTerminal*/LocalState/settings.json")
    )
)
if not paths:
    print("info: no Windows Terminal settings.json found; skipping WT profile setup")
    raise SystemExit(0)

for sp in paths:
    bak = sp + ".bak-showreply"
    if not os.path.exists(bak):
        shutil.copy2(sp, bak)
    with open(sp, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    schemes = {s.get("name") for s in (data.get("schemes") or []) if isinstance(s, dict)}
    profiles = data.setdefault("profiles", {})
    plist = profiles.setdefault("list", [])

    prof = {
        "background": "#000000",
        "font": {"size": font_size},
        "foreground": "#FFFFFF",
        "guid": guid,
        "hidden": True,
        "name": "Direct Answers",
        "padding": "10, 8, 10, 8",
    }
    if "Tango Dark 2" in schemes:
        prof["colorScheme"] = "Tango Dark 2"

    idx = next((i for i, p in enumerate(plist) if isinstance(p, dict) and str(p.get("guid") or "").lower() == guid), None)
    if idx is None:
        plist.append(prof)
    else:
        plist[idx] = prof

    tmp = f"{sp}.{os.getpid()}.partial"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=4, ensure_ascii=False)
    with open(tmp, "r", encoding="utf-8") as fh:
        json.load(fh)
    os.replace(tmp, sp)
    print(f"updated WT profile 'Direct Answers' (font.size={font_size}, hidden=true) in {sp}")
PY
