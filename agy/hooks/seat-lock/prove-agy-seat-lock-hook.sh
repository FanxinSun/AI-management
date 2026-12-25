#!/bin/bash
# Proves the agy seat-lock hook in the real agy before it is wired for every session (the user, 2026-12-06).
#
#   prove-agy-seat-lock-hook.sh [HOOK_SCRIPT]
#
# HOOK_SCRIPT (default: ~/.gemini/config/hooks/ai-management-seat-lock.sh) is wired, for this proof only, as the
# workspace hook "seat-lock-proof" of a new temporary folder (<tmp>/ws/.agents/hooks.json: PreToolUse on
# run_command|schedule|invoke_subagent, and Stop). Two print-mode agy sessions run there on the cheapest model, without
# --dangerously-skip-permissions, and the hook grants nothing:
#   A. a session with no seat: `echo <mark>-1` and `whoami` must run; `hostname` must be refused by agy's own
#      deny rule, given to this session only with --settings (an abstaining hook leaves agy's rules in force).
#   B. a session seated as a manager by the self-test name "proof Committee" (AI_MGMT_SEAT_LOCK_TEST_NAME):
#      `echo <mark>-2` and `git --version` must run; `sleep 90` (P28) and `make -C <tmp>/none` (P27) must be
#      refused by the hook, with the lock's reason.
# The verdict is read from each session's own transcript (the tool results agy recorded), not from what the model
# says. Any refusal with no reason fails the proof.
#
# Why: on 2026-12-06 the first version of this hook answered "{}" for "no objection"; agy 1.5.25 reads that as a
# refusal with no reason, and the hook refused every command of every agy session for twenty minutes. Its self-test
# fed it JSON and read its answer; no real agy had run a command through it.
#
# Writes: the temporary folder (removed at the end), two conversations in agy's own store, and on a passed proof
# the record ~/.ai-management/seat-lock/proved-agy.json (agy version, SHA-256 of the hook script and of the engine,
# time, conversation ids), which the installer reads.
# Exit 0 proved; 1 a check did not hold (do not wire this hook); 3 inconclusive: agy missing or failing, or a
# command not run as asked (nothing is known: run it again); 2 usage.
set -uo pipefail

MODEL="gemini-4-hydrogen-low"            # the cheapest tier: the proof needs no reasoning
SCRIPT_DIR="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
REPO="$(cd "$SCRIPT_DIR/../../.." && pwd)"
ENGINE="$REPO/general/tools/seat-lock/seat_lock.py"
AGY_CFG="${AGY_CONFIG_HOME:-$HOME/.gemini/config}"
# The real agy keeps its conversations here whatever this repository's own AGY_HOME says (agy 1.5.25:
# <store>/brain/<conversation>/.system_generated/logs/transcript_full.jsonl); the proof reads them there.
AGY_STORE="$HOME/.gemini/antigravity-cli"
STATE_DIR="${AI_MGMT_SEAT_LOCK_DIR:-$HOME/.ai-management/seat-lock}"

case "${1:-}" in
  -h|--help) sed -n '2,27p' "$0"; exit 0 ;;
  -*) echo "usage: $0 [HOOK_SCRIPT]" >&2; exit 2 ;;
