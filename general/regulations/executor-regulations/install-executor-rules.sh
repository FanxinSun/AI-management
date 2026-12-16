#!/bin/bash
# Installs the executor rules and the planner rules (The_Executor_Regulations.md, Parts A and B, short forms) for
# agy, Codex, Claude Code, and Gemini CLI. The rules bind the seat, whatever the brand, so every brand gets both blocks.
#
# Usage:
#   install-executor-rules.sh --agy-browser   only the agy browser rule, before the native instruction cutoff
#   install-executor-rules.sh                 agy global rules + Gemini CLI global rules/skills + Codex & Claude Code & shared skills; no guarded file is touched
#   install-executor-rules.sh --codex-policy  only: a short pointer to the two skills in the Codex global policy
#
# What it writes:
#   agy:   two marked sections in ~/.gemini/config/AGENTS.md (agy's global rules; AGY_CONFIG_HOME overrides the dir):
#          the executor rules and the planner rules
#   Codex: the skills ${CODEX_HOME:-~/.codex}/skills/executor-rules/SKILL.md and .../planner-rules/SKILL.md
#   Claude Code: the skills ${CLAUDE_HOME:-~/.claude}/skills/executor-rules/SKILL.md and .../planner-rules/SKILL.md
#          (loaded by their descriptions when a session acts as an executor or sits in the planner's seat; a
#          handover should still carry HANDOVER_RULES.md)
#   --codex-policy: a marked pointer to both skills in ${CODEX_HOME:-~/.codex}/AGENTS.md
#
# ~/.codex/AGENTS.md is guarded by the user's Codex policy: only the user changes it, even when the user asks an
# agent to. So --codex-policy asks for a word typed at the terminal and refuses without one. Run it yourself, in an
# ordinary terminal tab. Agents must not run it, or feed it input.
#
# Idempotent: a re-run replaces each marked section with the current text, keeps everything else, and leaves a
# .bak-executor-rules copy of any file it changes (the file as it was before the run). Works on Linux/WSL and macOS
# (needs bash and python3).
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
REPO="$(cd "$SCRIPT_DIR/../../.." && pwd)"
BLOCK="$SCRIPT_DIR/EXECUTOR_RULES_BLOCK.md"
PLANNER_BLOCK="$SCRIPT_DIR/PLANNER_RULES_BLOCK.md"
AGY_RULES="${AGY_CONFIG_HOME:-$HOME/.gemini/config}/AGENTS.md"
GEMINI_ROOT="${GEMINI_HOME:-$HOME/.gemini}"
GEMINI_RULES="$GEMINI_ROOT/GEMINI.md"
AGENTS_SKILLS_ROOT="${AGENTS_SKILLS_HOME:-$HOME/.agents/skills}"
CODEX_ROOT="${CODEX_HOME:-$HOME/.codex}"
CLAUDE_ROOT="${CLAUDE_HOME:-$HOME/.claude}"
SKILL="$CODEX_ROOT/skills/executor-rules/SKILL.md"
PLANNER_SKILL="$CODEX_ROOT/skills/planner-rules/SKILL.md"
CLAUDE_SKILL="$CLAUDE_ROOT/skills/executor-rules/SKILL.md"
CLAUDE_PLANNER_SKILL="$CLAUDE_ROOT/skills/planner-rules/SKILL.md"
GEMINI_SKILL="$GEMINI_ROOT/skills/executor-rules/SKILL.md"
GEMINI_PLANNER_SKILL="$GEMINI_ROOT/skills/planner-rules/SKILL.md"
SHARED_SKILL="$AGENTS_SKILLS_ROOT/executor-rules/SKILL.md"
SHARED_PLANNER_SKILL="$AGENTS_SKILLS_ROOT/planner-rules/SKILL.md"
CODEX_POLICY="$CODEX_ROOT/AGENTS.md"
BEGIN='<!-- BEGIN executor-rules (AI-management/executor-rules) -->'
END='<!-- END executor-rules -->'
PLANNER_BEGIN='<!-- BEGIN planner-rules (AI-management/executor-rules) -->'
PLANNER_END='<!-- END planner-rules -->'
DESCRIPTION='Rules for carrying out a handover from a manager session as its executor. No made-up facts (copy or delete), apply given lists exactly, stop on anything unclear, keep what was already accepted, log every job, report commands as they ran. Use whenever you start, continue or report on a handover, a manager nudge, or any task where another session decides and you do the hands-on work.'
PLANNER_DESCRIPTION='Rules for the planner seat: a Manager, Router, Committee, MoC, CEO, CTO or Planner session that plans, orders and judges while an executor session or workflow agents do the hands-on work. Accept no claim without its check, read the sender of a bridge line and the files of the script before acting on it, let a correction by the user come first, prove what you hand out, hand over data and not judgment, ask approvals in plain text, use colab-acct/colab CLI (dual Google AI accounts) / gcp-cpu-ctl for cloud compute and preserve designated cloud targets. Use whenever you write a handover or a nudge, review the report of an executor, give a verdict, relay an approval, or tell sessions of a rules change.'
BACKED_UP=""
BACKUP_SUFFIX=bak-executor-rules

