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
- `~/.local/bin/chrome-ai`, `~/.local/bin/chrome-ai-watch`, & `~/.local/bin/chrome-ai-form`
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

- **Windows Node 24 `UV_HANDLE_CLOSING` (`exit 9`) pitfall:** Calling `ws.close()` on Node 24's built-in `WebSocket` immediately before `process.exit()` triggers `Assertion failed: !(handle->flags & UV_HANDLE_CLOSING), file src\win\async.c` (`exit 9`). `chrome_ai_watch.mjs` and `chrome_ai_form.mjs` await the WebSocket `close` event cleanly (`300ms` bounded) and set `process.exitCode` rather than forcing `process.exit()`.

## Swift Single-Tab Web-Form Inspector & Filler (`chrome-ai-form`, Mandatory under `E39` / `P36`)

### I. Mandatory for agy on every browser task

[The agy browser rule](../../agy/rules/browser/AGY_BROWSER.md) applies to direct requests, executors and planners. Keep one writer per tab. Fetch static public documents directly when possible. Avoid custom CDP scripts, blank-tab loops, and reopening or reloading a draft.

Use the correct dedicated account. Open an exact URL once, or inspect a unique existing tab without stealing focus. Both return the tab ID, current page key, field list and current values. Keep snapshots private.

```bash
chrome-ai-form open "https://example.org/forms/123" --slot 1
# For an existing tab, use inspect instead of open.
chrome-ai-form inspect --slot 1 --url-match "example.org/forms/123" --no-focus
```

Check the account, URL, step and labels. Supply the returned `targetId` and `pageKey` to the next command. The key fingerprints the URL, headings, controls and buttons. It excludes answers, so always verify the values separately. For a fill request, batch known, authorized answers within 30 seconds of opening the form. Leave unresolved answers blank.

```bash
chrome-ai-form fill --slot 1 --target-id "$targetId" --page-key "$pageKey" \
  --set "City=Example" --select "Environment=Linux" --radio "External data=No"
```

* Use exact labels or unique selectors. A private `--spec` can carry fields for a single step, e.g. `{"fields":[{"selector":"#city","match":"City","value":"Example"}]}`. A spec alone cannot authorize submission or turn off preservation.
* The helper checks changes after settling. `REVIEW_REQUIRED` (exit 4) indicates a differing preserved answer or page alert. Review even when zero fields changed. After an error, inspect the same tab before resuming. Earlier changes may already be present.
* Use `--click-next` separately from submission. Check the new step and key after navigation or a conditional change. Keep existing answers and attachments. Use `--overwrite` only for a specifically authorized replacement in isolation.
* E28 and P23 apply before sending text, attaching files or submitting. An attachment can upload immediately. Only use `--submit` with explicit approval and a reviewed tab and page key. Require a new site confirmation. A missing button, timeout or unknown response is inconclusive. Check the site receipt before considering another attempt.

### II. Optional for complex agy tasks

[Playbook 06, §5](../../workflow/playbooks/06-multi-agent-and-session-hygiene.md#5-part-ii-for-agy-on-complex-browser-tasks) covers long sessions, slow services, multiple pages and coordinated recovery. Choose only useful tactics. Ordinary forms need no extra session or handoff.

### Installation and checks

The existing executor rules installer places the agy block before the native instruction cutoff. Its `--agy-browser` option updates only agy's browser instructions. Install the Chrome helper with the installer above. The helper is shared by agents on this machine.

The offline tests in [chrome_ai_form.test.mjs](chrome_ai_form.test.mjs) run the actual inspection, edit and navigation expressions against a synthetic DOM. They cover tab and field ambiguity, stale pages, concurrent input, exact options, read-back, and missing or stale submission confirmation. Site-specific behavior and service latency still require separate verification.
