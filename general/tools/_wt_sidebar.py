"""Windows Terminal sidebar transport shared by showreply and showfig.

The only operation that can open a pane is split on the already active tab.
A background tab gets an observer that cannot issue any terminal commands.
"""
import fcntl
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import select
import subprocess
import sys
import uuid


MANAGEMENT_NAME = re.compile(r"(?<![a-z0-9])ai[\s_-]*(?:management|mgmt)(?![a-z0-9])", re.I)


def is_management_session(session_name="", pid=0, cwd=""):
    """Check the target project, never the hook's or script's install location."""
    if MANAGEMENT_NAME.search(str(session_name or "")):
        return True
    paths = [cwd]
    if pid:
        try:
            paths.append(os.readlink(f"/proc/{int(pid)}/cwd"))
        except (OSError, TypeError, ValueError):
            pass
    for path in paths:
        if not isinstance(path, str) or not path:
            continue
        for candidate in (path, os.path.realpath(path)):
            if any(MANAGEMENT_NAME.match(part) for part in re.split(r"[/\\]", candidate)):
                return True
    return False


PS_HELPER = r'''
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
Add-Type -TypeDefinition @"
using System;
using System.Text;
using System.Runtime.InteropServices;

public static class WtSidebarApi {
  [DllImport("kernel32.dll")] public static extern bool FreeConsole();
  [DllImport("kernel32.dll", SetLastError=true)] public static extern bool AttachConsole(uint pid);
  [DllImport("kernel32.dll", CharSet=CharSet.Unicode)] public static extern uint GetConsoleTitleW(StringBuilder sb, uint n);
  [DllImport("kernel32.dll", SetLastError=true, CharSet=CharSet.Unicode)] public static extern bool SetConsoleTitleW(string title);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);
  [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr hWnd);
  [StructLayout(LayoutKind.Sequential)]
  private struct LASTINPUTINFO { public uint cbSize; public uint dwTime; }
  [DllImport("user32.dll")] private static extern bool GetLastInputInfo(ref LASTINPUTINFO input);
  public static bool InputQuiet() {
    var input = new LASTINPUTINFO { cbSize = 8 };
    return GetLastInputInfo(ref input) && unchecked((uint)Environment.TickCount - input.dwTime) >= 750;
  }
}
"@

function Strip-Spinner([string]$s) {
  if (-not $s) { return "" }
  $t = $s -replace '[\u2800-\u28FF\u23F9\uFE0F\u2733]', ''
  return $t.Trim()
}

function Quote-Arg([string]$a) {
  if ($a -eq '') { return '""' }
  if ($a -notmatch '[\s"]') { return $a }
  $sb = New-Object System.Text.StringBuilder
  [void]$sb.Append('"')
  $bs = 0
  foreach ($ch in $a.ToCharArray()) {
    if ($ch -eq '\') {
      $bs++
    } elseif ($ch -eq '"') {
      [void]$sb.Append(('\' * ($bs * 2 + 1)))
      [void]$sb.Append('"')
      $bs = 0
    } else {
      if ($bs -gt 0) { [void]$sb.Append(('\' * $bs)); $bs = 0 }
      [void]$sb.Append($ch)
    }
  }
  if ($bs -gt 0) { [void]$sb.Append(('\' * ($bs * 2))) }
  [void]$sb.Append('"')
  return $sb.ToString()
}

# This is a read-only test. Never select a tab, activate a window or replay input.
function Test-ActiveWindow([IntPtr]$handle) {
  return ($handle -ne [IntPtr]::Zero -and
          [WtSidebarApi]::GetForegroundWindow() -eq $handle -and
          [WtSidebarApi]::IsWindowVisible($handle) -and
          -not [WtSidebarApi]::IsIconic($handle))
}

function Test-Ready([IntPtr]$handle, $tab) {
  if (-not (Test-ActiveWindow $handle)) { return $false }
  try {
    $selection = $tab.GetCurrentPattern([System.Windows.Automation.SelectionItemPattern]::Pattern)
    if (-not $selection.Current.IsSelected) { return $false }
    # Avoid opening while typing, using the command palette, searching or editing a tab name.
    $focused = [System.Windows.Automation.AutomationElement]::FocusedElement
    return ($focused.Current.ClassName -eq 'TermControl' -and
            [WtSidebarApi]::InputQuiet() -and (Test-ActiveWindow $handle))
  } catch { return $false }
}

$action = $env:__TOOL___PS_ACTION
if ($action -notin @("locate", "split", "check", "wait")) { throw "Invalid sidebar action" }

$tabCond = New-Object System.Windows.Automation.PropertyCondition(
  [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
  [System.Windows.Automation.ControlType]::TabItem
)
if ($action -eq "wait") {
  # Only observe the original tab. Its index can change while the user is away.
  $handle = [IntPtr]([int64]$env:SIDEBAR_HWND)
  $window = [System.Windows.Automation.AutomationElement]::FromHandle($handle)
  $tab = $null
  foreach ($item in $window.FindAll([System.Windows.Automation.TreeScope]::Descendants, $tabCond)) {
    if (($item.GetRuntimeId() -join ',') -eq $env:SIDEBAR_TAB_ID) { $tab = $item; break }
  }
  if (-not $tab) { throw "The original tab no longer exists" }
  # A pipe from the WSL waiter bounds the lifetime. EOF also cancels the wait.
  while ([Console]::ReadLine() -eq "poll") {
    if (-not $tab.Current.ProcessId) { exit 1 }
    if (Test-Ready $handle $tab) {
      Write-Output '{"ok":true,"action":"ready"}'
      exit 0
    }
  }
  exit 0
}

$curPid = $PID
$wslPid = 0
for ($depth = 0; $depth -lt 8 -and $curPid -gt 0; $depth++) {
  $proc = Get-CimInstance Win32_Process -Filter ("ProcessId=" + $curPid)
  if (-not $proc) { break }
  if ($depth -gt 0 -and $proc.Name -match '^wsl(\.exe)?$') {
    $wslPid = [uint32]$proc.ProcessId
    break
  }
  $curPid = [int]$proc.ParentProcessId
}
if ($wslPid -eq 0) {
  Write-Output '{"ok":false,"dispatched":false,"error":"no wsl.exe ancestor found for caller interop"}'
  exit 1
}

[WtSidebarApi]::FreeConsole() | Out-Null
if (-not [WtSidebarApi]::AttachConsole($wslPid)) {
  Write-Output ('{"ok":false,"dispatched":false,"error":"AttachConsole(' + $wslPid + ') failed"}')
  exit 1
}

$sb = New-Object System.Text.StringBuilder 1024
[WtSidebarApi]::GetConsoleTitleW($sb, 1024) | Out-Null
$origTitle = $sb.ToString()

# Last check for a display title available only from Windows Terminal.
if ($action -ne "locate" -and $origTitle -match '__MANAGEMENT_NAME__') {
  Write-Output '{"ok":true,"action":"excluded_ai_management"}'
  exit 0
}

$root = [System.Windows.Automation.AutomationElement]::RootElement
$winCond = New-Object System.Windows.Automation.PropertyCondition(
  [System.Windows.Automation.AutomationElement]::ClassNameProperty,
  "CASCADIA_HOSTING_WINDOW_CLASS"
)
# A zero-width nonce preserves the visible title. Compare ordinally because
# normal PowerShell string comparisons can ignore Unicode format characters.
$nonce = [Guid]::NewGuid().ToByteArray() | ForEach-Object { [char](0x2061 + ($_ -band 3)) }
$marker = $origTitle + [char]0x2060 + (-join $nonce)
$targetWin = $null
$targetTab = $null
$targetHwnd = [IntPtr]::Zero
$targetTabIdx = -1
$matchMethod = ""

try {
  for ($attempt = 0; $attempt -lt 6 -and -not $targetTab; $attempt++) {
    # A busy agent can update its spinner during a UIA scan.
    [void]$sb.Clear()
    [WtSidebarApi]::GetConsoleTitleW($sb, 1024) | Out-Null
    if (-not [string]::Equals($sb.ToString(), $marker, [StringComparison]::Ordinal)) {
      $origTitle = $sb.ToString()
      $marker = $origTitle + [char]0x2060 + (-join $nonce)
      if (-not [WtSidebarApi]::SetConsoleTitleW($marker)) { break }
    }
    foreach ($delayMs in @(40, 90)) {
      Start-Sleep -Milliseconds $delayMs
      $wins = $root.FindAll([System.Windows.Automation.TreeScope]::Children, $winCond)
      foreach ($w in $wins) {
        $tabs = $w.FindAll([System.Windows.Automation.TreeScope]::Descendants, $tabCond)
        for ($ti = 0; $ti -lt $tabs.Count; $ti++) {
          $t = $tabs.Item($ti)
          if ([string]::Equals($t.Current.Name, $marker, [StringComparison]::Ordinal)) {
            $targetWin = $w
            $targetTab = $t
            $targetHwnd = [IntPtr]([int64]$w.Current.NativeWindowHandle)
            $targetTabIdx = $ti
            $matchMethod = "title_marker"
            break
          }
        }
        if ($targetTab) { break }
      }
      if ($targetTab) { break }
      [void]$sb.Clear()
      [WtSidebarApi]::GetConsoleTitleW($sb, 1024) | Out-Null
      if (-not [string]::Equals($sb.ToString(), $marker, [StringComparison]::Ordinal)) { break }
    }
  }
} finally {
  # Preserve title updates made by the agent during the scan.
  [void]$sb.Clear()
  [WtSidebarApi]::GetConsoleTitleW($sb, 1024) | Out-Null
  if ([string]::Equals($sb.ToString(), $marker, [StringComparison]::Ordinal)) {
    [WtSidebarApi]::SetConsoleTitleW($origTitle) | Out-Null
  }
}

if (-not $targetTab -and $origTitle -and $action -eq "locate") {
  $cleanOrig = Strip-Spinner $origTitle
  $exactMatches = @()
  $cleanMatches = @()
  $wins = $root.FindAll([System.Windows.Automation.TreeScope]::Children, $winCond)
  foreach ($w in $wins) {
    $tabs = $w.FindAll([System.Windows.Automation.TreeScope]::Descendants, $tabCond)
    for ($ti = 0; $ti -lt $tabs.Count; $ti++) {
      $t = $tabs.Item($ti)
      $tn = $t.Current.Name
      if ($tn -eq $origTitle) {
        $exactMatches += ,@($w, $t, $ti)
      } elseif ($cleanOrig -and (Strip-Spinner $tn) -eq $cleanOrig) {
        $cleanMatches += ,@($w, $t, $ti)
      }
    }
  }
  $chosen = $null
  if ($exactMatches.Count -eq 1) {
    $chosen = $exactMatches[0]
    $matchMethod = "unique_exact_title"
  } elseif ($exactMatches.Count -eq 0 -and $cleanMatches.Count -eq 1) {
    $chosen = $cleanMatches[0]
    $matchMethod = "unique_clean_title"
  }
  if ($chosen) {
    $targetWin = $chosen[0]
    $targetTab = $chosen[1]
    $targetHwnd = [IntPtr]([int64]$targetWin.Current.NativeWindowHandle)
    $targetTabIdx = [int]$chosen[2]
  }
}

if (-not $targetTab) {
  $errObj = @{
    ok = $false
    dispatched = $false
    error = "could not uniquely locate caller Windows Terminal tab (refusing blind -w 0 split)"
    orig_title = $origTitle
    wsl_pid = $wslPid
  }
  Write-Output ($errObj | ConvertTo-Json -Compress)
  exit 1
}

$wasSelected = $false
try {
  $wasSelected = [bool]$targetTab.GetCurrentPattern([System.Windows.Automation.SelectionItemPattern]::Pattern).Current.IsSelected
} catch {}

if ($action -eq "locate") {
  $res = @{
    ok = $true
    action = "locate"
    hwnd = [int64]$targetHwnd
    tab_index = $targetTabIdx
    tab_title = $origTitle
    tab_id = $targetTab.GetRuntimeId() -join ','
    was_selected = $wasSelected
    match_method = $matchMethod
    foreground_hwnd = [int64]([WtSidebarApi]::GetForegroundWindow())
  }
  Write-Output ($res | ConvertTo-Json -Compress)
  exit 0
}

$tabId = $targetTab.GetRuntimeId() -join ','
if (-not $tabId) { throw "Missing Windows Terminal tab identity" }
if ($origTitle -match '__MANAGEMENT_NAME__' -or $targetTab.Current.Name -match '__MANAGEMENT_NAME__') {
  Write-Output '{"ok":true,"action":"excluded_ai_management"}'
  exit 0
}
if ($env:SIDEBAR_TAB_ID -and ($env:SIDEBAR_TAB_ID -ne $tabId -or [int64]$env:SIDEBAR_HWND -ne [int64]$targetHwnd)) {
  throw "The original Windows Terminal tab changed"
}
function Write-Status([string]$status) {
  $result = @{ok=$true; action=$status; hwnd=[int64]$targetHwnd; tab_id=$tabId; tab_index=$targetTabIdx}
  Write-Output ($result | ConvertTo-Json -Compress)
  exit 0
}

if (-not (Test-Ready $targetHwnd $targetTab)) { Write-Status "deferred" }
if ($action -eq "check") { Write-Status "ready" }

$payloadJson = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($env:__TOOL___PAYLOAD_B64))
$payload = $payloadJson | ConvertFrom-Json

$wtArgs = @(
  "-w", "0",
  "split-pane", "-V", "-s", [string]$payload.pane_size
)
if ($payload.wt_profile) {
  $wtArgs += @("-p", [string]$payload.wt_profile)
}
$wtArgs += @(
  "--title", [string]$payload.title,
  "wsl.exe", "-d", [string]$payload.distro,
  "--", [string]$payload.self_path, "--pane", "--pid-file", [string]$payload.pid_file,
  "--ready-file", [string]$payload.ready_file
)
if ($payload.log_file) {
  $wtArgs += @("--log", [string]$payload.log_file, "--mute-file", [string]$payload.mute_file)
  if ($payload.start_full) { $wtArgs += @("--full") }
} else {
  foreach ($file in $payload.files) { $wtArgs += [string]$file }
}
$wtArgs += @(";", "move-focus", "left")

$argLine = ($wtArgs | ForEach-Object { Quote-Arg $_ }) -join ' '
$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.FileName = [string]$payload.wt_win
$psi.Arguments = $argLine
$psi.UseShellExecute = $false
$psi.RedirectStandardOutput = $true
$psi.RedirectStandardError = $true
$psi.CreateNoWindow = $true

# wt -w 0 resolves the most recently used window. Recheck immediately before dispatch.
if (-not (Test-Ready $targetHwnd $targetTab)) { Write-Status "deferred" }
$proc = [System.Diagnostics.Process]::Start($psi)
if (-not $proc.WaitForExit(15000)) {
  try { $proc.Kill() } catch {}
  Write-Output '{"ok":false,"dispatched":true,"error":"wt.exe timed out after 15s"}'
  exit 1
}

$out = @{
  ok = ($proc.ExitCode -eq 0)
  action = "split"
  wt_exit = $proc.ExitCode
  hwnd = [int64]$targetHwnd
  tab_index = $targetTabIdx
  tab_title = $origTitle
  match_method = $matchMethod
  wt_stderr = $proc.StandardError.ReadToEnd().Trim()
}
Write-Output ($out | ConvertTo-Json -Compress)
if ($proc.ExitCode -ne 0) { exit 1 }
exit 0
'''


