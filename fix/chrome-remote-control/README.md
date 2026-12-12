# Dedicated Chrome (AI Control) — Permanent Zero-Prompt CDP Remote Control

## Why Chrome keeps asking `Allow`

Chrome 136+ / 144+ (observed here on Windows Chrome `158.0.8127.37`):
1. Blocks `--remote-debugging-port` on the default `User Data` directory (`DevTools remote debugging requires a non-default data directory. Specify this using --user-data-dir.`).
2. When using `chrome://inspect/#remote-debugging` on `User Data` (`Local State` key `devtools.remote_debugging.user-enabled`), Chrome enforces `DevTools.RemoteDebugging.ConnectionPermission` (`"Allow remote debugging?"`) on **every new CDP WebSocket client connection**.
3. There is **no built-in setting, `Local State` key, `chrome://flags` flag, or Enterprise Policy** to remember or permanently disable that `Allow` modal on `User Data` (`RemoteDebuggingAllowed` only enables or disables remote debugging globally; `DevToolsDebuggingRestrictions` is absent in Chrome `158.0.8127.37`).

## Permanent Fix: Dedicated `--user-data-dir` + Multi-Slot CDP Ports (`9223`, `9224`)

Running dedicated Chrome instances with separate `--user-data-dir` folders (`RemoteControl` on port `9223`, `RemoteControl-2` on port `9224`, etc.):
- Runs side-by-side with your regular Chrome (`User Data`) **and** with each other, allowing **two Google AI accounts (`200 USD` primary + `100 USD` secondary)** to probe Colab GPUs simultaneously with zero port or cookie conflicts (`9222` stays untouched if `User Data` holds it).
- Never shows the `"Allow remote debugging?"` dialog — verified with two consecutive WebSocket `Target.getTargets` clients on headed Chrome `158.0.8127.37` connecting in 5 ms and 2 ms with zero prompts (and re-verified post-login at 57 ms and 1 ms).
- **Persistent Logins per Slot:**
  - `--slot 1` (default, port `9223`, `C:\Users\<WinUser>\AppData\Local\Google\Chrome\RemoteControl`, shortcut `Chrome (AI Control).lnk`): signed in persistently to the secondary (`100 USD`) Google account.
  - `--slot 2` (port `9224`, `C:\Users\<WinUser>\AppData\Local\Google\Chrome\RemoteControl-2`, shortcut `Chrome (AI Control 2).lnk`): dedicated isolated browser for the primary (`200 USD`) Google account (requires one-time sign-in).
  - Never copy cookies across directories and never launch an ad-hoc `--user-data-dir` (it will not have saved logins).

## Install

```bash
bash ~/AI-management/fix/chrome-remote-control/install-chrome-remote-control.sh
```

This creates:
- `~/.local/bin/chrome-ai` & `~/.local/bin/chrome-ai-watch`
- `C:\Users\<WinUser>\Desktop\Chrome (AI Control).lnk` (port `9223`) and `Chrome (AI Control 2).lnk` (port `9224`)
- Start Menu shortcuts for both slots under `Programs\`

## Mandatory Agent Workflow (Always Open Dedicated Chrome AI Control Slots)

When any AI agent needs Chrome remote control (including dual-account Colab GPU probing) on this machine:
1. **Always use `~/.local/bin/chrome-ai`** (`--slot 1` port `9223` / `--slot 2` port `9224`). **Never** connect to regular Chrome (`User Data` / port `9222` / `DevToolsActivePort`, which prompts `"Allow remote debugging?"` on every WebSocket client) and **never** invent another `--user-data-dir`.
2. **Start / probe / open URL across one or both slots:**
   ```bash
   ~/.local/bin/chrome-ai --all --status                                       # probe both ports 9223 and 9224 at once
   ~/.local/bin/chrome-ai --all --ensure                                       # ensure both slots 1 & 2 are running and print WS URLs
   ~/.local/bin/chrome-ai --open https://colab.research.google.com             # slot 1 (port 9223)
   ~/.local/bin/chrome-ai --slot 2 --open https://colab.research.google.com    # slot 2 (port 9224)
   ~/.local/bin/chrome-ai [--slot 1|2] --stop                                  # stop only that slot (--all stops both)
   ```
3. **Connect from Windows runtime (`node.exe` / `powershell.exe`) with `</dev/null`:**
   - Each slot serves `http://127.0.0.1:<9223|9224>/json/version` (`webSocketDebuggerUrl`) and does **not** write a `DevToolsActivePort` file.
   - Because WSL2 NAT mode separates Linux `127.0.0.1` from Windows `127.0.0.1`, connect using Windows `node.exe` (`/mnt/c/Program Files/nodejs/node.exe`) or `powershell.exe` on `http://127.0.0.1:<port>/json/version`.
   - **Critical WSL2 hang guard:** Always pass **`</dev/null`** when invoking Windows executables (`powershell.exe`, `cmd.exe`, `node.exe`, `tasklist.exe`) from non-interactive agent shells so they never hang reading open stdin.

```bash
# Example: fetch CDP version from Windows PowerShell without hanging stdin
powershell.exe -NoProfile -NonInteractive -Command "(Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:9223/json/version' -TimeoutSec 2).Content" </dev/null
```

## Zero-Gap CDP Watcher (`chrome-ai-watch`)

Instead of hand-chaining LLM `schedule` turns or writing ad-hoc `.mjs` scripts, run `~/.local/bin/chrome-ai-watch` (`--slot 1` / port `9223` or `--slot 2` / port `9224`, or `--all --once` to probe both slots in parallel) as a background command (`</dev/null` is handled automatically):

```bash
# Parallel one-shot JSON inspection across both Chrome AI Control slots (9223 & 9224)
~/.local/bin/chrome-ai-watch --all --once

# Single-slot inspection for slot 2 (port 9224)
~/.local/bin/chrome-ai-watch --slot 2 --once

# Continuous 30s wall-clock watch (with keepalive + atomic status JSON) until a download file stabilizes or runtime disconnects
~/.local/bin/chrome-ai-watch --slot 2 --interval 30 --until-file /mnt/c/Users/ROG/Downloads/outputs.tar.gz --fail-on-disconnect --status-file /mnt/d/project/watch.json
```

Supported flags: `--slot N`, `--all` (with `--once`), `--port N`, `--target-id ID`, `--url-match SUBSTR`, `--interval SEC` (default `30`, min `5`), `--max-seconds SEC` (exit `124`), `--once`, `--status-file PATH`, `--keep-awake` / `--no-keep-awake`, `--until-file PATH`, `--until-upload-done`, `--until-text REGEX`, `--until-idle`, `--fail-on-disconnect` (exit `3`), and `--selftest`.

- **Windows Node 24 `UV_HANDLE_CLOSING` (`exit 9`) pitfall:** Calling `ws.close()` on Node 24's built-in `WebSocket` immediately before `process.exit()` triggers `Assertion failed: !(handle->flags & UV_HANDLE_CLOSING), file src\win\async.c` (`exit 9`). `chrome_ai_watch.mjs` awaits the WebSocket `close` event cleanly (`300ms` bounded) and sets `process.exitCode` rather than forcing `process.exit()`.