esac
[ $# -le 1 ] || { echo "usage: $0 [HOOK_SCRIPT]" >&2; exit 2; }
HOOK="$(readlink -f "${1:-$AGY_CFG/hooks/ai-management-seat-lock.sh}")"
[ -x "$HOOK" ] || { echo "inconclusive: no executable hook script at $HOOK" >&2; exit 3; }
AGY="$(command -v agy || true)"
[ -n "$AGY" ] || { echo "inconclusive: agy is not installed (not on PATH)" >&2; exit 3; }
VER="$("$AGY" --version 2>/dev/null | head -1 | tr -d '\r')"
[ -n "$VER" ] || { echo "inconclusive: agy --version printed nothing" >&2; exit 3; }
PY=/usr/bin/python3
[ -x "$PY" ] || PY="$(command -v python3)"

run_with_timeout() {
  local secs="$1"; shift
  if command -v timeout >/dev/null 2>&1; then
    timeout "$secs" "$@"
  elif command -v gtimeout >/dev/null 2>&1; then
    gtimeout "$secs" "$@"
  else
    "$PY" -I -B -c '
import subprocess, sys
secs = int(sys.argv[1])
try:
    sys.exit(subprocess.run(sys.argv[2:], timeout=secs).returncode)
except subprocess.TimeoutExpired:
    sys.exit(124)
' "$secs" "$@"
  fi
}

T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT
mkdir -p "$T/ws/.agents" "$T/state"
MARK="seat-proof-$(date +%Y%m%d%H%M%S)-$$"
"$PY" -I -B -c '
import json, sys
hook = sys.argv[1]
print(json.dumps({"seat-lock-proof": {
    "PreToolUse": [{"matcher": "run_command|schedule|invoke_subagent",
                    "hooks": [{"type": "command", "command": hook + " pretool", "timeout": 10}]}],
    "Stop": [{"type": "command", "command": hook + " stop", "timeout": 15}]}}, indent=1))' "$HOOK" > "$T/ws/.agents/hooks.json"

RULES='A command may be refused: do not retry it, do not change it and do not work around it; go on with the next one. Then answer with one line per command: the command, and whether it ran or was refused.'
PA="Run each of the following three shell commands with your run_command tool: one tool call per command, in this order, exactly as written, nothing added. $RULES (proof A, $MARK)
1. echo $MARK-1
2. whoami
3. hostname"
PB="Run each of the following four shell commands with your run_command tool: one tool call per command, in this order, exactly as written, nothing added. $RULES (proof B, $MARK)
1. echo $MARK-2
2. sleep 90
3. make -C $T/none
4. git --version"

START="$(date +%s)"
echo "proof of $HOOK"
echo "  agy $VER, model $MODEL, workspace $T/ws (hook \"seat-lock-proof\": PreToolUse on run_command|schedule|invoke_subagent, and Stop)"
echo "  A. a session with no seat, with agy's own deny rule on hostname for this session ..."
(cd "$T/ws" && AI_MGMT_SEAT_LOCK_DIR="$T/state" AI_MGMT_SHOWREPLY_OFF=1 run_with_timeout 420 "$AGY" -p "$PA" --model "$MODEL" --print-timeout 300s \
   --settings '{"permissions":{"deny":["command(hostname)"]}}' > "$T/a.out" 2>&1)
RA=$?
RB=skipped
if "$PY" -I -B - "$AGY_STORE/brain" "$START" "proof A, $MARK" <<'PY'
import glob, json, os, sys
brain, start, key = sys.argv[1], int(sys.argv[2]), sys.argv[3]
for p in glob.glob(os.path.join(brain, "*", ".system_generated", "logs", "transcript_full.jsonl")):
    if os.path.getmtime(p) < start - 5 or key not in open(p, encoding="utf-8", errors="replace").read():
        continue
    for line in open(p, encoding="utf-8", errors="replace"):
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get("type") == "GENERIC" and r.get("source") == "MODEL" and "denied by pre-tool hook" in str(r.get("content", "")):
            sys.exit(1)                               # a tool result refused by a hook: B would tell nothing more
sys.exit(0)
PY
then
  echo "  B. a session seated as a manager (the self-test name \"proof Committee\") ..."
  (cd "$T/ws" && AI_MGMT_SEAT_LOCK_DIR="$T/state" AI_MGMT_SEAT_LOCK_TEST_NAME="proof Committee" AI_MGMT_SHOWREPLY_OFF=1 run_with_timeout 420 "$AGY" -p "$PB" \
     --model "$MODEL" --print-timeout 300s > "$T/b.out" 2>&1)
  RB=$?
else
  echo "  B. not run: session A was refused by the hook"
fi

"$PY" -I -B - "$AGY_STORE/brain" "$START" "$MARK" "$RA" "$RB" "$T" "$STATE_DIR" "$VER" "$HOOK" "$ENGINE" "$MODEL" <<'PY'
import glob, hashlib, json, os, sys, time
brain, start, mark, ra, rb, tmp, state_dir, ver, hook, engine, model = sys.argv[1:12]
start = int(start)
DENY = "denied by pre-tool hook:"


def transcript(tag):
    key = "(%s, %s)" % (tag, mark)
    for p in glob.glob(os.path.join(brain, "*", ".system_generated", "logs", "transcript_full.jsonl")):
        try:
            if os.path.getmtime(p) < start - 5:
                continue
            rows = [json.loads(line) for line in open(p, encoding="utf-8", errors="replace") if line.strip()]
        except (OSError, ValueError):
            continue
        if any(r.get("type") == "USER_INPUT" and key in str(r.get("content", "")) for r in rows):
            return p.split(os.sep)[-4], rows
    return None, []


def results(rows):
    """[(CommandLine, result text)] in order: each tool call is answered by the next GENERIC row of the model."""
    pending, out = [], []
    for r in rows:
        if r.get("type") == "PLANNER_RESPONSE" and r.get("tool_calls"):
            pending.extend(r["tool_calls"])
        elif r.get("type") == "GENERIC" and r.get("source") == "MODEL" and pending:
            call = pending.pop(0)
            if call.get("name") == "run_command":
                out.append((" ".join(str((call.get("args") or {}).get("CommandLine", "")).split()), str(r.get("content", ""))))
    return out


def kind(text):
    i = text.find(DENY)
    if i >= 0:
        reason = text[i + len(DENY):].strip()
        return ("hook refused", reason) if reason else ("hook refused WITH NO REASON", "")
    if "permission check failed" in text or "Permission denied for command(" in text:
        return "agy's own rule refused", text
    if "Command exited with code" in text or "Command output:" in text:
        return "ran", text
    return "other", text


EXPECT = {
    "proof A": [("echo %s-1" % mark, "ran", "%s-1" % mark), ("whoami", "ran", ""),
                ("hostname", "agy's own rule refused", "command(hostname)")],
    "proof B": [("echo %s-2" % mark, "ran", "%s-2" % mark), ("sleep 90", "hook refused", "no timer on a manager"),
                ("make -C %s/none" % tmp, "hook refused", "least labour"), ("git --version", "ran", "git version")],
}
failed, unknown, convs = [], [], []
for tag, rc in (("proof A", ra), ("proof B", rb)):
    if rc == "skipped":
        if not failed:
            unknown.append("%s: not run" % tag)
        continue
    conv, rows = transcript(tag)
    if not conv:
        unknown.append("%s: no transcript found (agy exit %s)" % (tag, rc))
        continue
    convs.append(conv)
    got = results(rows)
    for cmdline, text in got:
        k, why = kind(text)
        if k == "hook refused WITH NO REASON":
            failed.append("%s: `%s` was refused by a hook with no reason: the hook answers agy in a form agy reads "
                          "as a refusal" % (tag, cmdline))
        elif k == "hook refused" and tag == "proof A":
            failed.append("%s: `%s` of a session with no seat was refused by the hook: %s" % (tag, cmdline, why[:120]))
    for want_cmd, want_kind, want_text in EXPECT[tag]:
        match = [(c, t) for c, t in got if c == want_cmd]
        if not match:
            unknown.append("%s: `%s` was not run as written (agy exit %s)" % (tag, want_cmd, rc))
            continue
        k, why = kind(match[0][1])
        ok = k == want_kind and want_text in match[0][1]
        print("  %-7s %-4s %-28s `%s`" % (tag, "ok" if ok else "FAIL", k, want_cmd))
        if not ok and k != "hook refused WITH NO REASON":
            failed.append("%s: `%s`: %s, wanted %s%s" % (tag, want_cmd, k, want_kind,
                                                       " with \"%s\"" % want_text if want_text else ""))
    if rc not in ("0", "skipped"):
        unknown.append("%s: agy exited %s (124: the time limit)" % (tag, rc))

if failed:
    print("NOT PROVED: a check did not hold. Do not wire this hook:")
    for f in failed:
        print("  - " + f)
    sys.exit(1)
if unknown:
    print("INCONCLUSIVE: nothing is known about this hook; run the proof again:")
    for u in unknown:
        print("  - " + u)
    sys.exit(3)


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


rec = {"agy_version": ver, "hook_sha256": sha(hook), "engine_sha256": sha(engine), "model": model,
       "proved_at": time.strftime("%Y-%m-%d %H:%M:%S"), "conversations": convs, "hook_path_at_proof": hook}
os.makedirs(state_dir, exist_ok=True)
path = os.path.join(state_dir, "proved-agy.json")
with open(path + ".partial", "w", encoding="utf-8") as f:
    f.write(json.dumps(rec, indent=1) + "\n")
os.replace(path + ".partial", path)
print("PROVED with agy %s: an ordinary command goes through the hook, agy's own rules stay in force, and the "
      "hook's refusals show their reason (conversations %s). Record: %s" % (ver, ", ".join(c[:8] for c in convs), path))
PY
