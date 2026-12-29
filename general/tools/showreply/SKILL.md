---
name: showreply
description: Show direct answers and pending user decisions in Windows Terminal. Never open a sidebar for AI-management sessions.
---

# Direct-Answer Windows Terminal Sidebar (`showreply`)

**AI-management sessions never use the sidebar.** Keep all answers and approval requests in the main conversation. This includes the public and private projects, their subdirectories, and sessions identified by title, across all agents and roles. Never pin or backfill these tabs. This exception takes precedence over both triggers and the all-sessions override.

## Only two reasons to open or update the sidebar in other projects

1. **The user asked directly.** Show the answer to the user's own question or instruction in this session. Open history or pin an answer when the user explicitly asks.
2. **The user must decide now.** Show a specific pending approval or choice addressed to the user, even when an agent message prompted it. State the decision clearly.

Never open, refresh, backfill, or pin routine agent reports, acknowledgments, dispatches, command handoffs, automated notices, or mentions of future or resolved gates. Treat a line with a `[from …]` tag anywhere as agent traffic. This includes damaged sender tags at the start of a line, such as `rom lab-worker]`. Preserve separate user lines queued with it. Let automatic delivery handle eligible replies once. Respect mute and close settings.

Automatic delivery is limited to **MoC, Committee, and Council** sessions in agy, Claude Code, and Codex. The Stop hook and agy statusline use the same filter. `AI_MGMT_SHOWREPLY_ALL=1` broadens session eligibility only. The `--direct-only` setting keeps agy acknowledgments terse while allowing both cases above. The default 22pt view shows an abstract. Press `f` for full text or `c` to copy.

## Open quietly

Never bring a window forward, restore a minimized window, select another tab, simulate keys, or open a separate window to get attention. This applies to manual requests and pending approvals too. If the result says `deferred`, the answer is saved and the tool will wait for the user to return to that tab. Do not retry or report the pane as open. Closing or muting cancels the wait. The legacy `--focus` flag has no effect.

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

- Always invoke `~/.local/bin/showreply` synchronously. Never call raw `wt.exe -w 0 split-pane` directly.
- Set `AI_MGMT_SHOWREPLY_OFF=1` in environment if a headless/automated test run should suppress automatic Stop-hook opening.
