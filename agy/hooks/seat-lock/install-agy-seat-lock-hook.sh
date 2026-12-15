#!/bin/bash
# Installs the agy seat-lock hook (the user, 2026-12-06): ~/.gemini/config/hooks/ai-management-seat-lock.sh, wired
# into ~/.gemini/config/hooks.json as the named hook "ai-management-seat-lock" (PreToolUse on run_command|schedule|invoke_subagent,
# and Stop). Other named hooks are left as they are.
#
#   install-agy-seat-lock-hook.sh             writes the hook script, and wires it where it was never wired or where
#                                             the entry is still the one this installer wrote.
#   install-agy-seat-lock-hook.sh --rewire    wires it again after the entry was taken out or changed. The user's.
#
# An entry that the user, or a session on the user's word, took out or changed is LEFT AS IT IS: only the user puts a
# lifted lock back (--rewire). On 2026-12-06 a re-run of this installer put back, eleven minutes later, a hook the
# user had just had removed.
# PROOF FIRST: the new hook script is tested by itself, and then, before the tool hook goes live for every session
# (wiring, --rewire) and before a live hook script is replaced by a different one, it is proved in the real agy by
# prove-agy-seat-lock-hook.sh (two short print-mode sessions in a temporary folder). A proof on record for the same
# hook script, engine and agy version counts (~/.ai-management/seat-lock/proved-agy.json). Without a passed proof
# nothing is replaced and nothing is wired. On 2026-12-06 the first version of this hook, never run in a real agy
# session, refused every command of every agy session.
# Backup: ~/.gemini/config/hooks.json.bak-seat-lock, the file as it was before the last change made here.
# It also updates the installed status line (~/.gemini/antigravity-cli/statusline.py), when one is installed, to
# this repository's version, which records each session's title, state and model for the locks.
# Backup: statusline.py.bak-seat-lock
# Exit 0 installed and tested (wired, or left as it is, or agy absent: the last lines say which); 1 a self-test or
# the proof failed (nothing replaced, nothing wired); 3 the proof was inconclusive (nothing replaced, nothing wired:
# run it again); 2 usage.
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
PROVE="$SCRIPT_DIR/prove-agy-seat-lock-hook.sh"
AGY_CFG="${AGY_CONFIG_HOME:-$HOME/.gemini/config}"
AGY_CLI="${AGY_HOME:-$HOME/.gemini/antigravity-cli}"
STATE_DIR="${AI_MGMT_SEAT_LOCK_DIR:-$HOME/.ai-management/seat-lock}"
[ -f "$ENGINE" ] || { echo "missing $ENGINE" >&2; exit 1; }
[ -x "$PROVE" ] || { echo "missing $PROVE" >&2; exit 1; }
mkdir -p "$AGY_CFG/hooks" "$STATE_DIR"
H="$AGY_CFG/hooks/ai-management-seat-lock.sh"
C="$H.partial"                                  # the new hook script, until it has passed its tests
HOOKS_JSON="$AGY_CFG/hooks.json"
STAMP="$STATE_DIR/installed-agy.sha256"
PY=/usr/bin/python3
[ -x "$PY" ] || PY="$(command -v python3)"
T="$(mktemp -d)"
trap 'rm -rf "$T"; rm -f "$C"' EXIT             # a candidate that did not pass never stays behind

cat > "$C" <<'EOF'
#!/bin/bash
# Seat locks of the manager/executor team setup (the user, 2026-12-06). Rule text:
#   @REPO@/general/rules/team-seat-locks/The_Team_Seat_Lock_Rule.md
#   pretool : PreToolUse (run_command|schedule|invoke_subagent). A session seated as a manager (Manager, Router, Committee, MoC, CEO, CTO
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
sed -i.sedbak -e "s|@REPO@|$REPO|g" -e "s|@ENGINE@|$ENGINE|g" "$C" && rm -f "$C.sedbak"
chmod +x "$C"
bash -n "$C"

