# The `agy` Model Tier & Single-Model Executor Setup Rule

**Rule (set by the user, 2026-12-05):** every Antigravity CLI (`agy`) executor runs on an explicit **single model** matched to its seat—never on `Orchestrator` (`gemini-pro-orchestrator*`) and never on `Carbon` (`gemini-4-carbon-*`), which is reserved for the Committee / Manager / Planner seat:

| Seat | Approved `agy` Model (`--model` / `/model`) | Notes |
|---|---|---|
| **Normal executor** (`tree`, `prep`, `runner`, training, feature engineering, script delivery, browser/cloud execution) | **`gemini-4-hydrogen-high`** (`Gemini 4 Hydrogen (High)`) | Default executor setting (`gemini-4-hydrogen-medium` acceptable for purely procedural runner loops). Fast single-model execution with zero dual-pass `Orchestrator` overhead. |
| **Audit / fail-closed verifier / subtle review executor** (including when an `agy` session replaces a quota-exhausted `codex` auditor) | **`gemini-4-neon-high`** (`Gemini 4 Neon (High)`) *(or `gemini-4-neon-medium` for lighter checks)* | Extra reasoning depth catches subtle schema, boundary, and fail-closed verification edge cases without consuming `Carbon`. |
| **Committee / Manager / Planner** | **`gemini-4-carbon-high`** (`Gemini 4 Carbon (High)`), **`gemini-4-neon-xhigh`**, or **`Orchestrator`** (as set by the user) | Frontier tier (`Carbon > Neon > Hydrogen`); reserved strictly for planning, architecture, and verdicting. |

---

## Why

1. **Bare `agy` inherits `~/.gemini/antigravity-cli/settings.json`:** On 2026-12-05, replacing a quota-exhausted `codex` executor in its terminal tab with bare `agy --dangerously-skip-permissions` (omitting `--model`) caused the new executor to inherit `"model": "Orchestrator (Neon)"` (`planner: Gemini 4 Neon (Medium)` + `executor: Gemini 4 Hydrogen (High)`) from `~/.gemini/antigravity-cli/settings.json`, adding unnecessary dual-model orchestration overhead on a worker seat.
2. **Tier hierarchy (`Carbon > Neon > Hydrogen`) & shared Gemini pool:** Never guess relative model strength or quota pools from memory—inspect `agy models` and `agy usage` directly (E1). `Carbon` is stronger/heavier than `Neon` and `Hydrogen`, and all Gemini models in `agy` draw from the same `Gemini Models` weekly and 5-hour quota pool (`agy usage`), while Claude/GPT models draw from a separate pool.

---

## How to Apply

1. **Pass `--model` explicitly whenever launching a new `agy` executor:**
   ```bash
   # Normal executor
   agy --dangerously-skip-permissions --model gemini-4-hydrogen-high

   # Audit / fail-closed verifier executor
   agy --dangerously-skip-permissions --model gemini-4-neon-high
   ```
   *(Passing `--model` at launch sets that session's model without overwriting `~/.gemini/antigravity-cli/settings.json`, or use `--settings '{"model":"Gemini 4 Hydrogen (High)"}'` when an ephemeral override is needed.)*

2. **Switching a live `agy` session safely via the bridge:**
   - First verify via `send_to_tty --read <target>` that the session's LLM turn is idle (`STOPPED` in the status bar, empty `>` prompt—even if a background shell task is running).
   - Send `/model`:
     ```bash
     send_to_tty --raw <target> "/model gemini-4-hydrogen-high"   # normal executor
     send_to_tty --raw <target> "/model gemini-4-neon-high"       # audit executor
     ```
   - **Global side-effect warning:** Running `/model <id>` inside an `agy` TUI updates `"model"` in `~/.gemini/antigravity-cli/settings.json`, changing the default for later `agy` launches. Always verify both the target tab's status bar (`send_to_tty --read <target>`) and `~/.gemini/antigravity-cli/settings.json` afterwards (keeping `"Gemini 4 Hydrogen (High)"` or the user's chosen default intact).

3. **Check:**
   ```bash
   agy models
   agy usage
   grep -n '"model"' ~/.gemini/antigravity-cli/settings.json
   ```
