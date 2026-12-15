# The `agy` Model Tier & Single-Model Executor Setup Rule

**Rule (set by the user, 2026-12-05; the runner's and the audit's tiers amended by the user on 2026-12-06, see the table and the note under it):** every Antigravity CLI (`agy`) executor runs on an explicit **single model** matched to its seat—never on `Orchestrator` (`gemini-pro-orchestrator*`) and never on `Carbon` (`gemini-4-carbon-*`), which is reserved for the Committee / MoC / Manager / Planner seat:

| Seat | Approved `agy` Model (`--model` / `/model`) | Notes |
|---|---|---|
| **Normal executor** (`tree`, `prep`, training, feature engineering, script delivery, browser/cloud execution) | **`gemini-4-hydrogen-high`** (`Gemini 4 Hydrogen (High)`) | Default executor setting. Fast single-model execution with zero dual-pass `Orchestrator` overhead. |
| **Runner** (well-planned runs and procedural loops; the user, 2026-12-06) | **`gemini-4-hydrogen-medium`** (or `gemini-4-hydrogen-low`) | Strictly below the normal executor's tier: a runner runs the plan as written, with little thinking of its own. Until 2026-12-06 this table put `runner` with the normal executors and called `medium` "acceptable"; the user's rule of 2026-12-06 replaces that. |
| **Audit / fail-closed verifier / subtle review executor** (including when an `agy` session replaces a quota-exhausted `codex` auditor) | **`gemini-4-neon-high`** (`Gemini 4 Neon (High)`) *(or `gemini-4-neon-medium` for lighter checks)* | Strictly above the normal executor's tier (the user, 2026-12-06). Extra reasoning depth catches subtle schema, boundary, and fail-closed verification edge cases without consuming `Carbon`. |
| **Committee / MoC / Manager / Planner** | **`gemini-4-carbon-high`** (`Gemini 4 Carbon (High)`), **`gemini-4-neon-xhigh`**, or **`Orchestrator`** (as set by the user) | Frontier tier (`Carbon > Neon > Hydrogen`); reserved strictly for planning, architecture, and verdicting. |

**Amended 2026-12-06** (the user: "audit is a special executor, with a higher model/effort compared with normal
executor; runner ... has a lower model/effort compared with normal executor"). The bridge refuses a manager's order
to an audit that is not above `gemini-4-hydrogen-high`, or to a runner that is not below it, until its tier is
switched: [The Team Seat Lock Rule](../../../general/rules/team-seat-locks/The_Team_Seat_Lock_Rule.md).
`seat-lock check` shows each session's seat and tier.

---

## Why

1. **Bare `agy` inherits `~/.gemini/antigravity-cli/settings.json`:** On 2026-12-05, replacing a quota-exhausted `codex` executor in its terminal tab with bare `agy --dangerously-skip-permissions` (omitting `--model`) caused the new executor to inherit `"model": "Orchestrator (Neon)"` (`planner: Gemini 4 Neon (Medium)` + `executor: Gemini 4 Hydrogen (High)`) from `~/.gemini/antigravity-cli/settings.json`, adding unnecessary dual-model orchestration overhead on a worker seat.
2. **Tier hierarchy (`Carbon > Neon > Hydrogen`) & shared Gemini pool:** Never guess relative model strength or quota pools from memory—inspect `agy models` and `agy usage` directly (E1). `Carbon` is stronger/heavier than `Neon` and `Hydrogen`, and all Gemini models in `agy` draw from the same `Gemini Models` weekly and 5-hour quota pool (`agy usage`), while Claude/GPT models draw from a separate pool.

---

## How to Apply

1. **Launch and resume with explicit `--model <tier-id>` and the session's authorized mode flags.**
   Preserve deliberate restrictions. The autonomous examples below apply only to sessions authorized for that mode.
   Never race other sessions by copying and restoring global `settings.json`.
   ```bash
   # Normal executor
   agy --dangerously-skip-permissions --model gemini-4-hydrogen-high

   # Audit / fail-closed verifier executor
   agy --dangerously-skip-permissions --model gemini-4-neon-high

   # Runner
   agy --dangerously-skip-permissions --model gemini-4-hydrogen-medium
   ```
   *(Passing `--model` at launch sets that session's model without overwriting `~/.gemini/antigravity-cli/settings.json`, or use `--settings '{"model":"Gemini 4 Hydrogen (High)"}'` when an ephemeral override is needed.)*

2. **Switching a live `agy` session safely via the bridge:**
   - First verify via `send_to_tty --read <target>` that the session's LLM turn is idle (`STOPPED` in the status bar, empty `>` prompt—even if a background shell task is running).
   - Send `/model`:
     ```bash
     send_to_tty --raw <target> "/model gemini-4-hydrogen-high"   # normal executor
     send_to_tty --raw <target> "/model gemini-4-neon-high"       # audit executor
     send_to_tty --raw <target> "/model gemini-4-hydrogen-medium" # runner
     ```
   - **Global side-effect warning:** Running `/model <id>` inside an `agy` TUI updates `"model"` in `~/.gemini/antigravity-cli/settings.json`, changing the default for later `agy` launches. Always verify both the target tab's status bar (`send_to_tty --read <target>`) and `~/.gemini/antigravity-cli/settings.json` afterwards (keeping `"Gemini 4 Hydrogen (High)"` or the user's chosen default intact).

   - Wait for newer status or reply evidence after switching. The order gate holds `stale_pending_switch`.
     Carbon and Orchestrator are refused on worker seats, as are above-ceiling normal executors and low audits.
     The `invoke_subagent` Model enum is `inherit | flash_lite | flash | pro`. Confirmed reserved parents must
     choose a non-inherited option. The enum supplies no exact model guarantee. Use terminal executors pinned
     to `gemini-4-hydrogen-high` or `gemini-4-neon-high` when exact tiers matter.

3. **Check:**
   ```bash
   agy models
   agy usage
   grep -n '"model"' ~/.gemini/antigravity-cli/settings.json
   ```