# ---- 1. the new hook script by itself, before it replaces anything: a seat given by name, a state folder of its own ----
"$PY" -I -B "$ENGINE" --selftest
as() { AI_MGMT_SEAT_LOCK_DIR="$T" AI_MGMT_SEAT_LOCK_TEST_NAME="$1" "$C" "$2"; }
refuses() { "$PY" -I -B -c 'import json,sys; d=json.load(sys.stdin); sys.exit(0 if d.get("decision") == "deny" and len(d.get("reason", "")) > 40 else 1)'; }
silent() { local out; out="$(cat; printf x)"; [ "$out" = x ]; }          # not one byte: agy reads {} as a refusal
braces() { [ "$(cat)" = "{}" ]; }
call() { "$PY" -I -B -c 'import json,sys; print(json.dumps({"hookEventName":"PreToolUse","toolCall":{"name":sys.argv[1],"args":json.loads(sys.argv[2])}}))' "$1" "$2"; }
variant() { sed "s|^ENGINE=.*|ENGINE=\"$T/$1\"|" "$C" > "$T/h-$1.sh"; chmod +x "$T/h-$1.sh"; echo "$T/h-$1.sh"; }

call schedule '{"DurationSeconds":"240","Prompt":"check the executor","TimerCondition":"any"}' | as "odl Committee" pretool | refuses
call schedule '{"DurationSeconds":"240","Prompt":"check the executor","TimerCondition":"any"}' | as "AI management MoC" pretool | refuses
call run_command '{"CommandLine":"cd build && make -j8","WaitMsBeforeAsync":500}'             | as "AI management MoC" pretool | refuses
call run_command '{"CommandLine":"cd build && make -j8"}'                                     | as "MoC+Dirty" pretool | silent
call run_command '{"CommandLine":"cd build && make -j8","WaitMsBeforeAsync":500}'             | as "odl Committee" pretool | refuses
call run_command '{"CommandLine":"while true; do sleep 20; done"}'                            | as "e2 viz planner" pretool | refuses
call schedule '{"DurationSeconds":"240"}'                                                     | as "Committee+Dirty" pretool | refuses
call run_command '{"CommandLine":"git status"}'                                               | as "odl Committee" pretool | silent
call run_command '{"CommandLine":"cd build && make -j8"}'                                     | as "Committee+Dirty" pretool | silent
call schedule '{"DurationSeconds":"240"}'                                                     | as "odl-runner" pretool | silent
call run_command '{"CommandLine":"cd build && make -j8"}'                                     | as "vessel executor" pretool | silent
call run_command '{"CommandLine":"nvidia-smi -q -d TEMPERATURE,FAN"}'                         | as "Env Set Up" pretool | silent
printf '%s' '{"modelName":"gemini-4-carbon-high","toolCall":{"name":"invoke_subagent","args":{}}}' | as "odl Committee" pretool | refuses
printf '%s' '{"modelName":"Orchestrator (Neon)","toolCall":{"name":"invoke_subagent","args":{"Model":"inherit"}}}' | as "odl Committee" pretool | refuses
printf '%s' '{"modelName":"gemini-4-carbon-high","toolCall":{"name":"invoke_subagent","args":{"Model":"pro"}}}' | as "odl Committee" pretool | silent
call schedule '{"DurationSeconds":"30"}'                                                      | as "odl Committee" pretool | silent
call schedule '{"DurationSeconds":"240"}' | AI_MGMT_SEAT_LOCK_OFF=1 AI_MGMT_SEAT_LOCK_TEST_NAME="odl Committee" "$C" pretool | silent
echo 'not json'                                                                               | as "odl Committee" pretool | silent
printf ''                                                                                     | as "odl Committee" pretool | silent
echo '{"hookEventName":"Stop","terminationReason":"NO_TOOL_CALL","continuationActive":false}' | as "e1 executor" stop | braces
echo 'not json'                                                                               | as "e1 executor" stop | braces
# A missing engine, an engine that fails or says {}, and a decision without a reason: "no objection", said the way agy
# reads it. A refusal and a reminder with their reasons are printed whole.
h="$(variant none.py)"
call run_command '{"CommandLine":"make"}' | AI_MGMT_SEAT_LOCK_TEST_NAME="odl Committee" "$h" pretool | silent
echo '{}' | "$h" stop | braces
printf 'import sys\nsys.stdout.write("{}")\nsys.exit(0)\n' > "$T/empty.py"
call run_command '{"CommandLine":"make"}' | "$(variant empty.py)" pretool | silent
printf 'import sys\nsys.stdout.write(%s)\n' "'{\"decision\": \"deny\", \"reason\": \"\"}'" > "$T/noreason.py"
call run_command '{"CommandLine":"make"}' | "$(variant noreason.py)" pretool | silent
printf 'import sys\nsys.stdout.write(%s)\n' "'{\"decision\": \"deny\", \"reason\": \"a reason\"}'" > "$T/deny.py"
[ "$(call run_command '{"CommandLine":"make"}' | "$(variant deny.py)" pretool)" = '{"decision": "deny", "reason": "a reason"}' ]
printf 'import sys\nsys.stdout.write(%s)\n' "'{\"decision\": \"continue\", \"reason\": \"go on\"}'" > "$T/cont.py"
[ "$(echo '{}' | "$(variant cont.py)" stop)" = '{"decision": "continue", "reason": "go on"}' ]
printf 'raise SystemExit(3)\n' > "$T/fail.py"
call run_command '{"CommandLine":"make"}' | "$(variant fail.py)" pretool | silent
echo "self-test passed: the new hook script"

