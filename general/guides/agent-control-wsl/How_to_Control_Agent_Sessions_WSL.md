# Controlling Other Agent Sessions on WSL / Linux

This is the WSL version of [the macOS guide](../agent-control-macos/How_to_Control_Agent_Sessions_macOS.md). It uses the same script, [`send_to_tty.sh`](../../tools/agent-bridge/send_to_tty.sh), and the same names, `reply`, relay correction, registry (`~/.claude/agy-bridge/`) and log. **No setup is needed.** Sessions in ordinary Windows Terminal tabs work as they are.

## How a message reaches another Windows Terminal tab

Every WSL tab looks like this:

```text
Windows Terminal tab -> wsl.exe (Windows) -> Relay(pid) -> bash -> agy/claude
```

WSL gives each tab a socket, `/run/WSL/<Relay pid>_interop`. A Windows program launched with `WSL_INTEROP` pointing at that socket starts as a **child of that tab's `wsl.exe`**.

To send a message, `send_to_tty.sh`:

1. Walks up from the target's process to its `Relay(...)` ancestor and picks that tab's socket.
2. Launches [`conin_inject.ps1`](../../tools/agent-bridge/conin_inject.ps1) through the socket.
3. The script calls `FreeConsole` and then `AttachConsole(<parent wsl.exe>)`, so it is now on the target tab's console.
4. It calls `WriteConsoleInput` with the message as keystrokes. To the agent, this looks like typing.

The tab doesn't need focus, the window doesn't pop up, and the agents need no changes. Each send takes about 1 s because PowerShell has to start.

## Transport order on Linux (`VIA` column of `--list`)

| VIA | When |
|---|---|
| `tmux` | the target runs in a tmux pane (`tmux send-keys`) |
| `wt` | WSL, and the target's interop socket exists (the normal case) |
| `tiocsti` | only if `dev.tty.legacy_tiocsti=1` (off by default on kernels 6.2 and later) |
| `none` | the send fails and says why |

## Usage (same as macOS)

```bash
general/tools/agent-bridge/send_to_tty.sh --list
general/tools/agent-bridge/send_to_tty.sh --register agy-a
general/tools/agent-bridge/send_to_tty.sh --dry-run claude:573579
general/tools/agent-bridge/send_to_tty.sh claude:573579 "please review report.md"
general/tools/agent-bridge/send_to_tty.sh reply "done"
```

Return handling:

- **agy / gemini:** text followed by Enter in one burst.
- **Claude Code / Codex:** text without a trailing Enter, then lone Enters at +1.5 s and +2 s (`submit=1`, `BRIDGE_SUBMIT=1` inside `conin_inject.ps1`), because both treat a fast burst ending in Enter as a paste.

### Interactive dialog collisions (`D89`/`D90`, 2026-11-24) and pre-send `CONOUT$` + JSONL guards

- **What happened.** On `2026-11-24`, `e1 Committee` (`claude:3008`) opened an `AskUserQuestion` selector dialog twice (`16:06:56` and `16:11:09`). Incoming `send_to_tty.sh` Enter keystrokes from `Papers Supervisor` (`claude:12906`) and `codex:374060` picked `"Approve, cap 9,000 s (Recommended)"` and `"Hold, not yet"` (73 ms after the second picker opened), causing handovers to dispatch without human approval (`D89`/`D90`). <!-- handover-lint: allow -->
- **Fix in `send_to_tty.sh` + `conin_inject.ps1`:**
  1. **Claude JSONL dialog guard (`claude_open_dialog_of`):** Before typing into any Claude target, `send_to_tty.sh` inspects `~/.claude/sessions/<pid>.json` $\to$ `~/.claude/projects/*/<sessionId>.jsonl`. If an unanswered `AskUserQuestion`, `ExitPlanMode`, or `Artifact` tool call is open, it polls up to `BRIDGE_PROMPT_WAIT_SECS` (default 60 s) and refuses with `not sent: target has open interactive dialog (...)` (exit `1`) if still open.
  2. **Windows Terminal `CONOUT$` screen guard (`conin_inject.ps1`):** Reads `CONOUT$` on the attached console, checks the tail footer for interactive picker prompts (`Enter to select`, `Enter to confirm`, `Esc to cancel`, `to navigate`, `Tab to amend`, `Do you trust the contents of this`), and for Claude targets runs the same prompt-box / `/usage` panel auto-close / 4-attempt submit verification used on macOS and `tmux`. Setting `BRIDGE_READ_ONLY=1` (or running `send_to_tty.sh --read <target>`) dumps the screen without touching `CONIN$`; `BRIDGE_FORCE_SEND=1` bypasses the screen checks. It is the user's switch: no agent sets it without the user's word in its own session, and a refused send is reported, not forced.
  3. **Plain-text approvals rule:** Sessions must ask the user for approvals in plain text, never via `AskUserQuestion` pickers (also enforced by `claude/hooks/claude-guardrails/`).

