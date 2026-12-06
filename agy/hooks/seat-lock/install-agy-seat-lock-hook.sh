#!/bin/bash
# Installs the agy seat-lock hook (the user, 2026-12-06): ~/.gemini/config/hooks/ai-management-seat-lock.sh, wired
# into ~/.gemini/config/hooks.json as the named hook "ai-management-seat-lock" (PreToolUse on run_command|schedule,
# and Stop). Other named hooks are left as they are.
#
#   install-agy-seat-lock-hook.sh             writes the hook script, and wires it where it was never wired or where
#                                             the entry is still the one this installer wrote.
#   install-agy-seat-lock-hook.sh --rewire    wires it again after the entry was taken out or changed. The user's.
#
# An entry that the user, or a session on the user's word, took out or changed is LEFT AS IT IS: only the user puts a
# lifted lock back (--rewire). On 2026-12-06 a re-run of this installer put back, eleven minutes later, a hook the
# user had just had removed.
# Backup: ~/.gemini/config/hooks.json.bak-seat-lock, the file as it was before the last change made here.
# It also updates the installed status line (~/.gemini/antigravity-cli/statusline.py), when one is installed, to
# this repository's version, which records each session's title, state and model for the locks.
# Backup: statusline.py.bak-seat-lock
# Exit 0 installed and tested (wired or left as it is: the last lines say which), 2 usage, non-zero otherwise.
set -euo pipefail

REWIRE=0
case "${1:-}" in
  "") ;;
  --rewire) REWIRE=1 ;;
  *) echo "usage: $0 [--rewire]" >&2; exit 2 ;;
esac

SCRIPT_DIR="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
REPO="$(cd "$SCRIPT_DIR/../../.." && pwd)"
ENGINE="$REPO/general/tools/seat-lock/seat_lock.py"
AGY_CFG="${AGY_CONFIG_HOME:-$HOME/.gemini/config}"
AGY_CLI="${AGY_HOME:-$HOME/.gemini/antigravity-cli}"
STATE_DIR="${AI_MGMT_SEAT_LOCK_DIR:-$HOME/.ai-management/seat-lock}"
[ -f "$ENGINE" ] || { echo "missing $ENGINE" >&2; exit 1; }
mkdir -p "$AGY_CFG/hooks" "$STATE_DIR"
H="$AGY_CFG/hooks/ai-management-seat-lock.sh"
PY=/usr/bin/python3
[ -x "$PY" ] || PY="$(command -v python3)"

cat > "$H.partial" <<'EOF'
#!/bin/bash
# Seat locks of the manager/executor team setup (the user, 2026-12-06). Rule text:
#   @REPO@/general/rules/team-seat-locks/The_Team_Seat_Lock_Rule.md
#   pretool : PreToolUse (run_command|schedule). A session seated as a manager (Manager, Router, Committee, CEO, CTO
#             or Planner in the title its user gave it with /rename) puts no timer and no repeated check on itself,
#             and does no running, building or installing; with +Dirty in the title it may run its on-topic jobs.
#   stop    : Stop. A session with an unanswered order from a live manager reports before it stops; a manager whose
#             executors have reported gives them their next order. Each reminder comes once.
# Reads agy's hook JSON on stdin. The decisions are made by @ENGINE@
#
# HOW THIS HOOK SAYS "NO OBJECTION" (agy 1.5.25, probed with the real binary on 2026-12-06):
#   pretool : it prints NOTHING and exits 0. agy then goes on through its own permission rules, as if there were no
#             hook. It must never print {} or {"decision":""} here: agy reads both as a refusal ("tool call denied
#             by pre-tool hook: ", with no reason), for every session, seated or not.
#   stop    : it prints {} (any answer but "continue" lets the session stop).
# So only a refusal or a reminder with its reason is ever printed, and any error is "no objection".
# AI_MGMT_SEAT_LOCK_OFF=1 is the user's switch; an agent never sets it.
set -u
mode="${1:-pretool}"
input="$(cat 2>/dev/null || true)"
ENGINE="@ENGINE@"
pass() { [ "$mode" = stop ] && printf '{}\n'; exit 0; }
[ "${AI_MGMT_SEAT_LOCK_OFF:-0}" = 1 ] && pass
[ -f "$ENGINE" ] || pass
py=/usr/bin/python3
[ -x "$py" ] || py="$(command -v python3 2>/dev/null || true)"
[ -n "$py" ] || pass
out="$(printf '%s' "$input" | "$py" -I -B "$ENGINE" hook agy "$mode" 2>/dev/null)" || pass
case "$out" in
  '{"decision": "deny", "reason": "'[!\"]*|'{"decision": "continue", "reason": "'[!\"]*) printf '%s\n' "$out" ;;
  *) pass ;;                                   # no decision, or one without a reason: never passed on