# ---- 2. what the wiring would do ----
cat > "$T/wire.py" <<'PY'
import hashlib, json, os, shutil, stat, sys
op, path, cmd, stamp = sys.argv[1:5]
NAME = "ai-management-seat-lock"
data, mode = {}, 0o644
if os.path.exists(path):
    mode = stat.S_IMODE(os.stat(path).st_mode)
    text = open(path, encoding="utf-8").read()
    if text.strip():
        data = json.loads(text)
mine = {
    "PreToolUse": [{"matcher": "run_command|schedule|invoke_subagent",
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
if op == "decide":                              # same | wire | lifted, and whether agy runs the hook now
    if cur == mine:
        action = "same"
    elif (cur is not None and sha(cur) != last) or (cur is None and last):
        action = "lifted"                       # taken out or changed since this installer wrote it
    else:
        action = "wire"
    live = isinstance(cur, dict) and cur.get("enabled", True) is not False and bool(cur.get("PreToolUse") or cur.get("Stop"))
    print(action, "live" if live else "idle")
elif op == "holds":
    print(", ".join(sorted(k for k in cur if k != "enabled")) if isinstance(cur, dict) and cur else "nothing")
elif op == "stamp":
    record()
elif op == "wire":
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
PY
read -r ACTION LIVE <<<"$("$PY" -I -B "$T/wire.py" decide "$HOOKS_JSON" "$H" "$STAMP")"
WILL_WIRE=0
{ [ "$ACTION" = wire ] || { [ "$ACTION" = lifted ] && [ "$REWIRE" = 1 ]; }; } && WILL_WIRE=1
CHANGED=1
cmp -s "$C" "$H" && CHANGED=0

# ---- 3. the proof in the real agy: before the tool hook goes live, and before a live hook script is replaced ----
NEED_PROOF=0
[ "$WILL_WIRE" = 1 ] && NEED_PROOF=1
[ "$CHANGED" = 1 ] && [ "$LIVE" = live ] && NEED_PROOF=1
if [ "$NEED_PROOF" = 1 ]; then
  if ! command -v agy >/dev/null 2>&1; then
    echo "agy is not installed: nothing to prove the hook in, so it is NOT WIRED (run this again once agy is installed)"
    WILL_WIRE=0
  else
    VER="$(agy --version 2>/dev/null | head -1 | tr -d '\r')"
    if "$PY" -I -B - "$STATE_DIR/proved-agy.json" "$C" "$ENGINE" "$VER" <<'PY'
import hashlib, json, sys
rec_path, hook, engine, ver = sys.argv[1:5]
try:
    rec = json.load(open(rec_path, encoding="utf-8"))
except (OSError, ValueError):
    sys.exit(1)
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
sys.exit(0 if ver and rec.get("agy_version") == ver and rec.get("hook_sha256") == sha(hook)
         and rec.get("engine_sha256") == sha(engine) else 1)
PY
    then
      echo "proof: on record for this hook script, this engine and agy $VER ($STATE_DIR/proved-agy.json)"
    else
      echo "proof: the hook goes live only after it is proved in the real agy (two short print-mode sessions):"
      rc=0
      bash "$PROVE" "$C" || rc=$?
      case "$rc" in
        0) ;;
        1) echo "NOT INSTALLED: the proof failed. Nothing was replaced and nothing was wired." >&2; exit 1 ;;
        *) echo "NOT INSTALLED: the proof was inconclusive (exit $rc). Nothing was replaced and nothing was wired; run this again." >&2; exit 3 ;;
      esac
    fi
  fi
