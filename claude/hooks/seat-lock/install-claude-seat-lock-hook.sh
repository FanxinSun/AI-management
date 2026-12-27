#!/bin/bash
# Installs the Claude Code seat-lock hook (the user, 2026-12-06) into ~/.claude/hooks/ai-management-seat-lock.sh
# and wires it into ~/.claude/settings.json. It only adds its own two entries (PreToolUse and Stop): the guarded
# CLAUDE.md, agent-responsibility-rule.sh and every other entry are left as they are.
#
#   install-claude-seat-lock-hook.sh            writes the hook script, and wires it where it was never wired or
#                                               where its entries are still the ones this installer wrote.
#   install-claude-seat-lock-hook.sh --rewire   wires it again after an entry was taken out or changed. The user's.
#
# Entries that the user, or a session on the user's word, took out or changed are LEFT AS THEY ARE: only the user
# puts a lifted lock back (--rewire).
# Backup: ~/.claude/settings.json.bak-seat-lock, the file as it was before the last change made here.
# Exit 0 installed and tested (wired or left as it is: the last line says which), 2 usage, non-zero otherwise.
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
CLAUDE_DIR="${CLAUDE_HOME:-$HOME/.claude}"
STATE_DIR="${AI_MGMT_SEAT_LOCK_DIR:-$HOME/.ai-management/seat-lock}"
[ -f "$ENGINE" ] || { echo "missing $ENGINE" >&2; exit 1; }
mkdir -p "$CLAUDE_DIR/hooks" "$STATE_DIR"
H="$CLAUDE_DIR/hooks/ai-management-seat-lock.sh"
PY=/usr/bin/python3
[ -x "$PY" ] || PY="$(command -v python3)"

cat > "$H.partial" <<'EOF'
#!/bin/bash
# Seat locks of the manager/executor team setup (the user, 2026-12-06). Rule text:
#   @REPO@/general/rules/team-seat-locks/The_Team_Seat_Lock_Rule.md
#   pretool : PreToolUse (Bash|ScheduleWakeup|CronCreate|Skill|Monitor|RemoteTrigger). A session seated as a manager
#             (Manager, Router, Committee, MoC, CEO, CTO or Planner in the name its user gave it) puts no timer and no
#             repeated check on itself, and does no running, building or installing; with +Dirty in the name it may
#             run its on-topic jobs. Subagents and workflow agents are left alone.
#   stop    : Stop. A session with an unanswered order from a live manager reports before it stops; a manager whose
#             executors have reported gives them their next order. Each reminder comes once.
# The decisions are made by @ENGINE@
# "No objection" is said by printing nothing (Claude Code then goes on as if there were no hook). Only a refusal or
# a reminder is ever printed, and any error is "no objection".
# AI_MGMT_SEAT_LOCK_OFF=1 is the user's switch; an agent never sets it.
set -u
mode="${1:-pretool}"
input="$(cat 2>/dev/null || true)"
is_grok_caller() {
  local pid="$$" hops=0 line ppid cmd exe base
  while [ "$hops" -lt 10 ] && [ -n "$pid" ] && [ "$pid" -gt 1 ] 2>/dev/null; do
    line="$(ps -o ppid=,args= -p "$pid" 2>/dev/null | head -n 1)" || break
    line="${line#"${line%%[![:space:]]*}"}"
    ppid="${line%%[[:space:]]*}"
    cmd="${line#"$ppid"}"
    cmd="${cmd#"${cmd%%[![:space:]]*}"}"
    exe="${cmd%%[[:space:]]*}"
    base="${exe##*/}"
    case "$base" in
      claude) return 1 ;;
      grok) return 0 ;;
    esac
    case "$cmd" in
      *"@anthropic-ai/claude-code"*) return 1 ;;
      *xai-grok-agent-host*|*"/.grok/"*|*grok-agent-host*) return 0 ;;
    esac
    [ "$ppid" = "$pid" ] && break
    pid="$ppid"
    hops=$((hops + 1))
  done
  if [ "${CURSOR_VERSION:-}" = "headless" ] && [ -n "${CURSOR_PROJECT_DIR:-}" ]; then
    return 0
  fi
  if [ -n "${1:-}" ] && command -v jq >/dev/null 2>&1 && printf '%s' "$1" | jq -e '.cursor_version == "headless"' >/dev/null 2>&1; then
    return 0
  fi
  return 1
}
is_grok_caller "$input" && exit 0
ENGINE="@ENGINE@"
[ "${AI_MGMT_SEAT_LOCK_OFF:-0}" = 1 ] && exit 0
[ -f "$ENGINE" ] || exit 0
py=/usr/bin/python3
[ -x "$py" ] || py="$(command -v python3 2>/dev/null || true)"
[ -n "$py" ] || exit 0
out="$(printf '%s' "$input" | "$py" -I -B "$ENGINE" hook claude "$mode" 2>/dev/null)" || exit 0
[ -n "$out" ] && printf '%s\n' "$out"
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
denied() { jq -e '.hookSpecificOutput.permissionDecision == "deny" and (.hookSpecificOutput.permissionDecisionReason | length) > 40' >/dev/null; }
silent() { local out; out="$(cat; printf x)"; [ "$out" = x ]; }
call() { jq -n --arg t "$1" --argjson i "$2" '{tool_name:$t, tool_input:$i}'; }

