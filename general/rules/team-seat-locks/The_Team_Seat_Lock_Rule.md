# The Team Seat Lock Rule: seats, tiers, and the locks that hold a manager/executor team in shape

**Rule (set by the user on 2026-12-06), in the user's words:**

> add some hard locks to the manager/executor team working combination setup:
> 1. planner is manager; audit is a special executor, with a higher model/effort compared with normal executor;
>    runner is an executor runs well planned activities without too much thinking on its own, and has a lower
>    model/effort compared with normal executor
> 2. the manager should keep himself lowest effort on running physical work/manual labour, but focus on
>    planning/conducting/controlling the whole situation; all the executors should avoid idling as much as possible,
>    to keep the project progressing forward
> 3. the manager should not add any time (time scheduled repeated check) on himself; if timer is needed, he should
>    add timer to the executors rather than on himself
>
> the above applies to all ai brands, including agy/claude/codex

The quotation is the rule. It binds the seat, whatever the brand: agy, Claude Code, Codex and any other agent. It adds
to every other rule and relaxes none. A lock is what the harness refuses; where the harness cannot see, the rule
still holds.

## 1. The seats

A seat is read from a session's name, by whole words, in any letter case.

| Seat | Words in the name | What the seat is | Tier |
|---|---|---|---|
| **manager** | Manager, Router, Committee, MoC, CEO, CTO, Planner | plans, conducts, controls and judges | the user's choice |
| manager, hybrid | one of those, and Dirty | also does the jobs on its own topic itself | the user's choice |
| **audit** | Audit, Auditor | a special executor: checks other sessions' work independently | strictly above the normal executor's |
| **runner** | Runner | runs well-planned work as it is written, with little thinking of its own | strictly below the normal executor's |
| **executor** | Executor, Exec, Prep, Tree | the normal executor: the hands-on work | the brand's normal tier |