fi

# ---- 4. install and wire ----
if [ "$CHANGED" = 1 ]; then
  mv "$C" "$H"
  echo "installed: $H"
else
  echo "hook script already current: $H"
fi
if [ "$WILL_WIRE" = 1 ]; then
  "$PY" -I -B "$T/wire.py" wire "$HOOKS_JSON" "$H" "$STAMP"
  echo "wired: $HOOKS_JSON now names the hook (PreToolUse on run_command|schedule|invoke_subagent, and Stop); backup $HOOKS_JSON.bak-seat-lock"
elif [ "$ACTION" = same ]; then
  "$PY" -I -B "$T/wire.py" stamp "$HOOKS_JSON" "$H" "$STAMP"
  echo "wired: $HOOKS_JSON names the hook (PreToolUse on run_command|schedule|invoke_subagent, and Stop); nothing changed"
elif [ "$ACTION" = lifted ]; then
  echo "NOT WIRED, left as it is: the \"ai-management-seat-lock\" entry of $HOOKS_JSON is not the one this installer wrote (it now holds: $("$PY" -I -B "$T/wire.py" holds "$HOOKS_JSON" "$H" "$STAMP")). The user, or a session on the user's word, took it out or changed it, and only the user puts it back (the hook is proved in the real agy first):"
  echo "    $SCRIPT_DIR/$(basename "$0") --rewire"
fi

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
  # The status line's record: written for an agy ancestor only; when this installer itself runs under agy,
  # verify the written record matches the probe input, otherwise verify nothing was written.
  line="$(echo '{"conversation_title":"t","agent_state":"idle","model":{"id":"gemini-4-neon-high","effort":"high"},"terminal_width":80}' | AI_MGMT_SEAT_LOCK_DIR="$T/sl" "$PY" -I -B "$SL_DST" statusline)"
  [ -n "$line" ]
  "$PY" -I -B - "$T/sl/agy" <<'PY'
import glob, json, os, subprocess, sys
sl_dir = sys.argv[1]
def find_agy_ancestor():
    pid = os.getppid()
    for _ in range(6):
        if pid <= 1:
            break
        try:
            if os.path.isdir("/proc/self"):
                head, rest = open(f"/proc/{pid}/stat").read().rsplit(") ", 1)
                if head.split("(", 1)[1] == "agy":
                    return pid
                pid = int(rest.split()[1])
            else:
                out = subprocess.check_output(
                    ["ps", "-o", "ppid=,comm=", "-p", str(pid)], stderr=subprocess.DEVNULL
                ).decode().split(None, 1)
                if os.path.basename(out[1].strip()) == "agy":
                    return pid
                pid = int(out[0])
        except Exception:
            break
    return 0
agy_pid = find_agy_ancestor()
if agy_pid:
    rec = json.load(open(os.path.join(sl_dir, f"{agy_pid}.json"), encoding="utf-8"))
    assert rec.get("title") == "t" and rec.get("state") == "idle"
    assert rec.get("model") == "gemini-4-neon-high" and rec.get("effort") == "high"
else:
    assert not os.path.exists(sl_dir), f"unexpected seat-lock dir without agy ancestor: {glob.glob(sl_dir + '/*')}"
PY
else
  echo "note: no status line installed at $SL_DST: an agy session's live title and model are then read from its /rename history and its transcript (see agy/tools/statusline/README.md)"
fi