call CronCreate '{"cron":"*/5 * * * *"}'               | as "e1 Committee" pretool | denied     # a timer on a manager
call CronCreate '{"cron":"*/5 * * * *"}'               | as "AI management MoC" pretool | denied # MoC is a manager
call Bash '{"command":"cd b && make -j4"}'              | as "AI management MoC" pretool | denied # MoC labour lock
call Bash '{"command":"cd b && make -j4"}'              | as "MoC+Dirty" pretool | silent         # MoC+Dirty hybrid
call ScheduleWakeup '{"delaySeconds":600}'              | as "e2 viz planner" pretool | denied   # Planner is a manager
call Bash '{"command":"cd b && make -j4"}'              | as "e1 Committee" pretool | denied     # a build
call Bash '{"command":"while true; do sleep 30; done"}' | as "Router+Dirty" pretool | denied     # a hybrid keeps the timer lock
call Bash '{"command":"cd b && make -j4"}'              | as "Router+Dirty" pretool | silent     # and may run its own job
call Bash '{"command":"git status"}'                    | as "e1 Committee" pretool | silent
call ScheduleWakeup '{"stop":true}'                     | as "e1 Committee" pretool | silent
call CronCreate '{}'                                    | as "e1 executor" pretool | silent      # an executor may set a timer
call Bash '{"command":"cd b && make -j4"}'              | as "e1 executor" pretool | silent      # and build
call CronCreate '{}'                                    | as "AI-management" pretool | silent    # no seat, no lock
jq -n '{tool_name:"CronCreate", tool_input:{}, agent_id:"a1"}' | as "e1 Committee" pretool | silent   # a subagent
call CronCreate '{}' | AI_MGMT_SEAT_LOCK_OFF=1 AI_MGMT_SEAT_LOCK_TEST_NAME="e1 Committee" "$H" pretool | silent
echo 'not json'                                         | as "e1 Committee" pretool | silent     # any error: no objection
echo '{"stop_hook_active":false}'                       | as "e1 executor" stop | silent         # nothing owed
sed "s|^ENGINE=.*|ENGINE=\"$T/none.py\"|" "$H" > "$T/h1.sh"; chmod +x "$T/h1.sh"
call CronCreate '{}' | AI_MGMT_SEAT_LOCK_TEST_NAME="e1 Committee" "$T/h1.sh" pretool | silent     # a missing engine
grep -q "deny CronCreate" "$T/decisions.log"
jq -n '{tool_name:"CronCreate",tool_input:{},cursor_version:"headless"}' | as "e1 Committee" pretool | silent
call CronCreate '{"cron":"*/5 * * * *"}' | CURSOR_VERSION=headless CURSOR_PROJECT_DIR="$T" as "e1 Committee" pretool | silent
echo "self-test passed: $H"

