# Dedicated Chrome (AI Control) — Permanent Zero-Prompt CDP Remote Control

## Why Chrome keeps asking `Allow`

Chrome 136+ / 144+ (observed here on Windows Chrome `158.0.8127.37`):
1. Blocks `--remote-debugging-port` on the default `User Data` directory (`DevTools remote debugging requires a non-default data directory. Specify this using --user-data-dir.`).
2. When using `chrome://inspect/#remote-debugging` on `User Data` (`Local State` key `devtools.remote_debugging.user-enabled`), Chrome enforces `DevTools.RemoteDebugging.ConnectionPermission` (`"Allow remote debugging?"`) on **every new CDP WebSocket client connection**.
3. There is **no built-in setting, `Local State` key, `chrome://flags` flag, or Enterprise Policy** to remember or permanently disable that `Allow` modal on `User Data` (`RemoteDebuggingAllowed` only enables or disables remote debugging globally; `DevToolsDebuggingRestrictions` is absent in Chrome `158.0.8127.37`).

## Permanent Fix: Dedicated `--user-data-dir` + `--remote-debugging-port=9223`

Running a separate Chrome instance with its own `--user-data-dir` (`C:\Users\ROG\AppData\Local\Google\Chrome\RemoteControl`) and `--remote-debugging-port=9223`:
- Runs side-by-side with your regular Chrome (`User Data`) without port or lock conflicts (`9222` stays untouched if `User Data` holds it).
- Never shows the `"Allow remote debugging?"` dialog — verified with two consecutive WebSocket `Target.getTargets` clients on headed Chrome `158.0.8127.37` connecting in 5 ms and 2 ms with zero prompts (and re-verified post-login at 57 ms and 1 ms).
- **Persistent Login:** Signed in once to its Google account inside `Chrome (AI Control)` (`RemoteControl\Default`, `clear_on_exit` unset/`None`), so cookies and Google/Colab sessions persist across restarts and reboots. Note that regular Chrome (`User Data`) stores its own encrypted profiles separately (`Default`, `Profile 1`, `Profile 2`, `Profile 3`, each signed in to its own account); never copy cookies across directories and never launch an ad-hoc `--user-data-dir` (it will not have the saved login).

## Install

```bash
bash ~/AI-management/fix/chrome-remote-control/install-chrome-remote-control.sh
```

This creates:
- `~/.local/bin/chrome-ai`
- `C:\Users\<WinUser>\Desktop\Chrome (AI Control).lnk`
- `C:\Users\<WinUser>\AppData\Roaming\Microsoft\Windows\Start Menu\Programs\Chrome (AI Control).lnk`

Both shortcuts launch:

```text
"C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9223 --user-data-dir="C:\Users\ROG\AppData\Local\Google\Chrome\RemoteControl" --remote-allow-origins=* --no-first-run --no-default-browser-check
```

## Mandatory Agent Workflow (Always Open This Dedicated Chrome)

When any AI agent needs Chrome remote control on this machine:
1. **Always use `~/.local/bin/chrome-ai`** (port `9223`, `RemoteControl` dir, already signed in to its Google account). **Never** connect to regular Chrome (`User Data` / port `9222` / `DevToolsActivePort`, which prompts `"Allow remote debugging?"` on every WebSocket client) and **never** invent another `--user-data-dir`.
2. **Start / open URL / discover WS endpoint:**
   ```bash
   ~/.local/bin/chrome-ai                                   # ensure running, print ws://127.0.0.1:9223/devtools/browser/...
   ~/.local/bin/chrome-ai --status                          # check status without launching
   ~/.local/bin/chrome-ai --open https://colab.research.google.com  # open URL in RemoteControl Chrome
   ~/.local/bin/chrome-ai --stop                            # stop only the RemoteControl Chrome instance
   ```
3. **Connect from Windows runtime (`node.exe` / `powershell.exe`) with `</dev/null`:**
   - `--remote-debugging-port=9223` serves `http://127.0.0.1:9223/json/version` (`webSocketDebuggerUrl`) and does **not** write a `DevToolsActivePort` file.
   - Because WSL2 NAT mode separates Linux `127.0.0.1` from Windows `127.0.0.1`, connect using Windows `node.exe` (`/mnt/c/Program Files/nodejs/node.exe`) or `powershell.exe` on `http://127.0.0.1:9223/json/version`.
   - **Critical WSL2 hang guard:** Always pass **`</dev/null`** when invoking Windows executables (`powershell.exe`, `cmd.exe`, `node.exe`, `tasklist.exe`) from non-interactive agent shells so they never hang reading open stdin.

```bash
# Example: fetch CDP version from Windows PowerShell without hanging stdin
powershell.exe -NoProfile -NonInteractive -Command "(Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:9223/json/version' -TimeoutSec 2).Content" </dev/null
```

## Zero-Gap CDP Watcher (`chrome-ai-watch`)

Instead of hand-chaining LLM `schedule` turns or writing ad-hoc `.mjs` scripts, run `~/.local/bin/chrome-ai-watch` as a background command (`</dev/null` is handled automatically):

```bash
# One-shot JSON inspection of the matching Colab tab + outputframe.html iframes
~/.local/bin/chrome-ai-watch --once

# Continuous 30s wall-clock watch (with keepalive + atomic status JSON) until a download file stabilizes or runtime disconnects
~/.local/bin/chrome-ai-watch --interval 30 --until-file /mnt/c/Users/ROG/Downloads/outputs.tar.gz --fail-on-disconnect --status-file /mnt/d/project/watch.json
```

Supported flags: `--port N`, `--target-id ID`, `--url-match SUBSTR`, `--interval SEC` (default `30`, min `5`), `--max-seconds SEC` (exit `124`), `--once`, `--status-file PATH`, `--keep-awake` / `--no-keep-awake`, `--until-file PATH`, `--until-upload-done`, `--until-text REGEX`, `--until-idle`, `--fail-on-disconnect` (exit `3`), and `--selftest`.

- **Windows Node 24 `UV_HANDLE_CLOSING` (`exit 9`) pitfall:** Calling `ws.close()` on Node 24's built-in `WebSocket` immediately before `process.exit()` triggers `Assertion failed: !(handle->flags & UV_HANDLE_CLOSING), file src\win\async.c` (`exit 9`). `chrome_ai_watch.mjs` awaits the WebSocket `close` event cleanly (`300ms` bounded) and sets `process.exitCode` rather than forcing `process.exit()`.
