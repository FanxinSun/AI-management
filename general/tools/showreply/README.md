# Direct-Answer Windows Terminal Sidebar (`showreply`)

Automatically mirrors a session's final answer to any **direct user prompt** into a persistent, live-updating Windows Terminal right-hand side pane beside that session's tab, while filtering out `[from <sender>]` inter-agent bridge traffic, `[DOWNLOAD ...]` / `[PIPELINE ...]` automated notices, and bare slash commands.

## How It Works

1. **Direct-vs-bridge isolation & User-Gate detection (`extract_direct_user_text`, `detect_user_gate_prompt`):**
   - Strips `<USER_REQUEST>`, `<ADDITIONAL_METADATA>`, `<SYSTEM_MESSAGE>`, `<CONTEXT_SUMMARY>`, `<environment_context>`, and harness prefixes (`# AGENTS.md instructions`, `Stop hook feedback:`, `Caveat:`, `[Request interrupted`).
   - Drops `[from <sender>]` bridge lines (`send_to_tty`, `agy-auto-resume`), `[DOWNLOAD ...]` / `[PIPELINE ...]` lines, and bare no-text slash commands (`/model`, `/rename ...`, etc.).
   - If no direct user text remains in the turn (pure bridge/inter-agent traffic), the turn is ignored unless the agent reply actively asks the user for a **User Gate, approval, or decision** (upload/submit, push, deletion, budget, outbound text, choice/scale decision), in which case it is highlighted with a `USER GATE` badge and its ask sentence is surfaced in the abstract. Routine status/future-deferred mentions remain ignored.
2. **Untruncated transcript extraction:**
   - **agy:** Reads `transcript.jsonl` and automatically looks up sibling `transcript_full.jsonl` when `truncated_fields` contains `"content"`. Collects queued direct user prompts across the turn span.
   - **Claude Code & Codex:** Reads the session JSONL / rollout JSONL (skipping tool-only intermediate blocks and Codex `commentary` phase messages).
3. **Automatic Stop-hook push (`seat_lock.py`) — supervisor sessions only:**
   - Wired into `general/tools/seat-lock/seat_lock.py` (`notify_showreply`) and `agy/tools/statusline/statusline.py` (`--sync-pid`) whenever a `Stop` hook or turn finishes cleanly (`return None` / `{}`).
   - Restricted to **`MoC`**, **`Committee`**, and **`Council`** sessions (whole-word, case-insensitive match on session name/title); other sessions (executors, runners, auditors, unnamed tabs) do not auto-open or auto-push to the sidebar.
   - Override with `AI_MGMT_SHOWREPLY_ALL=1` to enable auto-display on any session, or disable everywhere with `AI_MGMT_SHOWREPLY_OFF=1`. Manual CLI commands (`--backfill`, `--pin`) remain available on any tab.
4. **Concise Abstract by default + larger font (`22pt`):**
   - Long or structured answers are automatically summarized into complete sentences (a short lead verdict + up to 4 key bullets via `build_answer_abstract`, stripping verbose parentheticals, table grids, fenced code dumps, and long `file:///` paths with zero `...` ellipsis truncation) so answers fit cleanly at `22pt` without scrolling. Full text stays in `<tab-key>.jsonl` for `[f]` (toggle Full/Abstract) and `[c]` (Copy full answer).
   - `install-showreply.sh` registers a hidden `"Direct Answers"` Windows Terminal profile (`font.size: 22`, matching the terminal's comfortable zoomed size; customizable via `SHOWREPLY_FONT_SIZE=<N>`), which `showreply` passes via `wt.exe split-pane -p "Direct Answers"`.
5. **Fail-closed Windows Terminal sidebar (`--pane`):**
   - Reuses the `SetConsoleTitleW` marker + UI Automation `(HWND, tab_index)` handshake to split only the owning tab (`wt.exe -w 0 focus-tab -t <idx> ; split-pane -V -s 0.42 ... ; move-focus left`), keeping focus on the left conversation pane and restoring any other active foreground window.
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
- `q` / `Esc` / `Ctrl+C`: close the pane (will re-open automatically on the next direct user Q&A)

## Installation

```bash
bash /home/rog/AI-management/general/tools/showreply/install-showreply.sh
```