- **`MoC` (`Member of Committee`) is a manager marker, same level as `Committee`** (the user, 2026-12-15: "for all
  brands, now MoC (member of Committee) is recognized as manager level session, same level as Committee").
- **Project-start organizational chart and on-demand roster adjustment (`E40`, `P37`; the user, 2026-12-16):** At
  project start, the team starts from the Small (`1–2` lanes), Medium (`3–4` lanes), or Large (`5+` lanes) canonical
  organizational chart in [`workflow/playbooks/07-project-organizational-charts.md`](../../../workflow/playbooks/07-project-organizational-charts.md)
  when stated by the user, or asks the user in one plain-text line when omitted; once progressing on the real case,
  agents may adjust the seat roster on demand while every active or newly added seat continues to obey Locks 1 to 3
  below.
- A manager's word wins over an executor's word in the same name. A session without a marker can receive a first order with an explicit worker assignment.
  A later order requires a title, registration or verified bootstrap record.
- **Only the user seats a manager.** The manager's words count in the title the user gave and nowhere else:
  - Claude Code: `name` in `~/.claude/sessions/<pid>.json`, when `nameSource` is `user` (`/rename`, `--name`). A name
    that Claude Code derived by itself is no designation.
  - agy: the last `/rename <title>` typed in that conversation (`~/.gemini/antigravity-cli/history.jsonl`), or the
    status line's live title when it is a title that was typed with `/rename`.
  - Codex: `thread_name` in `~/.codex/session_index.jsonl`.
- **An executor seat may also come from the bridge-registered name** (`send_to_tty.sh --register odl-runner`). A
  manager's word in a registered name seats nobody: a session never makes itself a manager.
- Conflicting worker markers in the title and registration break the lock. Align both before sending work.
  A first order may assign a worker through `Target Seat:`, `Target Executor:`, `Target Runner:`,
  `Target Audit:`, `/rename` or `--register`. Verified dispatch metadata records the assignment.

## 2. Lock 1: an audit runs above the normal executor's tier, a runner below it

- A tier is a model and an effort. Two tiers are compared **within one brand only**: the model decides first; on
  the same model, the effort. `gemini-4-neon-medium` and `gemini-helium-xhigh` are above `gemini-helium-high`;
  `gemini-helium-medium` and `gemini-4-hydrogen-high` are below it.
- What is known of each brand is in [`seat-tiers.tsv`](../../tools/seat-lock/seat-tiers.tsv), with the source of
  every line. Nothing in it is guessed:

  | Brand | Order of models | Normal executor's tier |
  |---|---|---|
  | agy | Hydrogen < Helium < Neon < Carbon (the user, 2026-12-05; Helium added 2026-12-19) | `gemini-helium-high` (the user, 2026-12-19; replaces `gemini-4-hydrogen-high`) |
  | Claude Code | Haiku < Sonnet < Opus < Fable (the user, 2026-11-10) | not set by the user |
  | Codex | not set by the user | not set by the user |

- Where the user has set no normal tier for a brand, an audit or a runner is measured against the normal executors
  of its own team and brand (the sessions its manager has sent orders to). Where there are none, or the models
  cannot be ordered, the comparison reports `unknown` or `no-reference`. Independent locks still apply.
- **Advisory order gates (user ruling 2026-12-23):** per the user's ruling (`"the rule is ridiculous. any two ai agent sessions should be allowed to send messages with each other"`), inter-session bridge policy gates emit advisory warnings on stderr (`exit 0`) rather than refusing sends on a reserved worker model, a normal executor above its defined ceiling, an audit at low effort, an audit/runner on the wrong side of the normal tier, or an unconfigured interactive default (still reported as violations in `seat-lock check`). Optional `medium..high` bands compare runners to the floor and audits to the ceiling. No band changes today's table. Keep authorized sandboxes. Replies, peer notices and `--raw` setup pass without advisory warnings so the tier can be put right. How to switch a tier:
  - agy: [The Agy Model Tier Rule](../../../agy/rules/model-tier-setup/The_Agy_Model_Tier_Rule.md) (`--model` at
    launch; `send_to_tty.sh --raw <target> "/model <id>"` on a live session, with its side effect on the default).
  - Claude Code and Codex: `/model` in the session (Codex: `/model <model> --reasoning=<level>`).
- A worker using Carbon or Orchestrator breaks the lock. Only a current explicit model, launch setting
  or active dual-model turn establishes Orchestrator. Past alternation and exiting plan mode prove nothing.
  After `/model`, a cached observation is `stale_pending_switch`. Wait for newer status, settings or reply
  evidence, and verify with `seat-lock seat <pid>` or `send_to_tty --read`. Launch and resume with an explicit
  `--model <tier-id>` and authorized mode flags. Never copy and restore global settings around a launch.
- On a confirmed reserved agy parent, `invoke_subagent` cannot inherit (including an omitted or empty Model).
  Explicit schema choices are `flash_lite`, `flash`, `pro`. These labels do not establish a raw model tier.
  For exact pinning use the terminal model IDs in the agy rule.

## 3. Lock 2: the manager's least labour; no idle executor

**The manager** plans, conducts and controls. Running, building, installing and producing data are an executor's
work, or a workflow agent's. In a manager-seated session the harness refuses, at the first word of each command (a
word inside a commit message, a heredoc or an order to another session is not a command):

- pipeline, logger and download runs: `run_logged.py`, `run_logged.sh`, `all_in_one.sh`, `pipe.py`,
  `download_wrapper.sh`, `download_one.sh`, `fetch_dst.py` (their `status` subcommand passes);
- cloud compute: `colab exec|run|install|new|repl|...`, `colab-drive-fetch run`, `gcp-cpu-ctl up|ssh|scp`;
- builds and test runs: `make`, `cmake`, `ninja`, `bazel`, compilers, `cargo build|test|run`, `go build|test`,
  `npm install|run|test`, `pytest`, `tox`, `ctest`, `docker build|run`;