# ---- wiring ----
S="$CLAUDE_DIR/settings.json"
[ -f "$S" ] || echo '{}' > "$S"
STAMP="$STATE_DIR/installed-claude.sha256"
# This installer's own entries as the file holds them now, in a canonical form, and their hash.
mine_now() {
  jq -cS '
    def mine: any(.hooks[]?; (.command // "") | contains("ai-management-seat-lock.sh"));
    {PreToolUse: [.hooks.PreToolUse[]? | select(mine)], Stop: [.hooks.Stop[]? | select(mine)]}' "$1"
}
sha_now() { mine_now "$1" | "$PY" -I -B -c 'import hashlib, sys; print(hashlib.sha256(sys.stdin.buffer.read()).hexdigest())'; }
jq '
  def cmd(m): "\"$HOME/.claude/hooks/ai-management-seat-lock.sh\" " + m;
  def wired(ev; m): any((.hooks[ev] // [])[]?.hooks[]?; .command == cmd(m));
  .hooks = (.hooks // {})
  | if wired("PreToolUse"; "pretool") then . else
      .hooks.PreToolUse = ((.hooks.PreToolUse // []) + [{
        matcher: "Bash|ScheduleWakeup|CronCreate|Skill|Monitor|RemoteTrigger",
        hooks: [{type: "command", command: cmd("pretool"), timeout: 10}]}]) end
  | if wired("Stop"; "stop") then . else
      .hooks.Stop = ((.hooks.Stop // []) + [{hooks: [{type: "command", command: cmd("stop"), timeout: 15}]}]) end
' "$S" > "$S.new"
jq empty "$S.new"
# Nothing but additions: the permissions and every entry that was there are unchanged.
jq -e --slurpfile old "$S" '
  . as $new | $old[0] as $o
  | ($new.permissions == $o.permissions)
    and ([($o.hooks // {}) | to_entries[] | .key as $k | .value[] | . as $e | ($new.hooks[$k] | index($e)) != null] | all)
' "$S.new" >/dev/null || { echo "refused: the new settings would change an existing entry; $S is untouched" >&2; rm -f "$S.new"; exit 1; }

if jq -e --slurpfile old "$S" '. == $old[0]' "$S.new" >/dev/null; then
  rm -f "$S.new"
  sha_now "$S" > "$STAMP"
  echo "wired: $S names the hook (PreToolUse and Stop); nothing changed"
else
  last="$(cat "$STAMP" 2>/dev/null || true)"
  foreign=0
  if [ "$(mine_now "$S")" = '{"PreToolUse":[],"Stop":[]}' ]; then
    [ -z "$last" ] || foreign=1                   # it was wired here before, and the entries are gone
  else
    [ "$(sha_now "$S")" = "$last" ] || foreign=1  # some of the entries are there, and not as this installer left them
  fi
  if [ "$foreign" = 1 ] && [ "$REWIRE" != 1 ]; then
    rm -f "$S.new"
    echo "NOT WIRED, left as it is: the seat-lock entries of $S are not the ones this installer wrote (it now holds: $(mine_now "$S" | jq -r '[to_entries[] | select(.value | length > 0) | .key] | join(", ") | if . == "" then "nothing" else . end')). The user, or a session on the user's word, took them out or changed them, and only the user puts them back:"
    echo "    $SCRIPT_DIR/$(basename "$0") --rewire"
  else
    cp -p "$S" "$S.bak-seat-lock"
    "$PY" -I -B -c 'import os, stat, sys; os.chmod(sys.argv[2], stat.S_IMODE(os.stat(sys.argv[1]).st_mode))' "$S" "$S.new"
    mv "$S.new" "$S"
    sha_now "$S" > "$STAMP"
    echo "wired: $S now names the hook (PreToolUse and Stop); backup $S.bak-seat-lock"
  fi
fi
