#!/bin/bash
# Installs the Codex seat-lock hook (the user, 2026-12-06).
#
#   install-codex-seat-lock-hook.sh            writes ~/.ai-management/seat-lock/hooks/codex-seat-lock.sh and tests
#                                              it. It writes nothing under ~/.codex: that folder is the user's.
#   install-codex-seat-lock-hook.sh --wire     adds the hook to ~/.codex/hooks.json (PreToolUse and Stop).
#
# ~/.codex/hooks.json carries the user's guarded Codex policy: only the user changes it, even when the user asks
# an agent to. So --wire asks for a word typed at the terminal and refuses without one. Run it yourself, in a
# terminal tab. Afterwards open /hooks in Codex and trust the two new entries: Codex runs no hook it has not been
# told to trust.
# Backup: ~/.codex/hooks.json.bak-seat-lock, the file as it was before the change; a second --wire changes nothing.
# "No objection" is said by printing nothing; only a refusal or a reminder is ever printed.
# Exit 0 done and tested, 1 refused or failed, 2 usage.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
REPO="$(cd "$SCRIPT_DIR/../../.." && pwd)"
ENGINE="$REPO/general/tools/seat-lock/seat_lock.py"
CODEX_DIR="${CODEX_HOME:-$HOME/.codex}"
HOOK_DIR="${AI_MGMT_SEAT_LOCK_HOOK_DIR:-$HOME/.ai-management/seat-lock/hooks}"
H="$HOOK_DIR/codex-seat-lock.sh"
HOOKS_JSON="$CODEX_DIR/hooks.json"
PY=/usr/bin/python3
[ -x "$PY" ] || PY="$(command -v python3)"
[ -f "$ENGINE" ] || { echo "missing $ENGINE" >&2; exit 1; }

case "${1:-}" in
  "") ;;
  --wire)
    [ -x "$H" ] || { echo "install the hook script first: run this script without options" >&2; exit 1; }
    if ! { exec 3</dev/tty; } 2>/dev/null; then
      echo "refused: --wire needs an interactive terminal; run it yourself in a terminal tab" >&2
      exit 1
    fi
    echo "This adds the seat-lock hook ($H) to the guarded Codex hooks file $HOOKS_JSON (PreToolUse and Stop)."
    printf 'Type INSTALL to go ahead: ' > /dev/tty
    read -r answer <&3 || answer=""
    exec 3<&-
    [ "$answer" = "INSTALL" ] || { echo "cancelled" >&2; exit 1; }
    "$PY" -I -B - "$HOOKS_JSON" "$H" <<'PY'
import json, os, shutil, sys
path, cmd = sys.argv[1], sys.argv[2]
data = {}
if os.path.exists(path) and open(path, encoding="utf-8").read().strip():
    data = json.load(open(path, encoding="utf-8"))
hooks = data.setdefault("hooks", {})
before = json.dumps(hooks, sort_keys=True)
added = []
for event, entry in (
    ("PreToolUse", {"matcher": ".*", "hooks": [{"type": "command", "command": cmd,
                    "statusMessage": "Seat locks: no timer and no labour on a manager", "timeout": 10}]}),
    ("Stop", {"hooks": [{"type": "command", "command": cmd,
              "statusMessage": "Seat locks: no silent idling", "timeout": 15}]}),
):
    rows = hooks.setdefault(event, [])
    if not any(h.get("command") == cmd for row in rows for h in row.get("hooks", [])):
        rows.append(entry)
        added.append(event)
old = json.loads(before)
assert all(hooks[k][:len(v)] == v for k, v in old.items()), "an existing entry would change"
if not added:
    print("already wired in %s: nothing changed" % path)
    sys.exit(0)
if os.path.exists(path):
    shutil.copy2(path, path + ".bak-seat-lock")     # the file as it was before this change
tmp = path + ".partial"
with open(tmp, "w", encoding="utf-8") as f:
    f.write(json.dumps(data, indent=2) + "\n")
os.chmod(tmp, 0o600)
os.replace(tmp, path)
print("added to %s: %s" % (path, ", ".join(added) or "nothing (already wired)"))
PY
    echo "Now open /hooks in Codex and trust the new entries (the status messages begin with \"Seat locks:\")."
    exit 0 ;;
  *) echo "usage: $0 [--wire]" >&2; exit 2 ;;
esac

