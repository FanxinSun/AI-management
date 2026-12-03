---
name: showfig
description: Show jpg/png figures, plots, charts and screenshots to the user in a Windows Terminal side pane (Sixel) with `showfig`. Use whenever you make, inspect or discuss a plot, chart, figure or image, and whenever the user asks to see an image file.
---

# Show figures in a Windows Terminal side pane

`~/.local/bin/showfig` draws `.jpg`/`.png` files as full-colour pixels in a split pane beside the chat. No sudo; Pillow and NumPy only. The agent TUIs (agy, claude, codex) strip or ignore terminal graphics inside their own text, so the side pane is the way to show an image.

## For visualization, plotting and data-analysis work

After you save a plot or figure, open it for the user at once, then say in one line which file you showed:

- `showfig /abs/path/fig.png` opens the side pane. The user closes it with `q`, Enter or Esc.
- `showfig a.png b.png c.png` opens one pane; the user flips with `n`, `p` or space. Use it for a set of plots.
- Pass absolute paths. Run it with your shell tool; it returns at once.

## Other modes

- `showfig --here fig.png` draws in the current terminal. Use it only in a plain shell tab, never from an agent tool shell (it prints raw escape codes into the tool output).
- `showfig --inline fig.png --cols 80` prints half-block text. agy strips its colour, so it is only for terminals that keep ANSI.
- `showfig --sixel fig.png` writes raw Sixel to stdout.
- `SHOWFIG_PANE_SIZE=0.6 showfig fig.png` changes the pane width (default 0.45).

Needs Windows Terminal with Sixel (1.22 or later) and `wt.exe` on the PATH (WSL). Not for sending images between agents.