class Terminal:
    def __init__(self, tool, powershell):
        self.tool = tool
        self._powershell = powershell
        self._command_override = None
        self._script = PS_HELPER.replace("__TOOL__", tool).replace("__MANAGEMENT_NAME__", MANAGEMENT_NAME.pattern)

    @property
    def command(self):
        if self._command_override is not None:
            return self._command_override
        ps_bin = self._powershell() if callable(self._powershell) else self._powershell
        return [ps_bin, "-NoProfile", "-NonInteractive", "-Command", self._script]

    @command.setter
    def command(self, value):
        self._command_override = value

    @command.deleter
    def command(self):
        self._command_override = None

    def _env(self, sock, action, extra):
        values = {self.tool + "_PS_ACTION": action, **(extra or {})}
        env = dict(os.environ, WSL_INTEROP=sock, **values)
        keys = [p for p in env.get("WSLENV", "").split(":") if p]
        env["WSLENV"] = ":".join(dict.fromkeys([*keys, *values]))
        return env

    def run(self, interop_sock, action, extra_env=None):
        proc = subprocess.run(self.command, env=self._env(interop_sock, action, extra_env),
                              stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=25)
        for line in reversed(proc.stdout.splitlines()):
            try:
                result = json.loads(line)
            except ValueError:
                continue
            if isinstance(result, dict):
                return proc.returncode, result
        return 1, {"ok": False, "error": proc.stderr.strip() or "Missing PowerShell response"}

    def wait(self, retry, observer_failed=None):
        """Observe one tab without holding a tab lock or repeatedly starting PowerShell."""
        job = json.load(sys.stdin)
        observing = False
        try:
            while current(job):
                observing = True
                env = self._env(job["socket"], "wait", target_env(job))
                with subprocess.Popen(self.command, env=env, stdin=subprocess.PIPE,
                                      stdout=subprocess.PIPE, text=True) as observer:
                    try:
                        while current(job) and observer.poll() is None:
                            # Guard against a stalled reader filling the pipe before cancellation.
                            try:
                                _, writable, _ = select.select([], [observer.stdin], [], 0.25)
                            except (OSError, ValueError):
                                break
                            if not writable:
                                continue
                            observer.stdin.write("poll\n")
                            observer.stdin.flush()
                            try:
                                observer.wait(timeout=0.20)
                            except subprocess.TimeoutExpired:
                                pass
                    except BrokenPipeError:
                        pass
                    finally:
                        # EOF stops the read-only observer even on cancellation.
                        try:
                            observer.stdin.close()
                        except BrokenPipeError:
                            pass
                    try:
                        rc = observer.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        observer.kill()
                        break
                    if rc or not current(job):
                        break
                    if json.loads(observer.stdout.read() or "{}").get("action") != "ready":
                        break
                # Re-resolve the owner and validate again under the normal lock.
                observing = False
                if retry(job) != "deferred":
                    break
        finally:
            with locked(job["lock"]):
                if owns_ticket(job):
                    try:
                        if observing and observer_failed and current(job):
                            observer_failed(job)
                    finally:
                        cancel(job["lock"])
        return 0


