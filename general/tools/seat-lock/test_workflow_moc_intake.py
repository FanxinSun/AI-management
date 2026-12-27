"""Isolated dispatch, tier and Stop regressions. No real queue or terminal writes."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(ROOT / 'codex/custom-build/session-helpers')]
import seat_lock as E
import send

ORIG_FD_TARGETS = E._fd_targets

THREAD = "01a27792-e702-7463-a932-bc55556e8375"
TARGET = "01a274f1-c451-79d1-869a-cc8bafca9a71"
TUIS = {806294: THREAD, 5619: TARGET, 909210: "01a277ba-79f5-7f11-8be0-f94aca245b2f",
        4427: "01a1af76-e9c6-7210-9174-f1b4a3c76d4f"}


class Fixture(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.root = Path(self.dir.name)
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.dict(os.environ, AGY_BRIDGE_HOME=str(self.root),
                                           CODEX_THREAD_ID=THREAD))
        self.stack.enter_context(patch.multiple(E, STATE_DIR=str(self.root), BRIDGE_HOME=str(self.root),
                                               CODEX_HOME=str(self.root), AGY_HOME=str(self.root),
                                               CLAUDE_HOME=str(self.root), AGY_CFG=str(self.root)))
        self.mock('_mac_process_starts', lambda: None)  # use the fixture's synthetic PIDs
        self.mock('proc_stat', lambda p: ({90: 5748, 5748: 4427}.get(p, 0), "t%d" % p))
        self.mock('proc_comm', lambda p: 'codex' if p in (*TUIS, 5748) else 'bash')
        self.mock('proc_cmdline', lambda p: ['codex','app-server'] if p == 5748 else ['bash','-c','send_to_tty agy:877342 report'])
        self.mock('proc_tty', lambda p: 'pts/14' if p in TUIS else '')
        self.mock('_fd_targets', lambda p: [f'thread-writer-locks/{TUIS[p]}.lock'] if p in TUIS else [])
        self.mock('_proc_thread', lambda p: '')
        self.mock('all_agents', lambda: [(p,'codex') for p in TUIS])
        self.mock('codex_title', lambda tid: 'Workflow MoC' if tid == THREAD else 'Workflow executor')
        self.mock('kind_of', lambda pid: 'codex' if pid in TUIS or pid == 5748 else '')
        self.manager = E.Session(806294)
        self.worker = E.Session(5619)
        self.mock('rollout_paths', lambda tid: [str(self.root / tid)] if tid else [])

    def mock(self, name, fn):
        self.stack.enter_context(patch.object(E, name, fn))

    def event(self, text='work', back=False, **kw):
        a, b = (self.worker, self.manager) if back else (self.manager, self.worker)
        return E.prepare_dispatch(a, b, text, 'codex_queue', **kw)


class MacCodex(Fixture):
    def setUp(self):
        super().setUp()
        self.stack.enter_context(patch.object(E.sys, 'platform', 'darwin'))
        self.mock('LINUX', False)
        self.started = 'Wed Dec 16 02:06:08 2026'
        self.mock('proc_stat', lambda p: (5748, self.started))
        self.pidfile = self.root / 'app-server-daemon' / 'daemon.pid'
        self.pidfile.parent.mkdir()
        self.pidfile.write_text(json.dumps(dict(pid=5748, processStartTime=self.started)))
        locks = [str(self.root / 'thread-writer-locks' / (t + '.lock')) for t in (THREAD, TARGET)]
        self.mock('_fd_targets', lambda p: locks + ['rollout-x-' + TUIS[4427] + '.jsonl',
                  '/other/thread-writer-locks/' + TUIS[909210] + '.lock'] if p == 5748 else [])
        self.mock('_ps', lambda p, field: f'ttys{p} {p} {p} codex')
        self.titles = {'/dev/ttys806294': 'Workflow MoC', '/dev/ttys5619': 'Workflow executor'}
        self.mock('_terminal_codex_titles', lambda: self.titles)
        self.mock('_received_threads', lambda *a: set())

    def test_shared_daemon_maps_only_its_live_writers_and_terminal_owner(self):
        self.assertEqual(E._daemon_threads(), {THREAD, TARGET})
        self.assertEqual(E.codex_thread(5748), '')
        self.assertEqual(E.agent_ancestor(start=90), 806294)
        self.assertEqual(E.codex_pid_for(TARGET), 5619)
        self.assertEqual(E.Session(5619).seat_source, 'title')
        self.assertEqual(E.Session(5619).seat, 'executor')
        self.titles['/dev/ttys5619'] = 'renamed while running'
        self.assertEqual(E.codex_pid_for(TARGET), 0)

    def test_ambiguous_tab_thread_and_stale_delivery_cannot_assign_seat(self):
        self.mock('_received_threads', lambda *a: {TARGET})
        self.titles['/dev/ttys4427'] = 'Workflow executor'
        self.assertEqual(E.codex_thread(5619), '')
        del self.titles['/dev/ttys4427']
        self.mock('codex_title', lambda tid: 'Workflow executor')
        self.assertEqual(E.codex_thread(5619), '')
        self.titles['/dev/ttys5619'] = 'unindexed manager'
        self.assertEqual(E.codex_thread(5619), '')

    def test_suspended_client_and_recycled_daemon_pid(self):
        self.mock('_ps', lambda p, field: 'ttys5619 5619 77 codex')
        self.assertEqual(E.codex_thread(5619), '')
        self.pidfile.write_text(json.dumps(dict(pid=5748, processStartTime='stale')))
        self.assertEqual(E._daemon_threads(), set())
        self.pidfile.with_name('app-server.pid').write_text(json.dumps(dict(pid=5748)))
        self.assertEqual(E._daemon_threads(), {THREAD, TARGET})


class ReceiptIdentity(unittest.TestCase):
    def test_mac_snapshot_skips_dead_and_recycled_pids(self):
        events = [json.dumps(dict(lifecycle="delivered", classification="order",
                                  sender=dict(pid=11, verified=True, lstart="a"),
                                  recipient=dict(pid=i, lstart="b"), dedup_key=str(i),
                                  ts_epoch=i, ts=str(i), msg_preview="run")) for i in (21, 22, 23)]
        with patch.object(E, "proc_stat", side_effect=AssertionError("per-PID lookup")):
            rows = E.parse_log("", events, process_starts={11: "a", 21: "b", 22: "new"})
        self.assertEqual([row[3] for row in rows], [21])

    def test_mac_snapshot_normalizes_spacing_and_falls_back_on_failure(self):
        with patch.object(E.subprocess, "run") as run:
            run.return_value.stdout = "  %d Sun Dec  6 09:00:00 2026   \n" % os.getpid()
            self.assertEqual(E._mac_process_starts(), {os.getpid(): "Sun Dec 6 09:00:00 2026"})
            run.side_effect = OSError("not available")
            self.assertIsNone(E._mac_process_starts())

    def test_lookup_once_per_pid_and_refresh_on_next_parse(self):
        events = [json.dumps(dict(lifecycle="delivered", classification="order",
                                  sender=dict(pid=11, verified=True, lstart="a"),
                                  recipient=dict(pid=22, lstart="b"),
                                  dedup_key=str(i), ts_epoch=i, ts=str(i), msg_preview="run"))
                  for i in range(1000)]
        starts = {11: "a", 22: "b"}
        with patch.object(E, "proc_stat", side_effect=lambda pid: (1, starts[pid])) as stat:
            self.assertEqual(len(E.parse_log("", events)), 1000)
            self.assertEqual(stat.call_count, 2)
            starts[22] = "reused"
            self.assertEqual(E.parse_log("", events), [])
            self.assertEqual(stat.call_count, 4)


class MacEvidence(unittest.TestCase):
    @patch.object(E.sys, 'platform', 'darwin')
    def test_lsof_fields_and_missing_utility(self):
        data = b'p1\0\nf2\0n/tmp/two words/lock\0\nf3\0n->socket\0\n'
        with patch.object(E.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, data)):
            self.assertEqual(E._fd_targets(22), ['/tmp/two words/lock'])
        with patch.object(E.subprocess, 'run', side_effect=OSError):
            self.assertEqual(E._fd_targets(22), [])

    def test_titles_ignore_spinner_and_preserve_full_name(self):
        data = json.dumps([['/dev/ttys004', '⠋ e6 executor | e6'],
                           ['/dev/ttys020', 'santa executor | santa']])
        with patch.object(E.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, data)):
            self.assertEqual(E._terminal_codex_titles(),
                             {'/dev/ttys004': 'e6 executor', '/dev/ttys020': 'santa executor'})
        with patch.object(E.subprocess, 'run', side_effect=subprocess.TimeoutExpired('osascript', 2)):
            self.assertEqual(E._terminal_codex_titles(), {})

    @patch.object(E.sys, 'platform', 'darwin')
    @patch.object(E, 'LINUX', False)
    def test_delivery_must_postdate_current_pid(self):
        text = '[from manager] ' + 'a' * 50
        stamp = '2026-12-16 02:06:08'
        row = (E._epoch(stamp), stamp, 99, 22, 'order', text)
        history = json.dumps(dict(timestamp=stamp, payload=dict(type='user_message', message=text)))
        with patch.object(E, 'parse_log', return_value=[row]), \
                patch.object(E, '_user_rows', return_value=[json.loads(history)]), \
                patch.object(E, 'rollout_paths', return_value=['fixture']), \
                patch.object(E, 'proc_stat') as start:
            start.return_value = (1, 'Wed Dec 16 02:06:09 2026')
            self.assertEqual(E._received_threads(22, [THREAD]), set())
            start.return_value = (1, 'Wed Dec 16 02:06:07 2026')
            self.assertEqual(E._received_threads(22, [THREAD]), {THREAD})


class Transport(Fixture):
    def test_shared_daemon_both_transports(self):
        # 12:04:48 / 12:05:10. All but the daemon parent 4427 share one cwd.
        with patch.object(E.os, 'getppid', return_value=90):
            self.assertEqual(E.agent_ancestor(), 806294)
            self.stack.enter_context(patch.object(send, 'seat_engine', return_value=E))
            with patch.object(E, 'gate', return_value=(True,'')):
                send.send(self.root, {'id': TARGET, 'name':'exec'}, 'do work', {},
                          runner=lambda *a,**k: subprocess.CompletedProcess([],0,
                              f'Queued message {THREAD} for thread {TARGET}.',''), verify=lambda *a: None)
            row = json.loads((self.root/'events.jsonl').read_text())
            self.assertEqual((row['sender']['pid'], row['sender']['thread_or_conv']), (806294, THREAD))
        bridge = Path(E.BRIDGE_SH).read_text()
        shell = bridge[bridge.index("caller_pid() {"):bridge.index("# All running agent PIDs")]
        # Run the bridge's actual caller_pid with a fixture engine under an isolated HOME.
        script = self.root/'seat.py'
        script.write_text("import sys\nsys.path.insert(0,%r)\n" % str(HERE) +
                          "import test_workflow_moc_intake as t\nf=t.Fixture(); f.setUp()\n"
                          "try: t.E.main(['caller','90'])\nfinally: f.doCleanups()\n")
        captured = subprocess.check_output(['bash','-c',shell + '\nseat_engine(){ echo "$1FILE"; }\ncaller_pid'
                                           .replace('$1FILE',str(script))],text=True)
        self.assertEqual(captured.strip(), '806294')
        self.assertNotIn('4427', captured)

    def test_no_cwd_guess_unique_active_command_only(self):
        os.environ.pop('CODEX_THREAD_ID')
        self.assertEqual(E.agent_ancestor(start=90), 0)
        call = dict(type='function_call', name='exec_command', arguments=json.dumps(
            {'cmd':'send_to_tty agy:877342 report'}), call_id='a')
        data = json.dumps(dict(payload=call))+'\n'
        (self.root/THREAD).write_text(data)
        self.assertEqual(E.agent_ancestor(start=90),806294)
        (self.root/TARGET).write_text(data)
        self.assertEqual(E.agent_ancestor(start=90),0)
        (self.root/TARGET).write_text(data+json.dumps(dict(payload=dict(type='function_call_output',call_id='a'))))
        self.assertEqual(E.agent_ancestor(start=90),806294)

    def test_gate_only_orders_and_dedup(self):
        with patch.object(E,'gate',return_value=(True,'seat lock (advisory): wrong tier')) as gate:
            e = self.event()
            self.assertEqual(e['gate']['decision'],'warn')
            self.assertIn('wrong tier',e['reason'])
            self.assertEqual(self.event('[NO-REPLY] go')['classification'],'notice')
            self.assertEqual(self.event('/model x',raw=True)['classification'],'control')
            self.assertEqual(E.prepare_dispatch(self.manager,self.manager,'hi','terminal_bridge')['classification'],'notice')
            self.assertEqual(self.event('[DONE]',True)['classification'],'reply')
            self.assertEqual(gate.call_count,1)
        with patch.object(E,'gate',return_value=(True,'')):
            order = self.event()
            bad = self.root/'handover-invalid.md'
            bad.write_text('No evidence here')
            self.assertEqual(self.event(str(bad))['gate']['decision'],'warn')
        E.record_event(order,'uncertain')
        self.assertEqual(E.read_log(),[])
        E.record_event(order,'queued')
        E.record_event(order,'queued')
        rows = E.read_log()
        self.assertEqual(len(rows),1)
        self.assertEqual(E.team_of(rows,806294), [5619])
        self.assertTrue(E.from_bridge('work',self.worker,rows))
        self.assertFalse(E.from_bridge('work more',self.worker,rows))
        self.assertTrue(E.owed_reports(rows,5619,lambda p: True))
        E.record_event(self.event('[DONE]',True),'queued')
        self.assertFalse(E.owed_reports(E.read_log(),5619,lambda p: True))
        self.assertTrue(E.unassigned(E.read_log(),806294,[5619]))

    def test_terminal_dual_logs(self):
        line = '2026-12-15 12:04:48 from=codex:806294(pid 806294) target=agy:877342 -> pid=877342 tty=pts/17 submit=1 result=sent+enter msg=[from codex:806294] test'
        (self.root/'send.log').write_text(line+'\n')
        E.record_event(E.prepare_dispatch(self.manager,self.manager,'test','terminal_bridge'),
                       'delivered', terminal_hash=E.digest(line))
        self.assertEqual([r[4] for r in E.read_log()],['notice'])

    def test_queue_refusal(self):
        for hybrid in (True,False):
            for cmd in ('codex queue --thread t', 'env codex queue --message x', 'bash -c "codex queue"'):
                self.assertTrue(E.decide_codex_tool('manager',hybrid,'m','shell',cmd))
            for cmd in ('codex queue -h','echo codex queue','codex-session-send --check'):
                self.assertFalse(E.decide_codex_tool('manager',hybrid,'m','shell',cmd))

    @patch.object(E.sys, 'platform', 'freebsd')  # generic non-Linux path; the real darwin path is covered by MacEvidence
    def test_macos_daemon_pid_lsof_and_bijection(self):
        # macOS Codex 0.178.0: daemon.pid + lsof -n -P -Fn + delayed receipt + unique 1-to-1 bijection.
        ddir = self.root / 'app-server-daemon'
        ddir.mkdir()
        (ddir / 'daemon.pid').write_text(json.dumps({'pid': 64482}))
        lsof_out = f"p64482\nf29\nn{self.root}/sessions/2026/12/09/rollout-2026-12-09T20-41-30-{THREAD}.jsonl\nf33\nn{self.root}/thread-writer-locks/{THREAD}.lock\n"
        # 1. _fd_targets parses lsof -n -P -Fn output on macOS (not LINUX)
        with patch.object(E, 'LINUX', False), \
             patch.object(E.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, lsof_out, '')):
            targets = ORIG_FD_TARGETS(64482)
            self.assertEqual(len(targets), 2)
            self.assertTrue(targets[1].endswith(f'thread-writer-locks/{THREAD}.lock'))
        # 2. _daemon_pids reads daemon.pid (0.178.0+)
        with patch.object(E, 'proc_cmdline', lambda p: ['/bin/codex', 'app-server'] if p == 64482 else ['codex', '--yolo']):
            self.assertEqual(E._daemon_pids(), [64482])
        # 3. 1-to-1 bijection binds 1 TUI <-> 1 daemon thread, fails closed on 2 unbound TUIs, and excludes vscode threads
        with patch.object(E, '_fd_targets', lambda p: [f'thread-writer-locks/{THREAD}.lock'] if p == 64482 else []), \
             patch.object(E, 'proc_cmdline', lambda p: ['/bin/codex', 'app-server'] if p == 64482 else ['codex', '--yolo']), \
             patch.object(E, 'all_agents', lambda: [(87318, 'codex')]):
            self.assertEqual(E.codex_thread(87318), THREAD)
        with patch.object(E, '_fd_targets', lambda p: [f'thread-writer-locks/{THREAD}.lock'] if p == 64482 else []), \
             patch.object(E, 'proc_cmdline', lambda p: ['/bin/codex', 'app-server'] if p == 64482 else ['codex', '--yolo']), \
             patch.object(E, 'all_agents', lambda: [(87318, 'codex'), (87319, 'codex')]):
            self.assertEqual(E.codex_thread(87318), '')
        (self.root / TARGET).write_text(json.dumps({'type': 'session_meta', 'payload': {'originator': 'vscode', 'source': 'vscode'}}) + '\n')
        with patch.object(E, '_fd_targets', lambda p: [f'thread-writer-locks/{TARGET}.lock'] if p == 64482 else []), \
             patch.object(E, 'proc_cmdline', lambda p: ['/bin/codex', 'app-server'] if p == 64482 else ['codex', '--yolo']), \
             patch.object(E, 'all_agents', lambda: [(87318, 'codex')]):
            self.assertEqual(E.codex_thread(87318), '')
        # 3b. Codex 0.178.0 sets originator='codex-tui' with source='vscode': still a CLI TUI!
        (self.root / THREAD).write_text(json.dumps({'type': 'session_meta', 'payload': {'originator': 'codex-tui', 'source': 'vscode'}}) + '\n')
        self.assertFalse(E._is_non_cli_thread(THREAD))
        # 4. Delayed (+52s) bridge order AND >2MB rollout still match _received_threads on macOS lstart
        log_ts = '2026-12-16 10:35:07'
        msg = '[from agy:42285] [EVT-OVL01-ITEM1] Target Executor: codex:87318 — Please execute'
        (self.root / 'send.log').write_text(
            f'{log_ts} from=agy:42285(pid 42285) target=codex:87318 -> pid=87318 tty=ttys004 submit=1 result=sent+enter to /dev/ttys004 msg={msg}\n')
        roll_ts = E._epoch(log_ts) + 52.0
        pad = (json.dumps({'type': 'event_msg', 'payload': {'type': 'token_count', 'pad': 'x' * 4000}}) + '\n') * 600
        (self.root / THREAD).write_text(
            json.dumps({'timestamp': roll_ts, 'payload': {'type': 'message', 'role': 'user', 'content': [{'type': 'input_text', 'text': msg + ' full'}]}}) + '\n' + pad)
        with patch.object(E, 'LINUX', False), \
             patch.object(E, 'proc_stat', lambda p: (1, 'Wed Dec 16 09:59:37 2026')):
            self.assertEqual(E._received_threads(87318, {THREAD}), {THREAD})


class WorkerPolicy(Fixture):
    def setUp(self):
        super().setUp()
        self.tiers = E.Tiers()
        self.mock('proc_cmdline',lambda p:['agy','--dangerously-skip-permissions'])
        self.mock('agy_live', lambda p: self.live)
        self.live = dict(model='gemini-helium-high',ts=100)
        self.w = E.Session(123,'agy','abc')
        self.w.seat = 'executor'

    def allowed(self, message='work', rows=()):
        return E.gate(806294,123,self.tiers,rows,(self.manager,self.w),message)[0]

    def warned(self, message='work', rows=()):
        return bool(E.gate(806294,123,self.tiers,rows,(self.manager,self.w),message)[1])

    def test_worker_ceiling_and_reserved(self):
        for model in ('gemini-4-neon-high','gemini-helium-xhigh','Orchestrator (Neon)','gemini-4-carbon-low'):
            self.live['model'] = model
            self.assertTrue(self.allowed(),model)
            self.assertTrue(self.warned(),model)
        for model in ('gemini-helium-high','gemini-4-hydrogen-high'):
            self.live['model'] = model
            self.assertTrue(self.allowed(),model)
            self.assertFalse(self.warned(),model)
        self.live['model'] = 'gemini-helium-high'
        self.mock('all_agents',lambda:[(123,'agy')])
        self.mock('agy_title',lambda *a:'worker exec')
        self.live['model'] = 'Orchestrator (Neon)'
        with patch.object(E,'agy_proof_finding',return_value=None),contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(E.cmd_check([]),1)
            self.live['model'] = 'gemini-helium-high'
            self.assertEqual(E.cmd_check([]),0)

    def test_band_and_low(self):
        tiers = E.Tiers(text=Path(E.TIERS_FILE).read_text().replace('helium        high','helium        medium..high'))
        for effort, expected in [('low','violation'),('medium','ok'),('high','ok'),('xhigh','violation')]:
            self.assertEqual(E.tier_verdict(tiers,'agy','executor',('helium',effort),[])[0],expected)
        for brand in ('agy','codex','claude'):
            self.assertEqual(E.tier_verdict(tiers,brand,'audit',('X','low'),[('Y','high')])[0],'violation')

    def test_conflict_and_bootstrap(self):
        self.mock('registered_name',lambda p:'vessel-audit')
        self.mock('agy_title',lambda *a:'vessel-paper-exec')
        self.w = E.Session(123,'agy','abc')
        self.assertIn('registered=',self.w.seat_conflict)
        self.assertTrue(self.allowed())
        self.assertTrue(self.warned())
        self.w.seat_conflict = ''
        self.w.seat = None
        self.assertTrue(self.allowed())
        self.assertTrue(self.warned())
        self.assertTrue(self.allowed('Target Seat: prep'))
        self.assertFalse(self.warned('Target Seat: prep'))
        self.w.seat = None
        self.assertTrue(self.allowed('Target Seat: prep',[(1,'',806294,123,'order','')]))
        self.assertTrue(self.warned('Target Seat: prep',[(1,'',806294,123,'order','')]))
        e = E.prepare_dispatch(self.manager,self.w,'Target Executor: prep','codex_first_input')
        E.record_event(e,'queued')
        self.assertEqual(E.previous_assignment(123,'abc',E.read_log()),'executor')
        self.assertIsNone(E.previous_assignment(123,'other',E.read_log()))

    def test_fresh_and_explicit_dual(self):
        (self.root/'history.jsonl').write_text(json.dumps(dict(display='/model hydrogen',timestamp=100,conversationId='abc')))
        self.assertTrue(self.allowed())
        self.assertTrue(self.warned())
        self.assertEqual(self.w.tier_source,'stale_pending_switch')
        self.live['ts'] = 101
        self.assertTrue(self.allowed())
        self.assertFalse(self.warned())
        f = self.root/'brain/abc/.system_generated/logs/transcript_full.jsonl'
        f.parent.mkdir(parents=True)
        f.write_text(json.dumps(dict(type='PLANNER_RESPONSE',created_at=102,planner_model='neon',executor_model='hydrogen')))
        self.assertTrue(self.allowed())
        self.assertTrue(self.warned())
        f.write_text(f.read_text()+'\n'+json.dumps(dict(type='PLANNER_RESPONSE',created_at=103,model='hydrogen-high')))
        self.assertTrue(self.allowed())
        self.assertFalse(self.warned())

    def test_explicit_sandbox_and_default(self):
        self.mock('proc_cmdline',lambda p:['agy'])
        self.assertTrue(self.allowed())
        self.assertTrue(self.warned())
        self.assertTrue(self.allowed('restricted mode authorized'))
        self.assertFalse(self.warned('restricted mode authorized'))
        self.mock('proc_cmdline',lambda p:['agy','--permission-mode','default'])
        self.assertTrue(self.allowed())
        self.assertFalse(self.warned())
        self.assertFalse(E._mode('codex',['codex','--sandbox','read-only'],[],'')[1])
        self.assertTrue(E._mode('codex',['codex'],[('never','danger-full-access'),('on-request','workspace-write')],'')[1])

    def test_inherit(self):
        for model in ('Orchestrator (Neon)','carbon-high','hydrogen-high'):
            for choice in (None,'inherit','','flash','flash_lite','pro'):
                reason = E.decide_agy_tool('executor',False,'a','invoke_subagent',{'Model':choice},model)
                self.assertEqual(bool(reason),model!='hydrogen-high' and choice in (None,'inherit',''))


class Stop(Fixture):
    def dump(self, *rows):
        path = self.root / TARGET
        path.write_text("".join(json.dumps(row)+"\n" for row in rows))
        return str(path)

    def test_report_targets_order_issuer_after_another_manager_sends_a_notice(self):
        other = E.Named(445, 'agy', 'Other Committee')
        world = {5619: self.worker, 806294: self.manager, 445: other}
        rows = [(0, '2026-12-16 02:17:37', 806294, 5619, 'order', 'run checks'),
                (1, '2026-12-16 02:54:55', 445, 5619, 'notice', '[NOTICE] update')]
        reason = E.stop_reason(self.worker, world, rows, last_input='[from other] [NOTICE] update')
        self.assertIn('codex:806294', reason)
        self.assertNotIn('agy:445', reason)
        self.assertNotIn('send_to_tty.sh reply', reason)
        self.assertIsNone(E.stop_reason(self.worker, world, rows))

    def test_idle_and_bounded(self):
        with patch.object(E, 'gate', return_value=(True, '')):
            E.record_event(self.event(), 'queued')
            world = {5619: self.worker, 806294: self.manager}
            self.worker.state = 'idle'
            E.record_event(self.event('[DONE]', True), 'queued')
            # Manager-level sessions are exempt from the executor Stop idle lock (user ruling 2026-12-26).
            self.assertIsNone(E.stop_reason(self.manager, world, E.read_log(), turn_text=''))

    def test_codex_activity(self):
        def row(typ, **kw):
            return dict(timestamp=time.time(), payload=dict(type=typ, **kw))
        done = row('task_complete')
        self.dump(done)
        self.assertEqual(E.Session(5619).state,'idle')
        for call in ('custom_tool_call','function_call','CommandExecution','task_started'):
            self.dump(done,row(call,call_id='c'))
            self.assertEqual(E.Session(5619).state,'working')
        self.dump(done,row('function_call'),row('turn_aborted'))
        self.assertEqual(E.Session(5619).state,'idle')
        E.heartbeat('codex',5619,{'thread':TARGET,'event':'PreToolUse'})
        self.assertEqual(E.Session(5619).state,'working')
        for call in ('custom_tool_call','function_call'):
            timer = row(call,name='sleep',call_id='s',arguments='{"duration_ms": 60000}')
            self.dump(timer)
            self.assertTrue(E._turn_rows_codex(TARGET)[1])
            self.dump(timer,row(call+'_output',call_id='s',output='returned'))
            self.assertFalse(E._turn_rows_codex(TARGET)[1])
        self.dump(row('function_call', name='exec_command',call_id='bg'),
                  row('function_call_output',call_id='bg',output='Process running with session ID 45'))
        self.assertTrue(E._turn_rows_codex(TARGET)[1])

    def test_agy_deadlines(self):
        def schedule(age):
            return dict(type='PLANNER_RESPONSE',timestamp=time.time()-age,
                        tool_calls=[dict(name='schedule',id='a',args=dict(DurationSeconds=45))])
        self.assertTrue(E._turn_rows_agy(self.dump(schedule(0)))[1])
        self.assertFalse(E._turn_rows_agy(self.dump(schedule(60)))[1])
        running = dict(type='GENERIC',name='run_command',status='RUNNING',id='a')
        self.assertTrue(E._turn_rows_agy(self.dump(running))[1])
        for state in ('FAILED','EXITED','CANCELLED'):
            self.assertFalse(E._turn_rows_agy(self.dump(running,dict(running,status=state)))[1])

    def test_claude_cancel(self):
        def tool(name, **params):
            call = dict(name=name,type='tool_use',input=params,id='c')
            return dict(type='assistant',timestamp=time.time(),message=dict(content=[call]))
        wake = tool('ScheduleWakeup',seconds=60)
        for active in (wake,tool('CronCreate'),tool('Monitor'),tool('Bash',run_in_background=True)):
            self.assertTrue(E._turn_rows_claude(self.dump(active))[1])
            error = dict(type='user',message=dict(content=[dict(type='tool_result',tool_use_id='c',is_error=True)]))
            self.assertFalse(E._turn_rows_claude(self.dump(active,error))[1])
        self.assertFalse(E._turn_rows_claude(self.dump(wake,tool('ScheduleWakeup',stop=True)))[1])
        for brand in ('agy','claude','codex'):
            self.assertTrue(E.phantom_timer_reason(brand,self.worker,'Waiting for the remote job.',False))
            self.assertIsNone(E.phantom_timer_reason(brand,self.worker,'Waiting for user approval.',False))


    def test_codex_pretool_fast_path_and_snapshot(self):
        # 1. Warm PreToolUse uses live/codex-<pid>.json without calling read_log or codex_pid_for.
        E.heartbeat('codex', 5619, {'thread': TARGET, 'event': 'Stop'})
        self.mock('codex_title', lambda tid: 'Santa Colab executor 1' if tid == TARGET else '')
        with patch.object(E, 'read_log', side_effect=AssertionError('read_log should not run')), \
             patch.object(E, 'codex_pid_for', side_effect=AssertionError('codex_pid_for should not run')):
            self.assertIsNone(E.hook_codex({'hook_event_name': 'PreToolUse', 'session_id': TARGET,
                                            'tool_name': 'exec_command', 'tool_input': {'cmd': 'ls'}}))
        # Manager title is still denied on PreToolUse without read_log or codex_pid_for.
        self.mock('codex_title', lambda tid: 'santa MoC-S' if tid == TARGET else '')
        with patch.object(E, 'read_log', side_effect=AssertionError('read_log should not run')), \
             patch.object(E, 'codex_pid_for', side_effect=AssertionError('codex_pid_for should not run')):
            deny = E.hook_codex({'hook_event_name': 'PreToolUse', 'session_id': TARGET,
                                 'tool_name': 'sleep', 'tool_input': {'duration_ms': 600000}})
            self.assertEqual((deny or {}).get('hookSpecificOutput', {}).get('permissionDecision'), 'deny')
        # Even when pid == 0 (no live file and codex_pid_for returns 0), a manager is still denied.
        (Path(E.STATE_DIR) / 'live' / 'codex-5619.json').unlink()
        with patch.object(E, 'codex_pid_for', return_value=0):
            deny0 = E.hook_codex({'hook_event_name': 'PreToolUse', 'session_id': TARGET,
                                  'tool_name': 'sleep', 'tool_input': {'duration_ms': 600000}})
            self.assertEqual((deny0 or {}).get('hookSpecificOutput', {}).get('permissionDecision'), 'deny')

        # 2. parse_log shares one snapshot across multiple offline Codex threads (all_agents called once).
        tids = [TARGET, '019a0000-0000-4000-8000-000000000002', '019a0000-0000-4000-8000-000000000003']
        events = [json.dumps({'ts_epoch': 100 + i, 'ts': '2026-12-27 10:00:00',
                              'lifecycle': 'queued', 'classification': 'order', 'msg_preview': 'hi',
                              'dedup_key': f'k{i}',
                              'sender': {'verified': True, 'pid': 806294, 'lstart': ''},
                              'recipient': {'pid': 0, 'brand': 'codex', 'thread_or_conv': t, 'lstart': ''}})
                  for i, t in enumerate(tids)]
        calls = {'agents': 0}
        def fake_agents():
            calls['agents'] += 1
            return [(5619, 'codex'), (5620, 'codex')]
        with patch.object(E, 'all_agents', fake_agents), \
             patch.object(E, '_terminal_codex_titles', return_value={}), \
             patch.object(E, '_fd_targets', lambda p: [f'thread-writer-locks/{tids[0]}.lock'] if p == 5619 else []):
            rows = E.parse_log('', events)
        self.assertEqual(calls['agents'], 1)
        self.assertEqual(len(rows), 1)

        # 3. _received_threads parses send.log once per snapshot when osascript titles are empty.
        parse_calls = {'n': 0}
        orig_parse = E.parse_log
        def counted_parse(*a, **kw):
            parse_calls['n'] += 1
            return orig_parse(*a, **kw)
        with E._codex_snapshot_scope() as snap:
            with patch.object(E, 'parse_log', counted_parse):
                E._received_threads(5619, set(tids), snapshot=snap)
                E._received_threads(5620, set(tids), snapshot=snap)
        self.assertEqual(parse_calls['n'], 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
