# The User's Words Rule: the user's words are the order, and nothing is added to them unseen

**Requested by the user on 2026-12-07**, in the Claude Code session of this repository. The user's words:

> [...] planner session and its related make strong hallucinatino last week, even with my several times of
> correction, they still go wrong, although finally it figured out a working solution. Investigate what happened,
> think about a solution to prevent happening again, then update the regulations etc here for agy, or even generally
> for all ai brands

The five points below are the answer to that request. Their wording is the investigating session's, not the user's:
it was written from the records of the sessions concerned (section 10), and the user changes it as the user sees fit.
The rule binds every seat and every brand: a planner, an executor, an audit, a reviewer, a coordinator, and a session
that works alone for its user. It adds to every other rule and relaxes none.

**What happened, in short.** The user asked for one thing in one sentence. The planner's handover quoted that
sentence word for word, and listed under it, as `Approved`, a plan of its own: package files in other versions than
the ones the user meant, a folder of script files, two settings, a helper function and a verification suite. The
linter passed the handover. Over one day the user found the additions one at a time, by reading the difference from
the last commit and asking of each line why it was there. Each correction was applied to the one place the user had
pointed at, and the next build was reported as verified again: eight signed builds in that day. What worked in the
end was the user's own method: every difference from the last state the user accepted is asked for, or it goes back.

## 1. The words are copied, not remembered

- What the user asked, corrected and ruled travels in the user's own words, copied by a command, with the time and
  the session they were typed in. [`user_words.py`](user_words.py) prints them from every brand's prompt history,
  and leaves out what other sessions typed into the tab through the bridge. Memory, a summary of a compaction, a
  handoff note and another session's relay are not the user's words.
- They stand at the head of a handover, under a line that names the user, in double quotation marks or as a block of
  `>` lines. A handoff or takeover note carries the rulings that are still open in the same way. After a compaction,
  a checkpoint or a takeover a session prints them again before its next order: a summary's restatement of the goal
  is not the goal.
- A sentence that says the user approved, ruled, confirmed or decided something carries the quotation. Where there
  is none, the sentence says "not ruled by the user" and whose decision it is. Silence rules nothing, and neither
  does a reply that does not answer the question.
- What another session reports the user said is looked up in the listing before it is acted on or quoted.

## 2. Nothing more, and nothing else

- An order holds what the words ask. To plan it thoroughly is to check what was asked more carefully. It adds nothing.
- Where the words can be read two ways, the session takes the reading that changes less, does it, and says in one
  line what the other reading would add. That needs no question (P19).
- The thing the user named is used as it is: that file, that version, from that source. "Back", "restore",
  "original", "past" and "as before" mean the last state the user accepted (a commit, a delivery), found by a
  command. A newer version is another thing. A build folder, a cache and the session's own working copy are not
  that state.
- Whatever an order adds or changes beyond the words is listed under the label **Beyond the user's words**, each
  item with its reason: a file, a setting, a version, a helper, a fallback, a clean-up, a check that stays in the
  product. The list stands in the handover and in the message to the user of the same turn. With nothing to list,
  the label says "nothing".
- An item that changes what the user ships, or what another team's program reads, is a proposal. The order leaves it
  out and the work goes on without it until the user says yes. If the work cannot be done at all without it, that
  one thing is asked in one line (P19). A reviewer's suggestion is a proposal too: an order that follows one lists
  it here.
- A report lists the same under the label **Beyond the handover**: what its author did, changed or left out against
  the order. An expectation, a tolerance, a name or an error text that the order fixed is never changed silently,
  and a failed or hung run is reported with the others. An edit in the working tree that the executor did not make
  stops its work: the edit may be the user's own. It is reported, not adapted.
- A session that works alone for its user says the same in its reply: what it changed beyond the request, or
  nothing.

## 3. An order asks; it does not answer

- A handover states no result in advance: no expected count, no cause, no "confirm that". It asks for the
  measurement, and for the check that could show the planner's guess wrong.
