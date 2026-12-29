"""Offline foreground and queue regression tests. No desktop or real terminal required."""
import base64
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parent
REPLY = runpy.run_path(str(ROOT / "showreply/showreply"))["main"].__globals__
FIG = runpy.run_path(str(ROOT / "showfig/showfig"))["main"].__globals__
DEFER = dict(ok=True, action="deferred", hwnd=321, tab_id="42,327,8", tab_index=1)


class QuietSidebarTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.sock = str(self.root / "interop")
        Path(self.sock).touch()
        self.paths = REPLY["_tab_paths"]("wt_fixture", tmp.name)
        self.ps = mock.Mock(return_value=(0, DEFER))
        self.sb = REPLY["sidebar"]
        for module in (REPLY, FIG):
            p = mock.patch.dict(module, find_tab_interop=lambda start_pid: (self.sock, "fixture"),
                                _run_ps_helper=self.ps, _to_win_path=lambda _: "wt.exe",
                                _wt_profile_exists=lambda: False, STATE_DIR=tmp.name)
            p.start()
            self.addCleanup(p.stop)

    def test_single_dispatch_no_activation_or_restore(self):
        for mod in (REPLY, FIG):
            ps = mod["_terminal"].command[-1]
            for banned in ("ForceForeground", "SetForegroundWindow", "AttachThreadInput", "keybd_event",
                           "SwitchToThisWindow", "ShowWindow(", "BringWindowToTop", "focus-tab",
                           ".Select(", ".SetFocus(", "PREV_HWND", '"restore"'):
                self.assertNotIn(banned, ps)
            for guard in ("GetForegroundWindow()", "IsIconic(", "IsWindowVisible(", "IsSelected",
                          "InputQuiet()", "SIDEBAR_TAB_ID", "GetRuntimeId()", '"move-focus", "left"'):
                self.assertIn(guard, ps)
            self.assertEqual(ps.count("::Start($psi)"), 1)
            self.assertEqual(ps.count('if (-not (Test-Ready $targetHwnd $targetTab))'), 2)
            self.assertIn('Write-Status "deferred" }\n$proc = [System.Diagnostics.Process]::Start($psi)', ps)
            self.assertIn('if ($action -eq "check") { Write-Status "ready" }', ps)

    def queue(self, eid="1"):
        data = io.StringIO()
        with mock.patch.object(subprocess, "Popen", return_value=mock.Mock(stdin=data)) as spawn, \
             mock.patch.object(data, "close"):
            result = REPLY["record_and_ensure"]([dict(id=eid, answer="private answer")],
                        open_only_if_new=True, keep_focus=True, start_full=True, state_dir=str(self.root))
            self.assertEqual(result["action"], "deferred")
            self.assertTrue(spawn.call_args.kwargs["start_new_session"])
            self.assertEqual(spawn.call_args.kwargs["env"]["WSL_INTEROP"], self.sock)
            self.assertNotIn("private answer", data.getvalue())
            return json.loads(data.getvalue())

    def test_queue_retry_same_tab_only_and_no_history_replay(self):
        old = self.queue()
        latest = self.queue("2")
        self.assertFalse(self.sb.current(old))
        self.assertTrue(self.sb.current(latest))
        self.assertEqual(REPLY["_retry_open"](old), "cancelled")
        result = REPLY["record_and_ensure"]([dict(id="2")], open_only_if_new=True, state_dir=str(self.root))
        self.assertEqual(result["action"], "already_recorded")
        self.assertTrue(self.sb.current(latest))
        self.assertEqual(self.ps.call_count, 2)

        def split(sock, action, extra_env):
            self.assertEqual((sock, action), (self.sock, "split"))
            self.assertEqual(extra_env["SIDEBAR_TAB_ID"], DEFER["tab_id"])
            self.assertEqual(extra_env["SIDEBAR_HWND"], "321")
            payload = json.loads(base64.b64decode(extra_env["SHOWREPLY_PAYLOAD_B64"]))
            self.assertTrue(payload["start_full"])
            Path(payload["ready_file"]).write_text('{"pid":1234}')
            return 0, dict(DEFER, action="split", prev_hwnd=999, tab_index=3)

        self.ps.side_effect = split
        self.assertEqual(REPLY["_retry_open"](latest), "opened_pane")
        self.assertEqual(self.ps.call_count, 3)
        self.assertFalse(self.sb.current(latest))
        self.assertEqual(len(Path(self.paths["log"]).read_text().splitlines()), 2)

    def test_filtered_worker_report_cannot_trigger_or_revive_deferred_open(self):
        report = dict(id="2", kind="direct", question="rom lab-worker] [job] Complete.", answer="Verified.")
        result = REPLY["record_and_ensure"]([report], open_only_if_new=True, state_dir=str(self.root))
        self.assertEqual(result["action"], "noop")
        self.ps.assert_not_called()
        self.assertFalse(Path(self.paths["log"]).exists())

        self.queue("1")
        latest = self.queue("2")
        # Simulate an older writer that misclassified the second entry.
        path = Path(self.paths["log"])
        first = path.read_text().partition("\n")[0]
        path.write_text(first + "\n" + json.dumps(report) + "\n")
        self.assertEqual(REPLY["_retry_open"](latest), "cancelled")
        self.assertEqual(self.ps.call_count, 2)
        self.assertEqual([r["id"] for r in REPLY["_load_entries"](str(path))], ["1"])

    def test_close_and_mute_cancel_even_after_unmute(self):
        with mock.patch.dict(REPLY, _tab_paths=lambda *a, **kw: self.paths,
                             _detect_caller_session=lambda **kw: ("agy", 0, "Lab Council", "", "")), \
             mock.patch("builtins.print"):
            for flag in ("--close", "--mute"):
                job = self.queue(flag)
                REPLY["main"]([flag])
                REPLY["main"](["--unmute"])
                self.assertFalse(self.sb.current(job))
                self.assertEqual(REPLY["_retry_open"](job), "cancelled")
        self.assertEqual(self.ps.call_count, 2)

    def test_agent_replaced_or_renamed_or_socket_gone(self):
        job = self.queue()
        job["pid"] = os.getpid()
        self.assertFalse(self.sb.current(job))
        with mock.patch.dict(REPLY, _detect_caller_session=lambda **kw: ("agy", 1, "AI management", "", "")):
            self.assertEqual(REPLY["_retry_open"](job), "cancelled")
        job["pid"] = 0
        Path(self.sock).unlink()
        self.assertFalse(self.sb.current(job))
        self.assertEqual(self.ps.call_count, 1)

    def test_lost_focus_after_wait_rearms_without_spawning_another_worker(self):
        job = self.queue()
        observer = [sys.executable, "-c", "input(); print('{\\\"action\\\":\\\"ready\\\"}')"]
        retry = mock.Mock(side_effect=["deferred", "opened_pane"])
        with mock.patch.object(sys, "stdin", io.StringIO(json.dumps(job))), \
             mock.patch.object(REPLY["_terminal"], "command", observer):
            REPLY["_terminal"].wait(retry)
        self.assertEqual(retry.call_count, 2)
        self.assertFalse(self.sb.current(job))

    def test_legacy_focus_options_cannot_force_or_replace_background_figure(self):
        pid = self.root / "pane.pid"
        pid.write_text("12345")
        close = mock.Mock()
        with mock.patch.dict(os.environ, SHOWFIG_RESTORE_FOCUS="0", HOME=str(self.root)), \
             mock.patch.dict(FIG, _close_existing_pane=close, _pid_file_for_tab=lambda *args: str(pid)), \
             mock.patch.object(FIG["sidebar"], "defer", return_value=True) as defer, \
             mock.patch("builtins.print") as output:
            rc = FIG["main"](["--focus", "--target-pid", "99999999", str(pid)])
            self.assertEqual(rc, 0)
            close.assert_not_called()
            defer.assert_called_once()
            self.assertIn("Queued", output.call_args.args[0])
            self.ps.assert_called_once_with(self.sock, "check", extra_env={})

    def test_dispatch_in_real_worker_with_simulated_terminal(self):
        # Run the real CLI and detached observer against a private fake PowerShell.
        # This also verifies the install path, pipe I/O, WSLENV and ready handshake.
        bin_dir = self.root / "bin"
        env = dict(os.environ, HOME=str(self.root), LOCAL_BIN_DIR=str(bin_dir),
                   AI_MGMT_SHOWREPLY_DIR=str(self.root), SHOWREPLY_SKIP_WT_PROFILE="1",
                   WT_SESSION="fixture", WSL_INTEROP=self.sock, PATH=str(bin_dir)+os.pathsep+"/usr/bin:/bin")
        for key in ("CLAUDE_HOME", "CODEX_HOME", "GEMINI_CONFIG_DIR"):
            env.pop(key, None)
        subprocess.run(["bash", str(ROOT / "showreply/install-showreply.sh")], env=env, check=True,
                       stdout=subprocess.PIPE)
        fake = bin_dir / "powershell.exe"
        fake.write_text("""#!/usr/bin/python3
import base64, json, os, sys
from pathlib import Path
action=os.environ['SHOWREPLY_PS_ACTION']
with Path("events").open("a") as f: print(action, file=f)
if action=="wait":
    for line in sys.stdin:
        if Path("active").exists():
            print('{"ok":true,"action":"ready"}')
            break
elif action=="split":
    if not Path("active").exists():
        print('{"ok":true,"action":"deferred","hwnd":321,"tab_id":"42,327,8"}')
    else:
        assert os.environ['SIDEBAR_TAB_ID']=='42,327,8'
        p=json.loads(base64.b64decode(os.environ['SHOWREPLY_PAYLOAD_B64']))
        Path(p["ready_file"]).write_text('{"pid":1000}')
        print('{"ok":true,"action":"split","hwnd":321}')
else:
    raise AssertionError(action)
""")
        fake.chmod(0o700)
        res = subprocess.run([str(bin_dir / "showreply"), "--focus", "--pin", "test", "answer"],
                             cwd=self.root, env=env, text=True, capture_output=True, timeout=10)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(json.loads(res.stdout)["action"], "deferred")
        events = self.root / "events"
        for _ in range(100):
            if events.read_text().splitlines() == ["split", "wait"]:
                break
            time.sleep(0.025)
        self.assertEqual(events.read_text().splitlines(), ["split", "wait"])
        (self.root / "active").touch()
        for _ in range(160):
            if not list(self.root.glob("*.pending")):
                break
            time.sleep(0.025)
        self.assertEqual(events.read_text().splitlines(), ["split", "wait", "split"])
        self.assertFalse(list(self.root.glob("*.pending")))
        self.assertFalse(list(self.root.glob("*.ready.*")))

    @unittest.skipUnless(os.environ.get("WSL_INTEROP") and os.path.isfile(REPLY["POWERSHELL"]),
                         "Requires Windows PowerShell through WSL")
    def test_powershell_focus_changes_without_launching_terminal(self):
        # Feed simulated desktop states through the real guard and argument builder.
        # End the script before Process.Start, even on a passing result.
        term = REPLY["_terminal"]
        ps = term.command[-1]
        probe = r'''
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
Add-Type -TypeDefinition @"
using System;
public static class WtSidebarApi {
    public static long fg=1;
    public static int calls=0;
    public static bool flip=false, minimized=false, visible=true, quiet=true;
    public static IntPtr GetForegroundWindow(){calls++;return new IntPtr(flip && calls>=3 ? 2:fg);}
    public static bool IsIconic(IntPtr handle){return minimized;}
    public static bool IsWindowVisible(IntPtr handle){return visible;}
    public static bool InputQuiet(){return quiet;}
}
"@
''' + ps[ps.index('function Quote-Arg'):ps.index('$action = $env:')].replace('[System.Windows.Automation.AutomationElement]::FocusedElement','$fakeFocus') + '''
function Test-Dispatch($mode) {
  $action="split"
  $targetHwnd=[IntPtr]1
  $targetTabIdx=3
  $origTitle="Mock MoC"
  $fakeFocus=[pscustomobject]@{Current=@{ClassName="TermControl"}}
  $targetTab=[pscustomobject]@{Current=@{Name="Mock MoC"}; Picked=($mode -ne 'otherTab')}
  $targetTab | Add-Member ScriptMethod GetRuntimeId {return @(42,123,223)}
  $targetTab | Add-Member ScriptMethod GetCurrentPattern { param($id)
    if ($mode -eq 'uiaFailure') {throw 'missing'}
    return [pscustomobject]@{Current=@{IsSelected=$this.Picked}}
  }
  [WtSidebarApi]::calls=0
  [WtSidebarApi]::flip=($mode -eq "lastMoment")
  [WtSidebarApi]::fg=1
  if ($mode -eq "otherApp"){[WtSidebarApi]::fg=2}
  [WtSidebarApi]::visible=($mode -ne "hidden")
  [WtSidebarApi]::minimized=($mode -eq "minimized")
  [WtSidebarApi]::quiet=($mode -ne "typing")
  if ($mode -eq "search"){ $fakeFocus.Current.ClassName="TextBox" }
  if ($mode -eq "excluded"){ $origTitle="AI-management Council" }
  $env:SIDEBAR_TAB_ID=""
  if ($mode -eq "moved") { $env:SIDEBAR_TAB_ID="42,123,224" }
''' + ps[ps.index('$tabId = $targetTab.GetRuntimeId()'):ps.index('$proc = [System.Diagnostics.Process]::Start')].replace("exit 0",'throw "early"') + r'''
  if ($argLine -notmatch 'split-pane' -or $argLine -notmatch 'move-focus left' -or $argLine -match 'focus-tab') {throw "bad command"}
  Write-Output '{"action":"would_split"}'
}
foreach ($mode in "otherApp","minimized","hidden","otherTab","typing","search","uiaFailure","excluded","lastMoment","moved","active") {
  try { Test-Dispatch $mode }
  catch {
    if ($_.Exception.Message -match 'original Windows Terminal tab changed') { Write-Output '{"action":"cancelled"}' }
    elseif ($_.Exception.Message -ne 'early') {throw}
  }
}
'''
        self.assertNotIn("::Start(", probe)
        self.assertNotIn("SetConsoleTitle", probe)
        data = dict(wt_win="unused.exe", pane_size="0.42", title="test", distro="Ubuntu",
                    self_path="/fake", log_file="unused")
        payload = base64.b64encode(json.dumps(data).encode()).decode()
        env = term._env(os.environ["WSL_INTEROP"], "split", {"SHOWREPLY_PAYLOAD_B64": payload})
        result = subprocess.run(term.command[:-1] + [probe], env=env, capture_output=True,
                                text=True, timeout=15, check=True)
        rows = [json.loads(line)["action"] for line in result.stdout.splitlines() if line.startswith("{")]
        self.assertEqual(rows, ["deferred"] * 7 + ["excluded_ai_management", "deferred",
                                                 "cancelled", "would_split"])


if __name__ == "__main__":
    unittest.main()