esac
exit 0
EOF
sed -i.sedbak -e "s|@REPO@|$REPO|g" -e "s|@ENGINE@|$ENGINE|g" "$H.partial" && rm -f "$H.partial.sedbak"
chmod +x "$H.partial"
bash -n "$H.partial"
mv "$H.partial" "$H"
echo "installed: $H"

# ---- self-test of the hook script, BEFORE anything is wired: a seat given by name, a state folder of its own ----
"$PY" -I -B "$ENGINE" --selftest
T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT
as() { AI_MGMT_SEAT_LOCK_DIR="$T" AI_MGMT_SEAT_LOCK_TEST_NAME="$1" "$H" "$2"; }
refuses() { "$PY" -I -B -c 'import json,sys; d=json.load(sys.stdin); sys.exit(0 if d.get("decision") == "deny" and len(d.get("reason", "")) > 40 else 1)'; }
silent() { local out; out="$(cat; printf x)"; [ "$out" = x ]; }          # not one byte: agy reads {} as a refusal
braces() { [ "$(cat)" = "{}" ]; }
call() { "$PY" -I -B -c 'import json,sys; print(json.dumps({"hookEventName":"PreToolUse","toolCall":{"name":sys.argv[1],"args":json.loads(sys.argv[2])}}))' "$1" "$2"; }

call schedule '{"DurationSeconds":"240","Prompt":"check the executor","TimerCondition":"any"}' | as "odl Committee" pretool | refuses
call run_command '{"CommandLine":"cd build && make -j8","WaitMsBeforeAsync":500}'             | as "odl Committee" pretool | refuses
call run_command '{"CommandLine":"while true; do sleep 20; done"}'                            | as "e2 viz planner" pretool | refuses
call schedule '{"DurationSeconds":"240"}'                                                     | as "Committee+Dirty" pretool | refuses
call run_command '{"CommandLine":"git status"}'                                               | as "odl Committee" pretool | silent
call run_command '{"CommandLine":"cd build && make -j8"}'                                     | as "Committee+Dirty" pretool | silent
call schedule '{"DurationSeconds":"240"}'                                                     | as "odl-runner" pretool | silent
call run_command '{"CommandLine":"cd build && make -j8"}'                                     | as "vessel executor" pretool | silent
call run_command '{"CommandLine":"nvidia-smi -q -d TEMPERATURE,FAN"}'                         | as "Env Set Up" pretool | silent
call schedule '{"DurationSeconds":"30"}'                                                      | as "odl Committee" pretool | silent
call schedule '{"DurationSeconds":"240"}' | AI_MGMT_SEAT_LOCK_OFF=1 AI_MGMT_SEAT_LOCK_TEST_NAME="odl Committee" "$H" pretool | silent
echo 'not json'                                                                               | as "odl Committee" pretool | silent
printf ''                                                                                     | as "odl Committee" pretool | silent
echo '{"hookEventName":"Stop","terminationReason":"NO_TOOL_CALL","continuationActive":false}' | as "e1 executor" stop | braces
echo 'not json'                                                                               | as "e1 executor" stop | braces
# A missing engine, and an engine that fails: still "no objection", said the way agy reads it.
sed "s|^ENGINE=.*|ENGINE=\"$T/none.py\"|" "$H" > "$T/h1.sh"; chmod +x "$T/h1.sh"
call run_command '{"CommandLine":"make"}' | AI_MGMT_SEAT_LOCK_TEST_NAME="odl Committee" "$T/h1.sh" pretool | silent
echo '{}' | "$T/h1.sh" stop | braces
printf 'import sys\nsys.stdout.write("{}")\nsys.exit(0)\n' > "$T/empty.py"
sed "s|^ENGINE=.*|ENGINE=\"$T/empty.py\"|" "$H" > "$T/h2.sh"; chmod +x "$T/h2.sh"
call run_command '{"CommandLine":"make"}' | "$T/h2.sh" pretool | silent        # an engine that says {} is not passed on
printf 'import sys\nsys.stdout.write(%s)\n' "'{\"decision\": \"deny\", \"reason\": \"\"}'" > "$T/noreason.py"
sed "s|^ENGINE=.*|ENGINE=\"$T/noreason.py\"|" "$H" > "$T/h4.sh"; chmod +x "$T/h4.sh"
call run_command '{"CommandLine":"make"}' | "$T/h4.sh" pretool | silent        # nor a refusal without a reason
printf 'import sys\nsys.stdout.write(%s)\n' "'{\"decision\": \"deny\", \"reason\": \"a reason\"}'" > "$T/deny.py"
sed "s|^ENGINE=.*|ENGINE=\"$T/deny.py\"|" "$H" > "$T/h5.sh"; chmod +x "$T/h5.sh"
[ "$(call run_command '{"CommandLine":"make"}' | "$T/h5.sh" pretool)" = '{"decision": "deny", "reason": "a reason"}' ]
printf 'import sys\nsys.stdout.write(%s)\n' "'{\"decision\": \"continue\", \"reason\": \"go on\"}'" > "$T/cont.py"
sed "s|^ENGINE=.*|ENGINE=\"$T/cont.py\"|" "$H" > "$T/h6.sh"; chmod +x "$T/h6.sh"
[ "$(echo '{}' | "$T/h6.sh" stop)" = '{"decision": "continue", "reason": "go on"}' ]      # a reminder is printed whole
printf 'raise SystemExit(3)\n' > "$T/fail.py"
sed "s|^ENGINE=.*|ENGINE=\"$T/fail.py\"|" "$H" > "$T/h3.sh"; chmod +x "$T/h3.sh"
call run_command '{"CommandLine":"make"}' | "$T/h3.sh" pretool | silent
echo "self-test passed: $H"