### Codex tabs: auto-submit and `app-server` caller resolution (fixed 2026-11-22)

- Earlier, `send_to_tty.sh` gated `submit=1` for `codex` on `[ "$OS" != Linux ]`, so on WSL a Codex tab treated `"text\r"` as a paste and left the message unsubmitted in the prompt box. `codex` now sets `submit=1` on Linux/WSL too, and `deliver_linux` omits the trailing `\r` from the initial burst when `submit=1`.
- Codex 0.171+ also runs tool shells under a tty-less `codex app-server` daemon, which caused `caller_pid()` to tag outgoing messages `[from codex:<daemon_pid>]` (making `reply` fail with `target 'reply' has no terminal`). `caller_pid()` now resolves a tty-less `codex` ancestor back to the live `codex` TUI process matching the thread's `cwd`.

### Codex usage-limit automated resume (2026-11-28)

Codex sessions halt when hitting the 5-hour quota limit (showing `5h 0% left` or `try again at <HH:MM>`). To ensure autonomous execution without stalling manager workflows:
- `codex-auto-resume` (`~/AI-management/general/tools/agent-bridge/codex_auto_resume.py`, global at `~/.local/bin/codex-auto-resume`) monitors running Codex processes, matches each to its active rollout in `~/.codex/sessions/`, extracts the exact epoch timestamp `rate_limits.primary.resets_at`, and polls/waits until reset.
- Once reset arrives, it checks that the session is idle and sends:
  `[from codex-auto-resume] Your 5-hour usage limit has reset. Resume execution from where you stopped under the active handover. Check for any half-made edits in the files you were writing when interrupted, fix or report them, and proceed with the remaining tasks.`
- Runs in the background via systemd user timer `codex-auto-resume.timer` every 30 s.
- Useful commands:
  ```bash
  codex-auto-resume --status           # View all running Codex sessions, 5h usage %, and reset countdown
  codex-auto-resume --check            # Run single check and resume eligible sessions
  codex-auto-resume --watch            # Watch live in terminal foreground
  codex-auto-resume --resume <target>  # Immediately resume target session
  ```
- Since 2026-12-03 the same watcher (also linked as `~/.local/bin/agy-auto-resume` and `~/.local/bin/agy-self-recover`) also resumes agy sessions that stopped on a `RESOURCE_EXHAUSTED` quota error, and since 2026-12-14 auto-recovers agy sessions halted on transient backend/transport errors (`404 NOT_FOUND`, `503 UNAVAILABLE`, `500`/`502`/`504`, dropped streams) using zero tokens, tail-bounded (`256 KiB`) low-CPU log scans (`Nice=10` in systemd), `20 s` / `60 s` backoff, and a hard cap of `2` retries per `15 min` (`--no-transient` disables transient recovery). Pull the repository and re-run `install-agent-bridge-tool.sh`, then check `agy-self-recover --status` (details: [How to Control Agent Sessions (macOS)](../agent-control-macos/How_to_Control_Agent_Sessions_macOS.md), section 5c).

### Switching an executor's model on WSL (tested 2026-11-14)

- **agy: works.** `send_to_tty.sh --raw agy:<pid> "/model gemini-4-hydrogen-high"` changed the session's model at
  once, and `~/.gemini/antigravity-cli/settings.json` went from `"Gemini 3.8 Flash (High)"` to
  `"Gemini 4 Hydrogen (High)"`. The setting is agy's global default, so later agy sessions start on it too. Model names
  come from `agy models`.
- **Codex: version first.** The argument form `"/model <model> --reasoning=<level>"` needs Codex 0.169.0 or later.
  - Check with `readlink /proc/<pid>/exe`.
  - On the old 0.154.0 custom build the command opens the picker, and the Returns of `--raw` accept the highlighted
    default without notice. A session running that build is restarted on 0.169.0 before any switch.
