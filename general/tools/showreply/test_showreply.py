#!/usr/bin/env python3
"""Offline unit & integration tests for general/tools/showreply/showreply and seat_lock.py hook."""
import datetime
import io
import importlib.machinery
import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
SHOWREPLY_PATH = os.path.join(REPO, "general", "tools", "showreply", "showreply")
SEAT_LOCK_PATH = os.path.join(REPO, "general", "tools", "seat-lock", "seat_lock.py")


def load_module(name, path):
    loader = importlib.machinery.SourceFileLoader(name, path)
    spec = importlib.util.spec_from_loader(name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


sr = load_module("showreply_mod", SHOWREPLY_PATH)
sl = load_module("seat_lock_mod", SEAT_LOCK_PATH)


class ShowReplyTests(unittest.TestCase):
    def test_extract_direct_user_text_filtering(self):
        # Pure direct question with AGY wrappers
        raw_agy = (
            "<USER_REQUEST>\nwhy retire it? compliance violation?\n</USER_REQUEST>\n"
            "<ADDITIONAL_METADATA>\nThe current local time is: 2026-12-20T23:16:47+08:00.\n</ADDITIONAL_METADATA>"
        )
        self.assertEqual(sr.extract_direct_user_text(raw_agy), "why retire it? compliance violation?")

        # Pure worker bridge message
        self.assertEqual(sr.extract_direct_user_text("[from ai-safety-audit] [AU66] Complete: PASS"), "")
        self.assertEqual(
            sr.extract_direct_user_text(
                "[from user@not a tty] [from agy-auto-resume] Your quota reset at 22:51."
            ),
            "",
        )
        self.assertEqual(sr.extract_direct_user_text("[DOWNLOAD set1] complete 10/10"), "")
        self.assertEqual(sr.extract_direct_user_text("[PIPELINE chunk-02] verified"), "")

        # System prefixes
        self.assertEqual(sr.extract_direct_user_text("# AGENTS.md instructions for /tmp/foo\n..."), "")
        self.assertEqual(sr.extract_direct_user_text("# AGENTS.md instructions\nfoo"), "")
        self.assertEqual(sr.extract_direct_user_text("Stop hook feedback:\n[follow-through] keep going"), "")
        self.assertEqual(
            sr.extract_direct_user_text(
                "Run each of the following three shell commands with your run_command tool: one tool call per command. "
                "(proof A, seat-proof-20261225123058-5766)\n1. echo seat-proof-20261225123058-5766-1\n2. whoami\n3. hostname"
            ),
            "",
        )
        self.assertEqual(sr.extract_direct_user_text("<environment_context>\n<cwd>/tmp</cwd>\n</environment_context>"), "")

        # Bare slash commands vs command with text
        self.assertEqual(sr.extract_direct_user_text("/model gemini-4-neon-high"), "")
        self.assertEqual(sr.extract_direct_user_text("/rename ai safety MoC-T"), "")
        self.assertEqual(sr.extract_direct_user_text("/goal improve local dual CV score"), "/goal improve local dual CV score")

        # Mixed queued batch containing bridge line + direct question
        mixed = (
            "<USER_REQUEST>\n"
            "[from ai-safety-executor] [EX1-32 status] progress 50%\n"
            "[from ai-safety-gpu-runner] [RN2-08] ready\n"
            "what is the user gate here?\n"
            "</USER_REQUEST>"
        )
        self.assertEqual(sr.extract_direct_user_text(mixed), "what is the user gate here?")
        self.assertEqual(sr.extract_direct_user_text('<hook_prompt hook_run_id="stop:1">continue</hook_prompt>'), "")

    def test_displaced_sender_is_not_a_direct_question(self):
        # A comparison symbol disappeared during terminal entry. The suffix
        # moved in front of the sender tag in the same USER_REQUEST line.
        report = "1e-6. Checks passed.[from strategic-moc] [NOTICE] Max error"
        self.assertEqual(sr.extract_direct_user_text(report), "")
        self.assertEqual(sr.extract_direct_user_text(report + "\nWhat changed?"), "What changed?")
        self.assertEqual(sr._extract_bridge_sender(["<USER_REQUEST>" + report + "</USER_REQUEST>"]), "strategic-moc")
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "transcript.jsonl")
            rows = [
                {"step_index": 1, "type": "USER_INPUT", "content": "<USER_REQUEST>\n" + report + "\n</USER_REQUEST>"},
                {"step_index": 2, "type": "PLANNER_RESPONSE", "content": "Verified and dispatched the next job."},
            ]
            with open(path, "w") as f:
                f.writelines(json.dumps(row) + "\n" for row in rows)
            with mock.patch.dict(os.environ, {"AI_MGMT_SHOWREPLY_OFF": "0"}), \
                 mock.patch.object(sr, "_detect_caller_session", return_value=("agy", 101, "Test MoC", "c1", path)), \
                 mock.patch.object(sr, "record_and_ensure") as record, mock.patch("builtins.print"):
                self.assertIsNone(sr.on_stop("agy", 101, "Test MoC", transcript_path=path, state_dir=td))
                self.assertEqual(sr.main(["--sync-pid", "101"]), 0)
                record.assert_not_called()
            self.assertEqual(sr.extract_agy_turns(path, backfill=True), [])
            with open(path, "w") as f:
                f.write(json.dumps({"type": "user", "message": {"content": report}}) + "\n")
                f.write(json.dumps({"type": "assistant", "message": {"content": "Dispatched."}}) + "\n")
            self.assertEqual(sr.extract_claude_turns(path, last_user_input="stale question?"), [])
            with open(path, "w") as f:
                for role, text in (("user", report), ("assistant", "Dispatched.")):
                    f.write(json.dumps({"payload": {"type": "message", "role": role,
                                                    "content": [{"type": "text", "text": text}]}}) + "\n")
            self.assertEqual(sr.extract_codex_turns(path), [])

    def test_missing_start_of_sender_tag(self):
        # Terminal input can lose the first characters before AGY writes
        # either transcript. There is no truncated_fields marker in this case.
        for sender in ("lab-modeling-executor", "peer_2.0", "agy:123", "user@pts/3", "user@not a tty"):
            message = f"[from {sender}] [job-5] Complete. Report attached."
            for lost in range(len("[from ") + 1):
                report = message[lost:].lstrip()
                with self.subTest(sender=sender, lost=lost):
                    self.assertEqual(sr.extract_direct_user_text(report), "")
                    self.assertEqual(sr.extract_direct_user_text(f"ETA?\n{report}\nWhy?"), "ETA?\nWhy?")
                    self.assertFalse(sr.detect_user_gate_prompt(report + " Please approve the upload.")[0])
        for prompt in ("rom size?", "from where?", "from [source] to [target]", "Why does a[i] fail?",
                       "[job-5] What changed?", "Please explain rom peer] in the screenshot."):
            self.assertEqual(sr.extract_direct_user_text(prompt), prompt)

    def test_lost_prefix_stop_sync_history_and_gate(self):
        report = "[from lab-modeling-executor] [job-5] Complete. Checks passed."[2:]
        routine = "Verified and dispatched the next job."
        with tempfile.TemporaryDirectory() as td, \
             mock.patch.dict(os.environ, AI_MGMT_SHOWREPLY_OFF="0", AI_MGMT_SHOWREPLY_ALL="1"):
            path = os.path.join(td, "transcript.jsonl")
            prompt = "<USER_REQUEST>\n" + report + "\n</USER_REQUEST>"
            rows = [{"step_index": 1, "type": "USER_INPUT", "content": "Earlier question?"},
                    {"step_index": 2, "type": "PLANNER_RESPONSE", "content": "Earlier answer."},
                    {"step_index": 3, "type": "USER_INPUT", "content": prompt},
                    {"step_index": 4, "type": "PLANNER_RESPONSE", "content": routine}]
            with open(path, "w") as f:
                f.writelines(json.dumps(row) + "\n" for row in rows)
            with mock.patch.object(sr, "_detect_caller_session", return_value=("agy", 101, "Lab MoC", "c1", path)), \
                 mock.patch.object(sr, "record_and_ensure") as record, mock.patch("builtins.print"):
                self.assertIsNone(sr.on_stop("agy", 101, "Lab MoC", transcript_path=path, state_dir=td))
                self.assertEqual(sr.main(["--sync-pid", "101"]), 0)
                record.assert_not_called()
            turns = sr.extract_agy_turns(path, limit=5, backfill=True)
            self.assertEqual([t[1] for t in turns], ["Earlier question?"])
            with open(path, "a") as f:
                f.write(json.dumps(dict(rows[2], step_index=5)) + "\n")
                f.write(json.dumps(dict(rows[3], step_index=6, content="Do you approve the upload?")) + "\n")
            gate, = sr.extract_agy_turns(path, include_kind=True)
            self.assertEqual(gate[4], "gate")
            self.assertIn("after lab-modeling-executor", gate[1])

            history = [{"kind": "direct", "question": report, "answer": routine},
                       {"kind": "direct", "question": report + "\nETA?", "answer": "Soon."},
                       {"kind": "direct", "question": report, "answer": "Do you approve the upload?"}]
            with open(path, "w") as f:
                f.writelines(json.dumps(row) + "\n" for row in history)
            self.assertEqual([(r["question"], r["kind"]) for r in sr._load_entries(path)],
                             [("ETA?", "direct"), (gate[1], "gate")])
            self.assertEqual(sr._tail_jsonl_rows(path), history)

    def test_clipped_bridge_does_not_create_a_question(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "transcript.jsonl")
            clipped = {"step_index": 1, "type": "USER_INPUT", "truncated_fields": ["content"],
                       "content": "<USER_REQUEST>\n[from worker] pass\n<truncated 180 bytes>\nremaining checks\n</USER_REQUEST>"}
            with open(path, "w") as f:
                f.write(json.dumps(clipped) + "\n")
                f.write(json.dumps({"step_index": 2, "type": "PLANNER_RESPONSE", "content": "Verified."}) + "\n")
            self.assertEqual(sr.extract_agy_turns(path, last_user_input="stale question?"), [])
            for queued in ("", "\nDid it pass?"):
                with open(os.path.join(td, "transcript_full.jsonl"), "w") as f:
                    f.write(json.dumps({"step_index": 1, "type": "USER_INPUT",
                                        "content": "[from worker] pass remaining checks" + queued}) + "\n")
                turns = sr.extract_agy_turns(path, include_kind=True)
                self.assertEqual([(t[1], t[4]) for t in turns], [("Did it pass?", "direct")] if queued else [])

    def test_history_hides_displaced_sender_without_rewriting_log(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "history.jsonl")
            report = "tail.[from peer] [NOTICE] head"
            rows = [{"kind": "direct", "question": report}, {"kind": "direct", "question": report + "\nETA?"},
                    {"kind": "gate", "question": "User Decision Needed"}]
            with open(path, "w") as f:
                f.writelines(json.dumps(row) + "\n" for row in rows)
            self.assertEqual([r["question"] for r in sr._load_entries(path)], ["ETA?", "User Decision Needed"])
            self.assertEqual(sr._tail_jsonl_rows(path), rows)

    def test_mode_change_alone_does_not_open_or_backfill(self):
        with tempfile.TemporaryDirectory() as td, \
             mock.patch.object(sr, "STATE_DIR", td), \
             mock.patch.object(sr, "_tab_paths", return_value=sr._tab_paths("wt_fixture", td)), \
             mock.patch.object(sr, "find_tab_interop", return_value=("", "fixture")), \
             mock.patch.object(sr, "_detect_caller_session", return_value=("agy", 101, "Test MoC", "c1", "")), \
             mock.patch.object(sr, "record_and_ensure", return_value={"ok": True}) as record, \
             mock.patch("builtins.print"):
            for flag in ("--direct-only", "--allow-gates", "--unmute"):
                self.assertEqual(sr.main([flag]), 0)
            record.assert_not_called()
            self.assertEqual(sr.main(["--direct-only", "--backfill", "1"]), 0)
            record.assert_called_once()

    def test_extract_agy_turns_truncation_and_interleaved_bridge(self):
        with tempfile.TemporaryDirectory() as td:
            log_dir = os.path.join(td, "conv-123", ".system_generated", "logs")
            os.makedirs(log_dir)
            compact_path = os.path.join(log_dir, "transcript.jsonl")
            full_path = os.path.join(log_dir, "transcript_full.jsonl")

            compact_rows = [
                # Turn 1: bridge-only -> must be ignored
                {"step_index": 1, "type": "USER_INPUT", "content": "[from ai-safety-audit] [AU50] Complete: PASS"},
                {"step_index": 2, "type": "PLANNER_RESPONSE", "content": "Recorded AU50 pass."},
                # Turn 2: direct user question + queued bridge before final truncated response
                {"step_index": 3, "type": "USER_INPUT", "content": "<USER_REQUEST>\nso what again?\n</USER_REQUEST>"},
                {"step_index": 4, "type": "PLANNER_RESPONSE", "tool_calls": [{"name": "run_command", "args": {}}]},
                {"step_index": 5, "type": "GENERIC", "status": "DONE", "content": "ok"},
                {"step_index": 6, "type": "USER_INPUT", "content": "[from ai-safety-runner] [RN13] running"},
                {"step_index": 7, "type": "PLANNER_RESPONSE", "content": "Truncated prefix...", "truncated_fields": ["content"], "created_at": "2026-12-20T15:35:34Z"},
                # Turn 3: trailing bridge-only turn must NOT trigger on live Stop (backfill=False),
                # while backfill=True still finds Turn 2 past Turn 3.
                {"step_index": 8, "type": "USER_INPUT", "content": "[from ai-safety-audit] [AU67] PASS"},
                {"step_index": 9, "type": "PLANNER_RESPONSE", "content": "Noted AU67 pass.", "created_at": "2026-12-20T15:36:00Z"},
            ]
            full_rows = list(compact_rows[:-3]) + [
                {
                    "step_index": 7,
                    "type": "PLANNER_RESPONSE",
                    "content": "Full untruncated explanation: **User gate** means explicit yes required.",
                    "created_at": "2026-12-20T15:35:34Z",
                }
            ] + compact_rows[-2:]
            with open(compact_path, "w", encoding="utf-8") as f:
                for r in compact_rows:
                    f.write(json.dumps(r) + "\n")
            with open(full_path, "w", encoding="utf-8") as f:
                for r in full_rows:
                    f.write(json.dumps(r) + "\n")

            # Live Stop mode (backfill=False): trailing turn is bridge-only -> must return []
            self.assertEqual(sr.extract_agy_turns(compact_path, conv_id="conv-123", limit=1, backfill=False), [])
            # Explicit backfill mode (backfill=True): skips bridge turns and recovers Turn 2
            turns = sr.extract_agy_turns(compact_path, conv_id="conv-123", limit=5, backfill=True)
            self.assertEqual(len(turns), 1)
            tid, q, a, _ = turns[0]
            self.assertEqual(tid, "agy:conv-123:step:7")
            self.assertEqual(q, "so what again?")
            self.assertIn("Full untruncated explanation:", a)

    def test_extract_claude_and_codex_turns(self):
        with tempfile.TemporaryDirectory() as td:
            cpath = os.path.join(td, "sess.jsonl")
            crows = [
                {"type": "user", "message": {"role": "user", "content": "[from worker] done"}},
                {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": "Ack worker."}]}},
                {"type": "user", "message": {"role": "user", "content": "Which fold improved most?"}},
                {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "name": "Bash"}]}},
                {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "content": "Fold 3: +0.012"}]}},
                {"type": "assistant", "uuid": "u-99", "timestamp": "2026-12-20T15:00:00Z", "message": {"role": "assistant", "content": [{"type": "text", "text": "Fold 3 improved by +0.012."}]}},
            ]
            with open(cpath, "w", encoding="utf-8") as f:
                for r in crows:
                    f.write(json.dumps(r) + "\n")
            cturns = sr.extract_claude_turns(cpath, session_id="sess", limit=5)
            self.assertEqual(len(cturns), 1)
            self.assertEqual(cturns[0][:3], ("claude:sess:u-99", "Which fold improved most?", "Fold 3 improved by +0.012."))

            rpath = os.path.join(td, "rollout.jsonl")
            rrows = [
                {"type": "response_item", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "<environment_context><cwd>/tmp</cwd></environment_context>"}]}},
                {"type": "response_item", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "Compare V4 vs V5."}]}},
                {"type": "response_item", "payload": {"type": "message", "role": "assistant", "phase": "commentary", "content": [{"type": "output_text", "text": "Checking files..."}]}},
                {"type": "response_item", "ordinal": 42, "timestamp": "2026-12-20T15:05:00Z", "payload": {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": "V5 beats V4 by +0.008 CV."}]}},
            ]
            with open(rpath, "w", encoding="utf-8") as f:
                for r in rrows:
                    f.write(json.dumps(r) + "\n")
            rturns = sr.extract_codex_turns(rpath, thread_id="th-1", limit=5)
            self.assertEqual(len(rturns), 1)
            self.assertEqual(rturns[0][:3], ("codex:th-1:42", "Compare V4 vs V5.", "V5 beats V4 by +0.008 CV."))

    def test_record_dedup_mute_live_pane_and_ansi_safety(self):
        with tempfile.TemporaryDirectory() as td:
            entry = {
                "id": "agy:c1:step:10",
                "ts": "2026-12-20T23:30:00+08:00",
                "brand": "agy",
                "session": "test-moc",
                "kind": "direct",
                "question": "Opt A or B?",
                "answer": "**No compliance issue.** Check `status.py` and [report](file:///tmp/r.md).",
            }
            # 1) Live pane already running -> zero PS / split calls, single append even on duplicate push
            with mock.patch.object(sr, "find_tab_interop", return_value=("/run/WSL/1_interop", "sess-uuid-1")), \
                 mock.patch.object(sr, "is_live_pane", return_value=True), \
                 mock.patch.object(sr, "_run_ps_helper") as ps_mock:
                res1 = sr.record_and_ensure([entry], brand="agy", pid=111, session_name="test-moc", state_dir=td)
                res2 = sr.record_and_ensure([entry], brand="agy", pid=111, session_name="test-moc", state_dir=td)
                self.assertEqual(res1["action"], "updated_live_pane")
                self.assertEqual(res2["action"], "updated_live_pane")
                ps_mock.assert_not_called()
                with open(res1["log"], encoding="utf-8") as lf:
                    lines = lf.read().splitlines()
                self.assertEqual(len(lines), 1)

            # 2) Muted tab -> appends to log, does not open pane unless force_open=True
            mute_path = sr._tab_paths("wt_sess-uuid-1", state_dir=td)["mute"]
            with open(mute_path, "w", encoding="utf-8") as f:
                f.write("1\n")
            entry2 = dict(entry, id="agy:c1:step:11", question="Muted q?")
            with mock.patch.object(sr, "find_tab_interop", return_value=("/run/WSL/1_interop", "sess-uuid-1")), \
                 mock.patch.object(sr, "is_live_pane", return_value=False), \
                 mock.patch.object(sr, "_run_ps_helper") as ps_mock:
                res3 = sr.record_and_ensure([entry2], brand="agy", pid=111, session_name="test-moc", state_dir=td)
                self.assertEqual(res3["action"], "muted")
                ps_mock.assert_not_called()
                with open(res3["log"], encoding="utf-8") as lf:
                    lines = lf.read().splitlines()
                self.assertEqual(len(lines), 2)

            # 3) Render check: must NEVER emit VT mouse tracking or altscreen sequences
            ansi = sr.render_entries_ansi([entry, entry2], idx=1, cols=72, show_all=True)
            for forbidden in ("?1000h", "?1002h", "?1003h", "?1005h", "?1006h", "?1015h", "?1016h", "?1049h"):
                self.assertNotIn(forbidden, ansi)
            self.assertIn("Opt A or B?", ansi)
            self.assertIn("Muted q?", ansi)

    def test_abstract_summarization_render_and_wt_profile(self):
        # Short answer passes through without abbreviation
        short_abs, is_abbr, orig_len = sr.build_answer_abstract("Yes, **3** jobs passed on `node-01`.")
        self.assertFalse(is_abbr)
        self.assertIn("Yes, **3** jobs passed", short_abs)
        self.assertGreater(orig_len, 0)

        # Long structured answer with links, tables, headings, code block -> condensed abstract
        long_ans = (
            "`Paper Topics` finished the read-only sweep in [SWEEP_REPORT.md](file:///mnt/d/paper-topics/SWEEP_REPORT.md) "
            "across 36 verified files with zero source mutations.\n\n"
            "---\n\n"
            "## 1. Open Decisions (`E38`)\n\n"
            "1. **`e2-sld-handedness` (`E2` — ready to draft):** Unblinded Step 9–10 analysis passed all checks and sits ready for paper writing.\n"
            "2. **`e11-delphi` (`E11` — paused on M4):** Has 2 static-fit bugs needing user routing.\n"
            "3. **Extra third item:** Should not overcrowd the first section when later sections exist.\n\n"
            "## 2. Inventory Table (`E21`)\n\n"
            "| Brand | Count |\n"
            "|---|---|\n"
            "| Claude | 20 |\n"
            "| agy | 927 |\n\n"
            "All SHA-256 digests matched across the backup store and primary logs.\n\n"
            "```bash\nsha256sum -c SHA256SUMS\n```\n"
        )
        abs_txt, is_abbr2, orig_len2 = sr.build_answer_abstract(long_ans)
        self.assertTrue(is_abbr2)
        self.assertGreater(orig_len2, 700)
        self.assertLess(len(abs_txt), 900)
        self.assertNotIn("file:///", abs_txt)
        self.assertNotIn("|---|", abs_txt)
        self.assertNotIn("…", abs_txt)
        self.assertNotIn("...", abs_txt)
        self.assertEqual(abs_txt.count("("), abs_txt.count(")"))
        self.assertTrue(abs_txt.endswith((".", "!", "?")))
        self.assertIn("Paper Topics", abs_txt)

        # Nested metadata parens + long run-on bullet + short ratio (6/6 OK) preservation (>420 chars -> summarized)
        nested_ans = (
            "Picked **`e11-delphi`** as the lead candidate (independent Gemini Carbon (High) review from /tmp/run, "
            "which checked every file; see log) for immediate submission.\n\n"
            "- **Verification (`6/6 OK`):** All unit tests (6/6 OK) and seat checks passed after editing, "
            "covering every branch cleanly while leaving upstream repositories untouched across four parallel runs "
            "and confirming full parity across every target binary and skill installation path.\n"
            "- **Next step:** Run the isolated smoke check across all four configured targets and archive "
            "the resulting digests cleanly before tagging.\n"
        )
        nested_abs, _, _ = sr.build_answer_abstract(nested_ans)
        self.assertNotIn("…", nested_abs)
        self.assertNotIn("...", nested_abs)
        self.assertNotIn("Gemini Carbon", nested_abs)
        self.assertIn("(6/6 OK)", nested_abs)
        self.assertEqual(nested_abs.count("("), nested_abs.count(")"))

        # Pure code-block answer -> compact code preview
        code_only = "```python\nline1()\nline2()\nline3()\nline4()\n```"
        code_abs, code_abbr, _ = sr.build_answer_abstract(code_only)
        self.assertTrue(code_abbr)
        self.assertIn("line1()", code_abs)
        self.assertNotIn("line4()", code_abs)

        # Render abstract vs full on narrow 48-col pane with zero mouse/altscreen escapes
        ent = {
            "id": "agy:x:step:1",
            "ts": "2026-12-21T00:05:00+08:00",
            "brand": "agy",
            "session": "test-moc",
            "kind": "direct",
            "question": "Please summarize everything across all folders and tell me the key blockers and inventory counts? Also mention any extra steps needed for verification.",
            "answer": long_ans,
        }
        q_abs = sr.build_question_abstract(ent["question"])
        self.assertNotIn("…", q_abs)
        self.assertNotIn("...", q_abs)
        abs_screen = sr.render_entries_ansi([ent], idx=0, cols=48, show_all=False, show_full=False)
        self.assertIn("ABS]", abs_screen)
        self.assertIn("press [f] for full", abs_screen)
        self.assertNotIn("…", abs_screen)
        full_screen = sr.render_entries_ansi([ent], idx=0, cols=80, show_all=False, show_full=True)
        self.assertIn("FULL]", full_screen)
        self.assertIn("file:///mnt/d/paper-topics/SWEEP_REPORT.md", full_screen)
        full_narrow = sr.render_entries_ansi([ent], idx=0, cols=48, show_all=False, show_full=True)
        for scr in (abs_screen, full_screen, full_narrow):
            for forbidden in ("?1000h", "?1002h", "?1003h", "?1005h", "?1006h", "?1015h", "?1016h", "?1049h"):
                self.assertNotIn(forbidden, scr)

        # WT profile lookup against temp settings.json
        with tempfile.TemporaryDirectory() as td:
            sp = os.path.join(td, "settings.json")
            with open(sp, "w", encoding="utf-8") as fh:
                json.dump({"profiles": {"list": [{"name": "PowerShell", "guid": "{111}"}]}}, fh)
            self.assertFalse(sr._wt_profile_exists(settings_paths=[sp]))
            with open(sp, "w", encoding="utf-8") as fh:
                json.dump({"profiles": {"list": [{"name": "Direct Answers", "guid": sr.WT_PROFILE_GUID, "font": {"size": 16}}]}}, fh)
            self.assertTrue(sr._wt_profile_exists(settings_paths=[sp]))

    def test_seat_lock_hook_agy_integration(self):
        with tempfile.TemporaryDirectory() as td:
            cid = "12345678-1234-1234-1234-123456789abc"
            tp = os.path.join(td, "transcript.jsonl")
            rows = [
                {"step_index": 1, "type": "USER_INPUT", "content": "<USER_REQUEST>\nstatus?\n</USER_REQUEST>"},
                {"step_index": 2, "type": "PLANNER_RESPONSE", "content": "3 jobs running, 0 failures.", "created_at": "2026-12-20T15:40:00Z"},
            ]
            with open(tp, "w", encoding="utf-8") as f:
                for r in rows:
                    f.write(json.dumps(r) + "\n")

            me = sl.Named(4242, "agy", "ai safety MoC-T")
            me.conv = cid
            data = {"conversationId": cid, "transcriptPath": tp, "terminationReason": "NO_TOOL_CALL"}

            with mock.patch.dict(os.environ, {"AI_MGMT_SHOWREPLY_DIR": td}, clear=False), \
                 mock.patch.object(sl, "stop_reason", return_value=None), \
                 mock.patch.object(sl, "agy_request_stop", return_value=None), \
                 mock.patch.object(sl, "offer_reason", return_value=None), \
                 mock.patch.object(sl, "phantom_timer_reason", return_value=None):
                # hook_agy returns None (lets Stop finish) and records into showreply log
                out = sl.hook_agy("stop", data, me=me)
                self.assertIsNone(out)
            log_file = os.path.join(td, "agy_4242.jsonl")
            # Either wt_<session>.jsonl (when WT_SESSION is inherited) or agy_4242.jsonl was written
            jsonl_files = [f for f in os.listdir(td) if f.endswith(".jsonl") and f != "transcript.jsonl"]
            self.assertEqual(len(jsonl_files), 1)
            with open(os.path.join(td, jsonl_files[0]), encoding="utf-8") as lf:
                saved = json.loads(lf.read().splitlines()[0])
            self.assertEqual(saved["question"], "status?")
            self.assertEqual(saved["answer"], "3 jobs running, 0 failures.")

    def test_seat_lock_hook_codex_integration_and_live_discovery(self):
        with tempfile.TemporaryDirectory() as td:
            tid = "01a27acf-c6ae-7f10-8713-8733a7656394"
            rp = os.path.join(td, "sessions", "2026", "12", "21", f"rollout-2026-12-21T01-00-00-{tid}.jsonl")
            os.makedirs(os.path.dirname(rp), exist_ok=True)
            rows = [
                {"type": "response_item", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "# AGENTS.md instructions\n<INSTRUCTIONS>ignored</INSTRUCTIONS>"}]}},
                {"type": "response_item", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "Which fold won?"}]}},
                {"type": "response_item", "ordinal": 10, "timestamp": "2026-12-21T01:05:00Z", "payload": {"type": "message", "role": "assistant", "phase": "final_answer", "content": [{"type": "output_text", "text": "Fold 4 won by +0.015."}]}},
            ]
            with open(rp, "w", encoding="utf-8") as f:
                for r in rows:
                    f.write(json.dumps(r) + "\n")

            show_dir = os.path.join(td, "showreply-out")
            os.makedirs(show_dir, exist_ok=True)
            me = sl.Named(5151, "codex", "ai safety Strategic MoC")
            me.conv = tid
            data = {"hook_event_name": "Stop", "session_id": tid, "stop_hook_active": False}

            with mock.patch.dict(os.environ, {"AI_MGMT_SHOWREPLY_DIR": show_dir}, clear=False), \
                 mock.patch.object(sl, "rollout_paths", return_value=[rp]), \
                 mock.patch.object(sl, "_turn_rows_codex", return_value=("Fold 4 won by +0.015.", False)), \
                 mock.patch.object(sl, "codex_last_input", return_value="Which fold won?"), \
                 mock.patch.object(sl, "defy_reason", return_value=None), \
                 mock.patch.object(sl, "offer_reason", return_value=None), \
                 mock.patch.object(sl, "stop_reason", return_value=None), \
                 mock.patch.object(sl, "phantom_timer_reason", return_value=None):
                out = sl.hook_codex(data, me=me)
                self.assertIsNone(out)

            jsonl_files = [f for f in os.listdir(show_dir) if f.endswith(".jsonl")]
            self.assertEqual(len(jsonl_files), 1)
            with open(os.path.join(show_dir, jsonl_files[0]), encoding="utf-8") as lf:
                saved = json.loads(lf.read().splitlines()[0])
            self.assertEqual(saved["brand"], "codex")
            self.assertEqual(saved["question"], "Which fold won?")
            self.assertEqual(saved["answer"], "Fold 4 won by +0.015.")

            # Verify _detect_caller_session reads live/codex-<pid>.json + session_index.jsonl and live/claude-<pid>.json
            seat_dir = os.path.join(td, "seat-lock")
            os.makedirs(os.path.join(seat_dir, "live"), exist_ok=True)
            with open(os.path.join(seat_dir, "live", "codex-5151.json"), "w", encoding="utf-8") as f:
                json.dump({"pid": 5151, "thread": tid}, f)
            with open(os.path.join(td, "session_index.jsonl"), "w", encoding="utf-8") as f:
                f.write(json.dumps({"id": tid, "thread_name": "ai safety Strategic MoC"}) + "\n")

            with mock.patch.dict(os.environ, {"AI_MGMT_SEAT_LOCK_DIR": seat_dir}, clear=False), \
                 mock.patch.object(sr, "CODEX_HOME", td), \
                 mock.patch.object(sr, "_proc_stat", return_value=("codex", 1, 100)):
                res = sr._detect_caller_session(target_pid=5151)
            self.assertEqual(res, ("codex", 5151, "ai safety Strategic MoC", tid, rp))

            claude_dir = os.path.join(td, "claude-proj")
            os.makedirs(claude_dir, exist_ok=True)
            csid = "cl-sess-123"
            cp = os.path.join(claude_dir, f"{csid}.jsonl")
            open(cp, "w", encoding="utf-8").close()
            with open(os.path.join(seat_dir, "live", "claude-6161.json"), "w", encoding="utf-8") as f:
                json.dump({"pid": 6161, "session": csid, "name": "e1 Committee"}, f)
            with mock.patch.dict(os.environ, {"AI_MGMT_SEAT_LOCK_DIR": seat_dir}, clear=False), \
                 mock.patch.object(sr, "_proc_stat", return_value=("claude", 1, 100)), \
                 mock.patch.object(sr.glob, "glob", return_value=[cp]):
                cres = sr._detect_caller_session(target_pid=6161)
            self.assertEqual(cres, ("claude", 6161, "e1 Committee", csid, cp))

    def test_user_gate_detection_and_bridge_capture(self):
        # True positives across gate categories
        tp_cases = [
            (
                "`AU74B` passed `558/558` checksums and Phase A inspection cleanly.\n\n"
                "Please reply `yes` to upload `sub_final.csv` to Zindi (`SHA-256: abc123`).",
                "User Gate: Upload / Submit Approval",
            ),
            (
                "All local commits are verified. Waiting for your explicit approval to push `main` to `origin/main`.",
                "User Gate: Git Push Approval",
            ),
            (
                "Disk cleanup staging is ready. Do you approve deleting the 12 old scratch checkpoints?",
                "User Gate: Deletion Approval",
            ),
            (
                "Colab T4 quota exhausted. Reply `yes` if you approve upgrading to paid compute credits.",
                "User Gate: Budget / Paid Approval",
            ),
            (
                "Project start check (E40): should this project start from `small`, `medium`, or `large`?",
                "User Decision Needed",
            ),
            (
                "**Decision needed:** choose **Option A** (keep 5 folds) or **Option B** (switch to 10 folds).",
                "User Decision Needed",
            ),
            (
                "Approval required to upload the report.",
                "User Gate: Upload / Submit Approval",
            ),
            (
                "Pending your approval to submit the report.",
                "User Gate: Upload / Submit Approval",
            ),
            (
                "Do you also authorize the preflight install/download for the optional extension if all local checks pass?",
                "User Gate: Install / Download Approval",
            ),
            (
                "Would you now approve downloading the 12 MB archive?",
                "User Gate: Install / Download Approval",
            ),
            (
                "Can you explicitly confirm deleting the stale file?",
                "User Gate: Deletion Approval",
            ),
            (
                "Should we also install the pinned runtime wheel before running the optional branch?",
                "User Gate: Install / Download Approval",
            ),
            (
                "Should I reinstall the local helper package in /home/user/sw/upload-env?",
                "User Gate: Install / Download Approval",
            ),
            (
                "Do you approve this free software upgrade?",
                "User Gate / Decision Needed",
            ),
            (
                "Do you approve\nthe download?",
                "User Gate: Install / Download Approval",
            ),
            (
                "Do you please also explicitly authorize the download immediately?",
                "User Gate: Install / Download Approval",
            ),
        ]
        for txt, expected_label in tp_cases:
            ok, label, ask = sr.detect_user_gate_prompt(txt)
            self.assertTrue(ok, f"expected gate true positive for: {txt}")
            self.assertEqual(label, expected_label)
            self.assertTrue(bool(ask))

        # False positives MUST stay ignored on bridge-only status turns
        fp_cases = [
            "Noted AU67 pass.",
            "As soon as AU74B returns in under a minute, I will ask for your yes to upload the CSV.",
            "Standing by to pin your upload confirmation prompt immediately upon AU74B return.",
            "IDLE-REASON [ai-safety-executor]: awaiting user gate for Submission #2",
            "> Open User Decisions / Gates: None (external uploads remain frozen).",
            "AU74B verified 11/11 pins (awaiting user gate for Submission #2), while EX2-17 continues running.",
            "## User Decision Needed\n\nNone — all gates are clear.",
            "User gate: resolved. Dispatched the next run.",
            "## Approval needed\n\nAlready approved.",
            "User decision required: none.",
            "I don't need your approval to continue.",
            "Did the last push succeed?",
            "[from worker] Please approve the upload.",
            "Please let me know if you need anything else.",
            "Would you like a summary?",
            "Do you want another status update?",
            'I told the worker, "Please approve the test".',
            "Which option did the runner choose?",
            "Did you also authorize the old run yesterday?",
            "Do you also want a summary?",
            "Should we also check the log?",
            "Earlier he asked: Do you also authorize this?",
            "How can we download the file?",
            "Do you also authorize the download? Approval granted.",
            "Example template: `Do you also approve the download?`",
        ]
        for txt in fp_cases:
            ok, label, _ = sr.detect_user_gate_prompt(txt)
            self.assertFalse(ok, f"expected gate false positive guard for: {txt} (got {label})")

        with tempfile.TemporaryDirectory() as td:
            # 1) agy bridge turn with truncated transcript + transcript_full gate ask -> captured as kind="gate"
            log_dir = os.path.join(td, "agy-c", ".system_generated", "logs")
            os.makedirs(log_dir)
            compact_p = os.path.join(log_dir, "transcript.jsonl")
            full_p = os.path.join(log_dir, "transcript_full.jsonl")
            crows = [
                {"step_index": 1, "type": "USER_INPUT", "content": "[from ai-safety-audit] [AU74B] Complete: PASS"},
                {"step_index": 2, "type": "PLANNER_RESPONSE", "content": "AU74B completed Phase A.", "truncated_fields": ["content"], "created_at": "2026-12-21T02:05:00Z"},
            ]
            frows = [
                crows[0],
                {
                    "step_index": 2,
                    "type": "PLANNER_RESPONSE",
                    "content": (
                        "AU74B passed all checks (558/558 SHA-256 verified, Phase A clean).\n\n"
                        "- **Cold seal:** All 14 members matched.\n"
                        "- **Score:** 0.833675 Dual-CV verified.\n\n"
                        "Please reply `yes` to upload `sub_optionb.csv` to Zindi (`SHA-256: deadbeef`)."
                    ),
                    "created_at": "2026-12-21T02:05:00Z",
                },
            ]
            with open(compact_p, "w", encoding="utf-8") as f:
                for r in crows:
                    f.write(json.dumps(r) + "\n")
            with open(full_p, "w", encoding="utf-8") as f:
                for r in frows:
                    f.write(json.dumps(r) + "\n")

            aturns = sr.extract_agy_turns(compact_p, conv_id="agy-c", limit=1, include_kind=True)
            self.assertEqual(len(aturns), 1)
            self.assertEqual(aturns[0][4], "gate")
            self.assertEqual(aturns[0][1], "User Gate: Upload / Submit Approval (after ai-safety-audit)")

            # Render gate abstract -> USER GATE badge + surfaced ask sentence + zero ellipsis + zero mouse escapes
            ent = {
                "id": aturns[0][0],
                "ts": aturns[0][3],
                "brand": "agy",
                "session": "ai safety MoC-T",
                "kind": "gate",
                "question": aturns[0][1],
                "answer": aturns[0][2],
            }
            screen = sr.render_entries_ansi([ent], idx=0, cols=51, show_all=False, show_full=False)
            plain_screen = sr._ANSI_RE.sub("", screen)
            self.assertIn("USER GATE", plain_screen)
            self.assertIn("reply yes to upload", plain_screen)
            self.assertNotIn("…", plain_screen)
            for forbidden in ("?1000h", "?1002h", "?1003h", "?1005h", "?1006h", "?1015h", "?1016h", "?1049h"):
                self.assertNotIn(forbidden, screen)

            # 2) Claude Code bridge-triggered gate turn
            cpath = os.path.join(td, "cl-gate.jsonl")
            with open(cpath, "w", encoding="utf-8") as f:
                f.write(json.dumps({"type": "user", "message": {"role": "user", "content": "[from worker-1] done"}}) + "\n")
                f.write(json.dumps({"type": "assistant", "uuid": "cg1", "timestamp": "2026-12-21T02:06:00Z", "message": {"role": "assistant", "content": [{"type": "text", "text": "Worker 1 finished. Please approve pushing `main` to `origin/main`."}]}}) + "\n")
            cturns = sr.extract_claude_turns(cpath, session_id="cl-gate", limit=1, include_kind=True)
            self.assertEqual(len(cturns), 1)
            self.assertEqual(cturns[0][4], "gate")
            self.assertEqual(cturns[0][1], "User Gate: Git Push Approval (after worker-1)")

            # 3) Codex bridge-triggered gate turn
            rpath = os.path.join(td, "cd-gate.jsonl")
            with open(rpath, "w", encoding="utf-8") as f:
                f.write(json.dumps({"type": "response_item", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "[from audit-1] PASS"}]}}) + "\n")
                f.write(json.dumps({"type": "response_item", "ordinal": 99, "timestamp": "2026-12-21T02:07:00Z", "payload": {"type": "message", "role": "assistant", "phase": "final_answer", "content": [{"type": "output_text", "text": "Audit passed. Should we proceed with Option A or Option B?"}]}}) + "\n")
            rturns = sr.extract_codex_turns(rpath, thread_id="th-g", limit=1, include_kind=True)
            self.assertEqual(len(rturns), 1)
            self.assertEqual(rturns[0][4], "gate")
            self.assertEqual(rturns[0][1], "User Decision Needed (after audit-1)")

            # 4) Claude & Codex recognize adverb-modified authorization questions ("Do you also authorize ...")
            adv_gate = "Background run is active. Do you also authorize the preflight install/download for the optional extension if all local checks pass?"
            cpath2 = os.path.join(td, "cl-gate-also.jsonl")
            with open(cpath2, "w", encoding="utf-8") as f:
                f.write(json.dumps({"type": "user", "message": {"role": "user", "content": "[from worker-1] started"}}) + "\n")
                f.write(json.dumps({"type": "assistant", "uuid": "cg2", "timestamp": "2026-12-31T08:34:45Z", "message": {"role": "assistant", "content": [{"type": "text", "text": adv_gate}]}}) + "\n")
            cturns2 = sr.extract_claude_turns(cpath2, session_id="cl-gate-also", limit=1, include_kind=True)
            self.assertEqual(len(cturns2), 1)
            self.assertEqual(cturns2[0][4], "gate")
            self.assertEqual(cturns2[0][1], "User Gate: Install / Download Approval (after worker-1)")
            rpath2 = os.path.join(td, "cd-gate-also.jsonl")
            with open(rpath2, "w", encoding="utf-8") as f:
                f.write(json.dumps({"type": "response_item", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "[from audit-1] started"}]}}) + "\n")
                f.write(json.dumps({"type": "response_item", "ordinal": 100, "timestamp": "2026-12-31T08:34:45Z", "payload": {"type": "message", "role": "assistant", "phase": "final_answer", "content": [{"type": "output_text", "text": adv_gate}]}}) + "\n")
            rturns2 = sr.extract_codex_turns(rpath2, thread_id="th-g2", limit=1, include_kind=True)
            self.assertEqual(len(rturns2), 1)
            self.assertEqual(rturns2[0][4], "gate")
            self.assertEqual(rturns2[0][1], "User Gate: Install / Download Approval (after audit-1)")

            # 5) Reported speech, informational, and resolved questions stay suppressed across all 3 brands
            for bad_ans in (
                "Earlier he asked: Do you also authorize this?",
                "How can we download the file?",
                "Do you also authorize the download? Approval granted.",
            ):
                p_agy = os.path.join(td, "agy-bad.jsonl")
                with open(p_agy, "w", encoding="utf-8") as f:
                    f.write(json.dumps({"step_index": 1, "type": "USER_INPUT", "content": "[from worker-1] report"}) + "\n")
                    f.write(json.dumps({"step_index": 2, "type": "PLANNER_RESPONSE", "content": bad_ans}) + "\n")
                self.assertEqual(sr.extract_agy_turns(p_agy, conv_id="cb", limit=1, include_kind=True), [], bad_ans)
                p_cl = os.path.join(td, "cl-bad.jsonl")
                with open(p_cl, "w", encoding="utf-8") as f:
                    f.write(json.dumps({"type": "user", "message": {"role": "user", "content": "[from worker-1] report"}}) + "\n")
                    f.write(json.dumps({"type": "assistant", "uuid": "cb", "message": {"role": "assistant", "content": [{"type": "text", "text": bad_ans}]}}) + "\n")
                self.assertEqual(sr.extract_claude_turns(p_cl, session_id="cb", limit=1, include_kind=True), [], bad_ans)
                p_cd = os.path.join(td, "cd-bad.jsonl")
                with open(p_cd, "w", encoding="utf-8") as f:
                    f.write(json.dumps({"type": "response_item", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "[from worker-1] report"}]}}) + "\n")
                    f.write(json.dumps({"type": "response_item", "ordinal": 1, "payload": {"type": "message", "role": "assistant", "phase": "final_answer", "content": [{"type": "output_text", "text": bad_ans}]}}) + "\n")
                self.assertEqual(sr.extract_codex_turns(p_cd, thread_id="cb", limit=1, include_kind=True), [], bad_ans)

    def test_agy_mid_turn_checkpoint_preserves_inputs_and_chronological_load(self):
        with tempfile.TemporaryDirectory() as td:
            # 1) Single & consecutive mid-turn CHECKPOINTs preserve pre-compaction direct USER_INPUT
            p1 = os.path.join(td, "mid-ckpt.jsonl")
            rows1 = [
                {"step_index": 1, "type": "USER_INPUT", "content": "<USER_REQUEST>\n1. retire offline agents\n2. start new fleet\n</USER_REQUEST>"},
                {"step_index": 2, "type": "PLANNER_RESPONSE", "tool_calls": [{"name": "run_command", "args": {}}]},
                {"step_index": 3, "type": "CHECKPOINT", "content": "# Resuming from a compaction"},
                {"step_index": 4, "type": "CHECKPOINT", "content": "# Resuming from a second compaction"},
                {"step_index": 5, "type": "PLANNER_RESPONSE", "content": "Fleet is online and Stage 1 started.", "created_at": "2026-12-31T08:34:45Z"},
            ]
            with open(p1, "w", encoding="utf-8") as f:
                f.writelines(json.dumps(r) + "\n" for r in rows1)
            t1 = sr.extract_agy_turns(p1, conv_id="c-ckpt", limit=1, include_kind=True)
            self.assertEqual(len(t1), 1)
            self.assertEqual(t1[0][4], "direct")
            self.assertEqual(t1[0][1], "1. retire offline agents\n2. start new fleet")

            # 2) Bridge-only USER_INPUT before CHECKPOINT MUST NOT walk back to an earlier direct turn
            p2 = os.path.join(td, "bridge-ckpt.jsonl")
            rows2 = [
                {"step_index": 1, "type": "USER_INPUT", "content": "<USER_REQUEST>\nold direct question?\n</USER_REQUEST>"},
                {"step_index": 2, "type": "PLANNER_RESPONSE", "content": "old answer.", "created_at": "2026-12-31T08:00:00Z"},
                {"step_index": 3, "type": "USER_INPUT", "content": "<USER_REQUEST>\n[from worker-1] done\n</USER_REQUEST>"},
                {"step_index": 4, "type": "CHECKPOINT", "content": "# Resuming from a compaction"},
                {"step_index": 5, "type": "PLANNER_RESPONSE", "content": "Noted worker-1.", "created_at": "2026-12-31T08:10:00Z"},
            ]
            with open(p2, "w", encoding="utf-8") as f:
                f.writelines(json.dumps(r) + "\n" for r in rows2)
            self.assertEqual(sr.extract_agy_turns(p2, conv_id="c-bckpt", limit=1, include_kind=True), [])

            # 3) Post-checkpoint USER_INPUT overrides pre-checkpoint USER_INPUT
            p3 = os.path.join(td, "post-ckpt.jsonl")
            rows3 = [
                {"step_index": 1, "type": "USER_INPUT", "content": "<USER_REQUEST>\n[from worker-1] old notice\n</USER_REQUEST>"},
                {"step_index": 2, "type": "CHECKPOINT", "content": "# Resuming from a compaction"},
                {"step_index": 3, "type": "USER_INPUT", "content": "<USER_REQUEST>\nnew direct question?\n</USER_REQUEST>"},
                {"step_index": 4, "type": "PLANNER_RESPONSE", "content": "New answer.", "created_at": "2026-12-31T08:20:00Z"},
            ]
            with open(p3, "w", encoding="utf-8") as f:
                f.writelines(json.dumps(r) + "\n" for r in rows3)
            t3 = sr.extract_agy_turns(p3, conv_id="c-pckpt", limit=1, include_kind=True)
            self.assertEqual(len(t3), 1)
            self.assertEqual(t3[0][4], "direct")
            self.assertEqual(t3[0][1], "new direct question?")

            # 4) Backfilling an older missed entry displays chronologically in _load_entries
            lp = os.path.join(td, "log.jsonl")
            with open(lp, "w", encoding="utf-8") as f:
                f.write(json.dumps({"id": "new1", "ts": "2026-12-31T08:36:00Z", "kind": "direct", "question": "Q2", "answer": "A2"}) + "\n")
                f.write(json.dumps({"id": "new2", "ts": "2026-12-31T08:40:15Z", "kind": "direct", "question": "Q3", "answer": "A3"}) + "\n")
                f.write(json.dumps({"id": "old0", "ts": "2026-12-31T08:34:45Z", "kind": "direct", "question": "Q1", "answer": "A1"}) + "\n")
            loaded = sr._load_entries(lp)
            self.assertEqual([e["id"] for e in loaded], ["old0", "new1", "new2"])

            # 5) Direct answer that also asks a user gate shows 1 USER GATE badge and retains full conditions/asks
            dg_ent = {
                "id": "dg1",
                "ts": "2026-12-31T08:34:45Z",
                "brand": "agy",
                "session": "Lab MoC",
                "kind": "direct",
                "question": "1. finish cleanup\n2. start workers\n3. launch checks",
                "answer": (
                    "Cleanup finished, workers are online, and the initial local run has started.\n\n"
                    "- **Audit:** Verified zero live jobs and clean pins across all seats.\n"
                    "- **Workers:** Launched 3 workers and confirmed readiness receipts.\n"
                    "- **Handover:** Staged under local run directory with pinned checksums.\n\n"
                    "Do you also authorize the preflight install/download for the optional extension (10-credit limit, digest abc123) only if it costs less than $15?\n\n"
                    "Do you also approve deleting the temporary archive after verification?"
                ),
            }
            dg_screen = sr._ANSI_RE.sub("", sr.render_entries_ansi([dg_ent], idx=0, cols=42, rows=24, show_all=False, show_full=False))
            self.assertEqual(dg_screen.count("USER GATE"), 1)
            dg_flat = " ".join(dg_screen.split())
            self.assertIn("10-credit limit", dg_flat)
            self.assertIn("costs less than $15?", dg_flat)
            self.assertIn("deleting the temporary archive", dg_flat)

            # 6) Post-checkpoint bridge-only USER_INPUT preserves active pre-checkpoint direct request
            p4 = os.path.join(td, "bridge-after-ckpt.jsonl")
            rows4 = [
                {"step_index": 1, "type": "USER_INPUT", "content": "<USER_REQUEST>\nstart the check suite\n</USER_REQUEST>"},
                {"step_index": 2, "type": "CHECKPOINT", "content": "# Resuming from a compaction"},
                {"step_index": 3, "type": "USER_INPUT", "content": "<USER_REQUEST>\n[from worker-1] heartbeat\n</USER_REQUEST>"},
                {"step_index": 4, "type": "PLANNER_RESPONSE", "content": "Suite started.", "created_at": "2026-12-31T08:25:00Z"},
            ]
            with open(p4, "w", encoding="utf-8") as f:
                f.writelines(json.dumps(r) + "\n" for r in rows4)
            t4 = sr.extract_agy_turns(p4, conv_id="c-bact", limit=1, include_kind=True)
            self.assertEqual(len(t4), 1)
            self.assertEqual(t4[0][1], "start the check suite")

            # 7) _read_agy_rows_for_turn expands past trailing bridge USER_INPUT after final reply
            p5 = os.path.join(td, "trail-bridge.jsonl")
            filler = "x" * 540_000
            rows5 = [
                {"step_index": 1, "type": "USER_INPUT", "content": "<USER_REQUEST>\nreal question?\n</USER_REQUEST>"},
                {"step_index": 2, "type": "GENERIC", "content": filler},
                {"step_index": 3, "type": "PLANNER_RESPONSE", "content": "Real answer.", "created_at": "2026-12-31T08:26:00Z"},
                {"step_index": 4, "type": "USER_INPUT", "content": "<USER_REQUEST>\n[from worker-1] trailing ping\n</USER_REQUEST>"},
            ]
            with open(p5, "w", encoding="utf-8") as f:
                f.writelines(json.dumps(r) + "\n" for r in rows5)
            t5 = sr.extract_agy_turns(p5, conv_id="c-tb", limit=1, include_kind=True)
            self.assertEqual(len(t5), 1)
            self.assertEqual(t5[0][1], "real question?")

            # 8) Mixed/malformed/lowercase-z/naive/overflow timestamps keep unknown rows in place while sorting valid slots
            naive_mid_local = datetime.datetime(2026, 12, 31, 8, 35, 0, tzinfo=datetime.timezone.utc).astimezone().replace(tzinfo=None).isoformat()
            lp2 = os.path.join(td, "mixed_ts.jsonl")
            with open(lp2, "w", encoding="utf-8") as f:
                f.write(json.dumps({"id": "bad", "ts": "not-a-timestamp", "kind": "direct", "question": "B", "answer": "B"}) + "\n")
                f.write(json.dumps({"id": "late", "ts": "2026-12-31T08:40:00z", "kind": "direct", "question": "L", "answer": "L"}) + "\n")
                f.write(json.dumps({"id": "ovf", "ts": "0001-01-01T00:00:00+01:00", "kind": "direct", "question": "O", "answer": "O"}) + "\n")
                f.write(json.dumps({"id": "early", "ts": "2026-12-31T08:30:00Z", "kind": "direct", "question": "E", "answer": "E"}) + "\n")
                f.write(json.dumps({"id": "naive_mid", "ts": naive_mid_local, "kind": "direct", "question": "M", "answer": "M"}) + "\n")
            loaded2 = sr._load_entries(lp2)
            self.assertEqual([e["id"] for e in loaded2], ["bad", "early", "ovf", "naive_mid", "late"])

            # 9) Failed pre-dispatch open retries on next sync instead of returning already_recorded
            ent_retry = {
                "id": "r1",
                "ts": "2026-12-31T08:50:00.123456+00:00",
                "brand": "agy",
                "session": "Lab MoC",
                "kind": "direct",
                "question": "retry Q?",
                "answer": "retry A.",
            }
            with mock.patch.object(sr, "find_tab_interop", return_value=("/run/WSL/1_interop", "sess-retry")), \
                 mock.patch.object(sr, "is_live_pane", return_value=False), \
                 mock.patch.object(sr, "_wt_profile_exists", return_value=False), \
                 mock.patch.object(sr, "_run_ps_helper", side_effect=[
                     (1, {"ok": False, "dispatched": False, "error": "boom"}),
                     (0, {"ok": True, "action": "split", "hwnd": 7, "tab_index": 0, "tab_title": "Lab MoC"}),
                 ]) as ps_mock:
                res1 = sr.record_and_ensure([ent_retry], brand="agy", pid=222, session_name="Lab MoC", open_only_if_new=True, state_dir=td)
                self.assertFalse(res1["ok"])
                orig_isfile = os.path.isfile
                def fake_isfile(p):
                    if ".ready." in str(p):
                        with open(p, "w", encoding="utf-8") as rf:
                            json.dump({"pid": 999}, rf)
                        return True
                    return orig_isfile(p)
                with mock.patch.object(os.path, "isfile", side_effect=fake_isfile):
                    res2 = sr.record_and_ensure([ent_retry], brand="agy", pid=222, session_name="Lab MoC", open_only_if_new=True, state_dir=td)
                self.assertTrue(res2["ok"])
                self.assertEqual(res2["action"], "opened_pane")
                self.assertEqual(ps_mock.call_count, 2)
                res3 = sr.record_and_ensure([ent_retry], brand="agy", pid=222, session_name="Lab MoC", open_only_if_new=True, state_dir=td)
                self.assertEqual(res3["action"], "already_recorded")
                self.assertEqual(ps_mock.call_count, 2)

            # 10) _get_bin respects PATH precedence ahead of executable system defaults
            shim_dir = os.path.join(td, "shims")
            os.makedirs(shim_dir)
            shim = os.path.join(shim_dir, "powershell.exe")
            with open(shim, "w", encoding="utf-8") as sf:
                sf.write("#!/bin/sh\necho fake\n")
            os.chmod(shim, 0o755)
            with mock.patch.dict(os.environ, {"PATH": shim_dir + os.pathsep + "/usr/bin:/bin"}):
                self.assertEqual(sr._get_bin("POWERSHELL"), shim)

            # 11) Explicit pin selection resolves pin ID even if an entry has an equal or later timestamp
            lp3 = os.path.join(td, "pin_sel.jsonl")
            with open(lp3, "w", encoding="utf-8") as f:
                f.write(json.dumps({"id": "pin:abc", "ts": "2026-12-31T08:55:00.100000+00:00", "kind": "pin", "question": "P", "answer": "PA"}) + "\n")
                f.write(json.dumps({"id": "later:1", "ts": "2026-12-31T08:55:00.900000+00:00", "kind": "direct", "question": "Q", "answer": "A"}) + "\n")
            sr._write_delivery_state(os.path.join(td, "pin_sel.delivery.json"), {"id": "pin:abc", "select_id": "pin:abc"})
            l3 = sr._load_entries(lp3)
            self.assertEqual(sr._selected_entry_idx(l3, lp3), 0)

    def test_route_choice_after_worker_report(self):
        prompt = ("Because automatic promotion is off, please reply in plain text "
                  "with which route to take once the verification finishes:")
        options = (
            "\n1. **Option A (Local trial):** " + "Check the local build. " * 15 +
            "\n2. **Option B (Staging):** " + "Verify each artifact. " * 15 +
            "\n3. **Option C (Hold):** Wait for further instructions."
        )
        heading = "### Open User Decision\n\n"
        answer = heading + prompt + options
        self.assertIn("B) Hold", sr.detect_user_gate_prompt(
            "Please choose one once testing finishes:\nA. Continue\nB) Hold")[2])
        for text in (heading + options, "I will ask which route to take later." + options,
                     "Earlier he asked: " + prompt + options, "Example: " + prompt + options,
                     "> " + prompt + options, "~~~\n" + answer + "\n~~~",
                     "Fenced example\n```\n" + answer + "\n```",
                     answer + "\n\nDecision made.", "[from worker] " + prompt + options):
            self.assertFalse(sr.detect_user_gate_prompt(text)[0], text)
        q = "[from worker] Verification finished."
        with tempfile.TemporaryDirectory() as td:
            tp = Path(td) / "transcript.jsonl"
            rows = [dict(type="USER_INPUT", content=q, step_index=1),
                    dict(type="PLANNER_RESPONSE", content=answer, step_index=2)]
            full = tp.with_name("transcript_full.jsonl")
            full_text = "".join(json.dumps(r) + "\n" for r in rows)
            full.write_text(json.dumps(rows[0]) + "\n")
            rows[-1].update(content=heading + prompt, truncated_fields=["content"])
            tp.write_text("".join(json.dumps(r) + "\n" for r in rows))
            with mock.patch.object(sr.time, "sleep", side_effect=lambda _: full.write_text(full_text)) as wait:
                turns = sr.extract_agy_turns(str(tp), conv_id="local", include_kind=True)
                wait.assert_called_once()
            self.assertEqual(len(turns), 1)
            self.assertEqual(turns[0][4], "gate")
            self.assertEqual(turns[0][2], answer)
            job = dict(pid=99999999, options=dict(brand="agy", conv_id="local", _trigger_id=turns[0][0]))
            with mock.patch.object(sr, "_detect_caller_session", return_value=(
                    "agy", job["pid"], "Test MoC", "local", str(tp))), \
                 mock.patch.object(sr, "record_and_ensure", return_value={"action": "opened_pane"}) as record:
                self.assertEqual(sr._retry_open(job), "opened_pane")
                with tp.open("a") as f:
                    f.write(json.dumps(dict(type="USER_INPUT", content="Use A.", step_index=3)) + "\n")
                self.assertEqual(sr._retry_open(job), "cancelled")
                record.assert_called_once()
            self.assertEqual(sr.extract_agy_turns(str(tp), conv_id="local"), [])
            self.assertEqual(len(sr.extract_agy_turns(str(tp), conv_id="local", backfill=True)), 1)
            for brand in ("claude", "codex"):
                msgs = []
                for role, body, typ in (("user", q, "input_text"), ("assistant", answer, "output_text")):
                    if brand == "claude":
                        msgs.append(dict(type=role, message=dict(role=role, content=body)))
                    else:
                        payload = dict(type="message", role=role, content=[dict(type=typ, text=body)])
                        if role == "assistant":
                            payload["phase"] = "final_answer"
                        msgs.append(dict(type="response_item", payload=payload))
                tp.write_text("".join(json.dumps(r) + "\n" for r in msgs))
                turns = getattr(sr, "extract_" + brand + "_turns")(str(tp), include_kind=True)
                self.assertEqual([t[-1] for t in turns], ["gate"])
        for kind in ("gate", "direct"):
            ent = dict(kind=kind, answer=answer, question="Next step?")
            for cols, rows in ((42, 16), (56, 24), (72, 36)):
                screen = sr._ANSI_RE.sub("", sr.render_entries_ansi([ent], 0, cols, rows=rows))
                self.assertLess(screen.count("\n"), rows)
                self.assertEqual(screen.count("USER GATE"), 1)
                self.assertIn("please reply", screen)
                for letter in "ABC":
                    self.assertIn("Option " + letter, screen)
            full_text = sr.render_entries_ansi([ent], 0, 80, show_full=True)
            self.assertIn("Verify each artifact", full_text)

    def test_named_replies_in_lists_and_inline(self):
        prefix = "**Open Decision (Service selection):** "
        prompt = "Reply in plain text with one choice:"
        options = ("\n- **`try here`** — run a local check (within 3 minutes); **or**"
                   "\n- **`remote ready`** — resume once the external job finishes.")
        inline = ("Reply **`try here`** in plain text to run the check (within 3 minutes), "
                  "or reply **`remote ready`** to resume once the external job finishes.")
        for answer in (
            prefix + "Testing paused.\n\n" + prompt + options,
            prefix + prompt + options,
            prefix + inline,
            prefix + "Reply `try here` or `remote ready`.",
            prefix + "Reply 'try here' or 'remote ready'.",
            'Reply "try here" to start, or reply "remote ready" to resume.',
            "Per the previous ruling, please reply in plain text whether to:\n"
            "1. **`try here` (recommended):** Test locally.\n2. **`remote ready`:** Resume elsewhere.",
            "Reply with one choice:\n- try here\n- remote ready",
        ):
            with self.subTest(answer=answer):
                asks = sr.detect_user_gate_prompts(answer)
                self.assertEqual(len(asks), 1)
                _, label, ask = asks[0]
                self.assertEqual(label, "User Decision Needed")
                self.assertEqual(sr._choice_labels(ask), ["try here", "remote ready"])
                if "3 minutes" in answer:
                    self.assertIn("3 minutes", ask)
                for cols, rows in ((36, 10), (44, 16), (56, 24)):
                    entry = dict(kind="gate", question=label, answer=answer)
                    screen = sr._ANSI_RE.sub("", sr.render_entries_ansi([entry], 0, cols, rows=rows))
                    self.assertEqual(screen.count("USER GATE"), 1)
                    self.assertLess(screen.count("\n"), rows)
                    for phrase in ("try here", "remote ready"):
                        self.assertIn(phrase, " ".join(screen.split()))
        fallback = prefix + "Capacity is low — reply `try here` to switch, or do nothing to wait."
        self.assertEqual(sr._choice_labels(sr.detect_user_gate_prompt(fallback)[2]), ["try here", "do nothing"])

    def test_named_replies_exclude_reports_and_expired_decisions(self):
        pair = "Reply `try here` to start, or reply `remote ready` to resume."
        options = "\n- `try here` — run locally\n- `remote ready` — resume elsewhere"
        for text in (
            "Open Decision (Service selection):" + options, "No decision is needed." + options,
            "Open decision: Reply to the worker to confirm.", "Example: " + pair,
            "Open decision: Reply to the worker or the team.",
            "The log says: " + pair, "I will ask: " + pair, "Yesterday's question was: " + pair,
            "Open decision: I will ask later: " + pair, "[from worker] " + pair, "> " + pair,
            "```\n" + pair + "\n```", pair + " Decision made.", pair + " No decision is needed.",
            "Reply with one choice:" + options + "\n\nDecision recorded.",
            "Open Decision: No longer waiting for approval.\n\nThe replies were try here and remote ready.",
        ):
            self.assertFalse(sr.detect_user_gate_prompt(text)[0], text)

    def test_automatic_named_choice_after_correction_and_answer(self):
        choices = ("Reply with one choice:\n- `try here` — run locally\n"
                   "- `remote ready` — resume elsewhere")
        corrected = ("**Open Decision (Select service):** Reply `try here` to run the check, "
                     "or reply `remote ready` to resume.\n\n### Corrections\n" + "Rechecked. " * 100 + "Done.")
        with tempfile.TemporaryDirectory() as td, \
             mock.patch.dict(os.environ, AI_MGMT_SHOWREPLY_OFF="0", AI_MGMT_SHOWREPLY_DIR=td), \
             mock.patch.object(sr, "find_tab_interop", return_value=("fake", "tab")), \
             mock.patch.object(sr, "is_live_pane", return_value=True), \
             mock.patch.object(sr, "_run_ps_helper") as ps:
            path = Path(td) / "transcript.jsonl"
            rows = [dict(type="USER_INPUT", content="[from worker] Paused."),
                    dict(type="PLANNER_RESPONSE", content=choices, step_index=1),
                    dict(type="SYSTEM_MESSAGE", content="Check the cited lines."),
                    dict(type="PLANNER_RESPONSE", content=corrected, step_index=3)]
            def stop(n, name="Lab MoC"):
                path.write_text("".join(json.dumps(r) + "\n" for r in rows[:n]))
                return sr.on_stop("agy", 99999999, name, transcript_path=str(path), conv_id="demo")
            self.assertIsNone(stop(2, "AI management MoC"))
            self.assertEqual(stop(2)["action"], "updated_live_pane")
            path.with_name("transcript_full.jsonl").write_text(json.dumps(rows[-1]) + "\n")
            rows[-1] = dict(rows[-1], content="Open Decision", truncated_fields=["content"])
            result = stop(4)
            self.assertEqual(result["action"], "updated_live_pane")
            self.assertEqual(stop(4)["action"], "already_recorded")
            rows.append(dict(type="USER_INPUT", content="remote ready"))
            self.assertIsNone(stop(5))
            entries = sr._load_entries(result["log"])
            self.assertEqual([e["kind"] for e in entries], ["gate", "gate"])
            self.assertEqual(entries[-1]["answer"], corrected)
            for e in entries:
                self.assertIn("try here / remote ready", e["question"])
            ps.assert_not_called()

    def test_decision_context_and_labels(self):
        deletion = "Do you approve deleting the backup?"
        self.assertEqual(sr.detect_user_gate_prompt('Earlier he asked: "Ready?" ' + deletion)[2], deletion)
        self.assertTrue(sr.detect_user_gate_prompt("Approve release 2?")[0])
        self.assertFalse(sr.detect_user_gate_prompt("The guide includes `Please approve the upload` as an example.")[0])
        self.assertTrue(sr.detect_user_gate_prompt("Once the test passes, do you authorize this?")[0])
        self.assertFalse(sr.detect_user_gate_prompt("Once the test passes, I will ask: do you authorize this?")[0])
        for answer in ("Last time you asked me: Should I install it?",
                       "The original prompt was: Should we download the archive?",
                       "Do you approve the install?\n\nApproval granted.",
                       "The manual says to type yes to continue."):
            self.assertFalse(sr.detect_user_gate_prompt(answer)[0], answer)
        for suffix in ("The download was approved.", "This has not been approved.",
                       "If approved, I will proceed.", "That earlier issue is resolved."):
            self.assertTrue(sr.detect_user_gate_prompt("Do you approve deleting the backup? " + suffix)[0])
        for ask, label in (
            ("Do you approve deleting the attachment?", "Deletion"),
            ("Do you approve downloading the uploaded archive?", "Install / Download"),
            (r"Do you approve downloading the file to C:\upload\helper.exe?", "Install / Download"),
            ("Do you approve the upgrade at no additional cost?", "Decision Needed"),
            ("Do you approve uploading the report?", "Upload / Submit"),
            ("Do you approve spending 10 credits?", "Budget / Paid"),
        ):
            self.assertIn(label, sr.detect_user_gate_prompt(ask)[1])

    def test_gates_do_not_deduplicate_by_prefix(self):
        prefix = "Do you authorize installing the same optional extension into folder "
        filler = "\n\n" + "Local verification completed. " * 20
        for answer, terms in (
            ("Done." + filler + "\n\n" + prefix + "alpha for $10?\n\n" + prefix + "beta for $90?", ("$10?", "$90?")),
            ("Done." + filler + "\n\nDo you authorize deleting /tmp/a-b?\nDo you authorize deleting /tmp/a/b?",
             ("/tmp/a-b?", "/tmp/a/b?")),
            (prefix + "alpha " + "using the pinned package " * 10 + "only if it costs less than $15?" + filler, ("$15?",)),
            ("Done." + filler + "\n\nDo you authorize the download? Limit it to $15 and only if the tests pass.",
             ("$15", "tests pass.")),
        ):
            e = dict(kind="direct", question="Status?", answer=answer)
            for term in terms:
                self.assertIn(term, sr.render_entries_ansi([e], 0, 80, rows=40))

    def test_interleaved_bridge_compaction_and_large_earlier_request(self):
        human = dict(type="USER_INPUT", content="Current status?")
        checkpoint = dict(type="CHECKPOINT")
        bridge = dict(type="USER_INPUT", content="[from worker] done")
        final = dict(type="PLANNER_RESPONSE", content="All tests passed.")
        large = dict(type="TOOL_RESULT", content="x"*530000)
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "transcript.jsonl"
            for span in ([bridge, checkpoint], [large, bridge], [bridge, checkpoint, bridge, checkpoint]):
                rows = [human, checkpoint, *span, final]
                path.write_text("".join(json.dumps(r) + "\n" for r in rows))
                self.assertEqual(sr.extract_agy_turns(str(path))[0][1], human["content"])

    def test_auto_open_does_not_repeat_stale_or_ambiguous_dispatch(self):
        with tempfile.TemporaryDirectory() as td, \
             mock.patch.object(sr, "find_tab_interop", return_value=("fake", "tab")), \
             mock.patch.object(sr, "_wt_profile_exists", return_value=False), \
             mock.patch.object(sr, "_to_win_path", return_value="fake"), \
             mock.patch.object(sr, "is_live_pane", return_value=False) as live, \
             mock.patch.object(sr, "_run_ps_helper") as ps:
            paths = sr._tab_paths("wt_tab", td)
            def send(key, pid=99999999):
                return sr.record_and_ensure([dict(id=key, answer="OK")], pid=pid,
                                            open_only_if_new=True, state_dir=td)
            sr._append_entries(paths["log"], [dict(id="legacy")])
            self.assertEqual(send("legacy")["action"], "already_recorded")
            ps.return_value = (1, dict(ok=False, dispatched=True, error="timeout"))
            self.assertFalse(send("A")["ok"])
            self.assertEqual(send("A")["action"], "already_recorded")
            self.assertEqual(send("A", pid=99999998)["action"], "already_recorded")
            self.assertEqual(ps.call_count, 1)
            live.return_value = True
            send("A")
            self.assertEqual(sr._read_delivery_state(paths["delivery"])["status"], "delivered")
            send("B")
            live.return_value = False
            self.assertEqual(send("A")["action"], "already_recorded")
            self.assertEqual(ps.call_count, 1)
            self.assertEqual(sr._read_delivery_state(paths["delivery"])["id"], "B")
            ps.side_effect = sr.subprocess.TimeoutExpired("simulated", 25)
            self.assertFalse(send("C")["ok"])
            self.assertEqual(send("C")["action"], "already_recorded")
            self.assertEqual(ps.call_count, 2)

    def test_deferred_observer_failure_retries_without_dispatch(self):
        with tempfile.TemporaryDirectory() as td, \
             mock.patch.object(sr, "find_tab_interop", return_value=(td, "tab")), \
             mock.patch.object(sr, "_wt_profile_exists", return_value=False), \
             mock.patch.object(sr, "_to_win_path", return_value="fake"), \
             mock.patch.object(sr, "is_live_pane", return_value=False), \
             mock.patch.object(sr, "_run_ps_helper") as ps:
            paths = sr._tab_paths("wt_tab", td)
            entry = dict(id="A", answer="OK")
            def send():
                return sr.record_and_ensure([entry], brand="agy", open_only_if_new=True, state_dir=td)
            ps.return_value = (0, dict(ok=True, action="deferred", hwnd=1, tab_id="tab"))
            pipe = io.StringIO()
            with mock.patch.object(sr.sidebar.subprocess, "Popen") as proc, mock.patch.object(pipe, "close"):
                proc.return_value.stdin = pipe
                self.assertEqual(send()["action"], "deferred")
            pipe.seek(0)
            with mock.patch.object(sys, "stdin", pipe), \
                 mock.patch.object(sr._terminal, "command", [sys.executable, "-IB", "-c", "raise SystemExit(1)"]):
                sr._terminal.wait(sr._retry_open, sr._observer_failed)
            self.assertFalse(Path(paths["lock"] + ".pending").exists())
            state = sr._read_delivery_state(paths["delivery"])
            self.assertEqual((state["status"], state["stage"], state["attempts"]), ("failed", "observer", 1))
            ps.return_value = (1, dict(ok=False, dispatched=False))
            for _ in range(sr.MAX_DELIVERY_RETRIES + 1):
                send()
            self.assertEqual(ps.call_count, sr.MAX_DELIVERY_RETRIES)

    def test_pin_selected_before_handshake_and_repeat_pin_refresh(self):
        with tempfile.TemporaryDirectory() as td, \
             mock.patch.object(sr, "find_tab_interop", return_value=("fake", "tab")), \
             mock.patch.object(sr, "_wt_profile_exists", return_value=False), \
             mock.patch.object(sr, "_to_win_path", return_value="fake"), \
             mock.patch.object(sr, "is_live_pane", return_value=False) as live, \
             mock.patch.object(sr, "_run_ps_helper") as ps:
            paths = sr._tab_paths("wt_tab", td)
            entries = [dict(kind="pin", id="old"), dict(id="new")]
            sr._append_entries(paths["log"], entries)
            def split(*args, **kwargs):
                self.assertEqual(sr._selected_entry_idx(entries, paths["log"]), 0)
                self.assertTrue(Path(paths["log"]).is_file())
                payload = json.loads(sr.base64.b64decode(kwargs["extra_env"]["SHOWREPLY_PAYLOAD_B64"]))
                Path(payload["ready_file"]).write_text('{"pid":123}')
                return 0, dict(ok=True, action="split")
            ps.side_effect = split
            for active in (False, True):
                live.return_value = active
                before = sr._viewer_revision(paths["log"])
                result = sr.record_and_ensure(entries[:1], select_id="old", state_dir=td)
                self.assertTrue(result["ok"])
                self.assertNotEqual(before, sr._viewer_revision(paths["log"]))
            self.assertEqual(ps.call_count, 1)

    def test_question_aware_eta_promotion_and_value_preservation(self):
        # Exact screenshot [14/14] reproduction: ETA buried in 2nd sentence's parenthetical
        q = "eta for uplaod #2?"
        ans = (
            "`RN16` on **`ai safety runner` (`pts/9`)** just verified all `25 / 25` SHA-256 pins (`932 MiB` RSS) "
            "and is actively executing its `CatBoost MultiRMSE` `enc_outer_0` smoke gate (`task-1826` on `4` CPU threads "
            "with `5m` self-timer `task-1828` armed), so **`ai safety runner`** has zero unblocked non-conflicting tasks "
            "to add while `RN16` runs. All other seats (**`ai safety audit`**, **`ai safety executor`**, "
            "**`ai safety modeling executor`**, and **`ai safety GPU lottery runner`**) remain active on the `N2` upgrade "
            "wave (`~03:29–03:36 CST` ETA for your `N2` upload `yes` gate unchanged)."
        )
        abs_txt, is_abbr, _ = sr.build_answer_abstract(ans, question=q)
        self.assertTrue(is_abbr)
        first_para = abs_txt.split("\n\n", 1)[0]
        self.assertIn("03:29–03:36", first_para)
        self.assertNotIn("…", abs_txt)
        self.assertNotIn("ai safety GPU lottery runner", abs_txt)
        self.assertNotIn("task-1826", abs_txt)
        self.assertEqual(abs_txt.count("("), abs_txt.count(")"))

        # Multi-sentence score/metric reply: preserve scores, ranks, and ~8-10m durations
        q2 = "how much did N1 score and what's the N2 plan?"
        ans2 = (
            "N1 (`RZF46nux`) scored **0.83794494** (`+0.04877` vs `0.78918`, jumping to **Rank #103/313** on the Zindi leaderboard). "
            "The key 9-column bottleneck is `risk_slow_1s = 0.143931` plus 1s high-visibility blind bleed on short horizons. "
            "Upgrading N2 across our four parallel workers (finishing in `~8-10m` on local CPU and Colab L4) "
            "with per-target R6 routing and high-visibility gating before running `Phase A` inspection and asking your separate `yes` gate for N2."
        )
        abs2, is_abbr2, _ = sr.build_answer_abstract(ans2, question=q2)
        self.assertTrue(is_abbr2)
        self.assertIn("0.83794494", abs2)
        self.assertIn("~8-10m", abs2)
        self.assertNotIn("…", abs2)
        self.assertEqual(abs2.count("("), abs2.count(")"))

    def test_system_wakeup_multi_response_attribution_and_open_only_if_new(self):
        with tempfile.TemporaryDirectory() as td:
            log_dir = os.path.join(td, "conv-bg", ".system_generated", "logs")
            os.makedirs(log_dir)
            tp = os.path.join(log_dir, "transcript.jsonl")
            rows = [
                {"step_index": 7444, "type": "USER_INPUT", "content": "<USER_REQUEST>\nhow long should I wait?\n</USER_REQUEST>"},
                {"step_index": 7470, "type": "GENERIC", "content": "Tool is running as background task-7470"},
                {"step_index": 7471, "type": "PLANNER_RESPONSE", "content": "About 2-3 minutes (~04:17-04:18 CST) remain until verification finishes.", "created_at": "2026-12-20T20:17:55Z"},
                {"step_index": 7472, "type": "SYSTEM_MESSAGE", "content": "<SYSTEM_MESSAGE>task-7470 finished</SYSTEM_MESSAGE>"},
                {"step_index": 7479, "type": "PLANNER_RESPONSE", "tool_calls": [{"name": "run_command", "args": {}}]},
                {"step_index": 7481, "type": "PLANNER_RESPONSE", "content": "HANDOVER_AU77 is confirmed WORKING on ai safety audit.", "created_at": "2026-12-20T20:22:40Z"},
            ]
            with open(tp, "w", encoding="utf-8") as f:
                for r in rows:
                    f.write(json.dumps(r) + "\n")

            # Live Stop at step 7481 with last_user_input="how long should I wait?":
            # MUST recover real answer step=7471 and NOT misattribute step=7481!
            turns = sr.extract_agy_turns(tp, conv_id="conv-bg", last_user_input="how long should I wait?", limit=1, backfill=False, include_kind=True)
            self.assertEqual(len(turns), 1)
            self.assertEqual(turns[0][0], "agy:conv-bg:step:7471")
            self.assertEqual(turns[0][1], "how long should I wait?")
            self.assertIn("About 2-3 minutes", turns[0][2])
            self.assertEqual(turns[0][4], "direct")

            # Later bridge-only turn must NOT walk back past bridge USER_INPUT to step 7471
            with open(tp, "a", encoding="utf-8") as f:
                f.write(json.dumps({"step_index": 7482, "type": "USER_INPUT", "content": "[from ai-safety-executor] [EX1-35B] running"}) + "\n")
                f.write(json.dumps({"step_index": 7485, "type": "PLANNER_RESPONSE", "content": "Recorded EX1-35B progress.", "created_at": "2026-12-20T20:23:30Z"}) + "\n")
            turns2 = sr.extract_agy_turns(tp, conv_id="conv-bg", last_user_input="[from ai-safety-executor] [EX1-35B] running", limit=1, backfill=False, include_kind=True)
            self.assertEqual(turns2, [])

            # open_only_if_new=True must NOT reopen closed pane when entry is already recorded
            entry = {
                "id": "agy:conv-bg:step:7471",
                "ts": "2026-12-20T20:17:55Z",
                "brand": "agy",
                "session": "ai safety MoC-T",
                "kind": "direct",
                "question": "how long should I wait?",
                "answer": "About 2-3 minutes (~04:17-04:18 CST) remain until verification finishes.",
            }
            with mock.patch.object(sr, "find_tab_interop", return_value=("/run/WSL/1_interop", "sess-bg")), \
                 mock.patch.object(sr, "is_live_pane", return_value=False), \
                 mock.patch.object(sr, "_run_ps_helper") as ps_mock:
                r1 = sr.record_and_ensure([entry], brand="agy", pid=222, open_pane_now=False, state_dir=td)
                self.assertEqual(r1["action"], "recorded")
                r2 = sr.record_and_ensure([entry], brand="agy", pid=222, open_pane_now=True, open_only_if_new=True, state_dir=td)
                self.assertEqual(r2["action"], "already_recorded")
                ps_mock.assert_not_called()

    def test_codex_subagent_uuidv7_filtering_and_gate_preservation(self):
        with tempfile.TemporaryDirectory() as td:
            rp = os.path.join(td, "rollout-subagent.jsonl")
            rows = [
                # Turn 1: real human queued message (UUIDv4 client_id) -> MUST be kept
                {
                    "type": "response_item",
                    "payload": {
                        "type": "message",
                        "role": "user",
                        "internal_chat_message_metadata_passthrough": {"turn_id": "t-human"},
                        "content": [{"type": "input_text", "text": "status on Colab?"}],
                    },
                },
                {
                    "type": "event_msg",
                    "payload": {
                        "type": "item_completed",
                        "turn_id": "t-human",
                        "item": {
                            "type": "UserMessage",
                            "client_id": "2ffb497b-3b98-48d6-a27f-29a8cf0ca6d0",
                            "content": [{"type": "text", "text": "status on Colab?"}],
                        },
                    },
                },
                {
                    "type": "response_item",
                    "ordinal": 10,
                    "timestamp": "2026-12-21T06:40:00Z",
                    "payload": {"type": "message", "role": "assistant", "phase": "final_answer", "content": [{"type": "output_text", "text": "Both Colab notebooks are ready."}]},
                },
                # Turn 2: Codex subagent worker report (UUIDv7 client_id) -> assistant asks USER GATE -> MUST capture as gate
                {
                    "type": "response_item",
                    "payload": {
                        "type": "message",
                        "role": "user",
                        "internal_chat_message_metadata_passthrough": {"turn_id": "t-gate"},
                        "content": [{"type": "input_text", "text": "[PS10 web] Complete\nNotebooks verified."}],
                    },
                },
                {
                    "type": "event_msg",
                    "payload": {
                        "type": "item_completed",
                        "turn_id": "t-gate",
                        "item": {
                            "type": "UserMessage",
                            "client_id": "01a2975d-c729-7942-9e2f-fc87d8010c60",
                            "content": [{"type": "text", "text": "[PS10 web] Complete\nNotebooks verified."}],
                        },
                    },
                },
                {
                    "type": "response_item",
                    "ordinal": 20,
                    "timestamp": "2026-12-21T06:50:00Z",
                    "payload": {"type": "message", "role": "assistant", "phase": "final_answer", "content": [{"type": "output_text", "text": "Preflight passed. Please reply `yes` to approve pushing `main` to `origin/main`."}]},
                },
                # Turn 3: Codex subagent worker report (UUIDv7 client_id) + routine acknowledgement -> MUST be ignored
                {
                    "type": "response_item",
                    "payload": {
                        "type": "message",
                        "role": "user",
                        "internal_chat_message_metadata_passthrough": {"turn_id": "t-worker"},
                        "content": [{"type": "input_text", "text": "[PS10 bench] Complete\nAll synthetic checks passed."}],
                    },
                },
                {
                    "type": "event_msg",
                    "payload": {
                        "type": "item_completed",
                        "turn_id": "t-worker",
                        "item": {
                            "type": "UserMessage",
                            "client_id": "01a2975c-fe5b-75b0-9e2f-fc87d8010c60",
                            "content": [{"type": "text", "text": "[PS10 bench] Complete\nAll synthetic checks passed."}],
                        },
                    },
                },
                {
                    "type": "response_item",
                    "ordinal": 30,
                    "timestamp": "2026-12-21T06:51:24Z",
                    "payload": {"type": "message", "role": "assistant", "phase": "final_answer", "content": [{"type": "output_text", "text": "PS10 training driver passed synthetic checks. Next step is Colab trial."}]},
                },
            ]
            with open(rp, "w", encoding="utf-8") as f:
                for r in rows:
                    f.write(json.dumps(r) + "\n")

            # Live mode: trailing turn 3 is non-gate UUIDv7 subagent -> returns []
            self.assertEqual(sr.extract_codex_turns(rp, thread_id="th-sub", limit=1, backfill=False, include_kind=True), [])

            # Backfill mode: recovers Turn 1 (direct) and Turn 2 (gate), excludes Turn 3
            bf = sr.extract_codex_turns(rp, thread_id="th-sub", limit=5, backfill=True, include_kind=True)
            self.assertEqual(len(bf), 2)
            self.assertEqual((bf[0][1], bf[0][4]), ("status on Colab?", "direct"))
            self.assertEqual((bf[1][1], bf[1][4]), ("User Gate: Git Push Approval", "gate"))

    def test_management_exclusion_precedes_role_override_and_extraction(self):
        with mock.patch.dict(os.environ, {"AI_MGMT_SHOWREPLY_OFF": "0", "AI_MGMT_SHOWREPLY_ALL": "1"}), \
             mock.patch.object(sr, "extract_agy_turns") as agy, \
             mock.patch.object(sr, "extract_claude_turns") as claude, \
             mock.patch.object(sr, "extract_codex_turns") as codex, \
             mock.patch.object(sr, "record_and_ensure") as record:
            for brand in ("agy", "claude", "codex"):
                for title in ("AI management MoC", "AI-Management Committee", "agy AI_MGMT Council", "AIManagement"):
                    self.assertFalse(sr.is_supervisor_sidebar_session(title))
                    self.assertIsNone(sr.on_stop(brand, 0, title))
                self.assertIsNone(sr.on_stop(brand, 0, "MoC", data={"cwd": "/work/AI-management/general"}))
                self.assertIsNone(sr.on_stop(brand, 0, "Council", data={"workspaceRoot": "/work/AI-management-private"}))
                self.assertIsNone(sr.on_stop(brand, 0, "", data={"workingDirectory": "/work/AI-management"}))
            for call in (agy, claude, codex, record):
                call.assert_not_called()
        for title in ("AI safety MoC", "Data management Council", "Thai management Committee"):
            self.assertFalse(sr.is_management_session(title, cwd="/work/other"))
        self.assertFalse(sr.is_management_session("AI Safety MoC", cwd="/work/not-AI-management"))
        self.assertFalse(sr.is_management_session("AI Safety MoC", cwd="/work/AI-managementology"))

    def test_management_manual_and_sync_paths_cannot_open_or_clear_mute(self):
        with tempfile.TemporaryDirectory() as td, \
             mock.patch.object(sr, "STATE_DIR", td), \
             mock.patch.object(sr, "_tab_paths", return_value=sr._tab_paths("wt_test", td)), \
             mock.patch.object(sr, "find_tab_interop", return_value=("fake", "test")), \
             mock.patch.object(sr, "_detect_caller_session", return_value=("agy", 111, "Other MoC", "c1", __file__)), \
             mock.patch.object(sr.os, "readlink", return_value="/work/AI-management/subdir"), \
             mock.patch.object(sr, "extract_agy_turns") as extract, \
             mock.patch.object(sr, "_run_ps_helper") as ps, mock.patch("builtins.print"):
            mute = os.path.join(td, "wt_test.muted")
            with open(mute, "w") as f:
                f.write("1")
            for args in ([], ["--pin", "Decision", "Approve the upload?"], ["--backfill", "3"],
                         ["--target-pid", "111", "--unmute"], ["--sync-pid", "111"], ["--direct-only"]):
                self.assertEqual(sr.main(args), 0)
            self.assertEqual(sr.record_and_ensure([], session_name="AI Management", force_open=True,
                                                  state_dir=td)["action"], "excluded_ai_management")
            extract.assert_not_called()
            ps.assert_not_called()
            self.assertEqual(os.listdir(td), ["wt_test.muted"])

    def test_supervisor_only_sidebar_rule(self):
        positives = [
            "ai safety MoC-T",
            "ai safety Strategic MoC",
            "e1 Committee",
            "Paper Topics Council agy",
        ]
        negatives = [
            "ai safety executor",
            "ai safety runner",
            "ai safety GPU lottery runner",
            "ai safety audit",
            "Zindi/AMD chores dealer (executor)",
            "agy:5809",
            "AI management",
            "",
            "democracy",
            "subcommittee",
            "councillor",
        ]
        for name in positives:
            self.assertTrue(sr.is_supervisor_sidebar_session(name), name)
            self.assertTrue(sl._is_showreply_supervisor(name), name)
        for name in negatives:
            self.assertFalse(sr.is_supervisor_sidebar_session(name), name)
            self.assertFalse(sl._is_showreply_supervisor(name), name)

        with tempfile.TemporaryDirectory() as td:
            cid = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
            tp = os.path.join(td, "transcript.jsonl")
            rows = [
                {"step_index": 1, "type": "USER_INPUT", "content": "<USER_REQUEST>\nstatus?\n</USER_REQUEST>"},
                {"step_index": 2, "type": "PLANNER_RESPONSE", "content": "All green.", "created_at": "2026-12-25T06:00:00Z"},
            ]
            with open(tp, "w", encoding="utf-8") as f:
                for r in rows:
                    f.write(json.dumps(r) + "\n")

            def _out_files(d):
                return [f for f in os.listdir(d) if f.endswith(".jsonl") and f != "transcript.jsonl"]

            # Non-supervisor direct on_stop() -> None, 0 files written
            with mock.patch.dict(os.environ, {"AI_MGMT_SHOWREPLY_DIR": td}, clear=False), \
                 mock.patch.object(sr, "find_tab_interop", return_value=("/run/WSL/1_interop", "sess-non")), \
                 mock.patch.object(sr, "is_live_pane", return_value=True):
                os.environ.pop("AI_MGMT_SHOWREPLY_OFF", None)
                os.environ.pop("AI_MGMT_SHOWREPLY_ALL", None)
                self.assertIsNone(sr.on_stop("agy", 999, session_name="ai safety executor", transcript_path=tp, conv_id=cid))
                self.assertEqual(_out_files(td), [])

            # Non-supervisor via seat_lock.hook_agy -> None, 0 files, showreply never loaded
            exec_me = sl.Named(999, "agy", "ai safety executor")
            exec_me.conv = cid
            data = {"conversationId": cid, "transcriptPath": tp, "terminationReason": "NO_TOOL_CALL"}
            with mock.patch.dict(os.environ, {"AI_MGMT_SHOWREPLY_DIR": td}, clear=False), \
                 mock.patch.object(sl, "stop_reason", return_value=None), \
                 mock.patch.object(sl, "agy_request_stop", return_value=None), \
                 mock.patch.object(sl, "offer_reason", return_value=None), \
                 mock.patch.object(sl, "phantom_timer_reason", return_value=None):
                os.environ.pop("AI_MGMT_SHOWREPLY_OFF", None)
                os.environ.pop("AI_MGMT_SHOWREPLY_ALL", None)
                self.assertIsNone(sl.hook_agy("stop", data, me=exec_me))
                self.assertEqual(_out_files(td), [])

            # Non-supervisor via seat_lock.hook_codex -> None, 0 files
            tid = "01a27acf-c6ae-7f10-8713-8733a7656395"
            rp = os.path.join(td, f"rollout-{tid}.jsonl")
            with open(rp, "w", encoding="utf-8") as f:
                f.write(json.dumps({"type": "response_item", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "status?"}]}}) + "\n")
                f.write(json.dumps({"type": "response_item", "ordinal": 1, "timestamp": "2026-12-25T06:00:00Z", "payload": {"type": "message", "role": "assistant", "phase": "final_answer", "content": [{"type": "output_text", "text": "All green."}]}}) + "\n")
            show_codex = os.path.join(td, "codex-out")
            os.makedirs(show_codex)
            audit_me = sl.Named(888, "codex", "ai safety audit")
            audit_me.conv = tid
            with mock.patch.dict(os.environ, {"AI_MGMT_SHOWREPLY_DIR": show_codex}, clear=False), \
                 mock.patch.object(sl, "rollout_paths", return_value=[rp]), \
                 mock.patch.object(sl, "_turn_rows_codex", return_value=("All green.", False)), \
                 mock.patch.object(sl, "codex_last_input", return_value="status?"), \
                 mock.patch.object(sl, "defy_reason", return_value=None), \
                 mock.patch.object(sl, "offer_reason", return_value=None), \
                 mock.patch.object(sl, "stop_reason", return_value=None), \
                 mock.patch.object(sl, "phantom_timer_reason", return_value=None):
                os.environ.pop("AI_MGMT_SHOWREPLY_OFF", None)
                os.environ.pop("AI_MGMT_SHOWREPLY_ALL", None)
                self.assertIsNone(sl.hook_codex({"hook_event_name": "Stop", "session_id": tid, "stop_hook_active": False}, me=audit_me))
                self.assertEqual(os.listdir(show_codex), [])

            # Council session via seat_lock.hook_agy -> allowed
            show_council = os.path.join(td, "council-out")
            os.makedirs(show_council)
            council_me = sl.Named(777, "agy", "Paper Topics Council agy")
            council_me.conv = cid
            with mock.patch.dict(os.environ, {"AI_MGMT_SHOWREPLY_DIR": show_council}, clear=False), \
                 mock.patch.object(sl, "stop_reason", return_value=None), \
                 mock.patch.object(sl, "agy_request_stop", return_value=None), \
                 mock.patch.object(sl, "offer_reason", return_value=None), \
                 mock.patch.object(sl, "phantom_timer_reason", return_value=None):
                os.environ.pop("AI_MGMT_SHOWREPLY_OFF", None)
                os.environ.pop("AI_MGMT_SHOWREPLY_ALL", None)
                self.assertIsNone(sl.hook_agy("stop", data, me=council_me))
                self.assertEqual(len([f for f in os.listdir(show_council) if f.endswith(".jsonl")]), 1)

            # AI_MGMT_SHOWREPLY_ALL=1 allows non-supervisor; AI_MGMT_SHOWREPLY_OFF=1 still blocks even MoC
            show_all = os.path.join(td, "all-out")
            os.makedirs(show_all)
            with mock.patch.dict(os.environ, {"AI_MGMT_SHOWREPLY_DIR": show_all, "AI_MGMT_SHOWREPLY_ALL": "1"}, clear=False), \
                 mock.patch.object(sr, "find_tab_interop", return_value=("/run/WSL/1_interop", "sess-all")), \
                 mock.patch.object(sr, "is_live_pane", return_value=True):
                os.environ.pop("AI_MGMT_SHOWREPLY_OFF", None)
                res = sr.on_stop("agy", 999, session_name="ai safety executor", transcript_path=tp, conv_id=cid)
                self.assertIsNotNone(res)
                self.assertTrue(res["ok"])
                self.assertEqual(len([f for f in os.listdir(show_all) if f.endswith(".jsonl")]), 1)

            show_off = os.path.join(td, "off-out")
            os.makedirs(show_off)
            with mock.patch.dict(os.environ, {"AI_MGMT_SHOWREPLY_DIR": show_off, "AI_MGMT_SHOWREPLY_ALL": "1", "AI_MGMT_SHOWREPLY_OFF": "1"}, clear=False):
                self.assertIsNone(sr.on_stop("agy", 111, session_name="ai safety MoC-T", transcript_path=tp, conv_id=cid))
                self.assertEqual(os.listdir(show_off), [])

    def test_stop_hook_notifies_showreply_even_when_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            # 1) agy Stop blocked by stop_reason -> still returns continue AND writes showreply entry
            cid = "11112222-3333-4444-5555-666677778888"
            atp = os.path.join(td, "agy_transcript.jsonl")
            with open(atp, "w", encoding="utf-8") as f:
                f.write(json.dumps({"step_index": 1, "type": "USER_INPUT", "content": "<USER_REQUEST>\nupdate? eta?\n</USER_REQUEST>"}) + "\n")
                f.write(json.dumps({"step_index": 2, "type": "PLANNER_RESPONSE", "content": "ETA is 19:05 CST.", "created_at": "2026-12-25T10:48:01Z"}) + "\n")

            show_agy = os.path.join(td, "show_agy")
            os.makedirs(show_agy)
            me_agy = sl.Named(94242, "agy", "ai safety MoC-T")
            me_agy.conv = cid
            with mock.patch.dict(os.environ, {"AI_MGMT_SHOWREPLY_DIR": show_agy, "WT_SESSION": ""}, clear=False), \
                 mock.patch.object(sl, "stop_reason", return_value="executors reported; dispatch next"), \
                 mock.patch.object(sl, "agy_request_stop", return_value=None), \
                 mock.patch.object(sl, "offer_reason", return_value=None), \
                 mock.patch.object(sl, "phantom_timer_reason", return_value=None):
                os.environ.pop("AI_MGMT_SHOWREPLY_OFF", None)
                out = sl.hook_agy("stop", {"conversationId": cid, "transcriptPath": atp, "terminationReason": "NO_TOOL_CALL"}, me=me_agy)
                self.assertEqual(out, {"decision": "continue", "reason": "executors reported; dispatch next"})
            agy_logs = [f for f in os.listdir(show_agy) if f.endswith(".jsonl")]
            self.assertEqual(len(agy_logs), 1)
            with open(os.path.join(show_agy, agy_logs[0]), encoding="utf-8") as lf:
                self.assertEqual(json.loads(lf.read().splitlines()[0])["question"], "update? eta?")

            # Cancelled turn -> returns None and writes 0 files
            show_cancel = os.path.join(td, "show_cancel")
            os.makedirs(show_cancel)
            with mock.patch.dict(os.environ, {"AI_MGMT_SHOWREPLY_DIR": show_cancel, "WT_SESSION": ""}, clear=False):
                os.environ.pop("AI_MGMT_SHOWREPLY_OFF", None)
                self.assertIsNone(sl.hook_agy("stop", {"conversationId": cid, "transcriptPath": atp, "terminationReason": "CANCELLED"}, me=me_agy))
            self.assertEqual(os.listdir(show_cancel), [])

            # 2) Claude Stop blocked by stop_reason -> still returns block AND writes showreply entry
            csid = "cl-blk-1"
            ctp = os.path.join(td, "claude.jsonl")
            with open(ctp, "w", encoding="utf-8") as f:
                f.write(json.dumps({"type": "user", "message": {"role": "user", "content": "gate status?"}}) + "\n")
                f.write(json.dumps({"type": "assistant", "uuid": "u-1", "timestamp": "2026-12-25T10:50:00Z", "message": {"role": "assistant", "content": [{"type": "text", "text": "All gates clear."}]}}) + "\n")
            show_cl = os.path.join(td, "show_cl")
            os.makedirs(show_cl)
            me_cl = sl.Named(96161, "claude", "e1 Committee")
            me_cl.conv = csid
            with mock.patch.dict(os.environ, {"AI_MGMT_SHOWREPLY_DIR": show_cl, "WT_SESSION": ""}, clear=False), \
                 mock.patch.object(sl, "_turn_rows_claude", return_value=("All gates clear.", False)), \
                 mock.patch.object(sl, "claude_last_input", return_value="gate status?"), \
                 mock.patch.object(sl, "stop_reason", return_value="executors reported"), \
                 mock.patch.object(sl, "offer_reason", return_value=None), \
                 mock.patch.object(sl, "phantom_timer_reason", return_value=None):
                os.environ.pop("AI_MGMT_SHOWREPLY_OFF", None)
                out_cl = sl.hook_claude("stop", {"session_id": csid, "transcript_path": ctp}, me=me_cl)
                self.assertEqual(out_cl, {"decision": "block", "reason": "executors reported"})
            cl_logs = [f for f in os.listdir(show_cl) if f.endswith(".jsonl")]
            self.assertEqual(len(cl_logs), 1)
            with open(os.path.join(show_cl, cl_logs[0]), encoding="utf-8") as lf:
                self.assertEqual(json.loads(lf.read().splitlines()[0])["question"], "gate status?")

            # 3) Codex Stop blocked by stop_reason -> still returns block AND writes showreply entry
            tid = "01a27acf-c6ae-7f10-8713-8733a7656396"
            rp = os.path.join(td, f"rollout-{tid}.jsonl")
            with open(rp, "w", encoding="utf-8") as f:
                f.write(json.dumps({"type": "response_item", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "ps10 eta?"}]}}) + "\n")
                f.write(json.dumps({"type": "response_item", "ordinal": 5, "timestamp": "2026-12-25T10:51:00Z", "payload": {"type": "message", "role": "assistant", "phase": "final_answer", "content": [{"type": "output_text", "text": "PS10 finishes in 10m."}]}}) + "\n")
            show_cd = os.path.join(td, "show_cd")
            os.makedirs(show_cd)
            me_cd = sl.Named(95151, "codex", "ai safety Strategic MoC")
            me_cd.conv = tid
            with mock.patch.dict(os.environ, {"AI_MGMT_SHOWREPLY_DIR": show_cd, "WT_SESSION": ""}, clear=False), \
                 mock.patch.object(sl, "rollout_paths", return_value=[rp]), \
                 mock.patch.object(sl, "_turn_rows_codex", return_value=("PS10 finishes in 10m.", False)), \
                 mock.patch.object(sl, "codex_last_input", return_value="ps10 eta?"), \
                 mock.patch.object(sl, "defy_reason", return_value=None), \
                 mock.patch.object(sl, "offer_reason", return_value=None), \
                 mock.patch.object(sl, "stop_reason", return_value="executors reported"), \
                 mock.patch.object(sl, "phantom_timer_reason", return_value=None):
                os.environ.pop("AI_MGMT_SHOWREPLY_OFF", None)
                out_cd = sl.hook_codex({"hook_event_name": "Stop", "session_id": tid, "stop_hook_active": False}, me=me_cd)
                self.assertEqual(out_cd, {"decision": "block", "reason": "executors reported"})
            cd_logs = [f for f in os.listdir(show_cd) if f.endswith(".jsonl")]
            self.assertEqual(len(cd_logs), 1)
            with open(os.path.join(show_cd, cd_logs[0]), encoding="utf-8") as lf:
                self.assertEqual(json.loads(lf.read().splitlines()[0])["question"], "ps10 eta?")

    def test_detect_caller_session_agy_live_heartbeat_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            cid = "1b6d95d5-ce13-4a4c-9728-a90c426e141c"
            seat_dir = os.path.join(td, "seat-lock")
            os.makedirs(os.path.join(seat_dir, "agy"), exist_ok=True)
            os.makedirs(os.path.join(seat_dir, "live"), exist_ok=True)
            with open(os.path.join(seat_dir, "agy", "1262.json"), "w", encoding="utf-8") as f:
                json.dump({"title": "ai safety MoC-T"}, f)
            with open(os.path.join(seat_dir, "live", "agy-1262.json"), "w", encoding="utf-8") as f:
                json.dump({"pid": 1262, "conversation": cid, "event": "pretool"}, f)
            agy_home = os.path.join(td, "agy-home")
            tp = os.path.join(agy_home, "brain", cid, ".system_generated", "logs", "transcript.jsonl")
            os.makedirs(os.path.dirname(tp), exist_ok=True)
            open(tp, "w", encoding="utf-8").close()

            orig_isdir = sr.os.path.isdir
            with mock.patch.dict(os.environ, {"AI_MGMT_SEAT_LOCK_DIR": seat_dir}, clear=False), \
                 mock.patch.object(sr, "AGY_HOME", agy_home), \
                 mock.patch.object(sr, "_proc_stat", return_value=("agy", 1, 100)), \
                 mock.patch.object(sr.os.path, "isdir", side_effect=lambda p: False if p == "/proc/1262/fd" else orig_isdir(p)):
                res = sr._detect_caller_session(target_pid=1262)
            self.assertEqual(res, ("agy", 1262, "ai safety MoC-T", cid, tp))

    def test_multi_section_round_robin_latex_and_no_dangling_cut(self):
        q = "who are you? what is this project? what you should do?"
        ans = (
            'I am **`"e1 MoC agy"`** (`pts/16`), the manager/planner session leading **Project E1** '
            '([README.md](file:///home/rog/Papers/e1-delphi-lep2-fourjet/README.md)), which tests whether the '
            '**ALEPH LEP2 four-jet dijet-mass excess** (`arXiv:1706.02255`) appears in **CERN DELPHI LEP2 '
            '$e^+e^-$ open data ($130\\text{–}208\\text{ GeV}$)**.\n\n'
            '### 1. Who I Am (and the 4 E1 Tabs in This Window)\n'
            '- **`"e1 MoC agy"` (`pts/16`, this session):** Head planner/manager of Project E1.\n'
            '- **My 3 worker sessions:** `"e1 executor"`, `"e1 runner"`, and `"e1 audit"`.\n\n'
            '### 2. What This Project Is (`e1-delphi-lep2-fourjet`)\n'
            '- **Scientific question:** Kile & von Wimmersperg-Toeller reported two localized dijet-mass excesses in archived ALEPH LEP2 four-jet events.\n'
            '- **Method ([CLAUDE.md](file:///home/rog/Papers/e1-delphi-lep2-fourjet/CLAUDE.md), [PLAN.md](file:///home/rog/Papers/e1-delphi-lep2-fourjet/plan/PLAN.md)):** '
            "Replicate ALEPH's four-jet preselection and both 90% signal ellipses on public **DELPHI** collision data and Monte Carlo simulation under strict pre-registration (`e1-prereg-v1`), keeping all non-$189\\text{ GeV}$ signal-region data sealed until the background model and systematics are frozen.\n\n"
            '### 3. What I Should Do Next\n'
            '1. **Launch Step `7-4` `slo` pilot automatically:** Dispatch `"e1 runner"` in a dedicated terminal tab to start `tools/all_in_one.sh slo` and supervise pilot acceptance.\n'
            '2. **Drive Steps `7-5` through `7-10` without stopping prematurely:** Coordinate all three workers through control-region checks and systematics.\n'
        )
        abs_txt, is_abbr, _ = sr.build_answer_abstract(ans, question=q)
        self.assertTrue(is_abbr)
        # Clean LaTeX conversion without breaking $200/$100 currency
        self.assertNotIn("$e^+e^-$", abs_txt)
        self.assertNotIn("\\text{", abs_txt)
        self.assertIn("e+e-", abs_txt)
        self.assertEqual(sr._clean_abstract_inline("Accounts: $200 primary and $100 default."), "Accounts: $200 primary and $100 default.")
        # No dangling "under strict." or "under." cut, and Section 2's Method bullet replaces redundant lead dup
        self.assertNotIn("under strict.", abs_txt)
        self.assertNotIn("under.", abs_txt)
        self.assertIn("Method (CLAUDE.md, PLAN.md): Replicate ALEPH's four-jet preselection", abs_txt)
        self.assertTrue(
            "Monte Carlo simulation." in abs_txt or "under strict pre-registration" in abs_txt,
            abs_txt,
        )
        # Round-robin ensures Section 3 ("What I Should Do Next") is represented in the abstract
        self.assertIn("Launch Step 7-4 slo pilot automatically", abs_txt)

        # A command handoff alone is neither an approval request nor a decision.
        ok, label, ask = sr.detect_user_gate_prompt(
            "Step 7-4 is staged and audited PASS.\n\nPlease run the command below in a separate terminal tab:\n```bash\ntools/all_in_one.sh slo\n```"
        )
        self.assertEqual((ok, label, ask), (False, "", ""))

    def test_codex_adaptive_tail_and_title_from_name(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as td:
            tid = "01a27acf-c6ae-7f10-8713-8733a7656399"
            rp = os.path.join(td, f"rollout-2026-12-26T00-00-00-{tid}.jsonl")
            filler = "x" * 70000
            with open(rp, "w", encoding="utf-8") as f:
                f.write(json.dumps({"type": "response_item", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "work aggressively on peer research"}]}}) + "\n")
                for _ in range(10):
                    f.write(json.dumps({"type": "compacted", "payload": {"summary": filler}}) + "\n")
                f.write(json.dumps({"type": "response_item", "ordinal": 20, "timestamp": "2026-12-26T07:07:37Z", "payload": {"type": "message", "role": "assistant", "phase": "final_answer", "content": [{"type": "output_text", "text": "Three Codex executors are dedicated to peer research."}]}}) + "\n")

            turns = sr.extract_codex_turns(rp, thread_id=tid, limit=1, backfill=False, include_kind=True)
            self.assertEqual(len(turns), 1)
            self.assertEqual(turns[0][1], "work aggressively on peer research")
            self.assertEqual(turns[0][2], "Three Codex executors are dedicated to peer research.")
            self.assertEqual(turns[0][4], "direct")

            codex_home = os.path.join(td, "codex_home")
            os.makedirs(codex_home, exist_ok=True)
            db_path = os.path.join(codex_home, "state_5.sqlite")
            conn = sqlite3.connect(db_path)
            conn.execute("CREATE TABLE threads (id TEXT PRIMARY KEY, name TEXT, title TEXT)")
            t_named = "01a27acf-c6ae-7f10-8713-8733a7656301"
            t_unnamed = "01a27acf-c6ae-7f10-8713-8733a7656302"
            conn.execute("INSERT INTO threads (id, name, title) VALUES (?, ?, ?)", (t_named, "ai safety Strategic MoC", "raw prompt"))
            conn.execute("INSERT INTO threads (id, name, title) VALUES (?, ?, ?)", (t_unnamed, None, "raw prompt only"))
            conn.commit()
            conn.close()
            with mock.patch.object(sr, "CODEX_HOME", codex_home):
                self.assertEqual(sr._codex_title_for_thread(t_named), "ai safety Strategic MoC")
                self.assertEqual(sr._codex_title_for_thread(t_unnamed), "")

    def test_direct_only_keeps_direct_and_real_gate_but_no_routine_reply(self):
        with tempfile.TemporaryDirectory() as td:
            cid = "1b6d95d5-ce13-4a4c-9728-a90c426e141d"
            tp = os.path.join(td, "transcript.jsonl")
            with open(tp, "w", encoding="utf-8") as f:
                f.write(json.dumps({"step_index": 1, "type": "USER_INPUT", "content": "<USER_REQUEST>\n0. Done.[from peer] [NOTICE] delta\n</USER_REQUEST>"}) + "\n")
                f.write(json.dumps({"step_index": 2, "type": "PLANNER_RESPONSE", "content": "Verified and dispatched."}) + "\n")

            open(os.path.join(td, "wt_tab-direct-only.direct-only"), "w").close()
            with mock.patch.dict(os.environ, {"AI_MGMT_SHOWREPLY_DIR": td}, clear=False), \
                 mock.patch.object(sr, "find_tab_interop", return_value=("/run/WSL/1_interop", "tab-direct-only")), \
                 mock.patch.object(sr, "is_live_pane", return_value=True):
                os.environ.pop("AI_MGMT_SHOWREPLY_OFF", None)
                os.environ.pop("AI_MGMT_SHOWREPLY_ALL", None)
                # A routine notice never opens or appends.
                self.assertIsNone(sr.on_stop("agy", 1262, session_name="ai safety MoC-T", transcript_path=tp, conv_id=cid))
                self.assertFalse(os.path.exists(os.path.join(td, "wt_tab-direct-only.jsonl")))

                # Direct user message still opens/records normally
                with open(tp, "a", encoding="utf-8") as f:
                    f.write(json.dumps({"step_index": 3, "type": "USER_INPUT", "content": "<USER_REQUEST>\ncodex is idle?\n</USER_REQUEST>"}) + "\n")
                    f.write(json.dumps({"step_index": 4, "type": "PLANNER_RESPONSE", "content": "Codex is waiting on S5.", "created_at": "2026-12-26T12:31:00Z"}) + "\n")
                res = sr.on_stop("agy", 1262, session_name="ai safety MoC-T", transcript_path=tp, conv_id=cid)
                self.assertIsNotNone(res)
                self.assertTrue(res["ok"])
                with open(tp, "a", encoding="utf-8") as f:
                    f.write(json.dumps({"step_index": 5, "type": "USER_INPUT", "content": "0. Done.[from peer] [NOTICE] delta"}) + "\n")
                    f.write(json.dumps({"step_index": 6, "type": "PLANNER_RESPONSE", "content": "Please approve the upload."}) + "\n")
                self.assertTrue(sr.on_stop("agy", 1262, "ai safety MoC-T", transcript_path=tp, conv_id=cid)["ok"])
                entries = sr._load_entries(os.path.join(td, "wt_tab-direct-only.jsonl"))
                self.assertEqual([(e["kind"], e["question"]) for e in entries],
                                 [("direct", "codex is idle?"), ("gate", "User Gate: Upload / Submit Approval (after peer)")])

    def test_macos_terminal_app_support(self):
        # 1. Default 22pt macOS font & non-overlapping geometry docking
        self.assertEqual(sr.MAC_FONT_SIZE, 22)
        p_right, s_right = sr._macos_compute_dock_layout([0, 40, 900, 800], [0, 0, 1504, 846], "0.42")
        self.assertEqual((p_right, s_right), ([0, 40, 900, 800], [904, 40, 1284, 800]))
        p_left, s_left = sr._macos_compute_dock_layout([600, 40, 1500, 800], [0, 0, 1504, 846], "0.42")
        self.assertEqual((p_left, s_left), ([600, 40, 1500, 800], [216, 40, 596, 800]))
        p_split, s_split = sr._macos_compute_dock_layout([0, 25, 1494, 787], [0, 0, 1504, 846], "0.42")
        self.assertLess(p_split[2], s_split[0])  # zero overlap when parent spans screen
        self.assertLessEqual(s_split[2], 1504)

        # 2. Clipboard uses pbcopy on macOS
        called = []

        def fake_run(cmd, **kw):
            called.append((cmd, kw.get("input")))
            return mock.Mock(returncode=0, stdout="", stderr="")

        with mock.patch.object(sr, "IS_MACOS", True), \
             mock.patch.object(sr, "PBCOPY", "/usr/bin/pbcopy"), \
             mock.patch.object(sr.subprocess, "run", side_effect=fake_run):
            self.assertTrue(sr._copy_clipboard("hello"))
        self.assertEqual(called, [(["/usr/bin/pbcopy"], "hello")])

        # 3. record_and_ensure opens hidden when parent is inactive, visible+docked when parent is active,
        #    and _close_pane_pid restores parent bounds and closes the companion window.
        with tempfile.TemporaryDirectory() as td:
            restored = []
            closed = []
            dock_calls = []
            open_calls = []

            def fake_open(title, cmd_line, bounds, font_size=22, hidden=False):
                import re as _re
                open_calls.append({"title": title, "cmd_line": cmd_line, "bounds": bounds, "font_size": font_size, "hidden": hidden})
                m = _re.search(r"--ready-file\s+'([^']+)'|--ready-file\s+(\S+)", cmd_line)
                rpath = m.group(1) or m.group(2)
                with open(rpath, "w", encoding="utf-8") as fh:
                    json.dump({"pid": 4242, "cols": 52, "rows": 30, "count": 1}, fh)
                return {"ok": True, "window_id": 7777, "error": ""}

            entry = {
                "id": "agy:c9:step:1",
                "ts": "2026-12-25T16:15:00+08:00",
                "brand": "agy",
                "session": "Santa MoC-T",
                "kind": "direct",
                "question": "q?",
                "answer": "a.",
            }
            # 3a. Even legacy keep_focus callers must leave a background window hidden and unresized.
            with mock.patch.object(sr, "IS_MACOS", True), \
                 mock.patch.object(sr, "find_tab_interop", return_value=("", "")), \
                 mock.patch.object(sr, "is_live_pane", return_value=False), \
                 mock.patch.object(sr, "_macos_tty_of_pid", return_value="/dev/ttys011"), \
                 mock.patch.object(sr, "_macos_find_tab", return_value={
                     "ok": True, "action": "locate", "backend": "terminal.app",
                     "window_id": 123, "tab_index": 0, "bounds": [0, 25, 1494, 787],
                     "desktop_bounds": [0, 0, 1504, 846], "front_win_id": 4289,
                     "front_app": "Terminal", "tab_title": "Santa MoC-T", "tty": "/dev/ttys011",
                 }), \
                 mock.patch.object(sr, "_macos_apply_dock_state", side_effect=lambda *a, **k: dock_calls.append((a, k))), \
                 mock.patch.object(sr, "_macos_open_companion_window", side_effect=fake_open), \
                 mock.patch.object(sr, "_macos_restore_focus", side_effect=lambda w, a: restored.append((w, a))):
                res = sr.record_and_ensure(
                    [entry], brand="agy", pid=41748, session_name="Santa MoC-T",
                    open_pane_now=True, open_only_if_new=True, keep_focus=True, state_dir=td,
                )
            self.assertTrue(res["ok"])
            self.assertEqual(res["backend"], "terminal.app")
            self.assertEqual(res["window_id"], 7777)
            self.assertFalse(res["visible"])
            self.assertEqual(dock_calls, [])
            self.assertTrue(open_calls[0]["hidden"])
            self.assertEqual(open_calls[0]["font_size"], 22)
            self.assertIn("--parent-win-id 123", open_calls[0]["cmd_line"])
            self.assertIn("--parent-tty /dev/ttys011", open_calls[0]["cmd_line"])
            self.assertIn("--title 'Direct Answers: Santa MoC-T'", open_calls[0]["cmd_line"])
            self.assertEqual(restored, [(4289, "Terminal")])

            # 3b. Active parent tab (front_win_id == window_id) -> docks parent and opens visible
            open_calls.clear()
            dock_calls.clear()
            entry2 = dict(entry, id="agy:c9:step:2")
            with mock.patch.object(sr, "IS_MACOS", True), \
                 mock.patch.object(sr, "find_tab_interop", return_value=("", "")), \
                 mock.patch.object(sr, "is_live_pane", return_value=False), \
                 mock.patch.object(sr, "_macos_tty_of_pid", return_value="/dev/ttys011"), \
                 mock.patch.object(sr, "_macos_find_tab", return_value={
                     "ok": True, "action": "locate", "backend": "terminal.app",
                     "window_id": 123, "tab_index": 0, "bounds": [0, 25, 1494, 787],
                     "desktop_bounds": [0, 0, 1504, 846], "front_win_id": 123,
                     "front_app": "Terminal", "tab_title": "Santa MoC-T", "tty": "/dev/ttys011",
                 }), \
                 mock.patch.object(sr, "_macos_apply_dock_state", side_effect=lambda *a, **k: dock_calls.append((a, k))), \
                 mock.patch.object(sr, "_macos_open_companion_window", side_effect=fake_open), \
                 mock.patch.object(sr, "_macos_restore_focus"):
                res2 = sr.record_and_ensure(
                    [entry2], brand="agy", pid=41748, session_name="Santa MoC-T",
                    open_pane_now=True, open_only_if_new=True, state_dir=td,
                )
            self.assertTrue(res2["visible"])
            self.assertFalse(open_calls[0]["hidden"])
            self.assertEqual(dock_calls[0][0][0], "dock")

            win_file = os.path.join(td, "agy_41748.pane.pid.win")
            with open(win_file, "r", encoding="utf-8") as wfh:
                meta = json.load(wfh)
            self.assertEqual(meta["win_id"], 7777)
            self.assertTrue(meta["docked"])

            dock_calls.clear()
            with mock.patch.object(sr, "IS_MACOS", True), \
                 mock.patch.object(sr, "is_live_pane", return_value=False), \
                 mock.patch.object(sr, "_macos_apply_dock_state", side_effect=lambda *a, **k: dock_calls.append((a, k))), \
                 mock.patch.object(sr, "_macos_close_window", side_effect=lambda w: closed.append(w) or True):
                self.assertTrue(sr._close_pane_pid(os.path.join(td, "agy_41748.pane.pid")))
            self.assertEqual(closed, [7777])
            self.assertEqual(dock_calls[0][0][0], "restore_parent")
            self.assertFalse(os.path.exists(win_file))


if __name__ == "__main__":
    unittest.main(verbosity=2)
