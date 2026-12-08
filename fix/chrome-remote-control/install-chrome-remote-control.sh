#!/usr/bin/env bash
# Installs the dedicated zero-prompt "Chrome (AI Control)" setup on WSL2:
#   - ~/.local/bin/chrome-ai
#   - Windows Desktop & Start Menu shortcuts launching Chrome with
#     --remote-debugging-port=9223 --user-data-dir="C:\Users\<WinUser>\AppData\Local\Google\Chrome\RemoteControl"
# On non-WSL hosts, skips cleanly with exit 0.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
QUIET=0
NO_SHORTCUTS=0

while (($#)); do
    case "$1" in
        --quiet) QUIET=1; shift ;;
        --no-shortcuts) NO_SHORTCUTS=1; shift ;;
        --help|-h)
            echo "Usage: install-chrome-remote-control.sh [--quiet] [--no-shortcuts]"
            exit 0
            ;;
        *) echo "unknown argument: $1" >&2; exit 1 ;;
    esac
done

log() {
    if (( ! QUIET )); then
        printf '%s\n' "$*"
    fi
}

CMD_EXE="/mnt/c/WINDOWS/System32/cmd.exe"
PS_EXE="/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
if [[ ! -x "$CMD_EXE" || ! -x "$PS_EXE" ]]; then
    log "skipping chrome-remote-control (not WSL)"
    exit 0
fi

WIN_USER="$( (cd /mnt/c && "$CMD_EXE" /d /c "echo %USERNAME%" </dev/null 2>/dev/null) | tr -d '\r\n' || true)"
if [[ -z "$WIN_USER" || "$WIN_USER" == "%USERNAME%" ]]; then
    WIN_USER="ROG"
fi

BIN_DIR="$HOME/.local/bin"
SHARE_DIR="$HOME/.local/share/chrome-remote-control"
mkdir -p "$BIN_DIR" "$SHARE_DIR"

install -m 0755 "$SCRIPT_DIR/chrome-ai" "$SHARE_DIR/chrome-ai"
install -m 0755 "$SCRIPT_DIR/chrome-ai-watch" "$SHARE_DIR/chrome-ai-watch"
install -m 0644 "$SCRIPT_DIR/chrome_ai_watch.mjs" "$SHARE_DIR/chrome_ai_watch.mjs"
install -m 0755 "$SCRIPT_DIR/install-chrome-remote-control.sh" "$SHARE_DIR/install-chrome-remote-control.sh"
ln -sfn "$SHARE_DIR/chrome-ai" "$BIN_DIR/chrome-ai"
ln -sfn "$SHARE_DIR/chrome-ai-watch" "$BIN_DIR/chrome-ai-watch"

WIN_LOCAL_DIR="/mnt/c/Users/${WIN_USER}/AppData/Local/chrome-remote-control"
mkdir -p "$WIN_LOCAL_DIR"
install -m 0644 "$SCRIPT_DIR/chrome_ai_watch.mjs" "$WIN_LOCAL_DIR/chrome_ai_watch.mjs"

if (( ! NO_SHORTCUTS )); then
    WIN_DATA_DIR="C:\\Users\\${WIN_USER}\\AppData\\Local\\Google\\Chrome\\RemoteControl"
    WIN_CHROME="C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe"
    WIN_ARGS="--remote-debugging-port=9223 --user-data-dir=\"${WIN_DATA_DIR}\" --remote-allow-origins=* --no-first-run --no-default-browser-check"
    (cd /mnt/c && WSLENV="${WSLENV:+${WSLENV}:}CHROME_AI_EXE_ENV:CHROME_AI_ARGS_ENV:CHROME_AI_DIR_ENV" CHROME_AI_EXE_ENV="$WIN_CHROME" CHROME_AI_ARGS_ENV="$WIN_ARGS" CHROME_AI_DIR_ENV="$WIN_DATA_DIR" "$PS_EXE" -NoProfile -NonInteractive -Command '
        New-Item -ItemType Directory -Force -Path $env:CHROME_AI_DIR_ENV | Out-Null
        $ws = New-Object -ComObject WScript.Shell
        $desktop = [Environment]::GetFolderPath("Desktop")
        $programs = [Environment]::GetFolderPath("Programs")
        foreach ($lnkPath in @(
            (Join-Path $desktop "Chrome (AI Control).lnk"),
            (Join-Path $programs "Chrome (AI Control).lnk")
        )) {
            $sc = $ws.CreateShortcut($lnkPath)
            $sc.TargetPath = $env:CHROME_AI_EXE_ENV
            $sc.Arguments = $env:CHROME_AI_ARGS_ENV
            $sc.IconLocation = ($env:CHROME_AI_EXE_ENV + ",0")
            $sc.Description = "Dedicated Chrome profile for permanent AI CDP remote control (port 9223)"
            $sc.Save()
            Write-Output ("shortcut: " + $lnkPath)
        }
    ' </dev/null)
fi

"$BIN_DIR/chrome-ai-watch" --selftest
log "installed chrome-ai and chrome-ai-watch: $BIN_DIR/chrome-ai -> $SHARE_DIR/chrome-ai"
