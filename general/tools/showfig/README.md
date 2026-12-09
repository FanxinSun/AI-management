# `showfig` — Terminal Side-Pane Figure Viewer

`showfig` displays saved `.png` / `.jpg` / image figures to the user in a dedicated Windows Terminal Sixel side pane beside **the calling session's own tab**, or inline in a plain terminal (`--here`, `--inline`, `--sixel`).

## Why Side Pane (Option 1) Was Chosen

Direct inline figure rendering inside current agent CLIs in Windows Terminal is blocked by protocol mismatches across terminals and harnesses:

* **Windows Terminal (`1.25.3131.0`)**: supports Sixel graphics natively, not the Kitty graphics protocol.
* **Agent CLI harnesses (`agy 1.5.23`, `claude 2.1.335`, `codex 0.172.0`)**: render inline images only via the Kitty protocol (`claude` also supports iTerm2), not Sixel.
* **ANSI half-block workaround inside `agy`**: `agy` strips ANSI colour codes (`exebox.StripANSI`, `model.stripANSICodes`, `render.stripAnsi`), turning half-block previews into solid blocks (tested on a keyboard photo).

By decision of the user (`2026-12-04 01:01 CST`, staying in Windows Terminal — Option 1), `showfig` opens a Windows Terminal Sixel side pane alongside the agent tab so plots render crisply without modifying the agent TUI.

> Note: `showfig` only shows image files on disk to the user; it does not pass images between agents.

## Exact Tab Targeting & Fail-Closed Design (Fixed 2026-12-05)

**Incident (2026-12-05):** `e2 viz executor` (`agy:3772`, `WIN[1] TAB[3]`) failed twice to open a sidebar on unrelated tabs (`TestFig` on `WIN[0]` and `E2 Brief 14 Figs` on `WIN[2]`, an ODL window) while its own tab still had no sidebar. Two root causes were observed:
1. Non-blocking `subprocess.Popen(wt.exe ...)` returned before `wt.exe` finished its IPC handoff, so short-lived agent tool shells tore down the child process before any pane opened.
2. Bare `wt.exe -w 0 sp -V ...` always targets the **most recently focused** Windows Terminal window and active tab rather than the calling agent's own window/tab.

**Fix in `showfig`:**
1. **Caller tab discovery (`WSL_INTEROP`):** Walks `/proc` to the calling tab's `Relay(<N>)` interop socket (with Codex `0.171+` `app-server` TUI lookup matching `send_to_tty.sh`). Fails closed if no interop socket exists.
2. **Exact `(HWND, tab_index)` lookup via `SetConsoleTitleW` + UI Automation:** Runs a PowerShell helper through the caller's `WSL_INTEROP` (passing helper env vars via `WSLENV`), attaches to the parent `wsl.exe` console, sets a temporary unique console title marker (`__SHOWFIG_<id>__`, immediately restored in `finally:`), and scans `CASCADIA_HOSTING_WINDOW_CLASS` `TabItem`s — immune to animated spinner titles and duplicate tab names, and works on background windows and unselected tabs.
3. **Fail-closed focus gate before `wt.exe`:** Selects the target `TabItem` via UIA `SelectionItemPattern`, brings the target `HWND` to foreground, and **verifies** `GetForegroundWindow() == targetHwnd` and `IsSelected == True`. If verification fails, `showfig` exits `1` without calling `wt.exe`.
4. **Synchronous split + ready handshake + focus restore:** Runs `wt.exe -w 0 focus-tab -t <idx> ; split-pane -V ...` synchronously, waits up to `6 s` for the viewer pane's `--ready-file` JSON handshake, cleanly replaces any prior `showfig` pane on the same tab (via per-tab PID file, trapping `SIGTERM` to `SystemExit(0)` so Windows Terminal's `closeOnExit: graceful` auto-closes the old pane instead of leaving `[process exited with code 143]`; opt out with `--keep-existing`), and restores the user's previous foreground window if another window was active (unless `--focus` or `SHOWFIG_RESTORE_FOCUS=0`).

## Modes & Usage

```bash
# Default: open/replace a right-side Windows Terminal Sixel pane on THIS tab (45% width)
showfig /abs/path/plot.png

# Open multiple figures and browse inside the pane
showfig fig1.png fig2.png fig3.png

# Read-only check: print the caller's exact Windows Terminal HWND and tab index
showfig --locate

# Target another live agent process's tab explicitly (e.g. from a coordinator)
showfig --target-pid 3772 /abs/path/plot.png

# Adjust pane split ratio (default: 0.45)
showfig --size 0.6 /abs/path/plot.png
SHOWFIG_PANE_SIZE=0.6 showfig /abs/path/plot.png

# Keep Windows focus on the figure's window (do not restore previous window)
showfig --focus /abs/path/plot.png

# Keep an earlier showfig pane on the same tab instead of replacing it
showfig --keep-existing /abs/path/plot.png

# Open in a brand-new standalone Windows Terminal window
showfig --new-window /abs/path/plot.png

# Print Sixel inline in a plain shell tab (never from an agent tool shell)
showfig --here /abs/path/plot.png

# Print Unicode half-blocks inline (pass-through fallback; agy strips ANSI colour)
showfig --inline /abs/path/plot.png --cols 80

# Emit raw Sixel output
showfig --sixel /abs/path/plot.png
```

Inside a multi-file side pane: `n` / `Space` next image, `p` previous image, `q` / `Enter` / `Esc` close.

## Requirements & Environment

* Windows Terminal 1.22+ with Sixel enabled, `wt.exe`, and `powershell.exe` accessible from WSL
* Python 3 with `Pillow` and `NumPy` (no `sudo` or extra system packages required)
* Environment variables: `SHOWFIG_PANE_SIZE` (default `0.45`), `SHOWFIG_RESTORE_FOCUS` (default `1`; set `0` to keep focus on the target window)

## Installation & Tests

`install-showfig.sh` installs the executable and skill across all supported agent harnesses:

* Binary: `~/.local/bin/showfig` (`0755`)
* Claude Code skill: `~/.claude/skills/showfig/SKILL.md`
* Codex skill: `~/.codex/skills/showfig/SKILL.md`
* Antigravity (`agy`) skill: `~/.gemini/config/skills/showfig/SKILL.md`
* Shared agent skill: `~/.agents/skills/showfig/SKILL.md`

```bash
bash general/tools/showfig/install-showfig.sh
python3 -m unittest -v general/tools/showfig/test_showfig.py
```
