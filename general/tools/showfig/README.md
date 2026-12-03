# `showfig` — Terminal Side-Pane Figure Viewer

`showfig` displays saved `.png` / `.jpg` / image figures to the user in a dedicated Windows Terminal side pane using Sixel graphics, or inline in the active terminal (`--here`, `--inline`, `--sixel`).

## Why Side Pane (Option 1) Was Chosen

Direct inline figure rendering inside current agent CLIs in Windows Terminal is blocked by protocol mismatches across terminals and harnesses:

* **Windows Terminal (`1.25.3131.0`)**: supports Sixel graphics natively, not the Kitty graphics protocol.
* **Agent CLI harnesses (`agy 1.5.23`, `claude 2.1.335`, `codex 0.172.0`)**: render inline images only via the Kitty protocol (`claude` also supports iTerm2), not Sixel.
* **ANSI half-block workaround inside `agy`**: `agy` strips ANSI colour codes (`exebox.StripANSI`, `model.stripANSICodes`, `render.stripAnsi`), turning half-block previews into solid blocks (tested on a keyboard photo).

By decision of the user (`2026-12-04 01:01 CST`, staying in Windows Terminal — Option 1), `showfig` opens a Windows Terminal Sixel side pane alongside the agent tab so plots render crisply without modifying the agent TUI.

> Note: `showfig` only shows image files on disk to the user; it does not pass images between agents.

## Modes & Usage

```bash
# Default: open a right-side Windows Terminal Sixel pane (45% width)
showfig /abs/path/plot.png

# Open multiple figures and browse inside the pane
showfig fig1.png fig2.png fig3.png

# Adjust pane split ratio (default: 0.45)
SHOWFIG_PANE_SIZE=0.6 showfig /abs/path/plot.png

# Print Sixel inline in the current terminal
showfig --here /abs/path/plot.png

# Print Unicode half-blocks inline (pass-through fallback; agy strips ANSI colour)
showfig --inline /abs/path/plot.png --cols 80

# Emit raw Sixel output
showfig --sixel /abs/path/plot.png
```

Inside a multi-file side pane: `n` / `Space` next image, `p` previous image, `q` / `Enter` / `Esc` close.

## Requirements & Environment

* Windows Terminal 1.22+ with Sixel enabled and `wt.exe` accessible from WSL (`PATH` or `/mnt/c/Users/ROG/AppData/Local/Microsoft/WindowsApps/wt.exe`)
* Python 3 with `Pillow` and `NumPy` (no `sudo` or extra system packages required)
* Environment variable: `SHOWFIG_PANE_SIZE` (default `0.45`)

## Installation

`install-showfig.sh` installs the executable and skill across all supported agent harnesses:

* Binary: `~/.local/bin/showfig` (`0755`)
* Claude Code skill: `~/.claude/skills/showfig/SKILL.md`
* Codex skill: `~/.codex/skills/showfig/SKILL.md`
* Antigravity (`agy`) skill: `~/.gemini/config/skills/showfig/SKILL.md`
* Shared agent skill: `~/.agents/skills/showfig/SKILL.md`

```bash
bash general/tools/showfig/install-showfig.sh
```
