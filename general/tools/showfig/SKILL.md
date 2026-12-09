---
name: showfig
description: Show jpg/png figures, plots, charts and screenshots to the user in a Windows Terminal side pane (Sixel) with `showfig`. Use whenever you make, inspect or discuss a plot, chart, figure or image, and whenever the user asks to see an image file.
---

# Show figures in a Windows Terminal side pane

`~/.local/bin/showfig` draws `.jpg`/`.png` files as full-colour pixels, bottom-aligned in a split pane beside a Windows Terminal tab: **this session's own tab** by default, or with `--target-pid` the tab of another session, where the user views the figures. No sudo; Pillow and NumPy only. The agent TUIs (`agy`, `claude`, `codex`) strip or ignore terminal graphics inside their own text, so the side pane is the way to show an image.

## Rules for `agy`, Claude Code, Codex, and Gemini agents

1. **Show figures where the user views them** (The Act-On-It Rule, 2026-12-08:
   `~/AI-management/general/rules/act-on-it/The_Act_On_It_Rule.md`).
   - Before you call `showfig`, find out where the user views this work: a viewer pane already open in another
     session's tab, or the user's word. After a compaction, take it from your transcript, not from the summary.
   - Refresh that viewer with `showfig --target-pid <pid> <files>`; `showfig --target-pid <pid> --locate` prints that
     tab without splitting it, and `send_to_tty.sh --list` gives the sessions' pids.
   - Never open a pane in the tab where the user types to you unless the user views figures there (incident
     2026-12-08: `e2 viz review` opened a figure in its own tab while the user viewed the set in another session's
     pane; the user: "huh? why show it here?"). A refresh that lies within your task is done, not offered.
2. **Always call `showfig` — never call raw `wt.exe -w 0 sp` / `split-pane` yourself.**
   - `wt.exe -w 0` targets whichever Windows Terminal window and tab were **most recently focused**, not the calling agent's own tab. Calling `wt.exe -w 0 sp` directly splits unrelated tabs whenever the user is looking at another window or tab (incident 2026-12-05: `e2 viz executor` split two unrelated windows while its own tab got no sidebar).
   - Running `wt.exe` via non-blocking `Popen` or background `&` inside an agent tool shell drops the pane silently when the tool shell exits before `wt.exe` finishes its IPC handoff.
3. **How `showfig` guarantees the right tab (fail-closed):**
   - Resolves the caller's exact `WSL_INTEROP` socket (walking `/proc` to `Relay(<N>)`, including Codex `0.171+` `app-server` TUI lookup).
   - Attaches to that tab's `wsl.exe` console, locates the exact Windows Terminal `(HWND, tab_index)` via a brief `SetConsoleTitleW` marker + UI Automation scan (immune to spinner animations and duplicate tab titles), activates and **verifies** `GetForegroundWindow() == targetHwnd` and `tab.IsSelected == True` before invoking `wt.exe` synchronously with `focus-tab -t <idx> ; split-pane -V ...`.
   - Waits for the viewer's `--ready-file` handshake before reporting success (exits non-zero if anything fails — never splits a wrong tab and never falsely reports success).
   - Automatically closes any prior `showfig` pane on the same tab before opening the new one (no stacked sliver panes), and restores the user's previous foreground window if another window was active.

## For visualization, plotting and data-analysis work

After you save a plot or figure, show it where the user views it (rule 1) with `showfig`, then say in one line which file(s) you showed, and in which tab:

- `showfig /abs/path/fig.png` opens (or replaces) the side pane on your own tab. The user closes it with `q`, Enter, or Esc.
- `showfig --target-pid <pid> /abs/path/fig.png` opens (or replaces) it on the tab of the session with that pid.
- `showfig a.png b.png c.png` opens one pane; the user flips with `n`, `p`, or Space. Use it for a set of plots.
- Pass absolute paths and run synchronously via your shell tool (never background `&`).

## Useful flags & other modes

- `showfig --locate` prints JSON `{hwnd, tab_index, tab_title, wsl_interop, ...}` for your tab without modifying focus or splitting.
- `showfig --target-pid <agent_pid> fig.png` targets that agent's tab: the way to refresh a viewer the user keeps in another session's tab (rule 1). With `--locate` it prints that tab's JSON without splitting it.
- `showfig --size 0.6 fig.png` (or `SHOWFIG_PANE_SIZE=0.6`) changes pane width fraction (default `0.45`).
- `showfig --focus fig.png` (or `SHOWFIG_RESTORE_FOCUS=0`) keeps Windows focus on the figure's window even if another window was active.
- `showfig --keep-existing fig.png` keeps any existing `showfig` pane on the same tab instead of replacing it.
- `showfig --new-window fig.png` opens a standalone Windows Terminal window instead of splitting a tab.
- `showfig --here fig.png` draws Sixel in the current terminal (plain shell tab only; never from an agent tool shell).
- `showfig --inline fig.png --cols 80` prints half-block text (`agy` strips its colour).
- `showfig --sixel fig.png` writes raw Sixel to stdout.

Needs Windows Terminal with Sixel (`1.22+`), `wt.exe`, and `powershell.exe` on WSL. Not for sending images between agents.
