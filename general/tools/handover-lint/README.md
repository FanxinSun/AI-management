# Handover & Statistical Script Pre-Flight Linter (`check_spec.py`)

Added on **2026-11-24** after inspecting multi-agent failures in E1 Step 5a across `e1 Committee` (`claude:3008`), `Papers Supervisor` (`claude:12906`), and `e1 executor` (`claude:3693`).

`check_spec.py` catches four structural and numerical defects **before** a handover, sub-plan, review reply, or statistics script is committed or dispatched:

## What It Checks

### On `.md` documents (handovers, sub-plans, review replies)
1. **`ERROR [META_CONTRACT]`** — Rejects meta-prose placeholders such as `"The command-line contract is exact"` when the document defines zero literal `--flag` CLI options (caught `5a-1.md` blocking `codex:374060`).
2. **`ERROR [RETIRED_PATH]`** — Flags references to removed pre-reorganization `AI-management` paths (`AI-management/agy-bridge/send_to_tty.sh`, `rules-gate/ack-rules.sh`, `executor-rules/...`, `download-ui-template/...`, old `How_to_Control_Other_Agy_Sessions_*.md`) while permitting installed runtime directories like `~/.claude/agy-bridge/` and bare prose labels like `` `rules-gate/` ``. <!-- handover-lint: allow -->
3. **`WARN [APPROVAL_PICKER_PATTERN]`** — Warns on quoted `"(Recommended)"` picker selections in approval records (`D89`/`D90`) or `"Do not ask the user again"` relays lacking an audited timestamp (`HH:MM` / ISO UTC). <!-- handover-lint: allow -->
4. **`WARN [ADDENDUM_HEADER_DRIFT]`** — Warns when a document gains an `## Addendum` / `## Erratum` section while its top header still asserts an unannotated absolute claim such as `"reads no E1 file"` (`REPLY.md` line 8 vs `sigcheck.cc`).
5. **`WARN [HOLD_WITHOUT_USER]`** (added 2026-11-27, P18) — Warns on a line that holds a session from its work until another session acts (a handover, the Committee, a manager, a nudge) and does not name the user's direct instruction as what lifts the hold. Example: `change no file in tools/ until the Committee's handover`, from the correction notice of 2026-11-27, which an executor then held up against its own user's request. Quotations are not holds: text in backticks or quotation marks, `>` lines and fenced blocks are skipped, and so is a negated wait ("do not wait for the Committee"). On 2026-11-27 it found nothing in this repository's documents, and 13 lines in the older handovers of `~/.claude/handover/`. All 13 are holds that only a manager's word lifts.

### On handovers and reports (added 2026-12-07)
These six codes belong to The User's Words Rule (`general/rules/user-words/The_Users_Words_Rule.md`). A handover is a Markdown file with `handover` as a whole word of its name, in any letter case (`HANDOVER_x_addendum1.md`, `handover-2.md`; not `HANDOVER_RULES.md`, not `shandover.md`). A report has `report` as a whole word of its name. Lines inside fenced code blocks never count. The quotations are read and looked up by `general/rules/user-words/user_words.py`, which the linter loads by path. If that file cannot be loaded, codes 3 and 4 are skipped and code 1 uses a simpler test.
1. **`ERROR [USER_WORDS_MISSING]`** (handovers, line 1) — the handover gives no quotation as the user's words. Fix: under a line that names the user, for example `**The user's words** (when, which session):`, copy the words in double quotation marks or as a block of `>` lines. Copy them with `user_words.py`. A quotation in a paragraph marked `<!-- user-words: skip -->` counts as present. A handover that rests on no words of the user's says so on one line, for example `**The user's words:** none`. Then this code does not fire, and **`WARN [USER_WORDS_NONE]`** marks that line: say whose decision the work is.
2. **`ERROR [BEYOND_WORDS_MISSING]`** (handovers, line 1) — no line begins with the label `Beyond the user's words`. The label may be a heading, a bold label, a list item or a numbered item. Fix: list under it everything the handover orders that the quoted words do not ask for (a file, a setting, a version, a check, a clean-up), each with its reason, or write `nothing`.
3. **`WARN [USER_QUOTE_NOT_FOUND]`** (handovers and reports) — a quotation given as the user's words is in no prompt the user typed on this machine, or only in a bridge message that another session wrote. The look-up reads every agent's prompt history once per run. It is skipped when no history holds a prompt. A quotation that the files of the reading list give as the user's words is not looked up: a handover pastes the rules block, and the rules quote words that the user typed on another machine. Fix: copy the words from `user_words.py`, or take the quotation marks away and say whose wording it is. `<!-- user-words: skip -->` in the paragraph exempts a quotation that was not typed on this machine.
4. **`WARN [USER_CLAIM_UNQUOTED]`** (handovers and reports) — a paragraph says the user ruled, approved or confirmed something (`per user's 2026-12-04 rulings`, `the user confirmed`) and holds no double-quoted text, and no block of `>` lines follows it. Fix: give the ruling as its quotation, with its time and session.
5. **`WARN [BEYOND_HANDOVER_MISSING]`** (reports that are not also handovers, line 1) — no line begins with the label `Beyond the handover`. Fix: list under it what the author did, changed or left out against the order, or write `nothing`.