- **Before either:** check that the session is idle, and afterwards confirm the change from its settings or its tab.

### A long message can vanish while the bridge says "sent" (found 2026-11-14)

- **What happened.** At about 23:30 CST on 14 November, a 1,130-character nudge went to an agy tab (`agy:1876610`,
  `/dev/pts/12`, Windows Terminal). The bridge printed `sent to /dev/pts/12 (windows terminal)` and exited 0, but
  nothing arrived. The user's screenshot showed agy's input box empty and the tab at STOPPED, and no work started. A
  lone Enter sent afterwards through `conin_inject.ps1` changed nothing.
- **What worked.** Minutes later a 204-character nudge that pointed to a handover file reached the same tab, and agy
  started within about 21 s. An 843-character nudge had reached the same tab earlier that evening.
- **Why the bridge said "sent".** `conin_inject.ps1` prints `ok` whenever `WriteConsoleInputW` returns true. It never
  compares the number of records written (`w`) with the number given, and nothing reads back what the target
  received. So "sent" means only that Windows accepted the call.
- **The cause is not known.** There is one failure, and length is the only known difference. The text and its Enter
  go in one `WriteConsoleInputW` call, two 20-byte records per character. That is 2,262 records (about 45 kB) for
  the lost message, against 1,688 (about 34 kB) for the 843-character one that arrived. No test has shown whether a
  size limit, agy's handling of a long burst or the tab's state lost the text.
- **What to do.**
  - Put the detail in a handover file, and send a nudge of two or three lines that names it.
  - After every nudge, check within about a minute that the work started: a reply, a commit or a new file. If
    nothing moves, ask the user to look at the tab. Never take "sent" as "delivered".
- **A possible fix, not made.** Check `w` against the record count and fail on a short write, and send long text
  in pieces.

### Host fixes are in `fix/`

Fixes for the machine itself are not kept in this guide: every Claude Code session must read this file, and every change to it sends every session back to read it again (moved 2026-11-25).

- Ctrl+V screenshot paste in agy on WSL: [`fix/wsl-clipboard/`](../../../fix/wsl-clipboard/README.md)
- NuPhy Air96 volume and screenshot keys: [`fix/nuphy-air96/`](../../../fix/nuphy-air96/README.md)
- Codex `app-server` socket starvation ("workspace routing discovery timed out"): [`fix/codex-app-server-socket/`](../../../fix/codex-app-server-socket/README.md)

## Tested (2026-11-04, WSL2 kernel 6.18, Windows Terminal 1.24)

A byte logger ran in a separate Windows Terminal tab.

- `send_to_tty.sh pts/8 'bridge test 2 $HOME'` arrived as `[from agy:1674500] bridge test 2 $HOME\r`. Nothing expanded.
- UTF-8 (`中文`) came through intact.
- The submit path delivered `X`, then `\r`, then `\r`.
- **Live two-way agent relay tested**: `agy-mgmt` (pts/6) messaged `crossbridge` (pts/0); `crossbridge` executed `send_to_tty.sh reply` and delivered the acknowledgment directly back into `agy-mgmt`'s terminal input stream.

## Session titles (`TITLE` column, title targets)

`--list` shows each session's user-given title, the one set with `/rename`:

- **Claude Code:** `name` in `~/.claude/sessions/<pid>.json`.
- **agy:** the conversation the process has open (`~/.gemini/antigravity-cli/conversations/<id>.db`), then the latest `/rename` for that conversation in `history.jsonl`.
- **Codex:** the thread ID from its active rollout or writer-lock file, then the latest `thread_name` for that ID in `~/.codex/session_index.jsonl`.

The title is read on every call, so it stays right when a tab is reused: `/clear` followed by `/rename e1 s1 executor` keeps the same PID and TTY, and the title column follows. A title works as a target:

```bash
general/tools/agent-bridge/send_to_tty.sh "e1 s1 executor" "Read the handover and start"
```

Case and `-`/`_`/space are ignored. When two live sessions share a title, the send is refused and both are listed.

Codex sessions use the same title targeting. For example, the live title
`AI management` can be addressed directly; use `codex:<pid>` when the session
has no indexed title or when an exact process is required:

```bash
general/tools/agent-bridge/send_to_tty.sh "AI management" "[NOTICE] Please read /path/report.md"
general/tools/agent-bridge/send_to_tty.sh codex:823959 "Please review /path/report.md"
```

