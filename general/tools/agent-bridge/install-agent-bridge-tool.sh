#!/bin/bash
# Installs send_to_tty.sh and conin_inject.ps1 into ~/.claude/agy-bridge/ (backing up
# changed copies to .bak-bridge), links ~/.local/bin/send_to_tty{,.sh} to this repo's
# script, and runs syntax, dialog-guard, seat-gate and handover-gate unit tests.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
BRIDGE_DEST="${AGY_BRIDGE_HOME:-$HOME/.claude/agy-bridge}"
LOCAL_BIN="${LOCAL_BIN:-$HOME/.local/bin}"

mkdir -p "$BRIDGE_DEST" "$LOCAL_BIN"

sync_file() (
  local src="$1" dst="$2" mode="$3" staged
  [ -f "$src" ] || { echo "missing $src" >&2; exit 1; }
  # An active sender may still be reading the previous script. Rename a
  # complete file on the same filesystem so it keeps its original inode.
  staged=$(mktemp "$dst.tmp.XXXXXX")
  trap 'rm -f "$staged"' EXIT
  install -m "$mode" "$src" "$staged"
  if [ "$src" = "$SCRIPT_DIR/send_to_tty.sh" ]; then bash -n "$staged"; fi
  if [ -f "$dst" ] && ! cmp -s "$src" "$dst"; then
    cp -p "$dst" "$dst.bak-bridge"
  fi
  mv -f "$staged" "$dst"
)

sync_file "$SCRIPT_DIR/send_to_tty.sh" "$BRIDGE_DEST/send_to_tty.sh" 0755
sync_file "$SCRIPT_DIR/conin_inject.ps1" "$BRIDGE_DEST/conin_inject.ps1" 0644
sync_file "$SCRIPT_DIR/codex_auto_resume.py" "$BRIDGE_DEST/codex_auto_resume.py" 0755

ln -sfn "$SCRIPT_DIR/send_to_tty.sh" "$LOCAL_BIN/send_to_tty"
ln -sfn "$SCRIPT_DIR/send_to_tty.sh" "$LOCAL_BIN/send_to_tty.sh"
ln -sfn "$SCRIPT_DIR/codex_auto_resume.py" "$LOCAL_BIN/codex-auto-resume"
ln -sfn "$SCRIPT_DIR/codex_auto_resume.py" "$LOCAL_BIN/agy-auto-resume"
ln -sfn "$SCRIPT_DIR/codex_auto_resume.py" "$LOCAL_BIN/agy-self-recover"
ln -sfn "$SCRIPT_DIR/codex_auto_resume.py" "$LOCAL_BIN/codex_auto_resume.py"

# Pick a Python with a working sqlite3 module (e.g. macOS /usr/bin/python3 when conda's _sqlite3 is broken).
PY=""
for candidate in python3 /usr/bin/python3 python3.14 python3.13 python3.12 python3.11 python3.10 python3.9; do
  if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c 'import sqlite3' 2>/dev/null; then
    PY="$candidate"
    break
  fi
done
[ -n "$PY" ] || { echo "install-agent-bridge-tool: needs python3 with sqlite3" >&2; exit 1; }

"$PY" -B "$SCRIPT_DIR/test_codex_auto_resume.py"

bash -n "$SCRIPT_DIR/send_to_tty.sh"

# Unit-test claude_prompt_state and claude_open_dialog_of using a temporary HOME mock
tmp_home="$(mktemp -d)"
tmp_gate="$(mktemp -d)"
trap 'rm -rf "$tmp_home" "$tmp_gate"' EXIT
mkdir -p "$tmp_home/.claude/sessions" "$tmp_home/.claude/projects/test-proj"
sid="11111111-2222-3333-4444-555555555555"
printf '{"pid":999999,"sessionId":"%s"}\n' "$sid" > "$tmp_home/.claude/sessions/999999.json"
cat > "$tmp_home/.claude/projects/test-proj/${sid}.jsonl" <<'JSONL'
{"type":"assistant","message":{"id":"m1","content":[{"type":"tool_use","id":"tu1","name":"AskUserQuestion","input":{}}]}}
JSONL