@contextmanager
def locked(path):
    with open(path, "a", encoding="utf-8") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        yield


def cancel(lock):
    Path(lock + ".pending").unlink(missing_ok=True)


def owns_ticket(job):
    try:
        return Path(job["lock"] + ".pending").read_text() == job["token"]
    except OSError:
        return False


def _owner(socket, pid):
    """Bind a request to this WSL relay and process lifetime, even across PID reuse."""
    try:
        inode = os.stat(socket).st_ino
        start = ""
        if pid:
            fields = Path(f"/proc/{pid}/stat").read_bytes().rsplit(b") ", 1)[1].split()
            if fields[0] == b"Z":
                return None
            start = fields[19].decode()
        return [inode, start]
    except (OSError, IndexError, ValueError):
        return None


def current(job):
    return (owns_ticket(job) and job["owner"] == _owner(job["socket"], job["pid"])
            and not (job.get("mute") and os.path.exists(job["mute"])))


def target_env(job):
    if not job:
        return {}
    return {"SIDEBAR_HWND": str(job["hwnd"]), "SIDEBAR_TAB_ID": job["tab_id"]}


def defer(script, lock, socket, pid, info, options, mute=""):
    """Called with lock held. Only a random cancellation token goes on disk."""
    owner = _owner(socket, pid)
    if not owner or not info.get("hwnd") or not info.get("tab_id"):
        return False
    job = dict(lock=lock, socket=socket, pid=pid, owner=owner, hwnd=info["hwnd"],
               tab_id=info["tab_id"], options=options, token=uuid.uuid4().hex, mute=mute)
    Path(lock + ".pending").write_text(job["token"])
    try:
        proc = subprocess.Popen([sys.executable, script, "--wait-for-tab"], stdin=subprocess.PIPE,
                                env=dict(os.environ, WSL_INTEROP=socket),
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                text=True, start_new_session=True)
        with proc.stdin:
            json.dump(job, proc.stdin)
        return True
    except OSError:
        cancel(lock)
        return False