- How a device behaves, or a program that someone else owns, is a fact only with its source: the document, the
  owner's statement or the measurement, each with its date. Without one it is written as a guess in every text
  that repeats it, the caption of a plot included.
- A report gives what was measured. Where the order announced a result, the report says "the order expected X;
  measured Y". A doubt of the executor's is written down, not left out.

## 4. A correction is a class

- The session quotes the correction (point 1) and names its kind in one line: "added what was not asked", "replaced
  the named thing", "said done before the check", "removed more than was ruled".
- In the same answer it lists every other instance of that kind in the work, from the difference list of point 5,
  with what it proposes for each. The user decides once, and does not have to find them one at a time.
- It passes the correction on in the user's words, in the same turn, to every session on the task. Each applies it
  to its own work.
- A correction stands as a ruling for the rest of the task, across compactions and handoffs. An option the user
  ruled out is not offered again, as a fallback either. A ruling is not widened: "abandon X" removes X, and leaves
  what stands beside X.
- When the user's own summary of the facts is wrong, the session says so, with the evidence, before it acts on it.

## 5. "Done" is said against the last state the user accepted

- Before "done", "verified", "final", "ready", "restored" or "matches", the session lists every difference between
  the work and the last state the user accepted, and marks each one as asked for, with the words, or as beyond them
  (point 2). For a git tree the list is the output of [`changed_paths.py`](changed_paths.py). No difference stays
  unlisted.
- A check that cannot see an addition is not this check: a comparison with the session's own working copy, a test
  against the values that the handover itself set, an installer left to pick the version. A reviewer is given the
  base revision and the user's words, and checks the same list.
- What is done on a device or on an outside site is done when the destination shows it: the printed page, the
  queue, the file on the site. Until then the message says what was sent and what the destination shows now. A
  step that waits for the user's hand (a button on the device, a login) is said at once.

## 6. The head of a handover

```markdown
# Handover: <the work, in a few words>

**The user's words** (2027-01-15 16:00, agy "alpha planner"):
> add the packages back to the repository for calling the script

**Base:** `1a2b3c4`, the last commit the user accepted.

**Beyond the user's words:** nothing is ordered. Proposed, and left out until the user says yes: a helper function
that calls the script (it would add lines to a file that ships).
```

A handover that rests on no words of the user's, such as a manager's own clean-up, says so on one line
(`**The user's words:** none`) and says whose decision the work is.

## 7. How the rule is held

```bash
# The user's words of a project, every brand, in time order (read-only)
/usr/bin/python3 -I ~/AI-management/general/rules/user-words/user_words.py /path/to/project --since 2027-01-15
# Is every quotation that a document gives as the user's words in a prompt the user typed? (exit 1: one is not)
/usr/bin/python3 -I ~/AI-management/general/rules/user-words/user_words.py --verify path/to/HANDOVER_x.md
# Every difference between a git tree and the last state the user accepted (read-only)
/usr/bin/python3 -I ~/AI-management/general/rules/user-words/changed_paths.py /path/to/repository --base 1a2b3c4
# The same, and does the report name every changed path? (exit 1: a path is not named)
/usr/bin/python3 -I ~/AI-management/general/rules/user-words/changed_paths.py /path/to/repository --base 1a2b3c4 --in path/to/REPORT_x.md
# The form of a handover or a report
/usr/bin/python3 -I ~/AI-management/general/tools/handover-lint/check_spec.py path/to/HANDOVER_x.md
```

