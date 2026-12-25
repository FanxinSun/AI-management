## 13. Team seats and their locks: tiers, least labour, no idling, no timer on the manager

Set by the user on 2026-12-06, verbatim: "add some hard locks to the manager/executor team working combination
setup: 1. planner is manager; audit is a special executor, with a higher model/effort compared with normal executor;
runner is an executor runs well planned activities without too much thinking on its own, and has a lower
model/effort compared with normal executor 2. the manager should keep himself lowest effort on running physical
work/manual labour, but focus on planning/conducting/controlling the whole situation; all the executors should avoid
idling as much as possible, to keep the project progressing forward 3. the manager should not add any time (time
scheduled repeated check) on himself; if timer is needed, he should add timer to the executors rather than on
himself. the above applies to all ai brands, including agy/claude/codex". The rules below bind the seat, whatever the
brand.

A seat is read from the session's name, by whole words: Manager, Router, Committee, MoC, CEO, CTO or Planner seats a
manager (with Dirty beside it, a hybrid that does its on-topic jobs); Audit or Auditor an audit; Runner a runner;
Executor, Exec, Prep or Tree a normal executor. Only the title the user gave seats a manager; an executor seat may
also come from the bridge-registered name.

- Tiers. An audit runs on a model or effort strictly above the normal executor's, a runner strictly below it,
  compared within one brand (the model first, then the effort). Per the user's `2026-12-23` ruling ("any two ai
  agent sessions should be allowed to send messages with each other"), inter-session bridge policy gates
  (seat/tier, handover, and `claude`-dispatch) are advisory-only (`exit 0`, stderr warnings): they never block
  messages between two sessions, while seat/tier locks remain visible in `seat-lock check`.
- The manager's least labour. A manager plans, conducts and controls. Runs, builds, installs, test runs, data
  production, and background or long jobs go to an executor or a workflow agent: a hook refuses them in a
  manager-seated session. A `+Dirty` hybrid keeps its on-topic jobs.
- No idle executor. An executor works on whatever is unblocked and tells its manager through the bridge when it
  finishes, stops or is blocked; a manager gives a reporting executor its next order at once or says why it has
  none. A Stop hook reminds each of them once (an executor, only at the end of a turn that a bridge message
  started).
- No timer on the manager. A manager sets no wake-up, cron, loop, watch, or wait of a minute or more on itself:
  a hook refuses them. When a wait is needed the timer goes on the executor, whose report wakes the manager.

Only the user lifts a tool-use or Stop lock: by the session's name, by running the command in a terminal tab or
with `! <command>`, by `AI_MGMT_SEAT_LOCK_OFF=1` at launch, or by taking a hook's entry out (an installer puts it
back only with the user's `--rewire`). `BRIDGE_FORCE_DISPATCH=1` suppresses advisory bridge warnings. No agent sets
one of these, and a refusal is reported, not worked around. `seat-lock check` shows every session's seat, tier and
lock.

Full text: ~/AI-management/general/rules/team-seat-locks/The_Team_Seat_Lock_Rule.md; planner rules P26 to P28 and
executor rules E31, E32 in ~/AI-management/general/regulations/executor-regulations/.
