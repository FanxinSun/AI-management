# The Act-On-It Rule: an update is applied, the context is recovered, output goes where the user looks, and the next step is done

**Requested by the user on 2026-12-08**, in the Claude Code session of this repository. The user's words:

> e2 viz review session got mind-broken today, it took no reactions after the new viz update relayed to him, and
> ignored the contexts, and even ask unecessary confirmation to user. Fix all these

The four points below are the answer to that request. Their wording is the investigating session's, not the user's:
it was written from the record of the session concerned (section 8), and the user changes it as the user sees fit.
The rule binds every seat and every brand: a planner, an executor, an audit, a runner, a reviewer, a viz session, and
a session that works alone for its user. It adds to every other rule and relaxes none: where a rule reserves a step
to the user, that rule holds.

**What happened, in short.** A review session, whose task from its user was the style of a project's figures, was
told through the bridge that the viz kit had a new release: reader-focused figures, lettered panels, a set check. It
read the guides, acknowledged, wrote "Key updates noted", and checked nothing against them. Three minutes after the
notice its context was compacted, and the new summary dropped what the summary of three days before had kept: where
the user views the figures, and the user's ruling, given to a sibling session, against a pane opened in the wrong tab.
An hour later it opened a figure in its own tab, where the user types to it. Asked "huh? why show it here?", it gave
two readings and asked which one was meant; after closing the pane it asked whether to refresh the figures in the
viewer pane. The user: "Oes it even need to ask "want me to refresh"??? are you insane???"

## 1. An update is applied, not acknowledged

When a message tells a session that a tool, kit, template or rule it works with has changed, the session applies the
change to the work in hand, in that turn:

- It reads what changed, then runs the update's own checks on its current work: for the viz kit, `viz set-check` and
  `viz layout-check` on the figure set; for a script template, `general/rules/script-delivery/check_frame.py` on
  captures of the script's screen; for a rule, what the rule asks of the work in hand.
- It fixes what the checks name where the fix lies within its task, and lists the rest under "Beyond the user's
  words" (The User's Words Rule, point 2).
- It tells its user, in one message, what changed in the work and what the checks printed, with the paths of their
  output. Where the update does not touch the work in hand, it says so in one line, with the reason.
- "Noted", "ACK" and "will apply" are not a reaction. A reply to the sender comes after the reaction, never in its
  place.

The sender's side, for every seat: a notice of an update names the work it applies to and the check whose output
shows that it was applied, and the sender judges the reaction by that output, not by the acknowledgment. "Read X" is
not an order to apply X.

## 2. The context outlives a compaction

A compaction keeps a summary, and a summary drops things. Before a session acts on anything that rests on its user's
setup or rulings (where the user views output, which tab or pane belongs to which session, what the user has
forbidden, which files the user works from), it takes it from the record, not from the summary:

- its own transcript before the compaction point (section 6 names each brand's file and marker), the earlier
  summaries included;
- the user's words in the project, every brand and every session, in time order:
  `user_words.py <project> --since <date>`. A ruling given to a sibling session binds the work too: the ruling behind
  this incident was given to the project's viz planner, not to the review session, and this command prints it.

When the record does not answer, the session says what it does not know before it acts on a guess.

## 3. Output goes where the user looks

A figure, a page or any viewer is shown where the user views that work, and never opened in the tab where the user
types to the session, unless the user views it there.

- Look up where the user views it (point 2): a viewer pane already open in another session's tab, or the user's word.
- Refresh that viewer instead of opening a new one: `showfig --target-pid <pid> <files>` replaces the `showfig` pane
  in the tab of the session with that pid. `send_to_tty.sh --list` gives the sessions' pids, and
  `showfig --target-pid <pid> --locate` prints the title and index of that session's tab without splitting it.
- `showfig` with no target draws in the session's own tab. That is right only when the user views figures there.

## 4. The next step is done, not offered

When the next step lies within what the user asked and needs no user gate, the session takes it and says, in one
line, that it did. It does not end its reply by offering it: "Do you want me to …?", "Shall I …?", "Should I …?",
"Want me to …?", "say so and I'll …", "let me know if you want …", "if you want, I can …".

- A question to the user is kept for a user gate (an upload or a text sent out under the user's name, a push to a
  public or gated repository, a change to a repository the user does not own, a deletion, opening protected data,
  budget beyond the plan, any approval the rules reserve to the user); for a question the user asked to be asked
  first; and for an unknown that nothing answers (the user's words, the rules, the plan, the session's own context
  and transcript) and that stops the work. Then it is one plain line, and the session stops (`~/.claude/CLAUDE.md`
  §12).
- What lies beyond the user's words is not asked as a question: it is listed under "Beyond the user's words", one
  line each, as a proposal that waits for the user's yes.
- A question about the session's own last action refers to that action. To "why show it here?" the answer is the
  cause, and the fix where the fix lies within the task; not a choice between readings.

## 5. How the rule is held

```bash
# The user's words of a project, every brand and every session, in time order (read-only)
/usr/bin/python3 -I ~/AI-management/general/rules/user-words/user_words.py /path/to/project --since 2026-12-05
# The compaction points of an agy transcript (read-only; section 6 names the other brands' files and markers)
grep -n '"type":"CHECKPOINT"' ~/.gemini/antigravity-cli/brain/<conversation>/.system_generated/logs/transcript_full.jsonl
# The live sessions with their pids, then the tab of one of them (read-only)
~/AI-management/general/tools/agent-bridge/send_to_tty.sh --list
~/.local/bin/showfig --target-pid <pid> --locate
# Refresh the figures in that tab's viewer pane
~/.local/bin/showfig --target-pid <pid> /abs/path/fig_01.png /abs/path/fig_02.png
# The Stop hook's cases
/usr/bin/python3 -I -B ~/AI-management/general/tools/seat-lock/seat_lock.py --selftest
```

- **The Stop hooks** of the seat-lock engine (`general/tools/seat-lock/seat_lock.py`, function `offer_reason`) read
  the end of each reply: its last two paragraphs, without code blocks, "> " quotations and link targets. When that
  prose, outside quoted and backticked spans, offers the next step in one of the forms of point 4, and the sentence
  of the offer names no user gate, the session is kept going once with the reminder of point 4: Claude Code and
  Codex by `{"decision": "block"}`, agy by `{"decision": "continue"}`. Every seat, the manager's included. A turn that
  a Stop hook has already continued (Claude Code and Codex: `stop_hook_active`; agy: `continuationActive`) is not held
  again, so the reminder comes once. A gate word counts anywhere in the offer's sentence, backticked commands
  included; a proposal under the label "Beyond the user's words" or "Beyond the handover" passes. Each reminder is
  logged in `~/.ai-management/seat-lock/decisions.log` with the kind `stop-offer`. The engine's self-test holds the
  cases, among them three replies captured from the incident.
- **The showfig skill** (`general/tools/showfig/SKILL.md`, installed for every brand by `install-showfig.sh`) shows
  where the user views, and refreshes an existing viewer with `--target-pid`.
- **The short forms** that every brand's session carries: E35 of
  [`EXECUTOR_RULES_BLOCK.md`](../../regulations/executor-regulations/EXECUTOR_RULES_BLOCK.md) and P32 of
  [`PLANNER_RULES_BLOCK.md`](../../regulations/executor-regulations/PLANNER_RULES_BLOCK.md).
- **The reading list** of [The Mandatory Repo-Read Rule](../mandatory-repo-read/The_Mandatory_Repo_Read_Rule.md)
  carries this file, so every session reads it whole.

## 6. Brand notes

- **agy.** A compaction is a `CHECKPOINT` row whose text begins "# Resuming from a compaction", in
  `~/.gemini/antigravity-cli/brain/<conversation>/.system_generated/logs/transcript_full.jsonl`; the rows before it
  keep the full text that the summary shortened. The Stop hook holds a turn only when it ended without a tool call
  (`terminationReason` `NO_TOOL_CALL`).
- **Claude Code.** A compaction is a row with `"subtype":"compact_boundary"` followed by one with
  `"isCompactSummary":true`, in `~/.claude/projects/<the project folder, with "/" as "-">/<session id>.jsonl`.
- **Codex.** A compaction is a row with `"type":"compacted"` in the thread's rollout file,
  `~/.codex/sessions/<yyyy>/<mm>/<dd>/rollout-<time>-<thread id>.jsonl`.
- **Gemini CLI, and any other agent.** No Stop hook carries point 4, and no compaction marker was checked on this
  machine: the session holds the rule by reading it, finds its own record, and says where (The Brand Neutrality Rule).

## 7. What the checks do not see

- The Stop hook reads words, not intent. It does not know whether a step lies within the user's words, or needs a
  gate that its word list lacks: the reminder asks the session to judge, and a session that judges its question
  needed restates it in one plain line and stops. A false reminder costs one more turn.
- It misses an offer in other words ("I could also …", "happy to …"), an offer before the last two paragraphs, and a
  question inside a code block or a quotation. It sees nothing of points 1 to 3: no hook stops a session that never
  runs an update's checks, or opens a pane in the wrong tab.
- **What it would have done.** Over the 16 days to 2026-12-08, the last reply of each turn on this machine would have
  drawn the reminder in 45 of 5,034 agy turns (0.9%), 51 of 1,498 Claude Code turns (3.4%) and 2 of 218 Codex turns
  (0.9%). Forty of the first version's reminders, read by hand, all ended by offering the next step or asking the
  user to choose it; one asked about a deletion that the gate list missed, and the list now catches it.

## 8. What the records showed

The review session's agy transcript, conversation `c04e1ad7`, 2026-12-08 (the machine's time, UTC+8):