- installs: `pip install`, `uv pip|sync`, `conda install|create`, `apt install`, `brew install`;
- background and detached jobs: a trailing `&`, `nohup`, `setsid`, `screen -d`, `tmux new-session`; in Claude Code
  also `run_in_background`, and a `timeout` above the default 120 s on anything but `git`, `gh`, the bridge,
  `seat-lock`, `check_spec.py`, `user_words.py`, `changed_paths.py` and `ack-rules.sh`.

Reading, git, the bridge, the linters, `--version`, `--help` and `-n` pass. So does the writing of plans, orders and
verdicts. **A hybrid (`+Dirty`) keeps its on-topic jobs:** this lock does not apply to it; Lock 3 does.

**The manager's own check is not labour (2026-12-09).** A manager's independent check for its verdict (P1, P5),
read-only and a few seconds long, such as the per-file check of a split, runs in the manager's own session, directly,
not under `run_logged.py`, which this lock refuses. Its output and its exit code are saved beside the verdict, and
they are its record in place of a line in the job log:

```bash
cd /path/to/project && /usr/bin/python3 -I tools/<check>.py <args> > runs/<step>/<check>-<id>.out 2> runs/<step>/<check>-<id>.err; echo "exit $?" > runs/<step>/<check>-<id>.exit
```

A check that runs long or produces data goes to an executor or a workflow agent, and the manager gives the verdict
from its saved output. This is the check's route, not a way around a refusal: a job the lock refuses still goes to an
executor or a workflow agent (section 6). e7's Committee found the gap on 2026-12-09, when the lock refused the check
that the chunked-pipeline guide had put under `run_logged.py`. The route is the one it took, proposed by the session
that installed the lock and approved by the user (2026-12-09: "yes to your proposal").

**No executor idles.** Every executor works on whatever part of its order is unblocked, and tells its manager
through the bridge when it finishes, stops or is blocked. The manager gives a reporting executor its next order at
once, or says why it has none. Two reminders hold this, each given once, on orders and reports of the last 24 hours:

- A worker receives one reminder for an unanswered live manager order on a bridge turn. Native Codex input
  matches the recipient thread and message digest. A user's own turn is exempt. A progress reply answers
  the order without establishing idle eligibility.
- A manager receives at most one reminder per completion of a live, idle team worker after its prior order.
  Peer managers and unrelated or busy sessions are excluded. Dispatch eligible work, or explain
  `IDLE-REASON [worker]: awaiting user gate`, `zero unblocked non-conflicting tasks` or
  `quota/hardware saturated`. Reasons are recorded. A new completion allows a new reminder.
- A worker claiming a future check or waiting on a job needs an active future wakeup for that job.
  An expired timer, finished synchronous sleep or exited background process does not qualify.
- **Sealed-vote receipts (`E41`, `P38`):** Under [`The_Reviewer_Vote_Independence_Rule.md`](../reviewer-vote-independence/The_Reviewer_Vote_Independence_Rule.md), an assigned non-manager `audit` worker answering its manager's sealed-ballot order sends bare `[R0 SEALED <voter> sha256=<64-hex> path=<file>]` without `[NOTICE]` so `seat_lock.py` records its owed `"reply"`, whereas peer or manager voters send `[NOTICE] [R0 SEALED ...]` (never converting a worker assignment into `[NOTICE]` to evade worker tier gates).

## 4. Lock 3: no timer on the manager

A manager puts no timer and no repeated check on its own session. The harness refuses, in a manager-seated session
(a hybrid included):