HOME="$tmp_home" bash -c '
set -e
src_fn="$(sed -n "/^claude_open_dialog_of()/,/^WIN_PS=/p" "'"$SCRIPT_DIR"'/send_to_tty.sh" | sed '\''$d'\'')"
eval "$src_fn"
ps_fn="$(sed -n "/^claude_prompt_state()/,/^deliver_macos()/p" "'"$SCRIPT_DIR"'/send_to_tty.sh" | sed '\''$d'\'')"
eval "$ps_fn"

[ "$(claude_open_dialog_of 999999)" = "AskUserQuestion" ] || exit 11
cat >> "'"$tmp_home"'/.claude/projects/test-proj/'"$sid"'.jsonl" <<'\''DONE'\''
{"type":"user","message":{"role":"user","content":[{"type":"tool_result","tool_use_id":"tu1","content":"ok"}]}}
DONE
[ -z "$(claude_open_dialog_of 999999)" ] || exit 12

dialog_scr="$(printf "Header\n────────────────────────\n ❯ 1. Approve\nEnter to select · ↑/↓ to navigate · Esc to cancel\n")"
[ "$(printf "%s" "$dialog_scr" | claude_prompt_state)" = "unknown" ] || exit 13

empty_scr="$(printf "Header\n────────────────────────\n❯ \n────────────────────────\n  auto mode on\n")"
[ "$(printf "%s" "$empty_scr" | claude_prompt_state)" = "empty" ] || exit 14

text_scr="$(printf "Header\n────────────────────────\n❯ hello\n────────────────────────\n")"
[ "$(printf "%s" "$text_scr" | claude_prompt_state)" = "text" ] || exit 15
'

# Unit-test agy_prompt_state (7 layouts) and acquire_tty_lock / release_tty_lock serialization
HOME="$tmp_home" bash -c '
set -e
STATE="'"$tmp_home"'/bridge-state"
mkdir -p "$STATE"
die() { echo "die: $*" >&2; exit 1; }
agy_fn="$(sed -n "/^LOCK_HELD_DIR=/,/^deliver_linux()/p" "'"$SCRIPT_DIR"'/send_to_tty.sh" | sed '\''$d'\'')"
eval "$agy_fn"