| Time | Steps | What the record shows |
|---|---|---|
| 10:31:56 | 416 | A bridge message: the viz kit and this repository were pulled and installed; "Run `viz guide` and read ~/AI-management/viz/docs/DESIGN.md for the updated reader-figure workflow and `viz set-check`." It asks for reading, not for application. |
| 10:34:38 | 427 | Compaction. The new summary keeps neither the earlier caution about `showfig` nor where the user views the figures. |
| 10:39:58 to 10:40:15 | 448 to 450 | An acknowledgment to the sender, and "Key updates noted". No check runs on the figure set, whose `viz/figures.yaml` declares no set. |
| 11:48:57 | 567 | `showfig` with no target: a pane opens in the session's own tab. |
| 11:54:33 to 11:59:35 | 572 to 580 | The user: "huh? why show it here?". The session gives two readings and asks which is meant; later it asks whether to refresh the set in the viewer pane. The user: "Oes it even need to ask "want me to refresh"??? are you insane???" |
| 12:17:36 | 594 | The correction, sent by this repository's Claude Code session on the user's word. |
| 12:18 to 12:29 | 595 to 645 | It reads its transcript before the compaction and the project's user's words; runs `viz set-check` and `viz layout-check`; declares the reader set; re-renders the set's six figures; refreshes all figures in the viewer tab's pane with `--target-pid`, not in its own tab; reports with the paths of the checks' output (set-check: 0 failed, 0 warned; the set's layout-check: 0 warnings in 6 figures). Its last reply asks nothing. |

The ruling that the compaction dropped, in the user's words to the project's viz planner (2026-12-05 11:39:28):
"close it on that tab, it affects me".

## 9. Paste-in form

For a `CLAUDE.md`, an `AGENTS.md`, or the "Rules" of a handover: [`CLAUDE_md_section15.md`](CLAUDE_md_section15.md).

## 10. Where it is in force

- Every brand: E35 and P32 (section 5), which `install-executor-rules.sh` installs for agy, Codex and Claude Code;
  and the required reading list of
  [The Mandatory Repo-Read Rule](../mandatory-repo-read/The_Mandatory_Repo_Read_Rule.md).
- The Stop hook of section 5, for agy, Claude Code and Codex on the WSL2 Linux machine since 2026-12-08: the three
  seat-lock hooks read the engine in place, and the agy hook was proved again on the changed engine with agy 1.5.26
  (`agy/hooks/seat-lock/prove-agy-seat-lock-hook.sh`, exit 0). On another machine it is in force after a pull, where
  the seat-lock hooks are installed; run the engine's self-test and the agy proof there first.
- The showfig skill, for every brand, after `general/tools/showfig/install-showfig.sh`.
- Claude Code's machine rules file `~/.claude/CLAUDE.md` is the user's: the user adds section 15 from the paste-in
  form.