| Brand | Refused |
|---|---|
| Claude Code | `ScheduleWakeup` (but `stop: true` passes), `CronCreate`, the `loop` and `schedule` skills, `Monitor` (a hybrid may use it for its own job), `RemoteTrigger` with `create`, `update`, `run` or `create_webhook_trigger` |
| agy | the `schedule` tool with `DurationSeconds` of 60 or more, or with none |
| Codex | the `sleep` tool with `duration_ms` of 60000 or more |
| every brand, in a shell command | a `while`, `until` or `for` loop with a `sleep` in it; `sleep` commands adding up to 60 s or more; `watch`; `crontab` (but `-l` passes); `at`; `batch`; `systemd-run --on-...` |

One wait shorter than 60 s passes. **When a wait is needed, the timer goes on the executor:** the manager orders it
to report when its job ends or at a set time, and ends its turn; the report wakes it. An executor sets the timer on
itself (agy: the `schedule` tool; Codex: a live watcher or pending wakeup; Claude Code: a background job, which calls the session
back when it exits, or `CronCreate` or `ScheduleWakeup`). A manager needs no timer to know whether a nudge arrived:
the bridge prints it and exits 0 (sent), 3 (typed, not submitted), 1 (not sent) or 2 (refused).

## 5. How the locks are held, per brand

One engine decides for every brand: [`general/tools/seat-lock/seat_lock.py`](../../tools/seat-lock/seat_lock.py)
(standard library only). The brand's hook hands it the event; any error lets the call through. A hook says "no
objection" by printing nothing; agy's `Stop` hook prints `{}`. agy 1.5.25 reads `{}`, or an empty `decision`, from a
`PreToolUse` hook as a refusal with no reason (probed with the real binary on 2026-12-06), so only a refusal or a
reminder with its reason is ever printed.

| | Claude Code | agy | Codex |
|---|---|---|---|
| Hook script | `~/.claude/hooks/ai-management-seat-lock.sh` | `~/.gemini/config/hooks/ai-management-seat-lock.sh` | `~/.ai-management/seat-lock/hooks/codex-seat-lock.sh` |
| Wired in | `~/.claude/settings.json`: `PreToolUse` (matcher `Bash\|ScheduleWakeup\|CronCreate\|Skill\|Monitor\|RemoteTrigger`) and `Stop` | `~/.gemini/config/hooks.json`, named hook `ai-management-seat-lock`: `PreToolUse` (matcher `run_command\|schedule\|invoke_subagent`) and `Stop` | `~/.codex/hooks.json`: `PreToolUse` (matcher `.*`) and `Stop`. **The user wires it**: the file is guarded |
| A refusal | `permissionDecision: "deny"` | `decision: "deny"` | `permissionDecision: "deny"` |
| A reminder before a stop | `decision: "block"` | `decision: "continue"` | `decision: "block"` |
| Subagents | left alone (`agent_id` in the event) | left alone (another conversation id) | not told apart: held to the same lock |
| Installer | `claude/hooks/seat-lock/install-claude-seat-lock-hook.sh` | `agy/hooks/seat-lock/install-agy-seat-lock-hook.sh` (proves the hook in the real agy before it wires it) | `codex/hooks/seat-lock/install-codex-seat-lock-hook.sh`, then `--wire` by the user and trust in `/hooks` |

- Per the user's `2026-12-23` ruling ("any two ai agent sessions should be allowed to send messages with each other"), the terminal bridge and both Codex queue paths run `gate` and `check_spec.py --gate-message` on manager orders in **advisory-only** mode (`exit 0`, warnings on stderr, `gate.decision="warn"` in `events.jsonl`); inter-session sends are never blocked by policy gates (`check_spec.py` itself still fails direct linting). Direct manager `codex queue` calls are still checked in `~/.codex` hooks (see section 3).
  `events.jsonl` beside `send.log` records process and thread identities, classification, decision, transport
  and receipt state. Queued means pending, uncertain requires reconciliation, and neither proves review.
  Shared Codex daemons require unique thread ownership. Their parent and working directory cannot identify a sender.
- agy's status line (`agy/tools/statusline/statusline.py`) records each session's live title, state and model in
  `~/.ai-management/seat-lock/agy/<pid>.json` (a `.partial` file, then a rename). It is the only source that
  follows a `/model` switch at once; without it the transcript's last reply is read, then the command line.
