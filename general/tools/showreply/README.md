# Direct-Answer Windows Terminal Sidebar (`showreply`)

**AI-management sessions never use the sidebar.** Show everything in the main conversation, including direct answers and pending user decisions. This applies to every agent and role, including manual opens, pins, backfills, and `AI_MGMT_SHOWREPLY_ALL=1`. Closing or muting an existing viewer remains available.

The filter checks the target session title and project directory, including `AI-management-private` and subdirectories. It accepts case variations, spaces, hyphens, underscores, and the abbreviation `AI mgmt`. A reference to the repository in another project's conversation does not exclude that project.

## Only two reasons to open or update the sidebar in other projects

1. **The user asked directly.** Show the answer to a question or instruction the user entered in this session. A direct request to open history or pin an answer also qualifies.
2. **The user must decide now.** Show a pending approval or choice addressed to the user, even after an agent message.

Routine status, agent reports, dispatches, command handoffs, and mentions of future or resolved gates stay out. The same rule applies to automatic delivery and agent use of manual commands.

## How It Works

1. **Direct-vs-bridge isolation & User-Gate detection (`extract_direct_user_text`, `detect_user_gate_prompt`):**
   - Strips `<USER_REQUEST>`, `<ADDITIONAL_METADATA>`, `<SYSTEM_MESSAGE>`, `<CONTEXT_SUMMARY>`, `<environment_context>`, and harness prefixes (`# AGENTS.md instructions`, `Stop hook feedback:`, `Caveat:`, `[Request interrupted`).
   - The bridge flattens a message onto one line. Terminal input can move a suffix ahead of the sender tag or drop the first characters before either transcript is written. The [shared sender filter](../_bridge_tags.py) recognizes intact tags anywhere and damaged prefixes such as `rom lab-worker]` at the start of a line. It excludes that line and keeps separate queued user lines. The viewer rechecks old direct entries without editing stored logs. A deferred automatic open rechecks its triggering entry before splitting the tab.
   - Drops automated notices and bare slash commands. With no direct request, only a current request for a decision or approval in the final answer qualifies. The sidebar displays a `USER GATE` badge and the question. Detection uses English text patterns, so unusual phrasing may be missed.
2. **Untruncated transcript extraction:**
   - **agy** reads `transcript.jsonl` and retrieves clipped prompts and answers from `transcript_full.jsonl` by step and type. An unrecoverable clipped prompt cannot establish a direct request.
   - **Claude Code & Codex:** Reads the session JSONL / rollout JSONL (skipping tool-only intermediate blocks and Codex `commentary` phase messages).
3. **Automatic Stop-hook push (`seat_lock.py`) — supervisor sessions only:**
   - The Stop hook in `general/tools/seat-lock/seat_lock.py` and the agy statusline's `--sync-pid` use the same filter. Duplicate entries cannot reopen a closed pane.
   - Restricted to **`MoC`**, **`Committee`**, and **`Council`** sessions (whole-word, case-insensitive match on session name/title); other sessions (executors, runners, auditors, unnamed tabs) do not auto-open or auto-push to the sidebar.
   - `AI_MGMT_SHOWREPLY_ALL=1` broadens session eligibility only. `AI_MGMT_SHOWREPLY_OFF=1` disables automatic delivery.
   - `--direct-only` retains terse agy bridge acknowledgments while allowing both sidebar triggers. The legacy `--allow-gates` clears terse mode. Changing mode or unmuting waits for the next eligible reply.
4. **Concise Abstract by default + larger font (`22pt`):**
   - Long or structured answers are automatically summarized into complete sentences (a short lead verdict + up to 4 key bullets via `build_answer_abstract`, stripping verbose parentheticals, table grids, fenced code dumps, and long `file:///` paths with zero `...` ellipsis truncation) so answers fit cleanly at `22pt` without scrolling. Full text stays in `<tab-key>.jsonl` for `[f]` (toggle Full/Abstract) and `[c]` (Copy full answer).
   - `install-showreply.sh` registers a hidden `"Direct Answers"` Windows Terminal profile (`font.size: 22`, matching the terminal's comfortable zoomed size; customizable via `SHOWREPLY_FONT_SIZE=<N>`), which `showreply` passes via `wt.exe split-pane -p "Direct Answers"`.
5. **Fail-closed Windows Terminal sidebar (`--pane`):**
   - [The shared sidebar helper](../_wt_sidebar.py) uses a temporary invisible title marker and UI Automation to identify the owning tab. A title match alone can support `--locate` but cannot authorize a split.
   - Only split when the owning window is already visible, in front, and on the correct tab with keyboard focus in the terminal and 750 ms without user input. Recheck immediately before launching the split and return keyboard focus to the original pane in the same command. Never activate, restore, select a tab, or synthesize keystrokes. The legacy `--focus` option has no effect.
   - A `deferred` result means the answer is saved. A separate observer waits for the user to return, then rechecks the session, window, and tab before opening. Closing or muting cancels the wait. New eligible replies supersede the pending open and retain the recorded answers. If a tab disappears or cannot be identified, the history stays available for backfill.
   - Once open, subsequent answers append to `~/.ai-management/direct-answers/<tab-key>.jsonl` and refresh inside the live pane within `0.25 s` with zero focus changes or extra splits.
   - Runs purely on the main screen buffer with **zero** VT mouse-tracking (`?1000h`..`?1006h`) and **zero** altscreen (`?1049h`) escape sequences so native Windows Terminal mouse drag-selection and wheel scrollback always work.

## Keybindings Inside the Sidebar

- `p` / `Left`: previous direct Q&A entry
- `n` / `Right`: next direct Q&A entry
- `f`: toggle Abstract view vs Full untruncated view (pass `--full` to start in full view)
- `g` / `Home` and `G` / `End`: jump to first / latest entry
- `a`: toggle single-entry view vs history view
- `c`: copy current **full** answer to Windows clipboard (`clip.exe`)
- `m`: mute auto-opening for this tab and close the pane (re-enable anytime with `showreply --unmute`)
- `q` / `Esc` / `Ctrl+C` closes the pane until the next direct answer or user decision.

## Installation

```bash
bash /home/rog/AI-management/general/tools/showreply/install-showreply.sh
```

Set `SHOWREPLY_SKIP_WT_PROFILE=1` to update only the WSL executable and skills while preserving the existing terminal profile.