## Process identity on WSL

Sessions are identified by PID plus start time. On Linux the start time is the kernel's start tick (`/proc/<pid>/stat`, field 22). The wall-clock `ps -o lstart` used before drifts on WSL after the host sleeps (2.5 h observed), which made live registrations show as "stale". Registrations and reply records written in the old format are upgraded automatically the first time they are read.

## Restoring tabs after a reboot or crash (2026-11-29)

Restore what was there: the same windows, the same tabs, the same flags (user, 2026-11-28: "restoration means restore as what is used to be"; "if it was run by --dangerously-skip-permissions, the resume should also with it").

```bash
A="agy --dangerously-skip-permissions --conversation"
# window the restoring session lives in: -w 0 ; every other window: -w new ; `\;` joins tabs of one window
wt.exe -w 0 new-tab --title "AI management" wsl.exe -d Ubuntu --cd /home/rog/AI-management bash -lic "$A <conversation-id>" \; new-tab --title "money search" wsl.exe -d Ubuntu --cd /home/rog bash -lic "$A <conversation-id>"
wt.exe -w new new-tab --title "<tab>" wsl.exe -d Ubuntu --cd <dir> bash -lic "$A <conversation-id>" \; new-tab --title "<codex tab>" wsl.exe -d Ubuntu --cd <dir> bash -lic "codex --yolo resume <thread-id>"
ps -eo tty,args | grep -E "agy --|codex" | grep -v -E "grep|bg-updater"      # check: one line per tab, flags visible
```

- Take titles, directories and ids from the old session's own record, not from memory: `agy conversations list`, the
  `conversation_summaries.db` (`workspace_uris`), `~/.codex/sessions/`.
- Mode flags cannot be read back after a reboot. Write them down while the tabs live (`ps -eo tty,args`), or the restore guesses (2026-11-29: the Codex `--yolo` was a guess from shell history).
- `ps` shows the processes, not the windows: look at the windows before writing "restored".
- A tab that opens on a permission dialog was started without the flag it had before: read the screen
  (`send_to_tty.sh --read <target>`) before looking for another cause.

## Relaunching a job in its own tab, and opening a new `agy` tab (2026-12-02)

How rule B36 of the Executor Regulations (E27, P22) is carried out on WSL; the details moved here from that rule on
2026-12-03.

- **Back to the tab it came from** (user, 2026-12-02: "this is the SOP: go back to where it came from"). Find the
  tab's shell (`ps -t <tty>`) and read its screen (`send_to_tty.sh --read <target>`), then relaunch the modified
  script there: `send_to_tty --raw pid:<shell_pid>` or `--tty <pts>`. Never move it into an agent's background
  task, and never leave the prompt for the user to re-type.
- **Stopping the old command without killing the wrapper.** In a wrapper or handoff shell whose own command line
  contains the pattern, `pkill -f "<pattern>"` matches itself and kills the wrapper (`agy:306565`, 2 December).
  Bracket one character (`[x]pattern`), or scan `/proc/[0-9]*/cmdline` and skip `os.getpid()` and `os.getppid()`.
- **Opening a new `agy` tab** (found 2026-12-02, `agy:2234`):
  - launch through a login shell, `bash -lic "agy --dangerously-skip-permissions"`: with a bare `-- agy` the tab
    dies, because `~/.local/bin` is not on the non-login `PATH`;
  - `wt.exe -w 0` targets the most recently used window, not the caller's: focus the caller's own Windows Terminal
    window first, through UI Automation (`CASCADIA_HOSTING_WINDOW_CLASS`), then run `wt.exe -w 0 new-tab ...`;
  - never probe an unknown `wt.exe` subcommand with `--help`: `wt.exe move-tab --help` opened a stray window;
  - after the session boots, name it with `send_to_tty --raw <target> "/rename <name>"` (`agy`'s own title
    overwrites `wt.exe --title`), then check the tab's window through UI Automation and the `TITLE` column of
    `send_to_tty.sh --list`.
- **A permission prompt is not a gate of the plan.** Claude Code's allow rules in `settings.json` match a command's
  prefix exactly: `~/.local/bin/send_to_tty` and `$HOME/.local/bin/send_to_tty` are different prefixes, and the
  one that is not allowed stops the session at a permission dialog. Read the screen before looking for a gate in the
  plan.