- `~/.ai-management/seat-lock/decisions.log` holds every refusal and reminder, tab-separated: time, brand, pid,
  name, lock, text. `stop/` remembers which reminders were given; `live/` holds each hook's last call.
- An installer wires its hook where it was never wired, or where the entry is still the one it wrote (its stamp:
  `~/.ai-management/seat-lock/installed-<brand>.sha256`). An entry that the user, or a session on the user's word,
  took out or changed is left as it is; `--rewire` puts it back, and is the user's. `seat-lock check` prints which
  hooks each brand's settings name (`hooks: ... tools wired | NOT WIRED, stop wired | NOT WIRED`).
- A hook is proved by real tool calls in a real session of its brand before it is wired for every session: an
  ordinary command of an unseated session must run, and a manager's refused one must show its reason. For agy,
  [`prove-agy-seat-lock-hook.sh`](../../../agy/hooks/seat-lock/prove-agy-seat-lock-hook.sh) does it: two print-mode
  sessions in a temporary folder with the hook wired there as a workspace hook, the verdict read from their
  transcripts (exit 0 proved, 1 failed, 3 inconclusive). The agy installer wires nothing, and replaces no live hook
  script, without a passed proof on record for that hook script, engine and agy version
  (`~/.ai-management/seat-lock/proved-agy.json`). `seat-lock check` reports a wired agy tool hook that no proof
  covers, as after an agy update. A copy of the faulty first version fails the proof (2026-12-06).

## 6. Only the user lifts a lock

| What | How | Effect |
|---|---|---|
| The seat | rename the session | no manager's word: no manager's lock. With `+Dirty`: the labour lock is off, the timer lock stays |
| One command | the user runs it: in a terminal tab, or with `! <command>` in a Claude Code session | a command the user runs is no tool call of the agent's, and passes no hook |
| Every lock in a session | start it with `AI_MGMT_SEAT_LOCK_OFF=1` | hooks and gate let everything through |
| One dispatch | `BRIDGE_FORCE_DISPATCH=1` on the bridge command | suppresses advisory tier/handover warnings for that send |
| A hook | the user takes its entry out of the brand's settings, or has a session do it on the user's word | the installers leave it out; the user's `--rewire` puts it back |

These switches are the user's, like `AI_MGMT_RULES_GATE_OFF`: no agent sets one without the user's word in its own
session, and a refusal is reported, not worked around. `AI_MGMT_SEAT_LOCK_TEST_NAME` is the installers' self-test
and nothing else. A manager refused a job hands it to an executor or to a workflow agent; a manager whose user tells
it directly to do a job itself says that the lock refuses it and how the user lifts it.

## 7. Commands

```bash
seat-lock check                              # every live session: seat, tier, tier lock, notes. Exit 0 clean, 1 a lock is broken
seat-lock seat <pid>                         # one session: name, seat, tier and where each was read
seat-lock classify manager 'cd b && make'    # what the locks say about a command for a seat (manager, manager+dirty, executor)
/usr/bin/python3 -I -B ~/AI-management/general/tools/seat-lock/seat_lock.py --selftest
/usr/bin/python3 -I -B ~/AI-management/general/tools/seat-lock/verify_doc_claims.py   # this document's claims, checked against the code
```

Install, on any machine (each installer tests itself and exits non-zero on a failure):

```bash
~/AI-management/general/tools/seat-lock/install-seat-lock.sh
~/AI-management/claude/hooks/seat-lock/install-claude-seat-lock-hook.sh
~/AI-management/agy/hooks/seat-lock/install-agy-seat-lock-hook.sh
~/AI-management/codex/hooks/seat-lock/install-codex-seat-lock-hook.sh          # the hook script only
~/AI-management/codex/hooks/seat-lock/install-codex-seat-lock-hook.sh --wire   # the user, in a terminal tab; then /hooks in Codex
```