- **The linter** ([`check_spec.py`](../../tools/handover-lint/README.md)). A handover is a Markdown file with
  `handover` as a whole word of its name; a report has `report`. `ERROR [USER_WORDS_MISSING]`: a handover gives no
  quotation as the user's words. `ERROR [BEYOND_WORDS_MISSING]`: it has no line that begins with the label "Beyond
  the user's words". `WARN [USER_QUOTE_NOT_FOUND]`: a quotation given as the user's words is in no prompt the user
  typed on this machine; a quotation that the files of the reading list give as the user's words, as in a pasted
  rules block, is not looked up. `WARN [USER_CLAIM_UNQUOTED]`: a paragraph says the user ruled or approved
  something and quotes nothing. `WARN [BEYOND_HANDOVER_MISSING]`: a report has no line that begins "Beyond the
  handover". `WARN [USER_WORDS_NONE]`: the handover says it rests on no words of the user's.
- **The bridge** (`send_to_tty.sh`). Before a session with a manager's seat sends a message that names a handover
  by its path, the bridge runs `check_spec.py --gate-message` on it. Per the user's `2026-12-23` ruling ("any two
  ai agent sessions should be allowed to send messages with each other"), this bridge gate is advisory-only
  (`exit 0`): when a named handover changed in the last 24 hours lacks the user's words or the label, or gives
  as the user's words what the user did not type, the bridge prints the findings as an advisory warning on stderr
  and still delivers the message (`check_spec.py` itself still fails direct linting). A `--raw` send and an
  executor's report are not checked. `BRIDGE_FORCE_DISPATCH=1` suppresses these advisory warnings and is the user's
  switch: no agent sets it.
- **A quotation that was not typed on this machine** (another machine, a spoken word, a cleared history) is marked
  in its paragraph with the comment `<!-- user-words: skip -->` and says where it comes from. The mark is for
  that case and no other.
- **The short forms** that every brand's session carries: P29, P30 and P31 of
  [`PLANNER_RULES_BLOCK.md`](../../regulations/executor-regulations/PLANNER_RULES_BLOCK.md), and E33 and E34 of
  [`EXECUTOR_RULES_BLOCK.md`](../../regulations/executor-regulations/EXECUTOR_RULES_BLOCK.md).

## 8. Brand notes

- **agy.** A `/goal` is the user's words like any other prompt, and is quoted with the command's name. In plan mode
  or Orchestrator mode the plan carries the "Beyond the user's words" list before any of it is carried out, and the
  model that writes the handover from the plan keeps the list. After a `CHECKPOINT` the summary's restatement of
  the goal is not the user's words: print them with `user_words.py`. The history is
  `~/.gemini/antigravity-cli/history.jsonl` (session titles from `conversation_summaries.db` and `/rename`).
- **Claude Code.** After a compaction the same holds for the summary. A subagent's hand-back and a task
  notification are not the user. The history is `~/.claude/history.jsonl` (user-given titles from `sessions/*.json`
  and `/rename`); a pasted text is read from the entry or from `~/.claude/paste-cache/`.
- **Codex.** The history is `~/.codex/history.jsonl`; a thread's folder is the `cwd` in the first line of its
  rollout file, and its title is in `session_index.jsonl`.
- **Gemini CLI.** The history is `~/.gemini/tmp/<project>/logs.json`, matched to the folder in `.project_root`
  beside it (`GEMINI_HOME` overrides `~/.gemini/tmp`).
- **Any other agent** (a new tool) is not read by `user_words.py`. Its session finds its own history
  and says so, as [The Brand Neutrality Rule](../brand-neutrality/The_Brand_Neutrality_Rule.md) asks.

## 9. What the checks do not see

- They see form and quotations. They do not see whether a task lies within the user's words: that judgment stays
  with the session. A "nothing" that is not true is a made-up statement (E1), and it stands in plain sight beside
  the task list.
- `user_words.py` reads the four stores named above, on this machine. It compares spaces, line breaks and the
  shape of quotation marks loosely and nothing else: a corrected typo is a different text.
- The bridge sees a handover only when the message names its path, and holds only a session with a manager's seat.
- `changed_paths.py` reads git trees. Ignored files are not listed, and an action outside the tree is not in it.

## 10. What the records showed