The `handover-lint: allow` marker does not waive `USER_WORDS_MISSING`, `USER_WORDS_NONE`, `BEYOND_WORDS_MISSING` or `USER_QUOTE_NOT_FOUND`. It waives `USER_CLAIM_UNQUOTED` on its line, and `BEYOND_HANDOVER_MISSING` on line 1.

### On `.py` scripts
1. **`ERROR [NORM_CDF_TAIL]`** — Rejects `1 - stats.norm.cdf(...)` or `1 - ndtr(...)`, which suffers catastrophic float64 cancellation to `0.0` at $z \ge 8.2924$ (`reach.py` v2 and `first_look_stats.py` crashing `limit()`/`upper_limit()` for $n \in \{0,\dots,37\}$); use `stats.norm.sf(...)`.
   **`ERROR [CDF_TAIL]`** (added 2026-11-25) is the same finding for every other distribution: `1 - stats.chi2.cdf(q, 1)` (exactly `0.0` from $q = 70.1$), `1.0 - norm(0, 1).cdf(z)`, or the two-line form through a temporary. The error is already 7% at $z = 8$. Comments and string literals are never findings.
2. **`ERROR [HARDCODED_PY_MINOR_SITE]`** — Rejects hardcoded `.local/lib/python3.<N>/site-packages` path literals (`first_look_stats.py`), enforcing `site.getusersitepackages()` or `sysconfig` for 10-year portability (`#` comments and docstrings mentioning the pattern are ignored).
3. **`WARN [SPLITLINES_LINE_NUM]`** — Flags `.splitlines()`, which splits on `\x0c` form feeds in PDF text layers instead of `\n` (E9).
4. **`WARN [FIXED_BOUND_MINIMIZE]`** — Flags `minimize_scalar(..., method='bounded', bounds=(const, const))`, which silently clamps MLEs on large excesses/deficits (`D92 (d)` clamping $\hat\mu$ at `60` / `-5`).

### On plan files (added 2026-11-26)
1. **`ERROR [PLAN_LAYOUT]`** — a Markdown file that is a plan file by name (`plan` or `subplan` as a whole word of the name, in any letter case, with words split at `_`, `-` and `.`) but does not sit where [The Project Planning Rule](../../rules/project-planning/The_Project_Planning_Rule.md) puts plan files: one `PLAN.md` per project (at the project root or in `<project>/plan/`, never both), `plan/PLAN_lane<N>.md` beside a root `PLAN.md`, and no plan root below another in the same git repository (a directory with its own `.git` is its own project). `PLAN_v2.md`, `test-plan.md` and a second `PLAN.md` further down are findings; `planning-notes.md` is not a plan file by name. The check reads the path only, so the `handover-lint: allow` marker does not waive it. Files under agent configuration, caches, installed packages and `/tmp` are left alone, unless `--plan-layout` names the path. On 2026-11-26 the verdict was compared with the Claude Code plan-file guard on 43 paths (24 refused, 19 allowed): identical.

### On the rules themselves (`--rules`, added 2026-12-03)
Run on the AI-management repository (default: the one that holds `check_spec.py`). Every finding is an `ERROR`.
1. **`RULES_ID`** — a rule whose ID differs from its number (`E`, `P` in the two blocks; `A`, `B` in Parts A and B of
   the Executor Regulations), a rule with no ID, or rules not numbered in order.
2. **`RULES_COVERAGE`** — an `A` rule that no `E` rule's heading names, or a `B` rule that no `P` or `E` heading names.
3. **`RULES_REF`** — an ID that is no rule's (`B40`), or a `§` that `~/.claude/CLAUDE.md` does not have, in the
   Regulations, the two blocks or `HANDOVER_RULES.md` (code spans such as `` `A100` `` are not IDs).
4. **`RULES_HANDOVER`** — the block in `HANDOVER_RULES.md` differs from the one `build_handover_block.py` builds from
   `EXECUTOR_RULES_BLOCK.md`; fix it with `build_handover_block.py --write`.
5. **`RULES_BARE_REF`** — a file on the reading list cites a rule by a bare number (`rule 12`, `Executor Rule 9`,
   `A1.3`); cite its ID.
