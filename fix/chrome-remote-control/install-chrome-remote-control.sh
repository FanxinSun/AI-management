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
install -m 0755 "$SCRIPT_DIR/chrome-ai-form" "$SHARE_DIR/chrome-ai-form"
install -m 0644 "$SCRIPT_DIR/chrome_ai_form.mjs" "$SHARE_DIR/chrome_ai_form.mjs"
install -m 0755 "$SCRIPT_DIR/install-chrome-remote-control.sh" "$SHARE_DIR/install-chrome-remote-control.sh"
ln -sfn "$SHARE_DIR/chrome-ai" "$BIN_DIR/chrome-ai"
ln -sfn "$SHARE_DIR/chrome-ai-watch" "$BIN_DIR/chrome-ai-watch"
ln -sfn "$SHARE_DIR/chrome-ai-form" "$BIN_DIR/chrome-ai-form"

WIN_LOCAL_DIR="/mnt/c/Users/${WIN_USER}/AppData/Local/chrome-remote-control"
mkdir -p "$WIN_LOCAL_DIR"
install -m 0644 "$SCRIPT_DIR/chrome_ai_watch.mjs" "$WIN_LOCAL_DIR/chrome_ai_watch.mjs"
install -m 0644 "$SCRIPT_DIR/chrome_ai_form.mjs" "$WIN_LOCAL_DIR/chrome_ai_form.mjs"

SRC_SKILL="$SCRIPT_DIR/SKILL.md"
if [[ -f "$SRC_SKILL" ]]; then
    SKILL_TARGETS=(
        "${CLAUDE_HOME:-$HOME/.claude}/skills/chrome-ai"
        "${CODEX_HOME:-$HOME/.codex}/skills/chrome-ai"
        "${GEMINI_CONFIG_DIR:-$HOME/.gemini/config}/skills/chrome-ai"
        "$HOME/.agents/skills/chrome-ai"
    )
    for sdir in "${SKILL_TARGETS[@]}"; do
        mkdir -p "$sdir"
        cp -f "$SRC_SKILL" "$sdir/SKILL.md"
        diff -u "$SRC_SKILL" "$sdir/SKILL.md"
        log "installed skill: $sdir/SKILL.md"
    done
fi

if (( ! NO_SHORTCUTS )); then
    WIN_CHROME="C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe"
    WIN_DIR_1="C:\\Users\\${WIN_USER}\\AppData\\Local\\Google\\Chrome\\RemoteControl"
    WIN_DIR_2="C:\\Users\\${WIN_USER}\\AppData\\Local\\Google\\Chrome\\RemoteControl-2"
    (cd /mnt/c && WSLENV="${WSLENV:+${WSLENV}:}CHROME_AI_EXE_ENV:CHROME_AI_DIR1_ENV:CHROME_AI_DIR2_ENV" CHROME_AI_EXE_ENV="$WIN_CHROME" CHROME_AI_DIR1_ENV="$WIN_DIR_1" CHROME_AI_DIR2_ENV="$WIN_DIR_2" "$PS_EXE" -NoProfile -NonInteractive -Command '
        $ws = New-Object -ComObject WScript.Shell
        $desktop = [Environment]::GetFolderPath("Desktop")
        $programs = [Environment]::GetFolderPath("Programs")
        $defs = @(
            @{ Name = "Chrome (AI Control).lnk"; Port = "9223"; Dir = $env:CHROME_AI_DIR1_ENV; Desc = "Chrome AI Control Slot 1 (port 9223)" },
            @{ Name = "Chrome (AI Control 2).lnk"; Port = "9224"; Dir = $env:CHROME_AI_DIR2_ENV; Desc = "Chrome AI Control Slot 2 (port 9224)" }
        )
        foreach ($d in $defs) {
            New-Item -ItemType Directory -Force -Path $d.Dir | Out-Null
            $wargs = "--remote-debugging-port=" + $d.Port + " --user-data-dir=`"" + $d.Dir + "`" --remote-allow-origins=* --no-first-run --no-default-browser-check"
            foreach ($folder in @($desktop, $programs)) {
                $lnkPath = Join-Path $folder $d.Name
                $sc = $ws.CreateShortcut($lnkPath)
                $sc.TargetPath = $env:CHROME_AI_EXE_ENV
                $sc.Arguments = $wargs
                $sc.IconLocation = ($env:CHROME_AI_EXE_ENV + ",0")
                $sc.Description = $d.Desc
                $sc.Save()
                Write-Output ("shortcut: " + $lnkPath)
            }
        }
    ' </dev/null)
fi

"$BIN_DIR/chrome-ai" --selftest
"$BIN_DIR/chrome-ai-watch" --selftest
"$BIN_DIR/chrome-ai-form" --selftest
log "installed chrome-ai, chrome-ai-watch, and chrome-ai-form: $BIN_DIR/chrome-ai -> $SHARE_DIR/chrome-ai"
