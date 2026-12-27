#!/usr/bin/env python3
"""Unit tests for codex_auto_resume.py."""

import unittest
from unittest.mock import Mock, patch
from pathlib import Path
import tempfile
import json
import time
import datetime

import codex_auto_resume as car

# Tests must never see the real agy sessions or live CLI/screens of the machine they run on.
REAL_FIND_AGY_PROCESSES = car.find_agy_processes
REAL_INSPECT_AGY_SCREEN = car.inspect_agy_screen_for_limits
REAL_FETCH_AGY_USAGE = car.fetch_agy_usage
car.find_agy_processes = lambda: []
car.inspect_agy_screen_for_limits = lambda target: car.parse_agy_screen_output("")
car.fetch_agy_usage = lambda: None

FIXTURES = Path(__file__).resolve().parent / "fixtures"

class TestCodexAutoResume(unittest.TestCase):
    def test_dated_weekly_reset(self):
        stamp = datetime.datetime(2026, 12, 22, 5, 25)
        text = "You’ve hit your usage limit. Try again at Dec 22nd,\n2026 5:25 AM."
        self.assertEqual(car.parse_reset_time_from_text(text), int(stamp.timestamp()))
        self.assertEqual(car.parse_reset_time_from_text("Try again at Feb 31st, 2026 5:25 AM"), 0)

    def test_mac_pid_binding(self):
        engine = Mock()
        engine.all_agents.return_value = [(1, "codex"), (2, "agy"), (3, "codex")]
        engine.proc_tty.side_effect = ["ttys008", "ttys009"]
        engine.codex_thread.side_effect = ["first", "second"]
        rows = car._mac_codex_processes(engine)
        self.assertEqual([(p["pid"], p["bound_thread"]) for p in rows], [(1, "first"), (3, "second")])

    def test_mac_same_directory_and_stale_limit(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(car, "CODEX_HOME", Path(temp)):
            base = Path(temp)
            reset = int(datetime.datetime(2026, 12, 22, 5, 25).timestamp())
            err = {"message": "You’ve hit your usage limit. Try again at Dec 22nd, 2026 5:25 AM."}
            with car.sqlite3.connect(base / "state_5.sqlite") as db:
                db.execute("CREATE TABLE threads(id, rollout_path, title, cwd, updated_at)")
                for i, name in enumerate(["first", "second"]):
                    path = base / name
                    rows = [{"type": "task_complete", "error": err, "completed_at": reset-90000}]
                    if i:
                        rows.extend([{"type": "task_started"}, {"type": "turn_aborted"}])
                    path.write_text("".join(json.dumps({"payload": row}) + "\n" for row in rows))
                    db.execute("INSERT INTO threads VALUES (?,?,?,?,?)", (name, str(path), name, temp, i))
            items = [dict(bound_thread=t, cmd_str="", cwd=temp, pid=i+1, tty="t", name="")
                     for i, t in enumerate(["first", "second", ""])]
            with patch.object(car, "find_codex_processes", return_value=items), patch.object(car.time, "time", return_value=reset-86000):
                records = car.get_session_records()
            self.assertEqual([r["status"] for r in records], ["RATE_LIMITED", "OK", "UNBOUND"])
            self.assertEqual(records[0]["seconds_remaining"], 86000)

    def test_new_week_requires_live_capacity(self):
        weekly = dict(windowDurationMins=10080, resetsAt=50000, usedPercent=1)
        self.assertTrue(car._new_week_available(dict(primary=weekly), 40000))
        self.assertFalse(car._new_week_available(dict(primary=weekly), 50000))
        self.assertFalse(car._new_week_available(dict(primary=weekly, secondary=dict(usedPercent=100)), 40000))
        self.assertFalse(car._new_week_available({}, 40000))

    @patch.object(car, "log_event", lambda *_: None)
    def test_mac_new_window_resumes_once_only_for_matching_thread(self):
        engine = Mock()
        engine.codex_thread.return_value = "A"
        err = dict(error_ts=100, resets_at=90000)
        row = dict(mac_bound=True, target="codex:42", pid=42, thread_id="A", rate_limited=True,
                   active_limit_error=err, resets_at=90000, status="RATE_LIMITED")
        limits = dict(primary=dict(windowDurationMins=10080, resetsAt=250000, usedPercent=1))
        with tempfile.TemporaryDirectory() as d, patch.object(car, "STATE_FILE", Path(d)/"state.json"), patch.object(
                car, "get_session_records", return_value=[row]), patch.object(car, "_seat_engine", return_value=engine), patch.object(
                car, "_live_codex_limits", return_value=limits), patch.object(car.time, "time", return_value=2000), patch.object(
                car, "get_thread_info_for_proc", return_value=dict(active_limit_error=err)), patch.object(
                car, "resume_session", return_value=True) as send:
            engine.codex_thread.return_value = "B"
            car.cmd_check()
            send.assert_not_called()
            engine.codex_thread.return_value = "A"
            car.cmd_check()
            car.cmd_check()
            send.assert_called_once()
            # The retry starts, then the same quota failure recurs. Another
            # poll must wait until the original reset, even on a new PID.
            row["rate_limited"] = False
            car.cmd_check()
            row.update(rate_limited=True, pid=43, target="codex:43")
            car.cmd_check()
            car.cmd_check()
            send.assert_called_once()
            row["status"] = "READY_TO_RESUME"
            with patch.object(car.time, "time", return_value=90020):
                car.cmd_check()
                car.cmd_check()
            self.assertEqual(send.call_count, 2)
            self.assertEqual(send.call_args.args, ("codex:43", 43))

    def test_format_countdown(self):
        self.assertEqual(car.format_countdown(0), "00:00:00")
        self.assertEqual(car.format_countdown(-10), "00:00:00")
        self.assertEqual(car.format_countdown(59), "00:00:59")
        self.assertEqual(car.format_countdown(60), "00:01:00")
        self.assertEqual(car.format_countdown(3665), "01:01:05")
        self.assertEqual(car.format_countdown(5 * 3600), "05:00:00")

    def test_state_load_save(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_state = Path(tmpdir) / "state.json"
            orig_state = car.STATE_FILE
            car.STATE_FILE = tmp_state
            try:
                self.assertEqual(car.load_state(), {})
                test_data = {"test_session:1234": {"resumed_for_reset": 123456789}}
                car.save_state(test_data)
                loaded = car.load_state()
                self.assertEqual(loaded, test_data)
            finally:
                car.STATE_FILE = orig_state

    def test_inspect_screen_detection_strict(self):
        orig_run = car.subprocess.run

        class MockResult:
            def __init__(self, stdout):
                self.stdout = stdout
                self.returncode = 0

        try:
            # 1. Normal screen with quota readout
            car.subprocess.run = lambda *args, **kwargs: MockResult("5h 77% left · weekly 81% left\n")
            limited, reset = car.inspect_screen_for_limits("dummy")
            self.assertFalse(limited)

            # 2. Scrollback mentioning 'usage limit' casually in instructions/git log
            casual_scrollback = (
                "Commit 6531047: feat(codex): auto-resume watcher on quota reset\n"
                "Fixing usage limit issue in executor regulations...\n"
                "Remaining tasks: check for 0% left in other files\n"
            )
            car.subprocess.run = lambda *args, **kwargs: MockResult(casual_scrollback)
            limited, reset = car.inspect_screen_for_limits("dummy")
            self.assertFalse(limited)

            # 3. Explicit active rate limit error banner
            dummy_screen_limit = "You've hit your usage limit. Please try again at 11:30 PM.\n"
            car.subprocess.run = lambda *args, **kwargs: MockResult(dummy_screen_limit)
            limited, reset = car.inspect_screen_for_limits("dummy")
            self.assertTrue(limited)
            self.assertGreater(reset, 0)

            # 4. Status line with 5h 0% left
            dummy_screen_zero = "Codex status: 5h 0% left · resets at 19:04\n"
            car.subprocess.run = lambda *args, **kwargs: MockResult(dummy_screen_zero)
            limited, reset = car.inspect_screen_for_limits("dummy")
            self.assertTrue(limited)
            self.assertGreater(reset, 0)
        finally:
            car.subprocess.run = orig_run

    def test_cmd_check_two_phase_state_machine(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_state = Path(tmpdir) / "state.json"
            orig_state = car.STATE_FILE
            orig_log = car.LOG_FILE
            orig_get_records = car.get_session_records
            orig_resume = car.resume_session
            car.STATE_FILE = tmp_state
            car.LOG_FILE = Path(tmpdir) / "resume.log"

            resumed_targets = []
            car.resume_session = lambda target, pid, reason="": resumed_targets.append((target, pid)) or True

            now = time.time()
            future_reset = int(now + 1800)  # resets in 30 minutes

            # Mock session actively rate limited
            mock_session = {
                "target": "e2-codex",
                "pid": 12345,
                "rate_limited": True,
                "resets_at": future_reset,
                "5h_used": 100.0,
                "weekly_used": 10.0,
                "seconds_remaining": 1800,
                "status": "RATE_LIMITED",
                "cwd": "/home/rog/test",
                "tty": "pts/0",
            }
            car.get_session_records = lambda: [mock_session]

            try:
                # Phase 1: Session is waiting for future reset
                ret = car.cmd_check()
                self.assertEqual(ret, 2)  # code 2 means sessions waiting
                self.assertEqual(len(resumed_targets), 0)
                state = car.load_state()
                self.assertIn("e2-codex:12345", state)
                self.assertEqual(state["e2-codex:12345"]["waiting_for_reset"], future_reset)

                # Phase 2: Time has passed reset + 15 seconds
                mock_session["resets_at"] = int(now - 20)  # reset 20s ago
                state["e2-codex:12345"]["waiting_for_reset"] = mock_session["resets_at"]
                car.save_state(state)

                ret = car.cmd_check()
                self.assertEqual(len(resumed_targets), 1)
                self.assertEqual(resumed_targets[0], ("e2-codex", 12345))
                state = car.load_state()
                self.assertEqual(state["e2-codex:12345"]["resumed_for_reset"], mock_session["resets_at"])

                # Phase 3: Immediate subsequent check while still rate-limited on screen
                # Must NOT send resume again!
                ret = car.cmd_check()
                self.assertEqual(len(resumed_targets), 1)  # Still 1, no duplicate resume

                # Phase 4: Session quota reset propagates (rate_limited becomes False)
                mock_session["rate_limited"] = False
                mock_session["5h_used"] = 0.0
                ret = car.cmd_check()
                self.assertEqual(ret, 0)
                state = car.load_state()
                self.assertNotIn("e2-codex:12345", state)  # Cleaned up
            finally:
                car.STATE_FILE = orig_state
                car.LOG_FILE = orig_log
                car.get_session_records = orig_get_records
                car.resume_session = orig_resume

    def test_rollout_null_primary_bucket_does_not_clobber_codex_quota(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            rollout = Path(tmpdir) / "rollout-test.jsonl"
            db_path = Path(tmpdir) / "state_5.sqlite"
            import sqlite3
            con = sqlite3.connect(db_path)
            con.execute("CREATE TABLE threads (id TEXT, rollout_path TEXT, title TEXT, cwd TEXT, updated_at INT)")
            con.execute(
                "INSERT INTO threads VALUES (?, ?, ?, ?, ?)",
                ("11111111-1111-1111-1111-111111111111", str(rollout), "test", "/tmp/proj", 100),
            )
            con.commit()
            con.close()

            events = [
                {
                    "payload": {
                        "type": "token_count",
                        "rate_limits": {
                            "limit_id": "codex",
                            "primary": {"used_percent": 100.0, "resets_at": 1795863843},
                            "secondary": {"used_percent": 31.0, "resets_at": 1796403177},
                            "rate_limit_reached_type": None,
                        },
                    }
                },
                {
                    "payload": {
                        "type": "token_count",
                        "rate_limits": {
                            "limit_id": "premium",
                            "primary": None,
                            "secondary": None,
                            "rate_limit_reached_type": None,
                        },
                    }
                },
            ]
            rollout.write_text("\n".join(json.dumps(e) for e in events) + "\n")

            orig_codex_home = car.CODEX_HOME
            car.CODEX_HOME = Path(tmpdir)
            try:
                info = car.get_thread_info_for_proc({
                    "cmd_str": "codex resume 11111111-1111-1111-1111-111111111111",
                    "cwd": "/tmp/proj",
                })
                self.assertEqual(info["primary_used_percent"], 100.0)
                self.assertEqual(info["resets_at"], 1795863843)
                self.assertEqual(info["secondary_used_percent"], 31.0)
            finally:
                car.CODEX_HOME = orig_codex_home

    def test_secondary_session_halted_at_sub_99_percent(self):
        """Reproduces e2 executor: last codex token_count was 65%, then sibling exhausted quota,
        causing task_complete usage_limit_exceeded error + null primary token_count."""
        with tempfile.TemporaryDirectory() as tmpdir:
            rollout = Path(tmpdir) / "rollout-e2.jsonl"
            db_path = Path(tmpdir) / "state_5.sqlite"
            import sqlite3
            con = sqlite3.connect(db_path)
            con.execute("CREATE TABLE threads (id TEXT, rollout_path TEXT, title TEXT, cwd TEXT, updated_at INT)")
            con.execute(
                "INSERT INTO threads VALUES (?, ?, ?, ?, ?)",
                ("01a21898-afb8-73b3-b594-e831eecc0a27", str(rollout), "e2", "/tmp/e2", 100),
            )
            con.commit()
            con.close()

            err_dt = datetime.datetime(2026, 11, 28, 16, 24, 56)
            reset_dt = datetime.datetime(2026, 11, 28, 19, 4, 3)
            events = [
                {
                    "timestamp": "2026-11-28T07:10:19.111Z",
                    "type": "event_msg",
                    "payload": {
                        "type": "token_count",
                        "rate_limits": {
                            "limit_id": "codex",
                            "primary": {"used_percent": 65.0, "resets_at": int(reset_dt.timestamp())},
                            "secondary": {"used_percent": 26.0, "resets_at": int(reset_dt.timestamp()) + 500000},
                            "rate_limit_reached_type": None,
                        },
                    },
                },
                {
                    "timestamp": "2026-11-28T08:24:56.375Z",
                    "type": "event_msg",
                    "payload": {
                        "type": "token_count",
                        "rate_limits": {
                            "limit_id": "premium",
                            "primary": None,
                            "secondary": None,
                            "rate_limit_reached_type": None,
                        },
                    },
                },
                {
                    "timestamp": "2026-11-28T08:24:56.386Z",
                    "type": "event_msg",
                    "payload": {
                        "type": "task_complete",
                        "error": {
                            "message": "You’ve hit your usage limit. Upgrade to Pro, visit settings or try again at 7:04 PM.",
                            "codex_error_info": "usage_limit_exceeded",
                        },
                        "completed_at": int(err_dt.timestamp()),
                    },
                },
            ]
            rollout.write_text("\n".join(json.dumps(e) for e in events) + "\n")

            orig_codex_home = car.CODEX_HOME
            car.CODEX_HOME = Path(tmpdir)
            try:
                info = car.get_thread_info_for_proc({
                    "cmd_str": "codex resume 01a21898-afb8-73b3-b594-e831eecc0a27",
                    "cwd": "/tmp/e2",
                })
                self.assertEqual(info["primary_used_percent"], 65.0)
                self.assertIsNotNone(info["active_limit_error"])
                self.assertEqual(info["active_limit_error"]["resets_at"], int(reset_dt.timestamp()))

                # New turn starting clears active_limit_error
                events.append({"timestamp": "2026-11-28T11:05:00Z", "type": "event_msg", "payload": {"type": "task_started"}})
                rollout.write_text("\n".join(json.dumps(e) for e in events) + "\n")
                info_resumed = car.get_thread_info_for_proc({
                    "cmd_str": "codex resume 01a21898-afb8-73b3-b594-e831eecc0a27",
                    "cwd": "/tmp/e2",
                })
                self.assertIsNone(info_resumed["active_limit_error"])
            finally:
                car.CODEX_HOME = orig_codex_home

    def test_screen_time_wrap_and_post_resume_guard(self):
        orig_run = car.subprocess.run

        class MockResult:
            def __init__(self, stdout):
                self.stdout = stdout
                self.returncode = 0

        try:
            # 1. Screen shows "try again at 7:04 PM" when wall clock is 8:37 PM -> today 19:04 (already passed)
            halted_screen = (
                "› [from e2-committee] Phase 1...\n"
                "■ You’ve hit your usage limit. Upgrade to Pro or try again at 7:04 PM.\n"
                "  ↳ Recap: pending.\n"
                "› Ask Codex to do anything\n"
                "  e2 executor · ~/Papers/e2 · never · 5h 91% left · weekly 67% left\n"
            )
            car.subprocess.run = lambda *args, **kwargs: MockResult(halted_screen)
            now_2037 = datetime.datetime(2026, 11, 28, 20, 37, 0)
            limited, reset = car.inspect_screen_for_limits("dummy", now_dt=now_2037)
            self.assertTrue(limited)
            self.assertEqual(reset, int(datetime.datetime(2026, 11, 28, 19, 4, 0).timestamp()))

            # 2. Screen at 11:30 PM showing "try again at 2:15 AM" -> tomorrow 02:15 AM
            late_screen = "■ You’ve hit your usage limit. Try again at 2:15 AM.\n› Ask Codex to do anything\n"
            car.subprocess.run = lambda *args, **kwargs: MockResult(late_screen)
            now_2330 = datetime.datetime(2026, 11, 28, 23, 30, 0)
            limited, reset = car.inspect_screen_for_limits("dummy", now_dt=now_2330)
            self.assertTrue(limited)
            self.assertEqual(reset, int(datetime.datetime(2026, 11, 29, 2, 15, 0).timestamp()))

            # 3. Scrollback with old limit banner followed by resumed agent output -> NOT rate limited
            resumed_screen = (
                "■ You’ve hit your usage limit. Upgrade to Pro or try again at 7:04 PM.\n"
                "› [from codex-auto-resume] Resume\n"
                "• Ran git status\n"
                "Worked for 12s • 19:05\n"
                "› Ask Codex to do anything\n"
            )
            car.subprocess.run = lambda *args, **kwargs: MockResult(resumed_screen)
            limited, reset = car.inspect_screen_for_limits("dummy", now_dt=now_2037)
            self.assertFalse(limited)
        finally:
            car.subprocess.run = orig_run

    def test_cmd_check_recovers_missed_post_reset_limit_and_dedups_by_thread(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_state = Path(tmpdir) / "state.json"
            orig_state = car.STATE_FILE
            orig_log = car.LOG_FILE
            orig_get_records = car.get_session_records
            orig_resume = car.resume_session
            car.STATE_FILE = tmp_state
            car.LOG_FILE = Path(tmpdir) / "resume.log"

            resumed_targets = []
            car.resume_session = lambda target, pid, reason="": resumed_targets.append((target, pid)) or True

            now = time.time()
            past_reset = int(now - 5400)  # 1.5h ago
            mock_session = {
                "target": "codex:3012",
                "pid": 3012,
                "thread_id": "01a21898-afb8-73b3-b594-e831eecc0a27",
                "rate_limited": True,
                "active_limit_error": {"error_ts": past_reset - 3600, "resets_at": past_reset, "message": "try again at 7:04 PM"},
                "screen_limited": True,
                "resets_at": past_reset,
                "5h_used": 65.0,
                "weekly_used": 26.0,
                "seconds_remaining": 0,
                "status": "READY_TO_RESUME",
                "cwd": "/home/rog/Papers/e2-sld-handedness",
                "tty": "pts/10",
            }
            car.get_session_records = lambda: [mock_session]

            try:
                ret = car.cmd_check()
                self.assertEqual(ret, 0)
                self.assertEqual(resumed_targets, [("codex:3012", 3012)])

                # Even if Codex restarts with a new PID before writing rollout, thread key prevents double resume
                mock_session["pid"] = 9999
                mock_session["target"] = "codex:9999"
                car.cmd_check()
                self.assertEqual(len(resumed_targets), 1)
            finally:
                car.STATE_FILE = orig_state
                car.LOG_FILE = orig_log
                car.get_session_records = orig_get_records
                car.resume_session = orig_resume


class TestAgyAutoResume(unittest.TestCase):
    """agy: the halt is read from the session's own log (fixtures are real lines of cli-20261203_223113.log)."""

    OPEN = FIXTURES / "agy-quota-halt-open.log"
    FULL = FIXTURES / "agy-quota-halt.log"
    LOGNAME = "cli-20261203_223113.log"

    def _copy(self, tmp, src, extra="", drop_resets=False):
        dst = Path(tmp) / self.LOGNAME
        text = src.read_text()
        if drop_resets:
            text = text.replace(" Resets in 19m17s.", "")
        dst.write_text(text + extra)
        return dst

    def test_parse_go_duration(self):
        p = car.parse_go_duration
        self.assertEqual(p("19m17s"), 1157)
        self.assertEqual(p("1h2m3s"), 3723)
        self.assertEqual(p("45s"), 45)
        self.assertEqual(p("1.5s"), 1)
        self.assertEqual(p("500ms"), 0)
        self.assertEqual(p("2500ms"), 2)
        self.assertEqual(p("19m17s."), 1157)
        self.assertEqual(p(""), 0)
        self.assertEqual(p("soon"), 0)
        self.assertEqual(p("5x"), 0)

    def _parse(self, src):
        with tempfile.TemporaryDirectory() as tmp:
            return car.parse_agy_log(self._copy(tmp, src))

    def test_parse_open_halt(self):
        halt = self._parse(self.OPEN)
        self.assertIsNotNone(halt)
        err = int(datetime.datetime(2026, 12, 3, 23, 15, 49).timestamp())
        self.assertEqual(halt["error_ts"], err)
        self.assertEqual(halt["resets_at"], err + 1157)
        self.assertEqual(halt["conversation"], "7853b1bf-874a-4759-a623-1cbac7e2e6e4")
        self.assertIn("Third-party quota reached", halt["message"])

    def test_two_lines_of_one_event_count_once(self):
        self.assertEqual(self.OPEN.read_text().count("RESOURCE_EXHAUSTED"), 2)
        with tempfile.TemporaryDirectory() as tmp:
            log = self._copy(tmp, self.OPEN)
            self.assertEqual(car.parse_agy_log(log)["error_ts"], int(datetime.datetime(2026, 12, 3, 23, 15, 49).timestamp()))

    def test_later_user_input_ends_the_halt(self):
        # the full fixture goes on to the user's 23:42:48 message
        self.assertIsNone(self._parse(self.FULL))

    def test_later_model_call_ends_the_halt(self):
        extra = "I1203 23:43:02.385258   71027 http_helpers.go:811] URL: https://x/v1internal:streamGenerateContent?alt=sse\n"
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(car.parse_agy_log(self._copy(tmp, self.OPEN, extra)))

    def test_model_switch_lines_are_not_activity(self):
        self.assertIn("Propagating selected model override", self.OPEN.read_text())
        self.assertIsNotNone(self._parse(self.OPEN))

    def test_no_reset_time_gives_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            halt = car.parse_agy_log(self._copy(tmp, self.OPEN, drop_resets=True))
            self.assertIsNotNone(halt)
            self.assertEqual(halt["resets_at"], 0)

    def test_log_without_a_halt_and_missing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            quiet = Path(tmp) / self.LOGNAME
            quiet.write_text("I1203 22:31:13.000000   1 x.go:1] hello\n")
            self.assertIsNone(car.parse_agy_log(quiet))
            self.assertIsNone(car.parse_agy_log(Path(tmp) / "cli-20261203_000000.log"))

    def test_year_rollover(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "cli-20261231_235900.log"
            log.write_text('E0101 00:05:00.000000   1 errorreport.go:282] x: RESOURCE_EXHAUSTED (code 429): quota. Resets in 10m0s.\n')
            halt = car.parse_agy_log(log)
            self.assertEqual(halt["error_ts"], int(datetime.datetime(2027, 1, 1, 0, 5, 0).timestamp()))

    def test_agy_log_for_start_allows_up_to_three_seconds(self):
        orig = car.AGY_HOME
        with tempfile.TemporaryDirectory() as tmp:
            car.AGY_HOME = Path(tmp)
            try:
                (Path(tmp) / "log").mkdir()
                start = datetime.datetime(2026, 12, 3, 22, 31, 12)
                self.assertIsNone(car.agy_log_for_start(start))
                f = Path(tmp) / "log" / "cli-20261203_223113.log"
                f.write_text("")
                self.assertEqual(car.agy_log_for_start(start), f)
                self.assertIsNone(car.agy_log_for_start(datetime.datetime(2026, 12, 3, 22, 31, 8)))
            finally:
                car.AGY_HOME = orig

    def test_find_agy_processes_parses_ps(self):
        orig_run, orig_reg = car.subprocess.run, car.get_registered_bridge_sessions

        class R:
            returncode = 0
            stdout = (
                " 4673 ttys003  Wed Nov 25 19:54:51 2026     agy --dangerously-skip-permissions --model gemini-4-hydrogen-high\n"
                "21185 ttys012  Thu Dec  3 22:31:13 2026     agy --dangerously-skip-permissions\n"
                "99 ??       Thu Dec  3 22:00:00 2026     /x/agy --bg-updater\n"
                "50 ttys001  Thu Dec  3 22:00:00 2026     vim agy.txt\n"
                "51 ttys001  Thu Dec  3 22:00:00 2026     /usr/local/bin/agy\n"
            )

        car.subprocess.run = lambda *a, **k: R()
        car.get_registered_bridge_sessions = lambda: {21185: {"name": "AI management", "kind": "agy"}}
        try:
            procs = REAL_FIND_AGY_PROCESSES()
        finally:
            car.subprocess.run, car.get_registered_bridge_sessions = orig_run, orig_reg
        self.assertEqual([p["pid"] for p in procs], [4673, 21185, 51])
        self.assertEqual(procs[0]["target"], "agy:4673")
        self.assertEqual(procs[1]["target"], "AI management")
        self.assertEqual(procs[1]["start"], datetime.datetime(2026, 12, 3, 22, 31, 13))
        self.assertEqual(procs[2]["tty"], "ttys001")

    def _check_setup(self, tmp):
        agy_home = Path(tmp) / "agy"
        (agy_home / "log").mkdir(parents=True)
        shutil_copy = (agy_home / "log" / self.LOGNAME)
        shutil_copy.write_text(self.OPEN.read_text())
        saved = {k: getattr(car, k) for k in (
            "STATE_FILE", "LOG_FILE", "AGY_HOME", "find_agy_processes", "get_session_records", "resume_agy_session", "pid_alive")}
        car.STATE_FILE = Path(tmp) / "state.json"
        car.LOG_FILE = Path(tmp) / "log.txt"
        car.AGY_HOME = agy_home
        car.get_session_records = lambda: []
        car.pid_alive = lambda pid: True
        car.find_agy_processes = lambda: [{
            "pid": 21185, "tty": "ttys012", "start": datetime.datetime(2026, 12, 3, 22, 31, 13),
            "name": "AI management", "target": "AI management", "cmd_str": "agy",
        }]
        return saved

    def _restore(self, saved):
        for k, v in saved.items():
            setattr(car, k, v)

    def test_check_resumes_once_after_the_reset(self):
        err = int(datetime.datetime(2026, 12, 3, 23, 15, 49).timestamp())
        reset = err + 1157
        sent = []
        with tempfile.TemporaryDirectory() as tmp:
            saved = self._check_setup(tmp)
            car.resume_agy_session = lambda target, pid, resets_at: sent.append((target, pid, resets_at)) or True
            real_time = car.time.time
            try:
                car.time.time = lambda: reset - 600          # before the reset: waits, returns 2, sends nothing
                self.assertEqual(car.cmd_check(), 2)
                self.assertEqual(sent, [])
                car.time.time = lambda: reset + 5            # inside the settle buffer: still waiting
                self.assertEqual(car.cmd_check(), 2)
                self.assertEqual(sent, [])
                car.time.time = lambda: reset + 60           # after: resumes once
                self.assertEqual(car.cmd_check(), 0)
                self.assertEqual(sent, [("AI management", 21185, reset)])
                car.cmd_check()                              # the log still shows the halt: no second message
                self.assertEqual(len(sent), 1)
            finally:
                car.time.time = real_time
                self._restore(saved)

    def test_check_ignores_an_old_halt_and_a_halt_without_reset_time(self):
        err = int(datetime.datetime(2026, 12, 3, 23, 15, 49).timestamp())
        sent = []
        with tempfile.TemporaryDirectory() as tmp:
            saved = self._check_setup(tmp)
            car.resume_agy_session = lambda *a: sent.append(a) or True
            real_time = car.time.time
            try:
                car.time.time = lambda: err + 13 * 3600      # older than 12 h
                car.cmd_check()
                self.assertEqual(sent, [])
                (car.AGY_HOME / "log" / self.LOGNAME).write_text(self.OPEN.read_text().replace(" Resets in 19m17s.", ""))
                car.time.time = lambda: err + 3600           # no reset time: never resumed automatically
                car.cmd_check()
                self.assertEqual(sent, [])
            finally:
                car.time.time = real_time
                self._restore(saved)

    def test_check_does_not_resume_a_session_that_answered_again(self):
        err = int(datetime.datetime(2026, 12, 3, 23, 15, 49).timestamp())
        sent = []
        with tempfile.TemporaryDirectory() as tmp:
            saved = self._check_setup(tmp)
            car.resume_agy_session = lambda *a: sent.append(a) or True
            (car.AGY_HOME / "log" / self.LOGNAME).write_text(self.FULL.read_text())
            real_time = car.time.time
            try:
                car.time.time = lambda: err + 2000
                self.assertEqual(car.cmd_check(), 0)
                self.assertEqual(sent, [])
            finally:
                car.time.time = real_time
                self._restore(saved)

    def test_resume_message_goes_through_send_to_tty(self):
        orig_run, orig_find = car.subprocess.run, car.find_send_to_tty
        calls = []

        class R:
            returncode = 0
            stdout = "sent+enter to /dev/ttys012"

        car.subprocess.run = lambda cmd, **k: calls.append(cmd) or R()
        car.find_send_to_tty = lambda: "/x/send_to_tty"
        with tempfile.TemporaryDirectory() as tmp:
            orig_log = car.LOG_FILE
            car.LOG_FILE = Path(tmp) / "l.txt"
            try:
                reset = int(datetime.datetime(2026, 12, 3, 23, 35, 6).timestamp())
                self.assertTrue(car.resume_agy_session("AI management", 21185, reset))
            finally:
                car.LOG_FILE = orig_log
                car.subprocess.run, car.find_send_to_tty = orig_run, orig_find
        self.assertEqual(calls[0][:2], ["/x/send_to_tty", "AI management"])
        self.assertIn("quota reset at 23:35", calls[0][2])
        self.assertIn("RESOURCE_EXHAUSTED", calls[0][2])

    def test_parse_agy_screen_output(self):
        halted = (
            "> [from vessel-exec-4] report ready\n\n"
            "⚠ Your AI credits balance is too low to continue.\n"
            "Error ID: 5deaadfc-97c6-4b11-990c-b3a74d6fbce6-11657-2008\n\n"
            "────────────────────────────────────────────────────────────\n"
            ">\n"
            "────────────────────────────────────────────────────────────\n"
            "? for shortcuts          auto · Gemini 4 Carbon (High) · high    ● STOPPED     Zindi vessel Committee\n"
        )
        r = car.parse_agy_screen_output(halted)
        self.assertTrue(r["halted"])
        self.assertFalse(r["working"])
        self.assertEqual(r["error_id"], "5deaadfc-97c6-4b11-990c-b3a74d6fbce6-11657-2008")
        self.assertEqual(r["trajectory_id"], "5deaadfc-97c6-4b11-990c-b3a74d6fbce6")
        self.assertEqual(r["error_step"], 11657)
        self.assertEqual(r["model"], "Gemini 4 Carbon (High)")

        # Quoted / discussed error in user prompt or assistant reply must NOT trigger
        discussed = (
            "> ⚠ Your AI credits balance is too low to continue.\n"
            "  Error ID: 5deaadfc-97c6-4b11-990c-b3a74d6fbce6-11657-2008\n"
            "  why cannot resume?\n\n"
            "  Because codex_auto_resume.py only looked for Resets in.\n"
            "────────────────────────────────────────────────────────────\n"
            ">\n"
            "────────────────────────────────────────────────────────────\n"
            "? for shortcuts          auto · Orchestrator (Neon) · medium    ● STOPPED     AI management\n"
        )
        self.assertFalse(car.parse_agy_screen_output(discussed)["halted"])

        # Indented continuation lines right before prompt must NOT trigger
        indented_paste = (
            "> look at this:\n"
            "  ⚠ Your AI credits balance is too low to continue.\n"
            "  Error ID: 5deaadfc-97c6-4b11-990c-b3a74d6fbce6-11657-2008\n"
            "────────────────────────────────────────────────────────────\n"
            ">\n"
            "────────────────────────────────────────────────────────────\n"
            "? for shortcuts          auto · Gemini 4 Hydrogen (High) · high    ● STOPPED     test\n"
        )
        self.assertFalse(car.parse_agy_screen_output(indented_paste)["halted"])

        # WORKING session must NOT trigger
        working = halted.replace("STOPPED", "WORKING")
        rw = car.parse_agy_screen_output(working)
        self.assertTrue(rw["working"])
        self.assertFalse(rw["halted"])

        # /usage overlay modal must NOT trigger
        overlay = (
            "GEMINI MODELS\n  Weekly Limit Remaining 0.00%\n"
            "  ↑/↓ Scroll · esc Close\n"
            "? for shortcuts          auto · Gemini 4 Hydrogen (High) · high    ● STOPPED     e1 executor\n"
        )
        self.assertFalse(car.parse_agy_screen_output(overlay)["halted"])

    def _sample_usage(self, gem_wk=0.24, gem_wk_reset="2026-12-18T08:52:31Z", gem_5h=0.0, gem_5h_reset="2026-12-12T00:00:00Z", tp_wk=0.0, tp_wk_reset="2026-12-18T07:07:54Z"):
        return {
            "groups": [
                {
                    "name": "Gemini Models",
                    "description": "Models within this group: Gemini 4 Neon, Gemini 4 Carbon, Gemini 4 Hydrogen, Orchestrator (Neon)",
                    "buckets": [
                        {"id": "gemini-weekly", "window": "weekly", "remaining_fraction": gem_wk, "reset_time": gem_wk_reset},
                        {"id": "gemini-5h", "window": "5h", "remaining_fraction": gem_5h, "reset_time": gem_5h_reset},
                    ],
                },
                {
                    "name": "Claude and GPT models",
                    "description": "Models within this group: Claude Opus 5.5, Claude Sonnet 5.5",
                    "buckets": [
                        {"id": "3p-weekly", "window": "weekly", "remaining_fraction": tp_wk, "reset_time": tp_wk_reset},
                        {"id": "3p-5h", "window": "5h", "disabled": True, "remaining_fraction": 1},
                    ],
                },
            ]
        }

    def test_resolve_agy_usage_reset_cases(self):
        err_ts = car._parse_iso_ts("2026-12-11T22:51:35Z")  # 2026-12-12 06:51:35 CST
        reset_5h = car._parse_iso_ts("2026-12-11T23:52:31Z")  # 2026-12-12 07:52:31 CST
        next_5h = car._parse_iso_ts("2026-12-12T04:52:31Z")  # 2026-12-12 12:52:31 CST
        weekly_3p = car._parse_iso_ts("2026-12-18T07:07:54Z")

        # 1. Gemini 5h exhausted -> RATE_LIMITED until reset_5h
        u_exhausted = self._sample_usage(gem_5h=0.0, gem_5h_reset="2026-12-11T23:52:31Z")
        st, r_at, rem = car.resolve_agy_usage_reset(u_exhausted, "Gemini 4 Carbon (High)", err_ts, err_ts + 30)
        self.assertEqual((st, r_at), ("RATE_LIMITED", reset_5h))
        self.assertGreater(rem, 3000)

        # 2. Server lag: past reset_5h + 15s, but remaining_fraction still 0.0 -> still RATE_LIMITED
        st, r_at, rem = car.resolve_agy_usage_reset(u_exhausted, "Gemini 4 Carbon (High)", err_ts, reset_5h + 30, prev_waiting=reset_5h)
        self.assertEqual((st, r_at, rem), ("RATE_LIMITED", reset_5h, 0))

        # 3. Reset propagated (remaining_fraction > 0) after settle -> READY_TO_RESUME
        u_refilled = self._sample_usage(gem_5h=1.0, gem_5h_reset="2026-12-12T04:52:31Z")
        st, r_at, rem = car.resolve_agy_usage_reset(u_refilled, "Gemini 4 Carbon (High)", err_ts, reset_5h + 30, prev_waiting=reset_5h)
        self.assertEqual((st, r_at, rem), ("READY_TO_RESUME", reset_5h, 0))

        # 4. Missed pre-reset window (daemon starts at 08:08 CST after 07:52 reset, sibling spent 5%) -> READY_TO_RESUME
        u_post = self._sample_usage(gem_5h=0.95, gem_5h_reset="2026-12-12T04:52:31Z")
        st, r_at, rem = car.resolve_agy_usage_reset(u_post, "Gemini 4 Carbon (High)", err_ts, reset_5h + 900, prev_waiting=0)
        self.assertEqual((st, r_at, rem), ("READY_TO_RESUME", next_5h - 5 * 3600, 0))

        # 5. Near-empty 5h bucket (0.3% remaining, same window) -> wait for reset_5h
        u_tiny = self._sample_usage(gem_5h=0.003, gem_5h_reset="2026-12-11T23:52:31Z")
        st, r_at, rem = car.resolve_agy_usage_reset(u_tiny, "Gemini 4 Carbon (High)", err_ts, err_ts + 120)
        self.assertEqual((st, r_at), ("RATE_LIMITED", reset_5h))

        # 6. Claude weekly exhausted (3p-5h disabled) -> wait for weekly_3p
        st, r_at, rem = car.resolve_agy_usage_reset(u_post, "Claude Opus 5.5", err_ts, err_ts + 60)
        self.assertEqual((st, r_at), ("RATE_LIMITED", weekly_3p))

        # 7. Usage unavailable -> LIMITED_NO_RESET
        self.assertEqual(car.resolve_agy_usage_reset(None, "Gemini 4 Carbon (High)", err_ts, err_ts + 60), ("LIMITED_NO_RESET", 0, 0))

    def test_credits_low_two_phase_auto_resume_via_usage_json(self):
        err_dt = datetime.datetime(2026, 12, 12, 6, 51, 35)
        err_ts = int(err_dt.timestamp())
        reset_ts = err_ts + 3600
        reset_iso = datetime.datetime.fromtimestamp(reset_ts, tz=datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        next_iso = datetime.datetime.fromtimestamp(reset_ts + 5 * 3600, tz=datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        log_text = (
            "I1212 06:45:38.911078 4284027 latency_breakdown.go:168] SEND_USER_CASCADE_MESSAGE_LATENCY latency breakdown: "
            "map[cascade_id:7fe50ecd-3547-40ad-8013-27018f811182 trajectory_id:5deaadfc-97c6-4b11-990c-b3a74d6fbce6]\n"
            "E1212 06:51:35.580070 4289344 errorreport.go:282] agent executor error: generating and executing: "
            "transport error (ResourceExhausted, HTTP 429): Resource has been exhausted (e.g. check quota).: "
            "RESOURCE_EXHAUSTED (code 429): Resource has been exhausted (e.g. check quota).\n"
        )
        screen_text = (
            "⚠ Your AI credits balance is too low to continue.\n"
            "Error ID: 5deaadfc-97c6-4b11-990c-b3a74d6fbce6-11657-2008\n"
            "────────────────────────────────────────────────────────────\n"
            ">\n"
            "────────────────────────────────────────────────────────────\n"
            "? for shortcuts          auto · Gemini 4 Carbon (High) · high    ● STOPPED     Zindi vessel Committee\n"
        )

        sent = []
        with tempfile.TemporaryDirectory() as tmp:
            agy_home = Path(tmp) / "agy"
            (agy_home / "log").mkdir(parents=True)
            log_path = agy_home / "log" / "cli-20261212_060000.log"
            log_path.write_text(log_text)
            saved = {k: getattr(car, k) for k in (
                "STATE_FILE", "LOG_FILE", "AGY_HOME", "SEAT_LOCK_AGY_DIR",
                "find_agy_processes", "get_session_records", "resume_agy_session",
                "pid_alive", "inspect_agy_screen_for_limits", "fetch_agy_usage",
            )}
            car.STATE_FILE = Path(tmp) / "state.json"
            car.LOG_FILE = Path(tmp) / "log.txt"
            car.AGY_HOME = agy_home
            car.SEAT_LOCK_AGY_DIR = Path(tmp) / "seat"
            car.get_session_records = lambda: []
            car.pid_alive = lambda pid: True
            car.find_agy_processes = lambda: [{
                "pid": 3752, "tty": "pts/13", "start": datetime.datetime(2026, 12, 12, 6, 0, 0),
                "name": "vessel-committee", "target": "vessel-committee", "cmd_str": "agy",
            }]
            car.inspect_agy_screen_for_limits = lambda target: car.parse_agy_screen_output(screen_text)
            car.resume_agy_session = lambda target, pid, r_at: sent.append((target, pid, r_at)) or True
            real_time = car.time.time
            try:
                # Phase 1: exhausted before reset -> wait (exit 2)
                car.fetch_agy_usage = lambda: self._sample_usage(gem_5h=0.0, gem_5h_reset=reset_iso)
                car.time.time = lambda: err_ts + 30
                self.assertEqual(car.cmd_check(), 2)
                self.assertEqual(sent, [])

                # Phase 2: past reset + 30s, but server still says 0.0 -> keep waiting
                car.time.time = lambda: reset_ts + 30
                self.assertEqual(car.cmd_check(), 2)
                self.assertEqual(sent, [])

                # Phase 3: quota refilled -> resumes once
                car.fetch_agy_usage = lambda: self._sample_usage(gem_5h=1.0, gem_5h_reset=next_iso)
                car.time.time = lambda: reset_ts + 45
                self.assertEqual(car.cmd_check(), 0)
                self.assertEqual(sent, [("vessel-committee", 3752, reset_ts)])

                # Phase 4: screen still shows banner on next poll -> NO duplicate resume
                car.time.time = lambda: reset_ts + 75
                self.assertEqual(car.cmd_check(), 0)
                self.assertEqual(len(sent), 1)
            finally:
                car.time.time = real_time
                self._restore(saved)

    def test_shared_log_isolates_halted_sibling_and_skips_stale_halt(self):
        err_dt = datetime.datetime(2026, 12, 12, 6, 51, 35)
        err_ts = int(err_dt.timestamp())
        reset_ts = err_ts + 3600
        next_iso = datetime.datetime.fromtimestamp(reset_ts + 5 * 3600, tz=datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        step_iso = datetime.datetime.fromtimestamp(err_ts - 4, tz=datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        # Shared log: vessel-committee hit 429 at 06:51:35, THEN healthy sibling logged streamGenerateContent at 06:55:00
        shared_log_text = (
            "I1212 06:45:38.911078 1 latency_breakdown.go:168] SEND_USER_CASCADE_MESSAGE_LATENCY latency breakdown: "
            "map[cascade_id:7fe50ecd-3547-40ad-8013-27018f811182 trajectory_id:5deaadfc-97c6-4b11-990c-b3a74d6fbce6]\n"
            "E1212 06:51:35.580070 2 errorreport.go:282] agent executor error: RESOURCE_EXHAUSTED (code 429): Resource has been exhausted (e.g. check quota).\n"
            "I1212 06:55:00.000000 3 http_helpers.go:817] URL: https://x/v1internal:streamGenerateContent?alt=sse\n"
        )
        halted_screen = (
            "⚠ Your AI credits balance is too low to continue.\n"
            "Error ID: 5deaadfc-97c6-4b11-990c-b3a74d6fbce6-11657-2008\n"
            "────────────────────────────────────────────────────────────\n>\n"
            "────────────────────────────────────────────────────────────\n"
            "? for shortcuts          auto · Gemini 4 Carbon (High) · high    ● STOPPED     Zindi vessel Committee\n"
        )
        healthy_screen = (
            "  Standing by idle.\n"
            "────────────────────────────────────────────────────────────\n>\n"
            "────────────────────────────────────────────────────────────\n"
            "? for shortcuts          auto · Gemini 4 Hydrogen (High) · high    ● STOPPED     vessel-map-exec\n"
        )

        sent = []
        with tempfile.TemporaryDirectory() as tmp:
            agy_home = Path(tmp) / "agy"
            (agy_home / "log").mkdir(parents=True)
            (agy_home / "log" / "cli-20261206_152440.log").write_text(shared_log_text)
            tdir = agy_home / "brain" / "7fe50ecd-3547-40ad-8013-27018f811182" / ".system_generated" / "logs"
            tdir.mkdir(parents=True)
            (tdir / "transcript.jsonl").write_text(json.dumps({"step_index": 11656, "created_at": step_iso}) + "\n")

            saved = {k: getattr(car, k) for k in (
                "STATE_FILE", "LOG_FILE", "AGY_HOME", "SEAT_LOCK_AGY_DIR",
                "find_agy_processes", "get_session_records", "resume_agy_session",
                "pid_alive", "inspect_agy_screen_for_limits", "fetch_agy_usage",
            )}
            car.STATE_FILE = Path(tmp) / "state.json"
            car.LOG_FILE = Path(tmp) / "log.txt"
            car.AGY_HOME = agy_home
            car.SEAT_LOCK_AGY_DIR = Path(tmp) / "seat"
            car.get_session_records = lambda: []
            car.pid_alive = lambda pid: True
            start_dt = datetime.datetime(2026, 12, 6, 15, 24, 40)
            car.find_agy_processes = lambda: [
                {"pid": 3674, "tty": "pts/11", "start": start_dt, "name": "vessel-map-exec", "target": "vessel-map-exec", "cmd_str": "agy"},
                {"pid": 3752, "tty": "pts/13", "start": start_dt, "name": "vessel-committee", "target": "vessel-committee", "cmd_str": "agy"},
            ]
            car.inspect_agy_screen_for_limits = lambda target: car.parse_agy_screen_output(
                halted_screen if target == "vessel-committee" else healthy_screen
            )
            car.fetch_agy_usage = lambda: self._sample_usage(gem_5h=0.95, gem_5h_reset=next_iso)
            car.resume_agy_session = lambda target, pid, r_at: sent.append((target, pid, r_at)) or True
            real_time = car.time.time
            try:
                # 1. After 5h reset (08:08 CST): ONLY vessel-committee is resumed; vessel-map-exec stays OK
                car.time.time = lambda: reset_ts + 900
                self.assertEqual(car.cmd_check(), 0)
                self.assertEqual([(t, p) for t, p, _ in sent], [("vessel-committee", 3752)])

                # 2. If halt is > 12h old (e.g. 72h later, untracked): ignored cleanly
                car.STATE_FILE.unlink(missing_ok=True)
                sent.clear()
                car.time.time = lambda: err_ts + 72 * 3600
                self.assertEqual(car.cmd_check(), 0)
                self.assertEqual(sent, [])
            finally:
                car.time.time = real_time
                self._restore(saved)

    def test_agy_log_for_proc_reads_proc_fd(self):
        if not Path(f"/proc/{car.os.getpid()}/fd").is_dir():
            self.skipTest("/proc/<pid>/fd not available on this OS")
        orig = car.AGY_HOME
        with tempfile.TemporaryDirectory() as tmp:
            car.AGY_HOME = Path(tmp)
            log_dir = Path(tmp) / "log"
            log_dir.mkdir()
            decoy = log_dir / "cli-20261206_152438.log"
            real = log_dir / "cli-20261206_152440.log"
            decoy.write_text("")
            real.write_text("")
            try:
                with open(real, "r"):
                    got = car.agy_log_for_proc(car.os.getpid(), datetime.datetime(2026, 12, 6, 15, 24, 38))
                    self.assertEqual(got.resolve(), real.resolve())
            finally:
                car.AGY_HOME = orig

    def test_parse_agy_transient_log_and_non_transient_exclusions(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "cli-20261214_160000.log"
            # 1. Real observed NOT_FOUND (code 404) turn abort -> transient
            log.write_text(
                "I1214 16:05:00.000000 100 service.go:1] Forwarding user message to conversation 63149ee8-8789-428d-8e65-6b4e93db1a5a\n"
                "E1214 16:06:24.831572 100 errorreport.go:282] agent executor error: generating and executing: "
                "transport error (NotFound, HTTP 404): Requested entity was not found.: NOT_FOUND (code 404): Requested entity was not found.\n"
            )
            details = car.parse_agy_log_details(log)
            self.assertIsNotNone(details["open_halt"])
            self.assertEqual(details["open_halt"]["kind"], "transient")
            self.assertEqual(details["open_halt"]["resets_at"], 0)
            self.assertEqual(details["last_error_kind"], "transient")

            # Later HandleUserInput clears the transient halt
            with open(log, "a") as f:
                f.write("I1214 16:07:00.000000 100 service.go:2] HandleUserInput called\n")
            self.assertIsNone(car.parse_agy_log(log))

            # 2. HTTP 503 Unavailable turn abort -> transient
            log.write_text(
                "E1214 16:10:00.000000 100 errorreport.go:282] agent executor error: pre-invocation hook: "
                "context summarization: transport error (Unavailable, HTTP 503): No capacity available\n"
            )
            halt = car.parse_agy_log(log)
            self.assertIsNotNone(halt)
            self.assertEqual(halt["kind"], "transient")

            # 3. Non-aborting background warnings and non-transient errors (401/403/400/cancel) -> ignored
            log.write_text(
                "W1214 16:11:00.000000 100 aicode_fallback.go:220] loadCodeAssist failed: HTTP 503 UNAVAILABLE\n"
                "E1214 16:11:01.000000 100 errorreport.go:282] agent executor error: UNAUTHENTICATED (code 401): token expired\n"
                "E1214 16:11:02.000000 100 errorreport.go:282] agent executor error: PERMISSION_DENIED (code 403): forbidden\n"
                "E1214 16:11:03.000000 100 errorreport.go:282] agent executor error: INVALID_ARGUMENT (code 400): bad request\n"
                "E1214 16:11:04.000000 100 errorreport.go:282] agent executor error: context canceled\n"
            )
            self.assertIsNone(car.parse_agy_log(log))

    def test_parse_agy_screen_output_transient_and_single_segment_error_id(self):
        halted = (
            "> continue the job\n\n"
            "⚠ NOT_FOUND (code 404): Requested entity was not found.\n"
            "Error ID: 4cc52ba3-d30d-4f0e-9308-0c10b7f4ba13-86\n\n"
            "────────────────────────────────────────────────────────────\n"
            ">\n"
            "────────────────────────────────────────────────────────────\n"
            "? for shortcuts          auto · Gemini 4 Hydrogen (Medium) · medium    ● STOPPED     worker\n"
        )
        r = car.parse_agy_screen_output(halted)
        self.assertTrue(r["halted"])
        self.assertEqual(r["halt_kind"], "transient")
        self.assertEqual(r["error_id"], "4cc52ba3-d30d-4f0e-9308-0c10b7f4ba13-86")
        self.assertEqual(r["trajectory_id"], "4cc52ba3-d30d-4f0e-9308-0c10b7f4ba13")
        self.assertEqual(r["error_step"], 86)

        # Pasted in user prompt must NOT trigger
        quoted = (
            "> ⚠ NOT_FOUND (code 404): Requested entity was not found.\n"
            "  Error ID: 4cc52ba3-d30d-4f0e-9308-0c10b7f4ba13-86\n"
            "  what's this error?\n"
            "────────────────────────────────────────────────────────────\n"
            ">\n"
            "────────────────────────────────────────────────────────────\n"
            "? for shortcuts          auto · Gemini 4 Hydrogen (Medium) · medium    ● STOPPED     AI management\n"
        )
        self.assertFalse(car.parse_agy_screen_output(quoted)["halted"])

    def test_parse_agy_log_tail_bounded_on_large_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "cli-20261214_120000.log"
            # Write > AGY_LOG_TAIL_BYTES of chatter before a final transient halt
            chatter = ("I1214 12:00:01.000000 100 verbose.go:1] " + ("x" * 200) + "\n") * 1500
            err_line = (
                "E1214 16:12:29.754471 100 errorreport.go:282] agent executor error: generating and executing: "
                "transport error (NotFound, HTTP 404): Requested entity was not found.: NOT_FOUND (code 404): Requested entity was not found.\n"
            )
            log.write_text(chatter + err_line)
            self.assertGreater(log.stat().st_size, car.AGY_LOG_TAIL_BYTES)
            details = car.parse_agy_log_details(log)
            self.assertTrue(details["truncated"])
            self.assertIsNotNone(details["open_halt"])
            self.assertEqual(details["open_halt"]["kind"], "transient")

    def test_transient_self_recovery_backoff_and_cap(self):
        t0 = int(datetime.datetime(2026, 12, 14, 16, 10, 0).timestamp())
        t1 = t0 + 120
        t2 = t1 + 120

        def _err_line(ts: int) -> str:
            dt = datetime.datetime.fromtimestamp(ts)
            return (
                f"E{dt.strftime('%m%d %H:%M:%S')}.000000 100 errorreport.go:282] agent executor error: "
                "generating and executing: transport error (NotFound, HTTP 404): Requested entity was not found.: "
                "NOT_FOUND (code 404): Requested entity was not found.\n"
            )

        sent = []
        with tempfile.TemporaryDirectory() as tmp:
            agy_home = Path(tmp) / "agy"
            (agy_home / "log").mkdir(parents=True)
            log_path = agy_home / "log" / "cli-20261214_160000.log"
            saved = {k: getattr(car, k) for k in (
                "STATE_FILE", "LOG_FILE", "AGY_HOME", "find_agy_processes",
                "get_session_records", "recover_agy_transient", "pid_alive",
                "inspect_agy_screen_for_limits",
            )}
            car.STATE_FILE = Path(tmp) / "state.json"
            car.LOG_FILE = Path(tmp) / "log.txt"
            car.AGY_HOME = agy_home
            car.get_session_records = lambda: []
            car.pid_alive = lambda pid: True
            car.find_agy_processes = lambda: [{
                "pid": 4444, "tty": "ttys024", "start": datetime.datetime(2026, 12, 14, 16, 0, 0),
                "name": "worker-1", "target": "worker-1", "cmd_str": "agy",
            }]
            car.inspect_agy_screen_for_limits = lambda target: car.parse_agy_screen_output("")
            car.recover_agy_transient = lambda target, pid, msg="": sent.append((target, pid, msg)) or True
            real_time = car.time.time
            try:
                # Error 1 at t0
                log_path.write_text(_err_line(t0))
                # Disabled via --no-transient -> skips completely
                car.time.time = lambda: t0 + 30
                self.assertEqual(car.cmd_check(recover_transient=False), 0)
                self.assertEqual(sent, [])

                # Enabled: before 20 s backoff -> waits (exit 2), sends nothing
                car.time.time = lambda: t0 + 5
                self.assertEqual(car.cmd_check(), 2)
                self.assertEqual(sent, [])

                # After 20 s backoff -> recovers once
                car.time.time = lambda: t0 + 25
                self.assertEqual(car.cmd_check(), 0)
                self.assertEqual(len(sent), 1)
                self.assertEqual(sent[0][:2], ("worker-1", 4444))

                # Same halt still open -> no duplicate recovery
                car.time.time = lambda: t0 + 35
                self.assertEqual(car.cmd_check(), 0)
                self.assertEqual(len(sent), 1)

                # Error 2 at t1 -> requires 60 s second-attempt backoff
                with open(log_path, "a") as f:
                    f.write("I1214 16:10:30.000000 100 service.go:2] HandleUserInput called\n")
                    f.write(_err_line(t1))
                car.time.time = lambda: t1 + 30
                self.assertEqual(car.cmd_check(), 2)
                self.assertEqual(len(sent), 1)

                car.time.time = lambda: t1 + 65
                self.assertEqual(car.cmd_check(), 0)
                self.assertEqual(len(sent), 2)

                # Error 3 at t2 within 15 min window -> capped, no 3rd recovery
                with open(log_path, "a") as f:
                    f.write("I1214 16:13:10.000000 100 service.go:2] HandleUserInput called\n")
                    f.write(_err_line(t2))
                car.time.time = lambda: t2 + 120
                self.assertEqual(car.cmd_check(), 0)
                self.assertEqual(len(sent), 2)
            finally:
                car.time.time = real_time
                self._restore(saved)

    def test_recover_agy_transient_message_goes_through_send_to_tty(self):
        orig_run, orig_find = car.subprocess.run, car.find_send_to_tty
        calls = []

        class R:
            returncode = 0
            stdout = "sent+enter to /dev/ttys024"

        car.subprocess.run = lambda cmd, **k: calls.append(cmd) or R()
        car.find_send_to_tty = lambda: "/x/send_to_tty"
        with tempfile.TemporaryDirectory() as tmp:
            orig_log = car.LOG_FILE
            car.LOG_FILE = Path(tmp) / "l.txt"
            try:
                self.assertTrue(car.recover_agy_transient("worker-1", 4444, "NOT_FOUND (code 404): Requested entity was not found."))
            finally:
                car.LOG_FILE = orig_log
                car.subprocess.run, car.find_send_to_tty = orig_run, orig_find
        self.assertEqual(calls[0][:2], ["/x/send_to_tty", "worker-1"])
        self.assertIn("[from agy-self-recover]", calls[0][2])
        self.assertIn("NOT_FOUND (code 404)", calls[0][2])

    def test_parse_agy_screen_output_161_credits_banner_and_credits_reply(self):
        # 1. agy 1.6.1 5-line credits halt banner above prompt box -> halted=True with exact error_id
        scr_halt = (
            "⚠ Your AI credits balance is too low to continue.\n"
            "Add AI credits:\n"
            "https://antigravity.google/g1-credits?utm_source=antigravity&utm_medium=web&utm_campaign=\n"
            "argon_insufficient_credits_add_credits&email=user%40example.com\n"
            "Error ID: 9fc538d6-ace5-4da3-8004-7a674203ab6a-2162-2008\n"
            "────────────────────────────────────────────────────────────\n"
            ">\n"
            "────────────────────────────────────────────────────────────\n"
            "? for shortcuts          auto · Gemini Hydrogen (High) · high    ● STOPPED     e1 executor\n"
        )
        r = car.parse_agy_screen_output(scr_halt)
        self.assertTrue(r["halted"])
        self.assertEqual(r["halt_kind"], "quota")
        self.assertEqual(r["error_id"], "9fc538d6-ace5-4da3-8004-7a674203ab6a-2162-2008")
        self.assertEqual(r["trajectory_id"], "9fc538d6-ace5-4da3-8004-7a674203ab6a")
        self.assertEqual(r["error_step"], 2162)

        # 2. If > /credits already ran below Error ID:, body no longer ends with Error ID -> halted=False
        scr_after_credits = (
            "⚠ Your AI credits balance is too low to continue.\n"
            "Add AI credits:\n"
            "https://antigravity.google/g1-credits?utm_source=antigravity&utm_medium=web&utm_campaign=\n"
            "argon_insufficient_credits_add_credits&email=user%40example.com\n"
            "Error ID: 9fc538d6-ace5-4da3-8004-7a674203ab6a-2162-2008\n\n"
            "> /credits\n"
            "  ⎿  Opening the AI credits page in your browser. If it doesn't open, visit:\n"
            "     https://antigravity.google/g1-credits?utm_source=antigravity&utm_medium=web&utm_campaign=\n"
            "     argon_insufficient_credits_add_credits&email=user%40example.com\n"
            "────────────────────────────────────────────────────────────\n"
            ">\n"
            "────────────────────────────────────────────────────────────\n"
            "? for shortcuts          auto · Gemini Hydrogen (High) · high    ● STOPPED     e1 executor\n"
        )
        self.assertFalse(car.parse_agy_screen_output(scr_after_credits)["halted"])

        # 3. LimitOptionsModel overlay (esc dismiss / enter/esc dismiss) -> halted=True, halt_kind="quota", limit_options=True
        scr_overlay = (
            "⚠ You've reached your Google AI Ultra quota limit. Resets 10:51 PM.\n"
            "Error ID: 9fc538d6-ace5-4da3-8004-7a674203ab6a-2162-2008\n"
            "Out of AI credits\n"
            "> Add AI credits\n"
            "  Not now\n"
            "enter/esc dismiss\n"
            "? for shortcuts          auto · Gemini Hydrogen (High) · high    ● STOPPED     e1 executor\n"
        )
        r_ov = car.parse_agy_screen_output(scr_overlay)
        self.assertTrue(r_ov["halted"])
        self.assertTrue(r_ov["limit_options"])
        self.assertEqual(r_ov["halt_kind"], "quota")
        self.assertEqual(r_ov["error_id"], "9fc538d6-ace5-4da3-8004-7a674203ab6a-2162-2008")
        self.assertEqual(r_ov["trajectory_id"], "9fc538d6-ace5-4da3-8004-7a674203ab6a")
        self.assertEqual(r_ov["error_step"], 2162)

        # 4. Non-limit modal (e.g., Switch Model or announcement) -> halted=False
        scr_other_modal = (
            "Switch Model\n"
            "> Gemini Helium (current)\n"
            "esc Go Back\n"
            "esc dismiss\n"
            "? for shortcuts          auto · Gemini Helium (High) · high    ● STOPPED     e1 executor\n"
        )
        r_om = car.parse_agy_screen_output(scr_other_modal)
        self.assertFalse(r_om["halted"])
        self.assertFalse(r_om["limit_options"])

        # 5. Google AI Ultra quota banner with Add AI credits URL -> halted=True, halt_kind="quota"
        scr_ultra = (
            "⚠ You've reached your Google AI Ultra quota limit. Resets 10:51 PM.\n"
            "Add AI credits:\n"
            "https://antigravity.google/g1-credits?utm_source=antigravity&utm_medium=web&utm_campaign=\n"
            "argon_insufficient_credits_add_credits&email=user%40example.com\n"
            "Error ID: 9fc538d6-ace5-4da3-8004-7a674203ab6a-2162-2008\n"
            "────────────────────────────────────────────────────────────\n"
            ">\n"
            "────────────────────────────────────────────────────────────\n"
            "? for shortcuts          auto · Gemini Carbon (High) · high    ● STOPPED     Santa MoC-T\n"
        )
        r_u = car.parse_agy_screen_output(scr_ultra)
        self.assertTrue(r_u["halted"])
        self.assertEqual(r_u["halt_kind"], "quota")
        self.assertEqual(r_u["error_step"], 2162)

        # 6. Exact agy 1.6.1 Quota limit reached (Google AI Ultra) modal with 'Keyboard: ↑/↓ Navigate  enter Select  esc Close'
        scr_ultra_modal = (
            "⚠ You've reached your Google AI Ultra quota limit. Resets 3:51 AM.\n"
            "Add AI credits:\n"
            "https://antigravity.google/g1-credits?utm_source=antigravity&utm_medium=web&utm_campaign=\n"
            "argon_insufficient_credits_add_credits&email=user%40example.com\n"
            "Error ID: 449126fe-e764-4900-bd1a-3e470571e8e7-12344\n"
            "────────────────────────────────────────────────────────────\n"
            ">\n"
            "────────────────────────────────────────────────────────────\n"
            "Antigravity CLI  quota limit reached\n"
            "Quota limit reached  (Google AI Ultra)\n"
            "> Add AI credits\n"
            "  Purchase top-up credits in your browser\n"
            "  Switch model\n"
            "  Continue with another available model (/model)\n"
            "  Not now\n"
            "Keyboard: ↑/↓ Navigate  enter Select  esc Close\n"
            "? for shortcuts          auto · Gemini Neon (High) · high    ⏹️ STOPPED     santa audit\n"
        )
        r_um = car.parse_agy_screen_output(scr_ultra_modal)
        self.assertTrue(r_um["halted"])
        self.assertTrue(r_um["limit_options"])
        self.assertEqual(r_um["halt_kind"], "quota")
        self.assertEqual(r_um["error_id"], "449126fe-e764-4900-bd1a-3e470571e8e7-12344")
        self.assertEqual(r_um["trajectory_id"], "449126fe-e764-4900-bd1a-3e470571e8e7")
        self.assertEqual(r_um["error_step"], 12344)
        self.assertEqual(r_um["model"], "Gemini Neon (High)")

        # 7. Narrow 60-col wrapped Quota limit reached modal (>15 non-empty lines above footer)
        scr_narrow_modal = (
            "Error ID: 449126fe-e764-4900-bd1a-3e470571e8e7-12344\n"
            "────────────────────────────────────────────────────────────\n"
            ">\n"
            "────────────────────────────────────────────────────────────\n"
            "Antigravity CLI  quota limit reached\n"
            "Quota limit reached  (Google AI Ultra)\n"
            "> Add AI credits\n"
            "  Purchase top-up credits\n"
            "  in your browser\n"
            "  Switch model\n"
            "  Continue with another\n"
            "  available model (/model)\n"
            "  Not now\n"
            "  Wait until quota\n"
            "  resets 3:51 AM\n"
            "  ● [11:50:01] task running\n"
            "  line1\n"
            "  line2\n"
            "  line3\n"
            "  line4\n"
            "  line5\n"
            "Keyboard: ↑/↓ Navigate\n"
            "enter Select  esc Close\n"
            "? for shortcuts  auto · Gemini Carbon (High) · high\n"
            "⏹️ STOPPED  Santa M5b Executor\n"
        )
        r_nm = car.parse_agy_screen_output(scr_narrow_modal)
        self.assertTrue(r_nm["halted"])
        self.assertTrue(r_nm["limit_options"])
        self.assertEqual(r_nm["halt_kind"], "quota")
        self.assertEqual(r_nm["error_id"], "449126fe-e764-4900-bd1a-3e470571e8e7-12344")

        # 8. Permission dialog with 'esc Close' below an older quota header must NOT trigger limit_options
        scr_perm_below_quota = (
            "Quota limit reached\n"
            "> Add AI credits\n"
            "  Not now\n"
            "Allow once\n"
            "Always allow\n"
            "Keyboard: ↑/↓ Navigate  enter Select  esc Close\n"
            "? for shortcuts          auto · Gemini Neon (High) · high    ● STOPPED     e1 executor\n"
        )
        r_pb = car.parse_agy_screen_output(scr_perm_below_quota)
        self.assertFalse(r_pb["halted"])
        self.assertFalse(r_pb["limit_options"])

    def test_shared_log_161_limit_options_rate_limited_then_resumed(self):
        err_dt = datetime.datetime(2026, 12, 19, 21, 30, 39)
        err_ts = int(err_dt.timestamp())
        reset_ts = err_ts + 4846
        step_iso = datetime.datetime.fromtimestamp(err_ts - 4, tz=datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        shared_log_text = (
            "I1219 21:25:00.000000 1 latency_breakdown.go:168] SEND_USER_CASCADE_MESSAGE_LATENCY latency breakdown: "
            "map[cascade_id:daa4d7bf-0607-4fff-9830-b793010b5339 trajectory_id:d26ad0d5-a7e3-490c-a929-6b9953b31a84]\n"
            "E1219 21:30:39.726457 2 errorreport.go:271] agent executor error: generating and executing: "
            "transport error (ResourceExhausted, HTTP 429): Individual quota reached. Please upgrade your subscription to increase your limits. Resets in 1h20m46s.: "
            "RESOURCE_EXHAUSTED (code 429): Individual quota reached. Please upgrade your subscription to increase your limits. Resets in 1h20m46s.\n"
            "I1219 21:35:00.000000 3 http_helpers.go:850] URL: https://x/v1internal:streamGenerateContent?alt=sse\n"
        )
        limit_screen = (
            "⚠ You've reached your Google AI Ultra quota limit. Resets 10:51 PM.\n"
            "Error ID: d26ad0d5-a7e3-490c-a929-6b9953b31a84-15262\n"
            "Quota limit reached\n"
            "> Upgrade your plan\n"
            "  Not now\n"
            "enter/esc dismiss\n"
            "? for shortcuts          auto · Gemini Carbon (High) · high    ● STOPPED     Santa MoC-T\n"
        )
        healthy_screen = (
            "  Standing by.\n"
            "────────────────────────────────────────────────────────────\n>\n"
            "────────────────────────────────────────────────────────────\n"
            "? for shortcuts          auto · Gemini Helium (High) · high    ● STOPPED     santa-exec\n"
        )
        sent = []
        with tempfile.TemporaryDirectory() as tmp:
            agy_home = Path(tmp) / "agy"
            (agy_home / "log").mkdir(parents=True)
            (agy_home / "log" / "cli-20261219_152910.log").write_text(shared_log_text)
            tdir = agy_home / "brain" / "daa4d7bf-0607-4fff-9830-b793010b5339" / ".system_generated" / "logs"
            tdir.mkdir(parents=True)
            (tdir / "transcript.jsonl").write_text(json.dumps({"step_index": 15261, "created_at": step_iso}) + "\n")
            saved = {k: getattr(car, k) for k in (
                "STATE_FILE", "LOG_FILE", "AGY_HOME", "SEAT_LOCK_AGY_DIR",
                "find_agy_processes", "get_session_records", "resume_agy_session",
                "pid_alive", "inspect_agy_screen_for_limits", "fetch_agy_usage",
            )}
            car.STATE_FILE = Path(tmp) / "state.json"
            car.LOG_FILE = Path(tmp) / "log.txt"
            car.AGY_HOME = agy_home
            car.SEAT_LOCK_AGY_DIR = Path(tmp) / "seat"
            car.get_session_records = lambda: []
            car.pid_alive = lambda pid: True
            start_dt = datetime.datetime(2026, 12, 19, 15, 29, 10)
            car.find_agy_processes = lambda: [
                {"pid": 41748, "tty": "ttys011", "start": start_dt, "name": "santa-committee", "target": "santa-committee", "cmd_str": "agy"},
                {"pid": 41749, "tty": "ttys012", "start": start_dt, "name": "santa-exec", "target": "santa-exec", "cmd_str": "agy"},
            ]
            car.inspect_agy_screen_for_limits = lambda target: car.parse_agy_screen_output(
                limit_screen if target == "santa-committee" else healthy_screen
            )
            car.fetch_agy_usage = lambda: self._sample_usage(gem_5h=0.0, gem_5h_reset=datetime.datetime.fromtimestamp(reset_ts, tz=datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
            car.resume_agy_session = lambda target, pid, r_at: sent.append((target, pid, r_at)) or True
            real_time = car.time.time
            try:
                car.time.time = lambda: err_ts + 60
                self.assertEqual(car.cmd_check(), 2)
                self.assertEqual(sent, [])

                next_iso = datetime.datetime.fromtimestamp(reset_ts + 5 * 3600, tz=datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                car.fetch_agy_usage = lambda: self._sample_usage(gem_5h=1.0, gem_5h_reset=next_iso)
                car.time.time = lambda: reset_ts + 30
                self.assertEqual(car.cmd_check(), 0)
                self.assertEqual([(t, p) for t, p, _ in sent], [("santa-committee", 41748)])
            finally:
                car.time.time = real_time
                self._restore(saved)

    def test_resume_agy_session_rejects_unsubmitted_or_blocked_output(self):
        orig_run, orig_find = car.subprocess.run, car.find_send_to_tty
        car.find_send_to_tty = lambda: "/x/send_to_tty"
        with tempfile.TemporaryDirectory() as tmp:
            orig_log = car.LOG_FILE
            car.LOG_FILE = Path(tmp) / "l.txt"
            try:
                for out, want in [
                    ("sent+enter to /dev/pts/9 (windows terminal)", True),
                    ("sent+enter to /dev/pts/9 (windows terminal, dismissed limit/credits prompt)", True),
                    ("sent (unsubmitted: dialog appeared while submitting) to /dev/pts/9", False),
                    ("not sent: target not at its prompt (limit_options) on /dev/pts/9", False),
                ]:
                    class R:
                        returncode = 0
                        stdout = out
                    car.subprocess.run = lambda cmd, _r=R, **k: _r()
                    self.assertEqual(car.resume_agy_session("worker-1", 4444, 1797673886), want, out)
                    self.assertEqual(car.recover_agy_transient("worker-1", 4444, "NOT_FOUND"), want, out)
            finally:
                car.LOG_FILE = orig_log
                car.subprocess.run, car.find_send_to_tty = orig_run, orig_find

    def test_unplanned_early_reset_and_anti_loop_guards(self):
        # 1. HandleUserInput echoing our own resume text ("RESOURCE_EXHAUSTED") must NOT count as a quota error
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "cli-20261219_131135.log"
            log.write_text(
                'I1220 12:04:27.000000 1 input_loop.go:151] HandleUserInput called with text: '
                '"[from agy-auto-resume] Your last turn stopped on a quota error (RESOURCE_EXHAUSTED) before you answered."\n'
            )
            det = car.parse_agy_log_details(log)
            self.assertIsNone(det["open_halt"])
            self.assertEqual(det["last_error_ts"], 0)

        # 2. Trailing exited /model command echo right below Error ID (santa-M4c-explorer) still detects quota halt
        scr_model_exit = (
            "⚠ You've reached your Google AI Ultra quota limit. Resets Dec 26 at 12:14 PM.\n"
            "Add AI credits:\n"
            "https://antigravity.google/g1-credits?utm_source=antigravity&utm_medium=web&utm_campaign=\n"
            "argon_insufficient_credits_add_credits&email=user%40example.com\n"
            "Error ID: 04d2f3ce-c6e3-420e-b769-ed4c1337fd32-4902\n"
            "> /model\n"
            "  ⎿  Exited /model command\n"
            "────────────────────────────────────────────────────────────\n>\n"
            "────────────────────────────────────────────────────────────\n"
            "? for shortcuts          auto · Gemini Hydrogen (High) · high    ⏹️ STOPPED     Santa M4c Explorer 0905\n"
        )
        r_me = car.parse_agy_screen_output(scr_model_exit)
        self.assertTrue(r_me["halted"])
        self.assertEqual(r_me["halt_kind"], "quota")
        self.assertEqual(r_me["error_id"], "04d2f3ce-c6e3-420e-b769-ed4c1337fd32-4902")

        # 3. Dec 24 loop guard: rolling 5h window with dust weekly_rem (0.002) MUST stay RATE_LIMITED
        err_ts = car._parse_iso_ts("2026-12-24T02:47:06Z")
        now_ts = err_ts + 120
        future_weekly = datetime.datetime.fromtimestamp(err_ts + 49 * 3600, tz=datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        rolling_5h = datetime.datetime.fromtimestamp(now_ts + 5 * 3600 - 10, tz=datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        u_dust = {
            "groups": [{
                "name": "Gemini Models",
                "description": "Models within this group: Gemini Hydrogen",
                "buckets": [
                    {"id": "gemini-weekly", "window": "weekly", "remaining_fraction": 0.002, "reset_time": future_weekly},
                    {"id": "gemini-5h", "window": "5h", "remaining_fraction": 1.0, "reset_time": rolling_5h},
                ],
            }]
        }
        st_dust, _, _ = car.resolve_agy_usage_reset(u_dust, "Gemini Hydrogen (High)", err_ts, now_ts, halt_resets_at=err_ts + 49 * 3600)
        self.assertEqual(st_dust, "RATE_LIMITED")

        # 4. End-to-end unplanned early reset:
        #    - Truncated >256KB log, weekly halt 25h old, future reset +24h -> Gemini refilled 100% => READY_TO_RESUME (early_reset=True)
        #    - Claude Opus 5.5 halted on 3p-weekly 0% => stays RATE_LIMITED
        #    - Cooldown blocks immediate re-resume for the same PID
        halt_dt = datetime.datetime(2026, 12, 24, 10, 59, 51)
        halt_ts = int(halt_dt.timestamp())
        now_dt = halt_dt + datetime.timedelta(hours=25, minutes=23)
        now = int(now_dt.timestamp())
        gem_weekly_reset = datetime.datetime.fromtimestamp(now + 24 * 3600, tz=datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        gem_5h_reset = datetime.datetime.fromtimestamp(now + 5 * 3600 - 60, tz=datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        cl_weekly_reset = datetime.datetime.fromtimestamp(now + 4 * 3600, tz=datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        u_early = {
            "groups": [
                {
                    "name": "Gemini Models",
                    "description": "Models within this group: Gemini Hydrogen",
                    "buckets": [
                        {"id": "gemini-weekly", "window": "weekly", "remaining_fraction": 0.99999, "reset_time": gem_weekly_reset},
                        {"id": "gemini-5h", "window": "5h", "remaining_fraction": 0.99996, "reset_time": gem_5h_reset},
                    ],
                },
                {
                    "name": "Claude and GPT models",
                    "description": "Models within this group: Claude Opus 5.5",
                    "buckets": [
                        {"id": "3p-weekly", "window": "weekly", "remaining_fraction": 0.0, "reset_time": cl_weekly_reset},
                        {"id": "3p-5h", "window": "5h", "disabled": True, "remaining_fraction": 1.0},
                    ],
                },
            ]
        }
        chatter = "I1225 12:00:00.000000 1 http_helpers.go:850] URL: https://x/v1internal:fetchAvailableModels\n" * 4000
        gem_log_text = (
            "E1224 10:59:51.000000 1 errorreport.go:271] agent executor error: generating and executing: "
            "transport error (ResourceExhausted, HTTP 429): Individual quota reached. Resets in 49h14m9s.: "
            "RESOURCE_EXHAUSTED (code 429): Individual quota reached. Resets in 49h14m9s.\n"
            + chatter
        )
        cl_log_text = (
            "E1224 10:59:51.000000 2 errorreport.go:271] agent executor error: generating and executing: "
            "transport error (ResourceExhausted, HTTP 429): Third-party quota reached. Resets in 29h0m0s.: "
            "RESOURCE_EXHAUSTED (code 429): Third-party quota reached. Resets in 29h0m0s.\n"
            + chatter
        )
        with tempfile.TemporaryDirectory() as tmp:
            agy_home = Path(tmp) / "agy"
            (agy_home / "log").mkdir(parents=True)
            (agy_home / "log" / "cli-20261219_142240.log").write_text(gem_log_text)
            (agy_home / "log" / "cli-20261219_131306.log").write_text(cl_log_text)
            self.assertGreater((agy_home / "log" / "cli-20261219_142240.log").stat().st_size, car.AGY_LOG_TAIL_BYTES)
            saved = {k: getattr(car, k) for k in (
                "STATE_FILE", "LOG_SCAN_CACHE_FILE", "LOG_FILE", "AGY_HOME", "SEAT_LOCK_AGY_DIR",
                "find_agy_processes", "inspect_agy_screen_for_limits", "fetch_agy_usage", "pid_alive",
            )}
            car.STATE_FILE = Path(tmp) / "state.json"
            car.LOG_SCAN_CACHE_FILE = Path(tmp) / "scan_cache.json"
            car.LOG_FILE = Path(tmp) / "log.txt"
            car.AGY_HOME = agy_home
            seat_dir = Path(tmp) / "seat"
            seat_dir.mkdir()
            (seat_dir / "94143.json").write_text(json.dumps({"state": "idle", "model": "Gemini Hydrogen (High)"}))
            (seat_dir / "53292.json").write_text(json.dumps({"state": "idle", "model": "Claude Opus 5.5 (High)"}))
            car.SEAT_LOCK_AGY_DIR = seat_dir
            car.pid_alive = lambda pid: True
            car.find_agy_processes = lambda: [
                {"pid": 94143, "tty": "ttys032", "start": datetime.datetime(2026, 12, 19, 14, 22, 40), "name": "gem-exp", "target": "gem-exp", "cmd_str": "agy"},
                {"pid": 53292, "tty": "ttys031", "start": datetime.datetime(2026, 12, 19, 13, 13, 6), "name": "cl-exp", "target": "cl-exp", "cmd_str": "agy"},
            ]
            car.inspect_agy_screen_for_limits = lambda target: car.parse_agy_screen_output("")
            car.fetch_agy_usage = lambda: u_early
            try:
                recs = {r["target"]: r for r in car.get_agy_records(now=now, state={})}
                self.assertEqual(recs["gem-exp"]["status"], "READY_TO_RESUME")
                self.assertTrue(recs["gem-exp"]["early_reset"])
                self.assertEqual(recs["cl-exp"]["status"], "RATE_LIMITED")

                # Cooldown blocks immediate second early-reset resume for same PID
                recs_cd = {r["target"]: r for r in car.get_agy_records(now=now, state={"agy-early-reset:94143": {"pid": 94143, "at": now - 60}})}
                self.assertEqual(recs_cd["gem-exp"]["status"], "RATE_LIMITED")
                self.assertFalse(recs_cd["gem-exp"]["early_reset"])
            finally:
                self._restore(saved)


if __name__ == "__main__":
    unittest.main()