# ---- wiring ----
HOOKS_JSON="$AGY_CFG/hooks.json"
"$PY" -I -B - "$HOOKS_JSON" "$H" "$STATE_DIR/installed-agy.sha256" "$REWIRE" "$SCRIPT_DIR/$(basename "$0")" <<'PY'
import hashlib, json, os, shutil, stat, sys
path, cmd, stamp, rewire, script = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4] == "1", sys.argv[5]
NAME = "ai-management-seat-lock"
data, mode = {}, 0o644
if os.path.exists(path):
    mode = stat.S_IMODE(os.stat(path).st_mode)
    text = open(path, encoding="utf-8").read()
    if text.strip():
        data = json.loads(text)
mine = {
    "PreToolUse": [{"matcher": "run_command|schedule",
                    "hooks": [{"type": "command", "command": cmd + " pretool", "timeout": 10}]}],
    "Stop": [{"type": "command", "command": cmd + " stop", "timeout": 15}],
}


def sha(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode("utf-8")).hexdigest()


def record():
    with open(stamp + ".partial", "w", encoding="utf-8") as f:
        f.write(sha(mine) + "\n")
    os.replace(stamp + ".partial", stamp)


cur = data.get(NAME)
last = open(stamp, encoding="utf-8").read().strip() if os.path.exists(stamp) else ""
if cur == mine:
    record()
    print("wired: %s names the hook (PreToolUse on run_command|schedule, and Stop); nothing changed" % path)
    sys.exit(0)
foreign = (cur is not None and sha(cur) != last) or (cur is None and last)
if foreign and not rewire:
    has = ", ".join(sorted(k for k in cur if k != "enabled")) if isinstance(cur, dict) and cur else "nothing"
    print("NOT WIRED, left as it is: the \"%s\" entry of %s is not the one this installer wrote (it now holds: %s). "
          "The user, or a session on the user's word, took it out or changed it, and only the user puts it back:\n"
          "    %s --rewire" % (NAME, path, has, script))
    sys.exit(0)
before = {k: v for k, v in data.items() if k != NAME}
if os.path.exists(path):
    shutil.copy2(path, path + ".bak-seat-lock")
data[NAME] = mine
assert {k: v for k, v in data.items() if k != NAME} == before
tmp = path + ".partial"
with open(tmp, "w", encoding="utf-8") as f:
    f.write(json.dumps(data, indent=2) + "\n")
os.chmod(tmp, mode)
os.replace(tmp, path)
record()
print("wired: %s now names the hook (PreToolUse on run_command|schedule, and Stop); backup %s.bak-seat-lock" % (path, path))
PY

# The status line: only where one is installed (it needs the user's own settings.json entry; see its README).
SL_SRC="$REPO/agy/tools/statusline/statusline.py"
SL_DST="$AGY_CLI/statusline.py"
if [ -f "$SL_DST" ]; then
  if ! cmp -s "$SL_SRC" "$SL_DST"; then
    cp -p "$SL_DST" "$SL_DST.bak-seat-lock"
    install -m 0755 "$SL_SRC" "$SL_DST"
    echo "updated: $SL_DST (backup $SL_DST.bak-seat-lock)"
  else
    echo "status line already current: $SL_DST"
  fi
  # The status line's record: written for an agy ancestor only, so here it must write nothing and print its line.
  line="$(echo '{"conversation_title":"t","agent_state":"idle","model":{"id":"gemini-4-neon-high","effort":"high"},"terminal_width":80}' | AI_MGMT_SEAT_LOCK_DIR="$T/sl" "$PY" -I -B "$SL_DST" statusline)"
  [ -n "$line" ] && [ ! -d "$T/sl/agy" ]
else
  echo "note: no status line installed at $SL_DST: an agy session's live title and model are then read from its /rename history and its transcript (see agy/tools/statusline/README.md)"
fi
