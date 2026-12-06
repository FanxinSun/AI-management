---
name: showfig
description: Show jpg/png figures, plots, charts and screenshots to the user in a Windows Terminal side pane (Sixel) with `showfig`. Use whenever you make, inspect or discuss a plot, chart, figure or image, and whenever the user asks to see an image file.
---

# Show figures in a Windows Terminal side pane

`~/.local/bin/showfig` draws `.jpg`/`.png` files as full-colour pixels, bottom-aligned in a split pane beside **this session's own tab**. No sudo; Pillow and NumPy only. The agent TUIs (`agy`, `claude`, `codex`) strip or ignore terminal graphics inside their own text, so the side pane is the way to show an image.

## Rules for `agy`, Claude Code, Codex, and Gemini agents

1. **Always call `showfig` — never call raw `wt.exe -w 0 sp` / `split-pane` yourself.**
   - `wt.exe -w 0` targets whichever Windows Terminal window and tab were **most recently focused**, not the calling agent's own tab. Calling `wt.exe -w 0 sp` directly splits unrelated tabs whenever the user is looking at another window or tab (incident 2026-12-05: `e2 viz executor` split two unrelated windows while its own tab got no sidebar).
   - Running `wt.exe` via non-blocking `Popen` or background `&` inside an agent tool shell drops the pane silently when the tool shell exits before `wt.exe` finishes its IPC handoff.
2. **How `showfig` guarantees your own tab (fail-closed):**
   - Resolves the caller's exact `WSL_INTEROP` socket (walking `/proc` to `Relay(<N>)`, including Codex `0.171+` `app-server` TUI lookup).
   - Attaches to that tab's `wsl.exe` console, locates the exact Windows Terminal `(HWND, tab_index)` via a brief `SetConsoleTitleW` marker + UI Automation scan (immune to spinner animations and duplicate tab titles), activates and **verifies** `GetForegroundWindow() == targetHwnd` and `tab.IsSelected == True` before invoking `wt.exe` synchronously with `focus-tab -t <idx> ; split-pane -V ...`.
   - Waits for the viewer's `--ready-file` handshake before reporting success (exits non-zero if anything fails — never splits a wrong tab and never falsely reports success).
   - Automatically closes any prior `showfig` pane on the same tab before opening the new one (no stacked sliver panes), and restores the user's previous foreground window if another window was active.

## For visualization, plotting and data-analysis work

After you save a plot or figure, open it on your tab with `showfig`, then say in one line which file(s) you showed:

- `showfig /abs/path/fig.png` opens (or replaces) the side pane on your own tab. The user closes it with `q`, Enter, or Esc.
- `showfig a.png b.png c.png` opens one pane; the user flips with `n`, `p`, or Space. Use it for a set of plots.
- Pass absolute paths and run synchronously via your shell tool (never background `&`).

## Useful flags & other modes

- `showfig --locate` prints JSON `{hwnd, tab_index, tab_title, wsl_interop, ...}` for your tab without modifying focus or splitting.
- `showfig --target-pid <agent_pid> fig.png` targets a specific running agent's tab (for example from a helper/coordinator session).
- `showfig --size 0.6 fig.png` (or `SHOWFIG_PANE_SIZE=0.6`) changes pane width fraction (default `0.45`).
- `showfig --focus fig.png` (or `SHOWFIG_RESTORE_FOCUS=0`) keeps Windows focus on the figure's window even if another window was active.
- `showfig --keep-existing fig.png` keeps any existing `showfig` pane on the same tab instead of replacing it.
- `showfig --new-window fig.png` opens a standalone Windows Terminal window instead of splitting a tab.
- `showfig --here fig.png` draws Sixel in the current terminal (plain shell tab only; never from an agent tool shell).
- `showfig --inline fig.png --cols 80` prints half-block text (`agy` strips its colour).
- `showfig --sixel fig.png` writes raw Sixel to stdout.

Needs Windows Terminal with Sixel (`1.22+`), `wt.exe`, and `powershell.exe` on WSL. Not for sending images between agents.