6. **`RULES_MISSING`** — a file on the reading list is missing (the former `RULES_SIZE` 45,000-byte cap on listed `.md` files was removed on 2026-12-15 because `ack_reads.py` and the Claude Code v3 rules-gate hook verify multi-call whole-file reads).

## Usage

```bash
# Built-in unit self-test
/usr/bin/python3 -I ~/AI-management/general/tools/handover-lint/check_spec.py --selftest

# Lint handovers, plans, or Python scripts before dispatching
/usr/bin/python3 -I ~/AI-management/general/tools/handover-lint/check_spec.py path/to/handover.md path/to/stats.py
/usr/bin/python3 -I ~/AI-management/general/tools/handover-lint/check_spec.py --strict path/to/plan/

# Check the rule IDs, their short forms, the handover block and the reading list (exit 0 clean, 1 findings, 2 missing file)
/usr/bin/python3 -I ~/AI-management/general/tools/handover-lint/check_spec.py --rules

# Check only the plan-file layout: a whole project, or one file path before the file is written
/usr/bin/python3 -I ~/AI-management/general/tools/handover-lint/check_spec.py --plan-layout path/to/project/
/usr/bin/python3 -I ~/AI-management/general/tools/handover-lint/check_spec.py --plan-layout path/to/project/plan/PLAN_lane2.md

# The dispatch gate: check the handovers that a message names, before the message is sent (exit 0 send, 2 stop)
/usr/bin/python3 -I ~/AI-management/general/tools/handover-lint/check_spec.py --gate-message "Executor: carry out ~/proj/HANDOVER_step2.md"
```

`--plan-layout` prints each finding as `ERROR [PLAN_LAYOUT] <path>:1: <reason>`, then the line `Checked <N> markdown file(s): <P> plan file(s) by name, <E> not canonical`, and exits 0 when nothing is found and 1 otherwise.

A finding on a line that ends with `handover-lint: allow` (in a comment) is skipped. Use it for a deliberate exception and give the reason on the same line. It does not waive `PLAN_LAYOUT`, and it does not waive four of the codes of The User's Words Rule (see above).

## As the dispatch gate (`--gate-message`, added 2026-12-07)

`check_spec.py --gate-message TEXT` checks a message that one session is about to send to another. It belongs to The User's Words Rule (`general/rules/user-words/The_Users_Words_Rule.md`).

- It finds every path in TEXT that begins with `/` or `~` and ends in `.md`. It keeps the paths that exist, are handovers by name, and were changed in the last `HANDOVER_GATE_MAX_AGE_S` seconds. The default is 86400. A value that is not a number means the default.
- For each kept file it makes three checks: `USER_WORDS_MISSING`, `BEYOND_WORDS_MISSING` and `USER_QUOTE_NOT_FOUND`. In the gate all three stop the message. `USER_WORDS_NONE` does not stop it.
- With a finding it prints one line per finding to stderr, `handover gate: <path>:<line>: [<CODE>] <message>`, then the line `handover gate: fix the handover, or the user sends it with BRIDGE_FORCE_DISPATCH=1`, and exits 2.
- With no finding it prints nothing and exits 0.
- It never breaks the bridge. Any error inside it gives exit 0 and nothing on stdout: a file that cannot be read, `user_words.py` missing, a message that looks like an option, no message at all. One line on stderr that begins `handover gate: not checked:` may say why.
- How to fix a stopped message: add the user's words and the `Beyond the user's words` label to the handover, or mark a quotation that was not typed on this machine with `<!-- user-words: skip -->`. Only the user sends it past the gate, with `BRIDGE_FORCE_DISPATCH=1`.

## As a write-time hook (`--hook`, added 2026-11-25)

`check_spec.py --hook` reads a Claude Code `PreToolUse` JSON on stdin and exits 10, with one line of reason, when a `Write`, `Edit` or `MultiEdit` of a `.py` file **adds** a `NORM_CDF_TAIL`, `CDF_TAIL` or `HARDCODED_PY_MINOR_SITE` finding. It parses the file as it would be after the edit, so:

- `#` comments and docstrings are ignored (and string literals are ignored for `1 - cdf`, while path literals in code remain checked for `HARDCODED_PY_MINOR_SITE`);
- an edit that only touches a hunk or line which already had the finding is let through (removing an old finding in one function does not excuse adding a new finding elsewhere);
- a line marked `handover-lint: allow` is skipped;
- any doubt (unreadable file, syntax error, an edit that would not apply) lets the edit through.

The Claude guardrails hook (`claude/hooks/claude-guardrails/`) calls it. Before 2026-11-25 that hook matched text: it refused comments, test strings and any edit of a line in an upstream file that already contained `1 - norm.cdf(`, and it missed the two-line form and every other distribution.
