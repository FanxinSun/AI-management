---
name: showreply
description: Open, backfill, or pin answers to direct user questions in a persistent Windows Terminal side pane (`showreply`) so user Q&A is never drowned out by inter-agent bridge messages.
---

# Direct-Answer Windows Terminal Sidebar (`showreply`)

Use `~/.local/bin/showreply` when you want to view, backfill, mute, unmute, or explicitly pin a direct user question/decision note in the persistent side pane beside a session's Windows Terminal tab.

Routine answers to direct user prompts — plus bridge-triggered turns where an agent asks for a **User Gate, approval, or decision** — in `agy`, Claude Code, and Codex are pushed automatically on `Stop` via `seat_lock.py` (`notify_showreply`) and `statusline.py` (`--sync-pid`) **only for `MoC`, `Committee`, and `Council` sessions** (whole-word, case-insensitive). Other sessions (executors, runners, auditors, unnamed tabs) do not auto-open or auto-push unless `AI_MGMT_SHOWREPLY_ALL=1` is set; manual `--backfill` and `--pin` remain available on any tab. By default, the sidebar uses the `22pt` `"Direct Answers"` Windows Terminal profile (`SHOWREPLY_FONT_SIZE` in `install-showreply.sh`) and displays a concise complete-sentence abstract (`[f]` toggles Full view; `[c]` copies the full answer).

## Commands

- **Open / backfill last 5 direct Q&As on the caller's tab (add `--full` to start in full-text view):**
  ```bash
  ~/.local/bin/showreply --backfill 5
  ```
- **Target another session's tab by PID (without disturbing other tabs):**
  ```bash
  ~/.local/bin/showreply --target-pid <pid> --backfill 5
  ```
- **Pin a high-visibility user question or decision gate into the sidebar:**
  ```bash
  ~/.local/bin/showreply --pin "User Decision Needed" "Option A: ... Option B: ..."
  ```
- **Locate the Windows Terminal HWND and tab index (read-only):**
  ```bash
  ~/.local/bin/showreply --locate
  ```
- **Mute, unmute, or close the sidebar:**
  ```bash
  ~/.local/bin/showreply --mute
  ~/.local/bin/showreply --unmute
  ~/.local/bin/showreply --close
  ```

## Rules

- Always invoke `~/.local/bin/showreply` synchronously; never call raw `wt.exe -w 0 split-pane` directly.
- Set `AI_MGMT_SHOWREPLY_OFF=1` in environment if a headless/automated test run should suppress automatic Stop-hook opening.