## Opening a side pane on the caller's own tab (2026-12-05)

When an `agy`, Claude Code, Codex, or Gemini session opens a Windows Terminal split pane (for example to show plots or figures):

- **Never call raw `wt.exe -w 0 sp` / `split-pane` directly, and never fire `wt.exe` via non-blocking `Popen` / `&` inside a tool shell.**
  - **Incident (`2026-12-05`, `e2 viz executor`):** non-blocking `Popen` in `showfig` was killed by short-lived tool-shell teardown before `wt.exe` finished its IPC handoff, and bare `wt.exe -w 0 sp` split whichever Windows Terminal window/tab was most recently focused — opening `TestFig` on the `AI management` window (`WIN[0]`) and `E2 Brief 14 Figs` on the ODL window (`WIN[2]`), while `e2 viz executor`'s own tab (`WIN[1] TAB[3]`) still got no sidebar.
- **Always use `~/.local/bin/showfig` (`general/tools/showfig/`) synchronously** for figures (`showfig /abs/path/fig.png ...`; `--locate` to inspect the caller's exact `(HWND, tab_index)` read-only; `--target-pid <pid>` to target another live agent tab explicitly).
- **Exact tab-targeting pattern for any WSL tool that must run `wt.exe` on its own tab:**
  1. Resolve the caller's `WSL_INTEROP` socket from `/proc/<pid>`'s `Relay(<N>)` ancestor (and for Codex `0.171+` `app-server`, match the live `codex` TUI process first).
  2. Launch `powershell.exe -NoProfile </dev/null` through that `WSL_INTEROP` (listing any custom env vars in `WSLENV`, otherwise WSL strips them before `powershell.exe` starts!).
  3. Use [the shared sidebar helper](../../tools/_wt_sidebar.py) to identify the original tab with an invisible title marker, the window handle and UI Automation tab ID. AI-management sessions stay sidebar-free.
  4. **Open silently.** Never bring a window forward, restore a minimized window, select a tab, simulate a keystroke or use a separate window to get attention. This applies even to manual opens and pending user decisions. Let `showreply` and `showfig` queue inactive tabs. Do not force a retry.
  5. Wait until the user returns to the correct window and tab, the terminal has keyboard focus and input has been idle for 750 ms. Verify the original target immediately before splitting. Return keyboard focus to the original pane in the same command and wait for the viewer's ready signal. Distinguish a queued request from a confirmed open.

## Dual-stack WSL2 + Windows host actions & safe external USB drive eject (2026-12-15)

How rules A35 and B40 of the Executor Regulations (E36, P33) apply on WSL2 (`2026-12-15`, `agy "odl Committee"` `c841a6cd`):

- **Check both non-interactive control planes before declaring a host task blocked.** Every WSL2 session reaches two planes: the unprivileged Linux guest (`sudo -n` may require interactive authentication) and `powershell.exe -NoProfile </dev/null` on the Windows host. Check Windows elevation directly (`([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)`) before assuming an action needs `sudo` or user GUI clicks, and **never** tell the user to run `wsl --shutdown` while live AI sessions run on the machine.
- **Query the veto source instead of guessing (E33).** When Win32 `CM_Request_Device_EjectW` returns `rc: 23` (`CR_REMOVE_VETOED`, `vetoType: 6` `PNP_VetoOutstandingOpen`), query `Get-WinEvent -FilterHashtable @{LogName='System'; Id=225} -MaxEvents 5` via `powershell.exe -NoProfile </dev/null` to identify the exact vetoing PID and device path.
- **Why `umount /mnt/<drive>` in one Linux shell still leaves USB drives locked on WSL2.** When `/etc/fstab` mounts a removable drive (`drvfs` / `9p`) under `[boot] systemd=true`, services with private mount namespaces (`systemd-resolved`, `systemd-udevd`, `earlyoom`, `chrony`, `systemd-logind` — visible across `/proc/[0-9]*/mounts`) retain cloned `9p` superblocks after `PID 1` unmounts `/mnt/<drive>`, keeping Windows `Plan9FileSystem` (`DllHost.exe`) open on the volume.
- **Zero-`sudo`, zero-downtime external USB drive safe-eject sequence (requires elevated `powershell.exe`):**
  1. Flush Linux buffers (`sync`), confirm `fuser -vm /mnt/<drive>` shows no active user processes, and verify zero `.partial` files remain.
  2. In `powershell.exe -NoProfile </dev/null`, check `fsutil dirty query <X>:` and run read-only `chkdsk <X>:` first if dirty.
  3. Confirm `Get-Partition -DriveLetter <X> | Get-Disk` has `BusType -eq 'USB'` (never offline internal `NVMe` system disks!), then run `Write-VolumeCache -DriveLetter <X>` followed by `Set-Disk -Number <N> -IsOffline $true` — cleanly severing `Plan9FileSystem`'s volume handle without Linux `sudo` and without disturbing `/mnt/c`, `/mnt/d`, or running WSL2 sessions.
  4. Invoke `cfgmgr32.dll` `CM_Request_Device_EjectW` on the USB parent device instance (`DEVPKEY_Device_Parent`, `USB\VID_...`) and verify `rc == 0`, `vetoType == 0`, and PnP problem state `CM_PROB_HELD_FOR_EJECT` ("Safe to Remove Hardware"), plus `Get-Disk` / `mount | grep '/mnt/<drive>'`.

## Swift single-tab Chrome web-form execution (`chrome-ai-form`, `E39` / `P36`, 2026-12-15)

Rules A38 and B43 of the Executor Regulations (E39, P36) apply when an agent fills or inspects a browser form or portal on WSL2.

- **Use `~/.local/bin/chrome-ai-form` (`fix/chrome-remote-control/README.md`), never throwaway raw-CDP `.mjs` scripts.**
  - `chrome-ai-form open "<url>" --slot 1` reuses an already-open matching tab without reloading (or navigates an idle `about:blank` tab) and prints the hydrated field schema + live user-filled values in `~1s`.
  - `chrome-ai-form inspect --slot 1 --url-match "<substr>" --no-focus` reads live form progress in `~1s` without stealing window focus or closing the tab.
  - **agy sessions** load [Part I](../../../agy/rules/browser/AGY_BROWSER.md) once per revision and apply it to every page, including in resumed conversations. Check the account and current step, then use the returned identifiers in `chrome-ai-form fill --slot 1 --target-id "$targetId" --page-key "$pageKey" --set "Field=Value" --radio "Q=Opt"`. Keep one writer, preserve existing input, check the read-back and resolve any `REVIEW_REQUIRED` result. Upload and submission each require explicit approval. A timeout leaves the outcome unconfirmed.
  - [Part II](../../../workflow/playbooks/06-multi-agent-and-session-hygiene.md#5-part-ii-for-agy-on-complex-browser-tasks) offers optional tactics for complex work. A routine page needs no extra operator.
- **Three strictly forbidden browser behaviors (`E39`, `P36`):**
  1. Never run `Target.createTarget("about:blank")` -> `Target.closeTarget` probe loops, and never open Chrome tabs just to read public web pages/articles (`curl` / Python `urllib` / `fetch` instead).
  2. Never close a target form/portal tab after scraping it, and never delete/re-upload already-attached file cards unless replacing an outdated file (`--overwrite`).
  3. Never leave an open form sitting blank for minutes while running deep codebase archaeology: batch-fill all immediately known fields within `<30s` first, and pass `--submit` only after explicit user `yes` (`E28`).

## Caveats

- Long text arrives in chunks of about 16 bytes, like fast typing, not as one paste.
- The WSL interop sockets (`/run/WSL/*_interop`) can be used by any process in the distro. That's how this works, and it also means any local process can type into your tabs.
- VS Code terminals and other hosts are reached the same way if they run on `wsl.exe`. Not tested.
- **Never pass unescaped `;` inside `wt.exe` commands (e.g. `bash -lc '<cmd>; exec bash'`).** `wt.exe` parses `;` as its own subcommand separator even when quoted in WSL bash, splitting `...; exec bash` into a second broken tab that fails with `[error 2147942402 (0x80070002) when launching 'exec bash']`. When user-authorized to open or resume a tab via `wt.exe`, invoke the command directly without `; exec bash` (e.g. `wt.exe -w 0 nt --title "<title>" wsl.exe --cd <dir> -- bash -lc '<cmd>'`) or escape the semicolon as `\;`.
- **Always pass `</dev/null` when invoking `powershell.exe` from non-interactive WSL shells.** Without `</dev/null` (and `-NoProfile`), `powershell.exe` blocks indefinitely waiting for STDIN EOF instead of returning or closing the console window.