Prove the agy hook, and put a lifted hook back (the user's):

```bash
~/AI-management/agy/hooks/seat-lock/prove-agy-seat-lock-hook.sh                  # in the real agy: exit 0 proved, 1 failed, 3 inconclusive
~/AI-management/agy/hooks/seat-lock/install-agy-seat-lock-hook.sh --rewire        # a lifted agy hook back, proved first
~/AI-management/claude/hooks/seat-lock/install-claude-seat-lock-hook.sh --rewire  # lifted Claude Code entries back
```

## 8. What the locks do not see

- Gemini CLI currently lacks seat discovery. Missing evidence is unverified. The queue and terminal logs
  cannot prove delivery, acceptance, or complete coverage of arbitrary transports.

- **Codex is not wired until the user wires it**, and Codex has no record of who gave a thread its name: a thread
  name that Codex made up with a manager's word in it is read as a manager.
- **An agy session renamed before its first message** is recognised from its status line's next refresh, or from
  its registered name. Without the status line installed, register the executor's name.
- **Two brands are never compared.** A Codex audit beside agy executors is "not checked" until the user sets an
  order across them. Claude Code and Codex have no normal tier until the user names one.
- **The labour lock reads commands, not intentions.** `python3 analysis.py` passes (in Claude Code, unless it runs
  in the background or with a timeout above the default), and no file edit is refused. The rule holds all the same.
- **Proved in a live session: agy's hook only.** Claude Code's hook has run under every Bash call of the unseated
  session that wrote it since 2026-12-06 14:18, so an ordinary call passes; its refusals are tested by its self-test,
  not yet in a live manager-seated session. Codex's hook says "no objection" by printing nothing, as the user's own
  Codex hook does; it has not run in Codex, which waits for the user's `--wire`.
- **Project-start scale and active-reporter count (`E40`, `P37`).** `seat_lock.py` enforces per-seat tier, labour,
  anti-idling, and timer locks, and intentionally adds no automatic active-reporter cap (`K`) because after starting
  from the Small, Medium, or Large organizational chart, agents may adjust the seat roster on demand during real
  execution (the user, 2026-12-16).
- **macOS:** written for it (`ps` in place of `/proc`), tested on WSL only as of 2026-12-06.

## 9. Paste-in form

For a `CLAUDE.md`, `AGENTS.md`, or the "Rules" of a handover: [`CLAUDE_md_section13.md`](CLAUDE_md_section13.md).

## 10. Where it is in force

- Every brand: P26 to P28 of [`PLANNER_RULES_BLOCK.md`](../../regulations/executor-regulations/PLANNER_RULES_BLOCK.md)
  and E31, E32 of [`EXECUTOR_RULES_BLOCK.md`](../../regulations/executor-regulations/EXECUTOR_RULES_BLOCK.md), which
  `install-executor-rules.sh` installs for agy, Codex and Claude Code; and the required reading list of
  [The Mandatory Repo-Read Rule](../mandatory-repo-read/The_Mandatory_Repo_Read_Rule.md).
- The hooks and the bridge gate of section 5, on the WSL machine since 2026-12-06 (Claude Code 2.1.337, agy 1.5.25;
  Codex 0.174.0 after the user's `--wire`). agy's tool lock (`PreToolUse`) is in force after the user's `--rewire`:
  the user had it lifted on 2026-12-06, when its first version refused every command of every agy session, and the
  installer proves the hook in the real agy before it puts it back.
- Claude Code's machine rules file `~/.claude/CLAUDE.md` is guarded: the user adds section 13 from the paste-in form.

Check what is installed:

```bash
grep -c "ai-management-seat-lock" ~/.claude/settings.json ~/.gemini/config/hooks.json
grep -c "codex-seat-lock" ~/.codex/hooks.json
seat-lock check
```