[ -f "$BLOCK" ] || { echo "missing $BLOCK" >&2; exit 1; }
[ -f "$PLANNER_BLOCK" ] || { echo "missing $PLANNER_BLOCK" >&2; exit 1; }

# backup_once FILE: keep the file as it was before this run (one copy per run, however many sections change).
backup_once() {
  case "$BACKED_UP" in *"|$1|"*) return ;; esac
  cp -p "$1" "$1.$BACKUP_SUFFIX"
  BACKED_UP="$BACKED_UP|$1|"
}

# upsert TARGET SECTION_FILE BEGIN END: replace the marked section in TARGET, or append it.
upsert() {
  local target="$1" section="$2" begin="$3" end="$4" tmp name
  name="${begin#<!-- BEGIN }"; name="${name%% *}"
  mkdir -p "$(dirname "$target")"
  [ -f "$target" ] || : > "$target"
  tmp="$(mktemp)"
  python3 -I - "$target" "$section" "$begin" "$end" "${5:-append}" > "$tmp" <<'PY'
import pathlib, sys
target, section_file, begin, end = sys.argv[1:5]
text = pathlib.Path(target).read_text()
section = f"{begin}\n{pathlib.Path(section_file).read_text().rstrip()}\n{end}"
if sys.argv[5] == "first":
    if text.count(begin) != text.count(end) or text.count(begin) > 1 or (end in text and text.index(end) < text.index(begin)):
        sys.exit(f"refused: {target} has malformed browser markers")
    if begin in text:
        head, rest = text.split(begin, 1)
        tail = rest.split(end, 1)[1]
        text = head + (tail[2:] if tail.startswith("\n\n") else tail)
    out = section + "\n\n" + text
    if len(section.encode()) > 24000:
        sys.exit("agy browser rule exceeds the native rule limit")
elif begin in text:
    head, rest = text.split(begin, 1)
    if end not in rest:
        sys.exit(f"refused: {target} has the begin marker but no end marker")
    out = head + section + rest.split(end, 1)[1]      # what follows the section stays as it is
else:
    sep = "" if not text.strip() else ("\n" if text.endswith("\n") else "\n\n")
    out = text + sep + section + "\n"
sys.stdout.write(out)
PY
  if cmp -s "$tmp" "$target"; then
    rm -f "$tmp"; echo "unchanged: $target ($name)"; return
  fi
  [ -s "$target" ] && backup_once "$target"
  cat "$tmp" > "$target"   # keeps the file's mode and owner
  rm -f "$tmp"
  grep -qF "$begin" "$target"
  echo "installed into $target ($name)"
}

# install_skill DEST LABEL NAME DESCRIPTION BLOCK_FILE: write the block as a skill file (frontmatter + block).
install_skill() {
  local dest="$1" label="$2" name="$3" description="$4" block="$5" tmp
  tmp="$(mktemp)"
  { printf -- '---\nname: %s\ndescription: "%s"\n---\n\n' "$name" "$description"; cat "$block"; } > "$tmp"
  mkdir -p "$(dirname "$dest")"
  if [ -f "$dest" ] && cmp -s "$tmp" "$dest"; then
    rm -f "$tmp"; echo "unchanged: $dest"; return
  fi
  [ -f "$dest" ] && cp -p "$dest" "$dest.bak-executor-rules"
  install -m 0644 "$tmp" "$dest"
  rm -f "$tmp"
  echo "installed $label skill: $dest"
}