Read on 2026-12-07 from the three sessions' own transcripts, their 23 handovers of 4 to 6 December, the reports and
the bridge log. The project's names are left out here; the incident table of
[`Executor_Regulations_History.md`](../../regulations/executor-regulations/Executor_Regulations_History.md) has
the rows.

- **The quotations were true; the list under them was not the user's.** Of the 34 quotations that `user_words.py`
  reads in the 23 handovers as the user's words, 33 were typed by the user as quoted. The handover that followed
  the user's one-sentence request put four items under its `Approved` label. Seven minutes before the request, the
  planner's own audit had found that no package was missing. The user's words on seeing the result: "fine, I just
  need all python packages added first, but you did more".
- **The named thing was replaced.** The user's words, typed in the executor's tab: "Defect. Itold you use exact past
  packages, but you updated their versions. [...] Pure risk. Feedback to planner, downgrade to original versions".
- **Each correction was handled alone.** The user's words, one after another on the same day: "then samely as last
  issue I pointed out: why add them,if all identical to past commits"; "with the same reason as the above two bugs.
  Why? Must?"; "so you added twice, in two different files. then revert"; "why do you delete here?".
- **A ruling was widened, and a ruling was invented.** After the user's words "ABANDON lua derivation, strictly call
  the py script originally" the plan removed more than the derivation, and the user typed the removed lines back by
  hand. One handover rested a decision on the user's "rulings" of two days; on the second of them the user had only
  asked a question about the matter. A handover of 6 December gave as the user's words a finding of the planner's
  own that the user had only quoted back: the quotation mark that set it apart was dropped.
- **"Verified" came from checks that could not see the fault.** The built package was compared with the session's
  own working copy. A comparison with the last commit was added for one item at a time, after each of the user's
  corrections. Eight signed builds were made in one day, seven of them of one version.
- **An outside action was reported before the destination showed it.** A print job was reported as done while it
  waited in the queue for a button on the printer. The user's words: "but nothing was printed".
- **A guess became a premise.** How a controller stops was taken from one run's records, written into an order as a
  fact, with the result stated in advance, and printed in the caption of the executor's plot.
- **A point the user had closed came back.** The reviewer had read the user's closing words, was compacted, and
  raised the point again. The user's words, in the reviewer's tab: "2. nonsense, don't touch configurations never
  changed since ancient times".
- **What it was not.** The plan that widened the order was written by the middle model tier at high effort, and
  the guess that became a premise by the top tier: a stronger model did not prevent it. The user's sentence came
  through the compaction word for word: repeating it to the session would not have prevented it either.

## 11. Paste-in form

For a `CLAUDE.md`, an `AGENTS.md`, or the "Rules" of a handover: [`CLAUDE_md_section14.md`](CLAUDE_md_section14.md).

## 12. Where it is in force

- Every brand: P29 to P31 and E33, E34 (section 7), which `install-executor-rules.sh` installs for agy, Codex and
  Claude Code; and the required reading list of
  [The Mandatory Repo-Read Rule](../mandatory-repo-read/The_Mandatory_Repo_Read_Rule.md).
- The linter's checks and the bridge's gate of section 7, on the macOS machine (tested on Python 3.9) and the WSL2
  Linux machine (tested on Python 3.14) since 2026-12-07. On another machine they are in force after
  a pull and a run of `general/regulations/executor-regulations/install-executor-rules.sh` and
  `general/tools/agent-bridge/install-agent-bridge-tool.sh`; run the three self-tests below there first.
- Claude Code's machine rules file `~/.claude/CLAUDE.md` is the user's: the user adds section 14 from the paste-in
  form.

Check the tools:

```bash
/usr/bin/python3 -I ~/AI-management/general/rules/user-words/user_words.py --selftest
/usr/bin/python3 -I ~/AI-management/general/rules/user-words/changed_paths.py --selftest
/usr/bin/python3 -I ~/AI-management/general/tools/handover-lint/check_spec.py --selftest
```