mkdir -p "$HOOK_DIR"
cat > "$H" <<'EOF'
#!/bin/bash
# Seat locks of the manager/executor team setup (the user, 2026-12-06). Rule text:
#   @REPO@/general/rules/team-seat-locks/The_Team_Seat_Lock_Rule.md
#   PreToolUse : a session seated as a manager (Manager, Router, Committee, MoC, CEO, CTO or Planner in its thread
#                name) puts no timer and no repeated check on itself (the sleep tool from one minute, sleep loops,
#                watch, cron), and does no running, building or installing; with +Dirty it may run its on-topic jobs.
#   Stop       : a session with an unanswered order from a live manager reports before it stops; a manager whose
#                executors have reported gives them their next order. Each reminder comes once.
# Reads Codex's hook JSON on stdin; the event is its hook_event_name.
# The decisions are made by @ENGINE@
# Fail open: any error lets the call through. AI_MGMT_SEAT_LOCK_OFF=1 is the user's switch; an agent never sets it.
set -u
input="$(cat 2>/dev/null || true)"
ENGINE="@ENGINE@"
[ "${AI_MGMT_SEAT_LOCK_OFF:-0}" = 1 ] && exit 0
[ -f "$ENGINE" ] || exit 0
py=/usr/bin/python3
[ -x "$py" ] || py="$(command -v python3 2>/dev/null || true)"
[ -n "$py" ] || exit 0
out="$(printf '%s' "$input" | "$py" -I -B "$ENGINE" hook codex 2>/dev/null)" || exit 0
[ -n "$out" ] && printf '%s\n' "$out"
exit 0
EOF
sed -i.sedbak -e "s|@REPO@|$REPO|g" -e "s|@ENGINE@|$ENGINE|g" "$H" && rm -f "$H.sedbak"
chmod +x "$H"
bash -n "$H"
echo "installed: $H"

# Self-test: the wrapper, with a seat given by name and a state folder of its own.
"$PY" -I -B "$ENGINE" --selftest
T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT
as() { AI_MGMT_SEAT_LOCK_DIR="$T" AI_MGMT_SEAT_LOCK_TEST_NAME="$1" "$H"; }
denied() { "$PY" -I -B -c 'import json,sys; d=json.load(sys.stdin); sys.exit(0 if d["hookSpecificOutput"]["permissionDecision"] == "deny" else 1)'; }
call() { "$PY" -I -B -c 'import json,sys; print(json.dumps({"hook_event_name":"PreToolUse","tool_name":sys.argv[1],"tool_input":json.loads(sys.argv[2])}))' "$1" "$2"; }

call sleep '{"duration_ms":600000}'                                       | as "e1 Committee" | denied
call sleep '{"duration_ms":600000}'                                       | as "AI management MoC" | denied
call exec '"await tools.exec_command({cmd:\"cd b && make -j4\"})"'        | as "AI management MoC" | denied
[ -z "$(call exec '"await tools.exec_command({cmd:\"cd b && make\"})"'   | as "MoC+Dirty")" ]
call exec '"await tools.exec_command({cmd:\"cd b && make -j4\"})"'        | as "CTO" | denied
call shell '{"command":["bash","-lc","while true; do sleep 5; done"]}'   | as "e1 Planner" | denied
[ -z "$(call exec '"await tools.exec_command({cmd:\"git status\"})"'     | as "e1 Committee")" ]
[ -z "$(call exec '"await tools.exec_command({cmd:\"cd b && make\"})"'   | as "Router+Dirty")" ]
[ -z "$(call sleep '{"duration_ms":600000}'                              | as "vessel executor")" ]
[ -z "$(call sleep '{"duration_ms":30000}'                               | as "e1 Committee")" ]
[ -z "$(call sleep '{"duration_ms":600000}' | AI_MGMT_SEAT_LOCK_OFF=1 AI_MGMT_SEAT_LOCK_TEST_NAME="e1 Committee" "$H")" ]
[ -z "$(echo 'not json'                                                  | as "e1 Committee")" ]
[ -z "$(echo '{"hook_event_name":"Stop","stop_hook_active":false}'       | as "vessel executor")" ]
echo "self-test passed: $H"
if grep -qF "$H" "$HOOKS_JSON" 2>/dev/null; then
  echo "wired in $HOOKS_JSON"
else
  echo "NOT WIRED YET: the user runs, in a terminal tab:  $0 --wire   and then trusts the entries in Codex's /hooks"
fi