if [ "${1:-}" = "--codex-policy" ]; then
  [ -f "$SKILL" ] && [ -f "$PLANNER_SKILL" ] || { echo "install the skills first: run this script without options" >&2; exit 1; }
  if ! { exec 3</dev/tty; } 2>/dev/null; then
    echo "refused: --codex-policy needs an interactive terminal; run it yourself in a terminal tab" >&2
    exit 1
  fi
  echo "This adds a short pointer to the executor-rules and planner-rules skills to the guarded Codex policy $CODEX_POLICY."
  printf 'Type INSTALL to go ahead: ' > /dev/tty
  read -r answer <&3 || answer=""
  exec 3<&-
  [ "$answer" = "INSTALL" ] || { echo "cancelled" >&2; exit 1; }
  pointer="$(mktemp)"
  cat > "$pointer" <<'EOF'
## Executor and planner rules

Whenever you act as an executor (you carry out a handover or a manager's nudge), load the `executor-rules` skill
(`~/.codex/skills/executor-rules/SKILL.md`) before the first task, and follow it for the whole job. Whenever you sit
in the planner's seat (your user made this session a manager), load the `planner-rules` skill
(`~/.codex/skills/planner-rules/SKILL.md`) before you plan, order or judge. Their rules add to this policy and never
relax it. Full text: `~/AI-management/general/regulations/executor-regulations/The_Executor_Regulations.md`.
EOF
  upsert "$CODEX_POLICY" "$pointer" "$BEGIN" "$END"
  rm -f "$pointer"
  exit 0
fi

if [ "$#" -eq 1 ] && [ "$1" = "--agy-browser" ]; then
  BACKUP_SUFFIX=bak-agy-browser
elif [ "$#" -ne 0 ]; then
  echo "usage: $0 [--codex-policy|--agy-browser]" >&2
  exit 2
fi
# strip_exact_section TARGET SECTION_FILE BEGIN END: remove BEGIN..END from TARGET only if its exact text matches SECTION_FILE.
strip_exact_section() {
  local target="$1" section_file="$2" begin="$3" end="$4" tmp name
  [ -f "$target" ] || return 0
  name="${begin#<!-- BEGIN }"; name="${name%% *}"
  tmp="$(mktemp)"
  python3 -I - "$target" "$section_file" "$begin" "$end" > "$tmp" <<'PY'
import pathlib, sys
target, section_file, begin, end = sys.argv[1:5]
text = pathlib.Path(target).read_text()
if begin not in text:
    sys.stdout.write(text)
    sys.exit(0)
head, rest = text.split(begin, 1)
if end not in rest:
    sys.exit(f"refused: {target} has the begin marker {begin} but no end marker")
body, tail = rest.split(end, 1)
actual_section = f"{begin}{body}{end}"
expected_section = f"{begin}\n{pathlib.Path(section_file).read_text().rstrip()}\n{end}"
if actual_section.strip() != expected_section.strip():
    # Unique or customized block with no exact active equivalent: preserve intact.
    sys.stdout.write(text)
    sys.exit(0)
h = head.rstrip()
t = tail.lstrip("\n")
if h and t:
    out = h + "\n\n" + t
elif h:
    out = h + "\n"
else:
    out = t
sys.stdout.write(out)
PY
  if cmp -s "$tmp" "$target"; then
    rm -f "$tmp"; echo "unchanged: $target ($name)"; return
  fi
  [ -s "$target" ] && backup_once "$target"
  cat "$tmp" > "$target"
  rm -f "$tmp"
  echo "deduplicated $target (removed exact duplicate $name)"
}

BROWSER_BEGIN='<!-- BEGIN agy-browser (AI-management/agy/rules/browser) -->'
BROWSER_END='<!-- END agy-browser -->'
AGY_EXTRA_RULES="${AGY_CONFIG_HOME:-$HOME/.gemini/config}/rules/AGENTS.md"
AGY_SHARES_GEMINI=0
if [ "$GEMINI_RULES" = "$HOME/.gemini/GEMINI.md" ] && [ "$AGY_RULES" = "$HOME/.gemini/config/AGENTS.md" ]; then
  AGY_SHARES_GEMINI=1
fi

upsert "$AGY_RULES" "$REPO/agy/rules/browser/AGY_BROWSER.md" "$BROWSER_BEGIN" "$BROWSER_END" first

if [ "${1:-}" = "--agy-browser" ]; then
  # Browser-only mode: touch ONLY an exact-duplicate agy-browser section in the extra file, preserving all other blocks/text.
  if [ -s "$AGY_EXTRA_RULES" ]; then
    strip_exact_section "$AGY_EXTRA_RULES" "$REPO/agy/rules/browser/AGY_BROWSER.md" "$BROWSER_BEGIN" "$BROWSER_END"
  fi
  exit 0
fi

upsert "$GEMINI_RULES" "$BLOCK" "$BEGIN" "$END"
upsert "$GEMINI_RULES" "$PLANNER_BLOCK" "$PLANNER_BEGIN" "$PLANNER_END"
if [ "$AGY_SHARES_GEMINI" = 1 ]; then
  # agy loads ~/.gemini/GEMINI.md as <RULE[user_global]> #1 alongside ~/.gemini/config/AGENTS.md as <RULE[user_global]> #2,
  # and follow_through.py supplies GEMINI.md's >24 KB overflow. Remove exact-duplicate executor/planner blocks from config/AGENTS.md,
  # while preserving any unique/modified section if it differs from GEMINI.md.
  strip_exact_section "$AGY_RULES" "$BLOCK" "$BEGIN" "$END"
  strip_exact_section "$AGY_RULES" "$PLANNER_BLOCK" "$PLANNER_BEGIN" "$PLANNER_END"
else
  upsert "$AGY_RULES" "$BLOCK" "$BEGIN" "$END"
  upsert "$AGY_RULES" "$PLANNER_BLOCK" "$PLANNER_BEGIN" "$PLANNER_END"
fi

# Deduplicate config/rules/AGENTS.md against active sources (config/AGENTS.md, plus GEMINI.md when shared),
# removing ONLY marked blocks and unmarked sections whose exact text is already active, preserving any unique block or rule.
if [ -s "$AGY_EXTRA_RULES" ]; then
  tmp_extra="$(mktemp)"
  python3 -I - "$AGY_EXTRA_RULES" "$AGY_RULES" "$GEMINI_RULES" "$AGY_SHARES_GEMINI" > "$tmp_extra" <<'PY'
import pathlib, re, sys
extra_p, agy_p, gem_p = [pathlib.Path(x) for x in sys.argv[1:4]]
shares_gemini = sys.argv[4] == "1"
active_parts = []
if agy_p.is_file():
    active_parts.append(agy_p.read_text())
if shares_gemini and gem_p.is_file():
    active_parts.append(gem_p.read_text())
active_text = "\n\n".join(active_parts)

text = extra_p.read_text()
block_re = re.compile(r"(<!-- BEGIN ([^\s>]+)[^>]*-->.*?<!-- END \2 -->)", re.S)

kept = []
pos = 0
def keep_unmarked(chunk):
    s = chunk.strip()
    if not s:
        return
    if s in active_text:
        return
    # Split on top-level markdown headings (# ...) so duplicate sections (e.g. Bridge Rule) drop while unique sections stay.
    secs = re.split(r"(?m)(?=^#\s+)", s)
    for sec in secs:
        st = sec.strip()
        if st and st not in active_text:
            kept.append(st)

for m in block_re.finditer(text):
    keep_unmarked(text[pos:m.start()])
    blk = m.group(1).strip()
    if blk not in active_text:
        kept.append(blk)
    pos = m.end()
keep_unmarked(text[pos:])

sys.stdout.write(("\n\n".join(kept) + "\n") if kept else "")
PY
  if ! cmp -s "$tmp_extra" "$AGY_EXTRA_RULES"; then
    backup_once "$AGY_EXTRA_RULES"
    cat "$tmp_extra" > "$AGY_EXTRA_RULES"
    echo "deduplicated $AGY_EXTRA_RULES (kept unique blocks, removed active duplicates)"
  else
    echo "unchanged: $AGY_EXTRA_RULES"
  fi
  rm -f "$tmp_extra"
fi

install_skill "$SKILL" Codex executor-rules "$DESCRIPTION" "$BLOCK"
install_skill "$PLANNER_SKILL" Codex planner-rules "$PLANNER_DESCRIPTION" "$PLANNER_BLOCK"
install_skill "$CLAUDE_SKILL" "Claude Code" executor-rules "$DESCRIPTION" "$BLOCK"
install_skill "$CLAUDE_PLANNER_SKILL" "Claude Code" planner-rules "$PLANNER_DESCRIPTION" "$PLANNER_BLOCK"
install_skill "$GEMINI_SKILL" "Gemini CLI" executor-rules "$DESCRIPTION" "$BLOCK"
install_skill "$GEMINI_PLANNER_SKILL" "Gemini CLI" planner-rules "$PLANNER_DESCRIPTION" "$PLANNER_BLOCK"
install_skill "$SHARED_SKILL" "Shared agents" executor-rules "$DESCRIPTION" "$BLOCK"
install_skill "$SHARED_PLANNER_SKILL" "Shared agents" planner-rules "$PLANNER_DESCRIPTION" "$PLANNER_BLOCK"