# A comparison pasted through the Windows console must reach AGY intact.
# The sender prefix belongs inside the paste. Enter remains a separate key.
for op in "≤" "≥"; do
  msg="[from peer] [NOTICE] tolerance ${op}1e-6. End of report."
  expected=$(printf "\033[200~%s\033[201~" "$msg")
  [ "$(wt_message_text "$msg" agy "")" = "$expected" ] || exit 51
  [ "$(wt_message_text "$msg" agy 1)" = "$msg" ] || exit 52
  [ "$(wt_message_text "$msg" codex "")" = "$msg" ] || exit 53
  [ "$(wt_message_text "$msg" claude "")" = "$msg" ] || exit 54
  if wt_message_text "$msg$(printf "\033[201~")" agy "" >/dev/null; then exit 55; fi
done
plain="[from peer] [NOTICE] job complete"
[ "$(wt_message_text "$plain" agy "")" = "$plain" ] || exit 56

R="──────────────────────────────"
agy_empty="$(printf "Done\n%s\n>\n%s\n? for shortcuts\n" "$R" "$R")"
[ "$(printf "%s" "$agy_empty" | agy_prompt_state)" = "empty" ] || exit 16

agy_ph="$(printf "Mode\n%s\n> Auto mode: edits & safe commands auto-approved (shift+tab to cycle)\n%s\n? for shortcuts\n" "$R" "$R")"
[ "$(printf "%s" "$agy_ph" | agy_prompt_state)" = "empty" ] || exit 17

agy_task="$(printf "History\n%s\n>\n%s\n  ● [16:59:02] python3 train.py running\n%s\n? for shortcuts\n" "$R" "$R" "$R")"
[ "$(printf "%s" "$agy_task" | agy_prompt_state)" = "empty" ] || exit 18

agy_task_txt="$(printf "History\n%s\n> [from agy:3641] [R148A 100m PROGRESS] alive\n%s\n  ● [16:59:02] python3 train.py running\n%s\n? for shortcuts\n" "$R" "$R" "$R")"
[ "$(printf "%s" "$agy_task_txt" | agy_prompt_state "" "[from agy:3641]")" = "text" ] || exit 19

agy_wrap="$(printf "History\n%s\n> [from agy:3641] line one\n  wrapped continuation line\n%s\n? for shortcuts\n" "$R" "$R")"
[ "$(printf "%s" "$agy_wrap" | agy_prompt_state "" "[from agy:3641]")" = "text" ] || exit 20

agy_dlg="$(printf "Tool confirm\n%s\n> Allow once\nEnter to confirm · Esc to cancel\n" "$R")"
[ "$(printf "%s" "$agy_dlg" | agy_prompt_state)" = "dialog" ] || exit 26

agy_scrolled="$(printf "Log output\n%s\n  ● [17:11:43] set -o pipefail; python3 run.py running\n%s\n? for shortcuts\n" "$R" "$R")"
[ "$(printf "%s" "$agy_scrolled" | agy_prompt_state)" = "unknown" ] || exit 27

agy_lim="$(printf "Out of AI credits\n> Add AI credits\n  Not now  Wait until quota resets\nesc dismiss\n")"
[ "$(printf "%s" "$agy_lim" | agy_prompt_state)" = "limit_options" ] || exit 29

agy_lim2="$(printf "Quota limit reached\n> Upgrade your plan\n  Not now\nenter/esc dismiss\n")"
[ "$(printf "%s" "$agy_lim2" | agy_prompt_state)" = "limit_options" ] || exit 33

agy_lim_narrow="$(printf "Antigravity CLI  quota limit reached\nQuota limit reached  (Google AI Ultra)\n> Add AI credits\n  Purchase top-up credits\n  in your browser\n  Switch model\n  Continue with another\n  available model (/model)\n  Not now\n  Wait until quota\n  resets 3:51 AM\n  extra1\n  extra2\n  extra3\n  extra4\n  extra5\nKeyboard: ↑/↓ Navigate\nenter Select  esc Close\n")"
[ "$(printf "%s" "$agy_lim_narrow" | agy_prompt_state)" = "limit_options" ] || exit 35

agy_lim_lower="$(printf "Antigravity CLI  quota limit reached\n> Add AI credits\n  Not now\nKeyboard: ↑/↓ Navigate  enter Select  esc Close\n")"
[ "$(printf "%s" "$agy_lim_lower" | agy_prompt_state)" = "limit_options" ] || exit 36

agy_perm_below_quota="$(printf "Quota limit reached\n> Add AI credits\n  Not now\nAllow once\nAlways allow\nKeyboard: ↑/↓ Navigate  enter Select  esc Close\n")"
[ "$(printf "%s" "$agy_perm_below_quota" | agy_prompt_state)" = "dialog" ] || exit 37

agy_lim_scroll="$(printf "Out of AI credits\n> Add AI credits\n  Not now\n%s\n>\n%s\n? for shortcuts\n" "$R" "$R")"
[ "$(printf "%s" "$agy_lim_scroll" | agy_prompt_state)" = "empty" ] || exit 34

agy_cred="$(printf "Error ID: abc\n%s\n> /credits\n%s\n? for shortcuts\n" "$R" "$R")"
[ "$(printf "%s" "$agy_cred" | agy_prompt_state)" = "prefill_credits" ] || exit 30

agy_esc="$(printf "Modal\n%s\nesc to dismiss\n" "$R")"
[ "$(printf "%s" "$agy_esc" | agy_prompt_state)" = "dialog" ] || exit 31

agy_esc_close="$(printf "Usage panel\n%s\nesc Close\n" "$R")"
[ "$(printf "%s" "$agy_esc_close" | agy_prompt_state)" = "dialog" ] || exit 43

agy_usage="$(printf "GEMINI MODELS\n  Models within this group: Gemini 4 Neon, Gemini 4 Hydrogen\n  Weekly Limit Remaining\n    [░░░░░░░░] 12.00%%\n  Five Hour Limit Remaining\n    Disabled: You have hit your weekly limit\n  Within each group, models share a weekly limit and a 5-hour limit.\n  ↑/↓ Scroll · pgup/pgdown Page · ctrl+end Bottom · ctrl+home Top · esc Close\n? for shortcuts   auto · Gemini 4 Hydrogen (High) · high  ● STOPPED  e1 executor\n")"
[ "$(printf "%s" "$agy_usage" | agy_prompt_state)" = "usage_panel" ] || exit 44

agy_usage_narrow="$(printf "CLAUDE AND GPT MODELS\n  Weekly Limit Remaining 0.00%%\n  ↑/↓ Scroll · pgup/pgdown Page\n  ctrl+end Bottom · ctrl+home Top\n  esc Close\n? for shortcuts  STOPPED\n")"
[ "$(printf "%s" "$agy_usage_narrow" | agy_prompt_state)" = "usage_panel" ] || exit 45

agy_usage_models_quota="$(printf "Models & Quota\n  Remaining AI Credits: 100\n%s\n  esc Close\n" "$R")"
[ "$(printf "%s" "$agy_usage_models_quota" | agy_prompt_state)" = "usage_panel" ] || exit 46

agy_usage_perm="$(printf "GEMINI MODELS\n  Weekly Limit Remaining 0.00%%\nAllow once\nAlways allow\n  ↑/↓ Scroll · pgup/pgdown Page · ctrl+end Bottom · ctrl+home Top · esc Close\n")"
[ "$(printf "%s" "$agy_usage_perm" | agy_prompt_state)" = "dialog" ] || exit 47

agy_usage_hist="$(printf "GEMINI MODELS\n  Weekly Limit Remaining 0.00%%\n  ↑/↓ Scroll · pgup/pgdown Page · ctrl+end Bottom · ctrl+home Top · esc Close\n%s\n>\n%s\n? for shortcuts\n" "$R" "$R")"
[ "$(printf "%s" "$agy_usage_hist" | agy_prompt_state)" = "empty" ] || exit 48

agy_post="$(printf "⚠ Your AI credits balance is too low to continue.\nAdd AI credits:\nhttps://antigravity.google/g1-credits?utm_source=antigravity\nargon_insufficient_credits_add_credits&email=a\nError ID: 9fc538d6-ace5-4da3-8004-7a674203ab6a-2162-2008\n%s\n>\n%s\n? for shortcuts\n" "$R" "$R")"
[ "$(printf "%s" "$agy_post" | agy_prompt_state)" = "empty" ] || exit 32

# Mocked deliver_macos test: limit_options sends \e[27u\e, then delivers message with (closed limit panel)
dm_fn="$(sed -n "/^deliver_macos()/,/^acquire_tty_lock /p" "'"$SCRIPT_DIR"'/send_to_tty.sh" | sed '\''$d'\'')"
eval "$dm_fn"
MOCK_CALLS="'"$tmp_home"'/mock_macos_calls.log"
: > "$MOCK_CALLS"
MOCK_STAGE=0
macos_tab_history() {
  if [ "$MOCK_STAGE" -eq 0 ]; then
    printf "Quota limit reached\n> Upgrade your plan\n  Not now\nenter/esc dismiss\n"
  else
    printf "History\n%s\n>\n%s\n? for shortcuts\n" "$R" "$R"
  fi
}
macos_do_script() {
  printf "%s\n" "$2" >> "$MOCK_CALLS"
  MOCK_STAGE=1
  echo "ok"
}
mock_res=$(deliver_macos "ttys099" "[from agy-auto-resume] resume now" 1 0 9999 agy)
[ "$mock_res" = "sent+enter to /dev/ttys099 (closed limit panel)" ] || { echo "unexpected mock_res=$mock_res"; exit 35; }
grep -Fq $'\''\e[27u\e'\'' "$MOCK_CALLS" || { echo "missing CSI-u dismiss in $MOCK_CALLS"; exit 36; }

# Mocked deliver_macos test: usage_panel sends \e[27u\e, then delivers message with (closed /usage panel)
: > "$MOCK_CALLS"
MOCK_STAGE=0
macos_tab_history() {
  if [ "$MOCK_STAGE" -eq 0 ]; then
    printf "GEMINI MODELS\n  Weekly Limit Remaining 12.00%%\n  ↑/↓ Scroll · pgup/pgdown Page · ctrl+end Bottom · ctrl+home Top · esc Close\n? for shortcuts  STOPPED\n"
  else
    printf "History\n%s\n>\n%s\n? for shortcuts\n" "$R" "$R"
  fi
}
mock_res_u=$(deliver_macos "ttys099" "[from worker] done" 1 0 9999 agy)
[ "$mock_res_u" = "sent+enter to /dev/ttys099 (closed /usage panel)" ] || { echo "unexpected mock_res_u=$mock_res_u"; exit 49; }
grep -Fq $'\''\e[27u\e'\'' "$MOCK_CALLS" || { echo "missing CSI-u usage dismiss in $MOCK_CALLS"; exit 50; }

# Concurrent lock serialization test on same fake TTY. Wall-clock stamps: on macOS (Python 3.9) time.monotonic()
# starts near 0 in every process, so it cannot order two processes (2026-12-09).
LOCK_LOG="'"$tmp_home"'/lock_times.log"
run_locked() {
  local id=$1
  acquire_tty_lock "pts/999"
  python3 -c "import time; print(f\"START $id {time.time():.6f}\")" >> "$LOCK_LOG"
  sleep 0.35
  python3 -c "import time; print(f\"END $id {time.time():.6f}\")" >> "$LOCK_LOG"
  release_tty_lock
}
run_locked w1 &
p1=$!
run_locked w2 &
p2=$!
wait "$p1" "$p2"
python3 - "$LOCK_LOG" <<'\''PY'\''
import sys
rows = [l.split() for l in open(sys.argv[1]).read().strip().splitlines()]
assert len(rows) == 4, rows
# Must strictly alternate START X, END X, START Y, END Y with END(first) <= START(second)
assert rows[0][0] == "START" and rows[1][0] == "END" and rows[0][1] == rows[1][1], rows
assert rows[2][0] == "START" and rows[3][0] == "END" and rows[2][1] == rows[3][1], rows
assert rows[0][1] != rows[2][1], rows
assert float(rows[1][2]) <= float(rows[2][2]), rows
PY
'

if [ -x /mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe ]; then
  ps_out="$(BRIDGE_SELFTEST=1 WSLENV=BRIDGE_SELFTEST /mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "$(wslpath -w "$SCRIPT_DIR/conin_inject.ps1")" </dev/null 2>&1 | tr -d '\r')"
  printf '%s\n' "$ps_out" | grep -q "CONIN_SELFTEST:PASS" || { echo "conin_inject selftest failed: $ps_out" >&2; exit 28; }
fi

# The seat gate (general/tools/seat-lock/): the function finds its engine, and lets through a script sender, a
# --raw send, the user's switch and two processes that are no agent sessions.
bash -c '
set -e
die2() { echo "refused: $*" >&2; exit 2; }
eval "$(sed -n "/^seat_engine()/,/^# ---- delivery ----/p" "$0" | sed '\''$d'\'')"
[ -f "$(seat_engine)" ] || exit 21
RAW="" BRIDGE_FORCE_DISPATCH=""; enforce_seat_gate "" 1 || exit 22
RAW=1; enforce_seat_gate 1 1 || exit 23
RAW="" BRIDGE_FORCE_DISPATCH=1; enforce_seat_gate 1 1 || exit 24
BRIDGE_FORCE_DISPATCH=""; enforce_seat_gate 1 1 || exit 25
' "$SCRIPT_DIR/send_to_tty.sh"

# The handover gate (The User's Words Rule; general/tools/handover-lint/check_spec.py --gate-message): the
# function finds its linter. With a stub seat engine that answers "manager" it emits an advisory warning (exit 0,
# citing BEYOND_WORDS_MISSING) for a message that names a fresh handover without the user's words, and stays
# silent on one that names a handover in the rule's form.
# A sender without a manager's seat, a script sender, a --raw send, the user's switch and a message that names no
# .md file also pass cleanly.
cat > "$tmp_gate/seat_stub.py" <<'PY'
import os
print("stub (stub pid 1)  seat=%s (from stub)" % os.environ.get("STUB_SEAT", "-"))
PY
printf '# Handover: a test\n\nDo the work.\n' > "$tmp_gate/HANDOVER_bad.md"
printf '# Handover: a test\n\n**The user'"'"'s words:** none; this clean-up is the manager'"'"'s own decision.\n\n**Beyond the user'"'"'s words:** nothing\n' > "$tmp_gate/HANDOVER_ok.md"
STUB="$tmp_gate/seat_stub.py" GATE_DIR="$tmp_gate" bash -c '
set -e
eval "$(sed -n "/^handover_linter()/,/^# ---- delivery ----/p" "$0" | sed '\''$d'\'')"
seat_engine() { echo "$STUB"; }
[ -f "$(handover_linter)" ] || exit 31
RAW="" BRIDGE_FORCE_DISPATCH=""
export STUB_SEAT=manager
rc=0; ( enforce_handover_gate 1 "carry out $GATE_DIR/HANDOVER_bad.md" ) 2>/dev/null || rc=$?
[ "$rc" = 0 ] || exit 32
( enforce_handover_gate 1 "carry out $GATE_DIR/HANDOVER_bad.md" ) 2>&1 | grep -q "BEYOND_WORDS_MISSING" || exit 33
enforce_handover_gate 1 "carry out $GATE_DIR/HANDOVER_ok.md" || exit 34
enforce_handover_gate 1 "no file is named in this message" || exit 35
enforce_handover_gate "" "carry out $GATE_DIR/HANDOVER_bad.md" || exit 36
RAW=1; enforce_handover_gate 1 "carry out $GATE_DIR/HANDOVER_bad.md" || exit 37
RAW="" BRIDGE_FORCE_DISPATCH=1; enforce_handover_gate 1 "carry out $GATE_DIR/HANDOVER_bad.md" || exit 38
BRIDGE_FORCE_DISPATCH=""
export STUB_SEAT=manager+dirty
rc=0; ( enforce_handover_gate 1 "carry out $GATE_DIR/HANDOVER_bad.md" ) 2>/dev/null || rc=$?
[ "$rc" = 0 ] || exit 39
( enforce_handover_gate 1 "carry out $GATE_DIR/HANDOVER_bad.md" ) 2>&1 | grep -q "BEYOND_WORDS_MISSING" || exit 42
export STUB_SEAT=executor; enforce_handover_gate 1 "my report on $GATE_DIR/HANDOVER_bad.md" || exit 40
export STUB_SEAT=-; enforce_handover_gate 1 "see $GATE_DIR/HANDOVER_bad.md" || exit 41
' "$SCRIPT_DIR/send_to_tty.sh"

echo "installed bridge tools to $BRIDGE_DEST and linked $LOCAL_BIN/send_to_tty{,.sh}; self-tests passed"
