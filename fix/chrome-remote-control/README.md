# Dedicated Chrome (AI Control) — Permanent Zero-Prompt CDP Remote Control

## Why Chrome keeps asking `Allow`

Chrome 136+ / 144+ (observed here on Windows Chrome `158.0.8127.37`):
1. Blocks `--remote-debugging-port` on the default `User Data` directory (`DevTools remote debugging requires a non-default data directory. Specify this using --user-data-dir.`).
2. When using `chrome://inspect/#remote-debugging` on `User Data` (`Local State` key `devtools.remote_debugging.user-enabled`), Chrome enforces `DevTools.RemoteDebugging.ConnectionPermission` (`"Allow remote debugging?"`) on **every new CDP WebSocket client connection**.
3. There is **no built-in setting, `Local State` key, `chrome://flags` flag, or Enterprise Policy** to remember or permanently disable that `Allow` modal on `User Data` (`RemoteDebuggingAllowed` only enables or disables remote debugging globally; `DevToolsDebuggingRestrictions` is absent in Chrome `158.0.8127.37`).

## Permanent Fix: Dedicated `--user-data-dir` + `--remote-debugging-port=9223`

Running a separate Chrome instance with its own `--user-data-dir` (`C:\Users\ROG\AppData\Local\Google\Chrome\RemoteControl`) and `--remote-debugging-port=9223`:
- Runs side-by-side with your regular Chrome (`User Data`) without port or lock conflicts (`9222` stays untouched if `User Data` holds it).
- Never shows the `"Allow remote debugging?"` dialog — verified with two consecutive WebSocket `Target.getTargets` clients on headed Chrome `158.0.8127.37` connecting in 5 ms and 2 ms with zero prompts.
- Requires signing in **once** inside `Chrome (AI Control)` to whichever Google / Colab / Zindi / GCP accounts AI agents use; sessions persist across restarts and reboots.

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

## Usage (Agents & Humans)

```bash
chrome-ai            # ensure Chrome (AI Control) is running, print ws://127.0.0.1:9223/devtools/browser/...
chrome-ai --status   # check status without launching
chrome-ai --open https://colab.research.google.com
chrome-ai --stop     # stop only the RemoteControl Chrome instance
```

From Windows `node.exe` (`/mnt/c/Program Files/nodejs/node.exe`), fetch `http://127.0.0.1:9223/json/version` (`webSocketDebuggerUrl`) instead of reading `User Data\DevToolsActivePort` (note: `--remote-debugging-port` serves `/json/version` on HTTP and does not write a `DevToolsActivePort` file).
