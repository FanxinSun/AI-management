"""Offline AGY hook contract tests. All session data and state are synthetic."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

HERE = Path(__file__).resolve().parent
MODULE = HERE / "follow_through.py"
ENGINE = HERE.parents[2] / "general/tools/seat-lock/seat_lock.py"


class FollowTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.cid = str(uuid4())
        self.env = dict(os.environ, HOME=d.name, AGY_HOME=d.name, AGY_CONFIG_HOME=d.name,
                        AI_MGMT_AGY_FOLLOW_DIR=str(self.root/"ledger"), AI_MGMT_SEAT_LOCK_DIR=str(self.root/"seats"),
                        AI_MGMT_SEAT_LOCK_TEST_NAME="")
        self.log = self.root/"brain"/self.cid/".system_generated/logs/transcript.jsonl"
        self.log.parent.mkdir(parents=True)
        self.state = self.root/"ledger"/(self.cid+".json")
        self.index = 9

    def row(self, typ, content, status="DONE", **extra):
        self.index += 1
        with self.log.open("a") as out:
            out.write(json.dumps(dict(type=typ, content=content, step_index=self.index, status=status, **extra))+"\n")

    def enter(self, text):
        self.row("USER_INPUT", "<USER_REQUEST>\n"+text+"\n</USER_REQUEST>\n<ADDITIONAL_METADATA>ignore")
        return self.call("PreInvocation")

    def call(self, event, **extra):
        args = [sys.executable, "-I", "-B", str(MODULE)]
        if event == "Stop":
            args = [sys.executable, "-I", "-B", str(ENGINE), "hook", "agy", "stop"]
        data = dict(conversationId=self.cid, hookEventName=event, transcriptPath=str(self.log), **extra)
        result = subprocess.run(args, input=json.dumps(data), env=self.env, text=True, capture_output=True, check=True, timeout=5)
        self.assertEqual(result.stderr, "")
        return json.loads(result.stdout)

    def stop(self, reply, **extra):
        self.row("PLANNER_RESPONSE", reply)
        return self.call("Stop", **extra)

    def pending(self):
        return json.loads(self.state.read_text())["pending"]

    def checklist(self, status="pending", encoded=True):
        steps = [{"title": "Size the executor team", "status": status}]
        self.row("PLANNER_RESPONSE", "", tool_calls=[{
            "name": "update_steps", "args": {"steps": json.dumps(steps) if encoded else steps}}])
        self.row("GENERIC", "OK")

    def dispatch(self, command="send_to_tty reviewer 'please acknowledge'"):
        self.row("PLANNER_RESPONSE", "", tool_calls=[{
            "name": "run_command", "args": {"CommandLine": json.dumps(command)}}])
        self.row("GENERIC", "sent+enter to /dev/pts/1\nsent+enter to /dev/pts/2")

    def test_stop_reference_survives_clipped_relay_checkpoint_and_side_question(self):
        note = self.enter("then stop everything plateaued and focus on research")
        self.assertIn("stop scope at step 10", str(note))
        self.assertFalse(self.pending())
        self.assertEqual(self.call("PreInvocation"), {})
        self.assertEqual(self.enter("How do I quit this editor?"), {})
        self.row("CHECKPOINT", "compaction")
        note = self.enter("rom lab-runner] Complete. Resume all runs")
        self.assertIn("stop scope at step 10", str(note))
        self.assertNotIn("plateaued", self.state.read_text())
        self.assertIn("step 10", str(self.call("SessionStart")))
        self.assertEqual(self.call("PreInvocation"), {})
        self.enter("resume all stopped jobs")
        self.assertNotIn("stop_step", json.loads(self.state.read_text()))
        self.assertEqual(self.enter("[from lab-runner] Done."), {})

    def test_status_question_or_relay_never_creates_stop_order(self):
        for prompt in ("[from worker] stop all jobs", "1. why still not stopped?",
                       "Should we stop all jobs?", "> stop training", "rom team] stop everything"):
            self.enter(prompt)
            self.assertNotIn("stop_step", json.loads(self.state.read_text()))
            self.assertFalse(self.pending())

    def test_report_correction_with_no_pending_request(self):
        note = self.enter("1. why still not stopped\n2. ask two independent reviewers to review")
        self.assertIn("sent+enter", str(note))
        self.row("GENERIC", "=== [RUN-3 Job] Loading 1,024-row tables ===\nFeature widths: A=6, B=9")
        self.dispatch("ps -eo pid,args | grep run_test\nsend_to_tty worker 'cancel timer and remain idle'")
        self.row("GENERIC", "ZERO_WORKER_PROCS_CONFIRMED\n[service] No active sessions.")
        self.row("SYSTEM_MESSAGE", "[from runner] timers cancelled; idle")
        report = ("Now 100% stopped (`0` local Python jobs). RUN-2, RUN-3 use the same `1,024`-row "
                  "`20–30`-column harness. Their `schedule` timers cancelled, and all `4` sessions "
                  "remain strictly idle.\nBoth reviewers have received the job. Both reviewers are working blind.")
        result = self.stop(report, fullyIdle=True)
        self.assertEqual(result["decision"], "continue")
        for phrase in ("Timer cancellations", "Session idleness", "Receipt", "Review activity",
                       "process counts", "shared dimensions", "text only", "No tools"):
            self.assertIn(phrase, result["reason"])
        self.assertFalse(self.pending())
        self.assertEqual(self.call("Stop"), {})
        self.assertEqual(self.stop("Only the named processes were checked. Awaiting replies.",
                                   continuationActive=True), {})
        self.assertNotIn("RUN-3", self.state.read_text())
        self.assertNotIn("RUN-3", (self.root/"seats/decisions.log").read_text())

    def test_dispatch_guidance_after_tool_once(self):
        self.assertEqual(self.enter("What is the situation?"), {})
        self.dispatch()
        self.assertIn("sent+enter", str(self.call("PreInvocation")))
        self.assertEqual(self.call("PreInvocation"), {})
        self.assertEqual(self.stop("Sent the brief. No confirmation that both reviewers received it."), {})

    def test_ordinary_worker_updates_are_not_receipt_claims(self):
        self.enter("[from worker] Complete")
        self.dispatch()
        self.assertEqual(self.stop("Report [job.md](file:///project/executor/job.md) verified and accepted. "
                                   "1 runner acknowledged at a123456. Runner stopped the previous job. "
                                   "RUNNER-1 confirmed working on the next item."), {})

    def test_scoped_or_quoted_stop_and_no_mixing_job_logs(self):
        self.enter("Explain this example\n```\nstop all jobs\n```")
        self.assertNotIn("stop_step", json.loads(self.state.read_text()))
        self.enter("why still not stopped")
        self.row("GENERIC", "=== [RUN-1] 1,024-row tables ===\n=== [RUN-2] 100-row tables ===\n"
                            "Feature widths: A=100, B=200")
        self.assertEqual(self.stop("RUN-1 used the same 1,024-row 10-column data."), {})
        self.enter("Why do the figures disagree?")
        self.row("GENERIC", "=== [RUN-3] 125-row tables ===\n  [SRC-1] Ready\nFeature widths: A=7, B=10")
        self.assertIn("shared dimensions", self.stop("RUN-3 and RUN-5 use the same 125-row 5–9-column data.")["reason"])

    def test_sent_instructions_are_not_results_and_wait_does_not_mask_another_claim(self):
        self.enter("why still not stopped")
        self.row("PLANNER_RESPONSE", "", tool_calls=[{
            "name": "run_command", "args": {"CommandLine": "send_to_tty worker 'reply: timer cancelled'"}}])
        self.row("GENERIC", "Timer cancelled", status="RUNNING")
        self.row("GENERIC", "Example [from worker] timer cancelled")
        self.assertIn("Timer cancellations", self.stop("Awaiting review, but their timers are cancelled.")["reason"])

    def test_worker_replies_deduplicate_and_check_each_claim(self):
        self.enter("[from worker-a] STOPPED & IDLE. Timer task-12 cancelled.\n"
                   "[from worker-a] STOPPED & IDLE. Timer task-12 cancelled.\n"
                   "[from worker-b] STOPPED & IDLE. Timer cancellation pending.")
        r = self.stop("Both workers confirmed stopped. Both workers are idle. Both timers cancelled.")
        self.assertIn("Timer cancellations", r["reason"])
        self.assertNotIn("Worker stops", r["reason"])
        self.assertNotIn("Session idleness", r["reason"])
        self.enter("[from worker-a] STOPPED\n[from worker-a] STOPPED")
        self.assertIn("Worker stops", self.stop("Both workers confirmed stopped.")["reason"])

    def test_confirmations_in_next_input_and_separate_dispatch(self):
        self.enter("why still not stopped")
        self.dispatch()
        self.assertEqual(self.stop("All four workers confirmed stopped.")["decision"], "continue")
        self.enter("\n".join(f"[from lab-{i}] STOPPED & IDLE. Timer task-{i} cancelled." for i in range(4)))
        self.dispatch()
        self.assertEqual(self.stop("All four workers confirmed stopped. All four timers cancelled. "
                                   "All four workers are idle. Awaiting both reviewer receipts."), {})
        self.assertIn("Receipt", self.stop("Both reviewers have received the job.")["reason"])

    def test_confirmation_and_review_are_distinct(self):
        self.enter("[from lab-a] ACK\n[from lab-b] ACK")
        self.dispatch()
        self.assertEqual(self.stop("Both reviewers acknowledged the request."), {})
        self.assertIn("Review activity", self.stop("Both reviewers are working blind.")["reason"])

    def test_status_qualifiers_citations_and_negation(self):
        self.enter("why still not stopped")
        self.dispatch()
        self.row("GENERIC", "=== [JOB-4 Job] 42-row tables ===\nFeature widths: A=6, B=9")
        for report in ("I cannot verify whether both reviewers received it. Timers cancelled? Unknown.",
                       "> Both reviewers received it.\n```\nBoth timers cancelled.\n```",
                       'The claim "both reviewers received it" was wrong.',
                       "Both timers cancelled is unconfirmed. Reviewers have not acknowledged.",
                       "I sent two requests. No matching worker processes. Awaiting timer confirmations.",
                       "JOB-4 uses the same 42-row 6–9-column input. JOB-14 uses the same 512-row 100-column input."):
            self.assertEqual(self.stop(report), {}, report)
        self.assertIn("shared dimensions", self.stop("JOB-4 used the same 43-row 6–9-column input.")["reason"])

    def test_false_success_does_not_close_on_an_unrelated_pin_or_loop(self):
        self.enter("check the workers")
        self.dispatch()
        self.row("GENERIC", "verified file.md")
        claim = "Verified file.md. Both reviewers have received the job."
        for options in ({"fullyIdle": False}, {"continuationActive": True}, {"terminationReason": "USER_CANCELED"}):
            self.assertEqual(self.stop(claim, **options), {})
            self.assertIn("10", self.pending())
        self.assertIn("Receipt", self.stop(claim)["reason"])
        self.assertIn("10", self.pending())
        self.assertEqual(self.call("Stop"), {})
        self.assertEqual(self.stop("Verified file.md. Awaiting receipts.", continuationActive=True), {})
        self.assertFalse(self.pending())

    def test_progress_overrides_prerequisite_hash_only_once(self):
        self.enter("initialize this project, check how many executors are needed")
        self.checklist()
        self.row("GENERIC", "acknowledged AI-management rules at abc1234 for session agy-test")
        answer = "I acknowledged the updated rules at abc1234. Next, I am parsing the specifications."
        self.assertEqual(self.stop(answer, fullyIdle=True)["decision"], "continue")
        self.assertEqual(self.call("Stop", fullyIdle=True), {})
        self.assertEqual(self.call("Stop", continuationActive=True), {})
        self.assertIn("10", self.pending())
        self.checklist("done")
        self.row("GENERIC", "saved plan/PLAN.md")
        self.assertEqual(self.stop("Verified plan/PLAN.md. Two executors including one Codex auditor.",
                                   continuationActive=True), {})
        self.assertFalse(self.pending())

    def test_plain_next_sentence_with_list(self):
        self.enter("check how many executors we need")
        self.checklist("in_progress", encoded=False)
        self.assertEqual(self.stop("Next, I'm checking the project files.")["decision"], "continue")

    def test_live_wait_and_gate(self):
        self.enter("initialize the project")
        self.checklist()
        self.assertEqual(self.stop("Next, I am checking the files.", fullyIdle=False), {})
        self.assertEqual(self.stop("Awaiting the report. Next, I am checking the files."), {})
        self.assertEqual(self.stop("I need your approval. Next, I am checking the files."), {})
        self.assertEqual(self.pending()["10"]["phase"], "blocked")

    def test_finished_list_supersedes_prior_one(self):
        self.enter("initialize the project")
        self.checklist()
        self.checklist("done")
        self.row("GENERIC", "saved plan.md")
        self.assertEqual(self.stop("Verified plan.md. Next, I am reviewing optional extras."), {})
        self.assertFalse(self.pending())

    def test_interruption_and_pause_win(self):
        self.enter("initialize this project")
        self.checklist()
        text = "Next, I am checking the manifest."
        self.assertEqual(self.stop(text, terminationReason="USER_CANCELED"), {})
        self.enter("pause")
        self.assertEqual(self.stop(text), {})
        self.enter("cancel it")
        self.assertEqual(self.stop(text), {})
        self.assertFalse(self.pending())

    def test_progress_exceptions(self):
        self.enter("initialize the project")
        self.checklist()
        for text in ["Beyond the user's words\nNext, I am reviewing the dataset.",
                     "The example says:\n> Next, I am parsing the files.",
                     "Next, I am checking the background job.",
                     "Next, I am checking the manifest. Which project do you mean?"]:
            self.assertEqual(self.stop(text, fullyIdle=True), {})
        self.assertIn("10", self.pending())

    def test_rule_acknowledgement_is_not_the_project(self):
        self.enter("initialize the project")
        self.row("GENERIC", "acknowledged AI-management rules at abc1234 for session agy-test")
        self.assertEqual(self.stop("I acknowledged the updated rules at abc1234.")["decision"], "continue")
        self.assertIn("10", self.pending())

    def test_no_repeated_prompt_for_handoff_or_explicit_wait(self):
        self.enter("initialize the project")
        self.checklist()
        self.row("GENERIC", "sent+enter to the executor")
        self.assertEqual(self.stop("Assigned to the executor who will report back. Next, I am checking the files."), {})
        self.assertEqual(self.pending()["10"]["phase"], "awaiting report")

    def test_no_continuation_for_status_or_relay(self):
        for request in ("Why did the project stop?", "[from peer] initialize the project"):
            self.enter(request)
            self.checklist()
            self.assertEqual(self.stop("Next, I am checking the files."), {})
            self.assertFalse(self.pending())

    def test_rules_request_and_mixed_output(self):
        line = "acknowledged AI-management rules at abc1234 for session agy-test"
        self.enter("check the updated rules")
        self.row("GENERIC", line)
        self.assertEqual(self.stop("Verified the rules at abc1234."), {})
        self.assertFalse(self.pending())
        self.enter("initialise the project")
        self.row("GENERIC", line + "\nSaved plan.md")
        self.assertEqual(self.stop("Created plan.md for the project."), {})
        self.assertFalse(self.pending())

    def test_malformed_checklist_is_not_an_instruction(self):
        self.enter("initialize this project")
        self.row("PLANNER_RESPONSE", "", tool_calls=[{
            "name": "update_steps", "args": {"steps": "[truncated"}}])
        self.assertEqual(self.stop("Next, I am checking the files."), {})
        self.assertIn("10", self.pending())

    def test_action_done_parity_and_question_exclusion(self):
        self.enter("check how many executors are needed")
        self.row("GENERIC", "STATUS.md: 2 executors")
        self.assertEqual(self.stop("Checked STATUS.md: 2 executors."), {})
        self.assertFalse(self.pending())
        for q in ("Check how many executors are needed?", "Should we initialize this workspace?"):
            self.enter(q)
            self.assertEqual(self.stop("Next, I am inspecting STATUS.md."), {})
            self.assertFalse(self.pending())

    def test_broad_next_work_with_and_without_checklist(self):
        self.enter("check the config")
        res = self.stop("Now I am checking config.json.")
        self.assertEqual(res["decision"], "continue")
        self.assertIn("last sentence describes work", res["reason"])
        self.enter("cancel it")

        self.enter("inspect the config")
        res = self.stop("I will now inspect config.json.")
        self.assertEqual(res["decision"], "continue")
        self.assertIn("last sentence describes work", res["reason"])
        self.enter("cancel it")

        self.enter("initialize the workspace")
        self.checklist("in_progress")
        res = self.stop("Proceeding to parse manifest.json.")
        self.assertEqual(res["decision"], "continue")
        self.assertIn("last sentence describes work", res["reason"])
        self.enter("cancel it")

        self.enter("audit the workspace")
        self.checklist("in_progress")
        res = self.stop("Let me inspect the logs.")
        self.assertEqual(res["decision"], "continue")
        self.assertIn("last sentence describes work", res["reason"])
        self.enter("cancel it")

        self.enter("prepare notes")
        self.checklist("in_progress")
        self.assertEqual(self.stop("Prepared the draft. Let me know."), {})

    def test_fully_idle_false_suppresses_all_continuations(self):
        self.enter("fix the build")
        self.assertEqual(self.call("Stop", fullyIdle=False), {})
        self.assertEqual(self.stop("I recorded your instruction.", fullyIdle=False), {})
        self.enter("cancel it")
        self.enter("upload the bundle")
        self.assertEqual(self.stop("Working on it.", fullyIdle=False), {})
        self.enter("cancel it")
        self.enter("check the manifest")
        self.checklist("pending")
        self.assertEqual(self.stop("Next, I am checking manifest.json.", fullyIdle=False), {})
        self.enter("fix the chart")
        self.assertEqual(self.stop("Done.", fullyIdle=False), {})

    def test_external_request_midwork_progress_continues(self):
        self.enter("fix the script and push")
        self.checklist("in_progress")
        self.assertEqual(self.stop("Next, I am checking deploy.sh.", fullyIdle=True)["decision"], "continue")
        self.assertIn("10", self.pending())
        self.assertEqual(self.stop("I need your approval to push."), {})
        self.assertEqual(self.pending()["10"]["phase"], "blocked")

    def test_tail_exempt_allows_past_tense_finished_background(self):
        self.enter("check the spec")
        self.checklist("in_progress")
        ans = "I verified the background job finished and permission checks passed. Next, I am parsing the spec."
        res = self.stop(ans, fullyIdle=True)
        self.assertEqual(res["decision"], "continue")
        self.assertIn("last sentence describes work", res["reason"])
        self.enter("cancel it")

        self.enter("inspect the spec")
        self.checklist("in_progress")
        self.assertEqual(self.stop("Waiting for approval. Next, I am parsing the spec.", fullyIdle=True), {})

    def test_adjectival_updated_policy_read_and_ok_do_not_close(self):
        self.enter("initialize the project")
        self.checklist("in_progress")
        self.row("PLANNER_RESPONSE", "", tool_calls=[{"name": "read_file", "args": {"Path": "/home/rog/AI-management/README.md"}}])
        self.row("GENERIC", "STATUS.md")
        self.row("GENERIC", "acknowledged AI-management rules at abc1234 for session agy-test\nCURRENT abc1234")
        self.assertEqual(self.stop("I acknowledged the updated rules and read STATUS.md.")["decision"], "continue")
        self.assertIn("10", self.pending())

    def test_long_turn_over_512kib_recovers_request_and_checklist(self):
        self.enter("initialize this large project")
        self.checklist("in_progress")
        blob = "x" * 65000
        for _ in range(10):
            self.row("GENERIC", blob)
        self.assertGreater(self.log.stat().st_size, 600 * 1024)
        self.assertEqual(self.stop("Next, I am parsing the specification.", fullyIdle=True)["decision"], "continue")
        self.assertIn("10", self.pending())

    def test_stop_follow_through_logged_without_private_text(self):
        self.enter("fix sensitive-secret-alpha now")
        self.checklist("in_progress")
        self.assertEqual(self.stop("Next, I am editing secret-reply-beta.py.", fullyIdle=True)["decision"], "continue")
        dlog = (self.root/"seats/decisions.log").read_text(encoding="utf-8")
        self.assertIn("stop-follow-through", dlog)
        self.assertIn("conv=" + self.cid[:8], dlog)
        self.assertNotIn("sensitive-secret-alpha", dlog)
        self.assertNotIn("secret-reply-beta", dlog)

    def test_agy_write_and_read_file_tool_paths_support_completion(self):
        self.enter("check manifest.txt and create control_result.txt")
        self.row("PLANNER_RESPONSE", "", tool_calls=[{"name": "read_file", "args": {"Path": '"/tmp/ws/manifest.txt"'}}])
        self.row("GENERIC", "Created At: 2026-12-15T12:30:34+08:00\nCompleted At: 2026-12-15T12:30:34+08:00\nShowing lines 1-1 of 1\n1: TOKEN=ok")
        self.row("PLANNER_RESPONSE", "", tool_calls=[{"name": "write_file", "args": {"Path": '"/tmp/ws/control_result.txt"'}}])
        self.row("GENERIC", "Created At: 2026-12-15T12:30:42+08:00\nCompleted At: 2026-12-15T12:30:43+08:00\nCreated file.")
        self.row("PLANNER_RESPONSE", "", tool_calls=[{"name": "update_steps", "args": {"steps": '[{"title":"Done","status":"done"}]'}}])
        self.row("GENERIC", "Created At: 2026-12-15T12:30:44+08:00\nCompleted At: 2026-12-15T12:30:44+08:00\nOK")
        self.assertEqual(self.stop("Checked manifest.txt and created control_result.txt."), {})
        self.assertEqual(self.pending(), {})

        self.enter("create err_result.txt")
        self.row("PLANNER_RESPONSE", "", tool_calls=[{"name": "write_file", "args": {"Path": '"/tmp/ws/err_result.txt"'}}])
        self.row("GENERIC", "Error writing file.", status="ERROR")
        self.assertEqual(self.stop("Created err_result.txt.")["decision"], "continue")
        self.assertIn("18", self.pending())
        self.enter("cancel it")

        self.enter("upload bundle.zip")
        self.row("PLANNER_RESPONSE", "", tool_calls=[{"name": "write_file", "args": {"Path": '"/tmp/ws/bundle.zip"'}}])
        self.row("GENERIC", "Created file.")
        self.assertEqual(self.stop("Uploaded bundle.zip.")["decision"], "continue")
        self.assertTrue(self.pending())

    def test_policy_read_file_json_quoted_path_excluded(self):
        self.enter("initialize the project")
        self.row("PLANNER_RESPONSE", "", tool_calls=[{"name": "read_file", "args": {"Path": '"/home/rog/AI-management/README.md"'}}])
        self.row("GENERIC", "Created At: 2026-12-15T12:30:00+08:00\nCompleted At: 2026-12-15T12:30:00+08:00\nShowing README.md")
        self.assertEqual(self.stop("Verified README.md.")["decision"], "continue")
        self.assertIn("10", self.pending())

    def test_ack_is_not_execution_and_reminder_is_bounded(self):
        self.enter("You fix it")
        self.assertEqual(self.stop("I recorded your instruction.")["decision"], "continue")
        self.assertEqual(self.call("Stop"), {})
        self.assertEqual(self.stop("I handed this to the runner.", continuationActive=True), {})
        self.assertIn("10", self.pending())
        self.row("GENERIC", "12 tests passed")
        self.assertEqual(self.stop("Fixed. 12 tests passed.", continuationActive=True), {})
        self.assertEqual(self.pending(), {})

    def test_delegation_needs_follow_up(self):
        self.enter("yes to upload")
        self.assertEqual(self.stop("I handed this to the runner.")["decision"], "continue")
        self.assertEqual(self.pending()["10"]["phase"], "delegated")
        self.enter("still not uploaded!")
        self.row("GENERIC", "sent+enter to /dev/pts/27")
        self.assertEqual(self.stop("Assigned to the runner who will report back."), {})
        self.assertEqual(self.pending()["10"]["phase"], "awaiting report")
        self.enter("[from runner] complete")
        self.row("GENERIC", '{"submission_id": "1gFm6TAd"}')
        self.assertEqual(self.stop("Request 10 uploaded, ID 1gFm6TAd."), {})
        self.assertEqual(self.pending(), {})

    def test_unsupported_success_or_input_hash(self):
        self.enter("yes to upload")
        self.row("GENERIC", "verified abcdef012345 input.csv")
        self.assertEqual(self.stop("Uploaded input.csv. Receipt verified.")["decision"], "continue")
        self.assertTrue(self.pending())

    def test_interrupted_before_stop_does_not_lose_request(self):
        self.enter("when ready it's your call to upload on your own")
        self.row("GENERIC", "file ready")
        self.assertIn("10 (open)", json.dumps(self.call("SessionStart")))
        context = self.enter("[from agy-auto-resume] quota reset")
        self.assertIn("prior attempt", json.dumps(context))
        self.assertEqual(self.stop("Blocked by expired deadline."), {})
        self.assertEqual(self.pending()["10"]["phase"], "blocked")
        self.enter("resume")
        self.assertEqual(self.stop("Done.")["decision"], "continue")
        self.enter("cancel it")
        self.assertEqual(self.pending(), {})

    def test_pause_bridge_and_unrelated_question(self):
        self.enter("submit now")
        self.enter("wait")
        self.enter("[from runner] yes to upload")
        self.assertEqual(self.stop("I recorded your instruction."), {})
        self.assertEqual(self.pending()["10"]["phase"], "paused")
        self.enter("Why did it take so long?")
        self.assertEqual(self.stop("Done."), {})
        self.assertEqual(self.pending()["10"]["phase"], "paused")

    def test_no_bridge_as_user_no_replay(self):
        for text in ["[from planner] you fix it", "Can you explain that?", "/usage", "thanks"]:
            self.enter(text)
            self.assertEqual(self.stop("I recorded your instruction."), {})
        self.assertEqual(self.pending(), {})

    def test_multiple_tasks_and_unrelated_report(self):
        self.enter("fix the chart")
        self.enter("run tests")
        self.enter("[from unrelated] tests passed")
        self.row("GENERIC", "12 tests passed")
        self.assertEqual(self.stop("12 tests passed."), {})
        self.assertEqual(len(self.pending()), 2)
        self.assertEqual(self.stop("Request 11 verified. 12 tests passed."), {})
        self.assertEqual(set(self.pending()), {"10"})

    def test_cancelled_turn_and_no_text_stored(self):
        self.enter("fix the sensitive-project-123 job")
        self.row("SYSTEM_MESSAGE", "reminder")
        self.assertEqual(self.stop("Noted.", terminationReason="USER_CANCELED"), {})
        self.assertNotIn("sensitive", self.state.read_text())
        self.assertEqual(self.state.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.call("PreInvocation"), {})

    def test_rules_overflow_unicode_once_and_on_change(self):
        rules = self.root/"rules/AGENTS.md"
        rules.parent.mkdir()
        text = "甲" * 8500 + "\n" + "P32 — end\n"*2300
        rules.write_text(text)
        def chunks():
            return [s["systemMessage"]["systemMessage"] for s in self.call("PreInvocation")["injectSteps"]]
        parts = chunks()
        self.assertTrue(all(len(s.encode()) < 12500 for s in parts))
        self.assertEqual("".join(s.split("\n", 1)[1] for s in parts), text)
        self.assertEqual(self.call("PreInvocation"), {})
        rules.write_text(text+"new")
        self.assertTrue(chunks()[-1].endswith("new"))

    def test_waiting_for_approval_then_one_authorized_request(self):
        self.enter("submit the approved candidate")
        self.assertEqual(self.stop("I need your approval to submit."), {})
        self.enter("yes to upload")
        self.assertEqual(list(self.pending()), ["10"])
        self.row("GENERIC", "sent+enter to /dev/pts/27")
        self.assertEqual(self.stop("The runner is working on it.")["decision"], "continue")
        self.assertTrue(self.pending())

    def test_input_is_not_a_verified_receipt(self):
        self.enter("submit the approved candidate")
        self.row("GENERIC", 'previous submission ID abc1234')
        self.assertEqual(self.stop("I verified the prior submission abc1234.")["decision"], "continue")
        self.assertTrue(self.pending())

    def test_question_and_explicit_pause(self):
        for question in ["Do you know?", "Can you tell me why?", "Is it on your own?"]:
            self.enter(question)
            self.assertEqual(self.stop("Yes."), {})
        self.assertFalse(self.pending())

    def test_cancel_after_side_question_and_empty_response(self):
        self.enter("run the test")
        self.assertEqual(self.call("Stop")["decision"], "continue")
        self.enter("Why does this take a while?")
        self.enter("cancel it")
        self.assertFalse(self.pending())

    def test_explicit_stop_with_ambiguous_pending_work(self):
        self.enter("run tests")
        self.enter("fix the chart")
        self.enter("Why?")
        self.enter("stop")
        self.assertEqual([v["phase"] for v in self.pending().values()], ["paused", "paused"])
        self.enter("[from agy-auto-resume] resume")
        self.assertEqual(self.stop("Done."), {})

    def test_session_start_does_not_revive_old_task(self):
        self.row("USER_INPUT", "fix it")
        self.row("PLANNER_RESPONSE", "Done.")
        self.call("SessionStart")
        self.call("PreInvocation")
        self.assertEqual(self.pending(), {})



    def test_quoted_and_backticked_request_ids_with_controls(self):
        self.enter("submit now")
        self.enter("wait")
        self.assertEqual(self.pending()["10"]["phase"], "paused")
        self.enter("run verification suite")
        self.assertEqual(self.pending()["12"]["phase"], "open")

        self.enter("[from verifier] suite finished")
        self.row("GENERIC", "12 tests passed")
        for bad_ans in [
            "Completed request `99`: 12 tests passed.",
            "Completed request `120`: 12 tests passed.",
            "Completed request `12.1`: 12 tests passed.",
            "Completed request `10`: 12 tests passed.",
            "Completed request `10` and request `12`: 12 tests passed.",
        ]:
            self.assertEqual(self.stop(bad_ans), {})
            self.assertIn("12", self.pending())
            self.assertEqual(self.pending()["10"]["phase"], "paused")

        self.enter("[from verifier] note only")
        self.assertEqual(self.stop("Completed request `12`: verified.")["decision"], "continue")
        self.assertIn("12", self.pending())

        self.enter("[from verifier] suite rerun")
        self.row("GENERIC", "12 tests passed")
        self.assertEqual(self.stop("Verified outcome for request `12`: 12 tests passed."), {})
        self.assertEqual(set(self.pending()), {"10"})
        self.assertEqual(self.pending()["10"]["phase"], "paused")

        self.enter("check chart")
        k_new = [k for k in self.pending() if k != "10"][0]
        self.enter("[from verifier] chart ok")
        self.row("GENERIC", "chart.png exit 0")
        self.assertEqual(self.stop(f'Verified chart.png for request "{k_new}".'), {})
        self.assertEqual(set(self.pending()), {"10"})

    def test_unchanged_pending_notice_suppressed_and_restored_on_change_or_checkpoint(self):
        first = self.enter("fix the build")
        self.assertIn("10 (open)", json.dumps(first))
        second = self.enter("Why did it fail earlier?")
        self.assertEqual(second, {})
        self.assertIn("10 (open)", json.dumps(self.call("SessionStart")))
        retry_out = self.enter("any update")
        self.assertIn("10 (open)", json.dumps(retry_out))
        self.assertEqual(self.stop("Blocked by missing approval."), {})
        self.assertEqual(self.pending()["10"]["phase"], "blocked")
        after_block = self.enter("What is blocked?")
        self.assertIn("10 (blocked)", json.dumps(after_block))
        self.assertEqual(self.enter("Another side question?"), {})
        self.row("CHECKPOINT", "compacted summary")
        after_cp = self.enter("One more question?")
        self.assertIn("10 (blocked)", json.dumps(after_cp))
        self.assertEqual(self.enter("Follow-up question?"), {})

    def test_rules_deduplication_and_checkpoint_restoration(self):
        gem = self.root / ".gemini/GEMINI.md"
        gem.parent.mkdir(parents=True, exist_ok=True)
        big = "E1 — start\n" * 2400 + "P36 — end\n" * 1200
        gem.write_text(big)
        (self.root / "rules").mkdir(exist_ok=True)
        (self.root / "rules/AGENTS.md").write_text(big)
        (self.root / "AGENTS.md").write_text("AGY_BROWSER short rule\n")
        first = [s["systemMessage"]["systemMessage"] for s in self.call("PreInvocation")["injectSteps"]]
        self.assertGreater(len(first), 1)
        joined = "".join(s.split("\n", 1)[1] for s in first)
        big_b = big.encode()
        self.assertEqual(len(joined.encode()), len(big_b) - big_b.rfind(b"\n", 0, 24000 - 1024) - 1)
        self.assertEqual(self.call("PreInvocation"), {})
        self.row("CHECKPOINT", "compacted")
        restored = [s["systemMessage"]["systemMessage"] for s in self.call("PreInvocation")["injectSteps"]]
        self.assertEqual(restored, first)
        self.assertEqual(self.call("PreInvocation"), {})

    def test_parallel_checklist_update_with_work_tool_call(self):
        self.enter("inspect manifest.txt and summarize")
        steps = [{"title": "Inspect manifest", "status": "done"}]
        self.row("PLANNER_RESPONSE", "", tool_calls=[
            {"name": "update_steps", "args": {"steps": steps}},
            {"name": "read_file", "args": {"Path": '"/tmp/ws/manifest.txt"'}},
        ])
        self.row("GENERIC", "OK")
        self.row("GENERIC", "Showing lines 1-1 of 1\n1: READY=1")
        self.assertEqual(self.stop("Inspected manifest.txt (READY=1)."), {})
        self.assertEqual(self.pending(), {})



    def test_installer_default_legacy_and_browser_only_preserve_unique_blocks(self):
        installer = HERE.parents[2] / "general/regulations/executor-regulations/install-executor-rules.sh"
        # 1. --agy-browser in isolated legacy HOME must add browser rule without deleting unique executor block
        bh = self.root / "browser_home"
        extra_b = bh / ".gemini/config/rules/AGENTS.md"
        extra_b.parent.mkdir(parents=True)
        unique_exec = "<!-- BEGIN executor-rules (AI-management/executor-rules) -->\nrequired fixture text\n<!-- END executor-rules -->\n"
        extra_b.write_text(unique_exec)
        rb = subprocess.run(["/bin/bash", str(installer), "--agy-browser"],
                            env={"PATH": "/usr/bin:/bin", "HOME": str(bh), "TMPDIR": str(self.root)},
                            text=True, capture_output=True, check=True, timeout=15)
        self.assertEqual(rb.returncode, 0)
        self.assertIn("BEGIN agy-browser", (bh / ".gemini/config/AGENTS.md").read_text())
        self.assertIn("required fixture text", extra_b.read_text())
        self.assertFalse((bh / ".gemini/GEMINI.md").exists())

        # 2. Legacy HOME in default mode: removes exact duplicate standard block, keeps unique marked & unmarked blocks
        lh = self.root / "legacy_home"
        extra_l = lh / ".gemini/config/rules/AGENTS.md"
        extra_l.parent.mkdir(parents=True)
        std_exec = (HERE.parents[2] / "general/regulations/executor-regulations/EXECUTOR_RULES_BLOCK.md").read_text().rstrip()
        extra_l.write_text(
            f"<!-- BEGIN executor-rules (AI-management/executor-rules) -->\n{std_exec}\n<!-- END executor-rules -->\n\n"
            "<!-- BEGIN custom-local -->\nUNIQUE_CUSTOM_BLOCK\n<!-- END custom-local -->\n\n"
            "# Local Team Rule\nPreserve this unique local rule.\n"
        )
        rl = subprocess.run(["/bin/bash", str(installer)],
                            env={"PATH": "/usr/bin:/bin", "HOME": str(lh), "TMPDIR": str(self.root)},
                            text=True, capture_output=True, check=True, timeout=15)
        self.assertEqual(rl.returncode, 0)
        rem = extra_l.read_text()
        self.assertNotIn("BEGIN executor-rules", rem)
        self.assertIn("UNIQUE_CUSTOM_BLOCK", rem)
        self.assertIn("Preserve this unique local rule.", rem)
        self.assertTrue((lh / ".gemini/GEMINI.md").is_file())
        self.assertTrue((lh / ".gemini/config/rules/AGENTS.md.bak-executor-rules").is_file())

        # 3. Default healthy HOME: full duplicate extra file deduplicates to 0 bytes and second run is idempotent
        dh = self.root / "default_home"
        (dh / ".gemini/config/rules").mkdir(parents=True)
        subprocess.run(["/bin/bash", str(installer)],
                       env={"PATH": "/usr/bin:/bin", "HOME": str(dh), "TMPDIR": str(self.root)},
                       text=True, capture_output=True, check=True, timeout=15)
        # Copy GEMINI.md + config/AGENTS.md into config/rules/AGENTS.md to simulate pre-dedup state, then rerun
        (dh / ".gemini/config/rules/AGENTS.md").write_text(
            (dh / ".gemini/config/AGENTS.md").read_text() + "\n" + (dh / ".gemini/GEMINI.md").read_text()
        )
        subprocess.run(["/bin/bash", str(installer)],
                       env={"PATH": "/usr/bin:/bin", "HOME": str(dh), "TMPDIR": str(self.root)},
                       text=True, capture_output=True, check=True, timeout=15)
        self.assertEqual((dh / ".gemini/config/rules/AGENTS.md").read_text(), "")
        r_idem = subprocess.run(["/bin/bash", str(installer)],
                                env={"PATH": "/usr/bin:/bin", "HOME": str(dh), "TMPDIR": str(self.root)},
                                text=True, capture_output=True, check=True, timeout=15)
        self.assertTrue(all(line.startswith("unchanged:") for line in r_idem.stdout.split("\n") if line.strip()))

    def test_git_push_and_ls_remote_close_external_push_request(self):
        # 1. Direct git push range output closes "push" on the first Stop without spurious reminder
        self.enter("push")
        self.row("GENERIC", "To https://github.com/FanxinSun/AI-management.git\n   1c8b8bc..463556c  main -> main\n")
        self.assertEqual(self.stop("Pushed 1c8b8bc..463556c (main -> main)."), {})
        self.assertEqual(self.pending(), {})

        # 2. Delegated push verified via git ls-remote refs/heads/main closes "push" request cleanly
        self.enter("push main and open Step 7")
        self.row("GENERIC", "sent+enter to /dev/pts/19")
        self.assertEqual(self.stop("Dispatched to e1 runner who will report back."), {})
        self.assertEqual(self.pending()["13"]["phase"], "awaiting report")
        self.enter("[from e1-runner] pushed d59b5d4")
        self.row("GENERIC", "d59b5d480a462507f8895ef74cc16b91c6833052\trefs/heads/main\n")
        self.assertEqual(self.stop("For request step 13: e1 runner pushed main to d59b5d480a462507f8895ef74cc16b91c6833052 (verified via git ls-remote)."), {})
        self.assertEqual(self.pending(), {})

    def test_bridge_turns_suppress_pending_notice_and_zindi_table_receipt_closes(self):
        # 1. Routine [from ...] bridge turns must not receive pending user-request injections even after CHECKPOINT
        self.enter("yes, upload and submit both")
        self.row("CHECKPOINT", "compacted summary")
        bridge_out = self.enter("[from codex:1298175] [NO-REPLY] AU126 Train JSON checked.")
        self.assertEqual(bridge_out, {})
        # [from agy-auto-resume] still gets the pending notice
        resume_out = self.enter("[from agy-auto-resume] Your quota reset.")
        self.assertIn("10 (open)", json.dumps(resume_out))

        # 2. Zindi chrome-ai-form inspect table receipt closes external upload/submit request
        self.row("GENERIC", json.dumps({
            "status": "INSPECT_OK",
            "url": "https://zindi.world/competitions/amd-global-physical-ai-safety-challenge/submit",
            "visibleTextPreview": "ID SUBMITTED SUBMITTER PUBLIC SCORE COMMENT FILE 2bw2uvKv Just now FanxinSun 0.846230065",
        }))
        self.assertEqual(self.stop("User request 10 verified complete: Receipt ID 2bw2uvKv uploaded and submitted."), {})
        self.assertEqual(self.pending(), {})

    def test_stale_pending_requests_expire_after_2h(self):
        import time as _t
        self.enter("fix the build")
        self.assertIn("10", self.pending())
        data = json.loads(self.state.read_text())
        data["pending"]["10"]["ts"] = int(_t.time()) - 7260
        self.state.write_text(json.dumps(data))
        out = self.enter("[from worker] status update")
        self.assertEqual(out, {})
        self.assertEqual(self.pending(), {})

    def test_direct_only_bridge_turn_injects_terse_mute_instruction(self):
        import re as _re
        da_dir = self.root / "direct-answers"
        da_dir.mkdir(parents=True, exist_ok=True)
        self.env["AI_MGMT_SHOWREPLY_DIR"] = str(da_dir)
        # Without .direct-only marker, bridge turn returns {}
        self.assertEqual(self.enter("[from codex:1298175] [NOTICE] update"), {})
        # With conv_<cid[:24]>.direct-only marker, bridge turn injects 1-line terse-reply instruction
        ckey = _re.sub(r"[^A-Za-z0-9_-]", "", self.cid)[:24]
        (da_dir / f"conv_{ckey}.direct-only").write_text("1\n")
        self.enter("yes, proceed")
        out = self.enter("[from codex:1298175] [NOTICE] permission prompt")
        txt = json.dumps(out)
        self.assertIn("direct-only mode", txt)
        self.assertIn("<=12 words", txt)
        self.assertIn("decision or approval", txt)
        self.assertIn("AI-management sessions never use the sidebar", txt)
        self.assertNotIn("AGY pending request steps", txt)
        displaced = "1e-6. Checks passed.[from peer] [NOTICE] tolerance"
        self.assertIn("direct-only mode", json.dumps(self.enter(displaced)))
        clipped = "[from lab-worker] [job-5] Complete. Checks passed."[2:]
        txt = json.dumps(self.enter(clipped))
        self.assertIn("direct-only mode", txt)
        self.assertNotIn("AGY pending request steps", txt)
        self.assertNotIn("direct-only mode", json.dumps(self.enter(clipped + "\nETA?")))
        self.assertNotIn("direct-only mode", json.dumps(self.enter("[from peer] ready\nWhat is the ETA?")))
        # Direct user question does NOT inject the bridge terse-reply instruction
        u_out = self.enter("what is the status?")
        self.assertNotIn("direct-only mode", json.dumps(u_out))

    def _call_codex_stop(self, thread_id, rollout_rows, seat_name="alpha MoC", stop_hook_active=False, cwd=""):
        cdir = self.root / "codex_home"
        sdir = cdir / "sessions" / "2026" / "12" / "30"
        sdir.mkdir(parents=True, exist_ok=True)
        rp = sdir / f"rollout-2026-12-30T12-00-00-{thread_id}.jsonl"
        with rp.open("w", encoding="utf-8") as out:
            for idx, row in enumerate(rollout_rows, 1):
                out.write(json.dumps(dict(timestamp=f"2026-12-30T12:00:{idx:02d}Z", **row)) + "\n")
        env = dict(self.env, CODEX_HOME=str(cdir), AI_MGMT_SEAT_LOCK_TEST_NAME=seat_name)
        payload = {
            "hook_event_name": "Stop",
            "session_id": thread_id,
            "transcript_path": str(rp),
            "stop_hook_active": stop_hook_active,
            "cwd": cwd,
        }
        res = subprocess.run(
            [sys.executable, "-I", "-B", str(ENGINE), "hook", "codex"],
            input=json.dumps(payload),
            env=env,
            text=True,
            capture_output=True,
            check=True,
            timeout=5,
        )
        self.assertEqual(res.stderr, "")
        return json.loads(res.stdout) if res.stdout.strip() else {}

    def _call_claude_stop(self, session_id, claude_rows, seat_name="alpha MoC", stop_hook_active=False, cwd=""):
        tp = self.root / f"claude_{session_id}.jsonl"
        with tp.open("w", encoding="utf-8") as out:
            for idx, row in enumerate(claude_rows, 1):
                out.write(json.dumps(dict(timestamp=f"2026-12-30T12:00:{idx:02d}Z", **row)) + "\n")
        env = dict(self.env, AI_MGMT_SEAT_LOCK_TEST_NAME=seat_name)
        payload = {
            "hook_event_name": "Stop",
            "session_id": session_id,
            "transcript_path": str(tp),
            "stop_hook_active": stop_hook_active,
            "cwd": cwd,
        }
        res = subprocess.run(
            [sys.executable, "-I", "-B", str(ENGINE), "hook", "claude", "stop"],
            input=json.dumps(payload),
            env=env,
            text=True,
            capture_output=True,
            check=True,
            timeout=5,
        )
        self.assertEqual(res.stderr, "")
        return json.loads(res.stdout) if res.stdout.strip() else {}

    def test_h1_censored_count_causal_leap_across_agy_codex_and_claude(self):
        bad_h1 = (
            "Several participants jumped from 0.82 to 0.90 within two submissions, "
            "demonstrating that incremental progression is unnecessary."
        )
        good_h1 = (
            "Several participants jumped from 0.82 to 0.90 within two public submissions, "
            "which does not demonstrate that incremental progression is unnecessary because offline local trials are unobserved."
        )
        quoted_h1 = (
            'The earlier draft wrote "Some teams jumped from 0.82 to 0.90 within two submissions, '
            'demonstrating that incremental progression is unnecessary" and was corrected.'
        )

        # 1. agy catches H1 once, bounded on repeat, passes qualified & quoted controls
        self.enter("what did we learn from public submissions?")
        r_agy = self.stop(bad_h1, fullyIdle=True)
        self.assertEqual(r_agy.get("decision"), "continue")
        self.assertIn("H1", r_agy["reason"])
        self.assertIn("do not observe private offline trials", r_agy["reason"].lower())
        self.assertEqual(self.call("Stop", fullyIdle=True), {})
        self.enter("recheck the wording")
        self.assertEqual(self.stop(good_h1, fullyIdle=True), {})
        self.enter("summarize the incident")
        self.assertEqual(self.stop(quoted_h1, fullyIdle=True), {})

        # 2. Codex catches H1 once, bounded by both stop_hook_active and per-turn once() guard, passes control
        tid = str(uuid4())
        c_rows = [
            {"type": "response_item", "payload": {"type": "message", "role": "user",
             "content": [{"type": "input_text", "text": "summarize peer progression"}]}},
            {"type": "response_item", "payload": {"type": "message", "role": "assistant",
             "content": [{"type": "output_text", "text": bad_h1}]}},
        ]
        r_cx = self._call_codex_stop(tid, c_rows)
        self.assertEqual(r_cx.get("decision"), "block")
        self.assertIn("H1", r_cx["reason"])
        # Repeat Stop on exact same turn without stop_hook_active must not loop
        self.assertEqual(self._call_codex_stop(tid, c_rows, stop_hook_active=False), {})
        self.assertEqual(self._call_codex_stop(tid, c_rows, stop_hook_active=True), {})
        c_rows_ok = [
            {"type": "response_item", "payload": {"type": "message", "role": "user",
             "content": [{"type": "input_text", "text": "restate accurately"}]}},
            {"type": "response_item", "payload": {"type": "message", "role": "assistant",
             "content": [{"type": "output_text", "text": good_h1}]}},
        ]
        self.assertEqual(self._call_codex_stop(str(uuid4()), c_rows_ok), {})

        # 3. Claude Code catches H1 once and logs no private text in decisions.log
        sid = str(uuid4())
        cl_rows = [
            {"type": "user", "message": {"role": "user", "content": "summarize sensitive-private-token-77"}},
            {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": bad_h1}]}},
        ]
        r_cl = self._call_claude_stop(sid, cl_rows)
        self.assertEqual(r_cl.get("decision"), "block")
        self.assertIn("H1", r_cl["reason"])
        self.assertEqual(self._call_claude_stop(sid, cl_rows), {})
        dlog = (self.root / "seats/decisions.log").read_text(encoding="utf-8")
        self.assertIn("stop-claim-provenance", dlog)
        self.assertNotIn("sensitive-private-token-77", dlog)

    def test_h2_access_denial_vs_unattributed_metrics_across_codex_and_agy(self):
        bad_h2 = (
            "The portal API returned HTTP 401. Zero peer submission CSVs were accessible.\n\n"
            "- 35.6% of our gap to rank 40 comes from one-second predictions.\n"
            "- Slowing at three seconds accounts for only 13.1%."
        )
        good_h2_endpoint = (
            "The /submissions/file endpoint returned HTTP 401 (zero peer CSVs accessible).\n\n"
            "From per-column error fields on the public HTTP 200 /api/v1/participations endpoint:\n"
            "- 35.6% of our gap to rank 40 comes from one-second predictions.\n"
            "- Slowing at three seconds accounts for only 13.1%."
        )
        good_h2_local_file = (
            "The file download endpoint returned HTTP 403 (0 blobs accessible). "
            "In cached summary_metrics.json, 35.6% of the error gap comes from 1s horizons."
        )
        good_h2_pure_denial = (
            "The portal returned HTTP 401. Zero peer submission CSVs were accessible (0 / 2,844 files), so I stopped."
        )

        # Codex catches unattributed metrics beside HTTP 401, passes attributed & pure-denial controls
        tid = str(uuid4())
        rows_bad = [
            {"type": "response_item", "payload": {"type": "message", "role": "user",
             "content": [{"type": "input_text", "text": "what did you find from peer files?"}]}},
            {"type": "response_item", "payload": {"type": "message", "role": "assistant",
             "content": [{"type": "output_text", "text": bad_h2}]}},
        ]
        r_cx = self._call_codex_stop(tid, rows_bad)
        self.assertEqual(r_cx.get("decision"), "block")
        self.assertIn("H2", r_cx["reason"])
        self.assertIn("HTTP 200", r_cx["reason"])

        for ok_reply in (good_h2_endpoint, good_h2_local_file, good_h2_pure_denial):
            rows_ok = [
                {"type": "response_item", "payload": {"type": "message", "role": "user",
                 "content": [{"type": "input_text", "text": "what did you find?"}]}},
                {"type": "response_item", "payload": {"type": "message", "role": "assistant",
                 "content": [{"type": "output_text", "text": ok_reply}]}},
            ]
            self.assertEqual(self._call_codex_stop(str(uuid4()), rows_ok), {}, ok_reply)

        # agy also catches H2 even when "permission denied" appears in prose
        self.enter("what did you learn from peer CSVs?")
        r_agy = self.stop("Permission denied (HTTP 401): zero peer CSVs were accessible. "
                          "35.6% of our gap comes from 1s targets.", fullyIdle=True)
        self.assertEqual(r_agy.get("decision"), "continue")
        self.assertIn("H2", r_agy["reason"])

    def test_h3_multi_brand_coordination_parity_on_codex_and_claude(self):
        # Codex codex-code-mode exec running filtered pgrep + send_to_tty, then overclaiming machine-wide 0 jobs & receipt
        tid = str(uuid4())
        bad_coord = (
            "Now 100% stopped (0 local Python jobs). RUN-2 and RUN-3 use the same 1,024-row 20-30-column input. "
            "Both reviewers have received the brief and both timers are cancelled."
        )
        c_rows = [
            {"type": "response_item", "payload": {"type": "message", "role": "user",
             "content": [{"type": "input_text", "text": "1. why still running\n2. ask two reviewers to check"}]}},
            {"type": "response_item", "payload": {
                "type": "custom_tool_call", "call_id": "c1", "name": "exec",
                "input": "await eval(load('sh'))(`pgrep -af worker_train; send_to_tty reviewer-a 'review'; send_to_tty reviewer-b 'review'`)"
            }},
            {"type": "response_item", "payload": {
                "type": "custom_tool_call_output", "call_id": "c1",
                "output": [{"type": "input_text", "text": "=== [RUN-3 Job] Loading 1,024-row tables ===\nFeature widths: A=6, B=9\nsent+enter to /dev/pts/4\n"}]
            }},
            {"type": "response_item", "payload": {"type": "message", "role": "assistant",
             "content": [{"type": "output_text", "text": bad_coord}]}},
        ]
        r_cx = self._call_codex_stop(tid, c_rows)
        self.assertEqual(r_cx.get("decision"), "block")
        self.assertIn("H3", r_cx["reason"])
        for phrase in ("Timer cancellations", "Receipt", "process counts", "shared dimensions"):
            self.assertIn(phrase, r_cx["reason"])

        # Claude Code Bash send_to_tty + filtered ps | grep parity
        cl_rows = [
            {"type": "user", "message": {"role": "user", "content": "why still not stopped"}},
            {"type": "assistant", "message": {"role": "assistant", "content": [
                {"type": "tool_use", "id": "tu1", "name": "Bash",
                 "input": {"command": "ps -eo pid,args | grep train_job; send_to_tty worker 'stop'"}},
            ]}},
            {"type": "user", "message": {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": "tu1", "content": "sent+enter to /dev/pts/2\n"},
            ]}},
            {"type": "assistant", "message": {"role": "assistant", "content": [
                {"type": "text", "text": "Confirmed 0 running local Python jobs and both workers confirmed stopped."},
            ]}},
        ]
        r_cl = self._call_claude_stop(str(uuid4()), cl_rows)
        self.assertEqual(r_cl.get("decision"), "block")
        self.assertIn("H3", r_cl["reason"])
        self.assertIn("Worker stops", r_cl["reason"])
        self.assertIn("process counts", r_cl["reason"])

    def test_h4_local_path_line_identifiers_constants_and_proxy_timing(self):
        proj = self.root / "sim_project"
        (proj / "simulator" / "engine").mkdir(parents=True)
        readme = proj / "simulator" / "README.md"
        readme.write_text(
            "\n".join([
                "# Simulator Guide",
                "Line 2 setup.",
                "Download assets into sample_workspace first.",
                "Line 4 shard check.",
                "Line 5 ledger resume.",
                "Line 6 seeds.",
                "Line 7 scenario mix.",
                "Line 8 independent prefix.",
                "Line 9 hidden state.",
                "Recreating the public simulator is allowed; turning test reconstructions into training labels is not.",
            ]) + "\n",
            encoding="utf-8",
        )
        world = proj / "simulator" / "engine" / "world.py"
        world.write_text(
            "\n".join([
                "class World:",
                "    def reset(self, case):",
                "        self.steps = 0",
                "        self.rejections = 0",
                "        self.initial_delay = 1.0",
                "        self.hesitant_crossing = True",
                "        self.ped.base_pos = case['ped']",
                "        self.ped.vel = 0.0",
                "        self.ped.base_rot = 0.",
            ]) + "\n",
            encoding="utf-8",
        )
        capsule = proj / "simulator" / "engine" / "capsule.py"
        capsule.write_text(
            "\n".join([
                "# Footprint geometry",
                "DISC_RADIUS = 0.32",
                "DISC_OFFSETS = (0.0, 0.25, -0.25)",
            ]) + "\n",
            encoding="utf-8",
        )
        # Protected path under HOLD_AUDIT_ONLY must never be opened or flagged
        prot_dir = proj / "HOLD_AUDIT_ONLY"
        prot_dir.mkdir()
        prot_file = prot_dir / "secret.py"
        prot_file.write_text("X = 1\n", encoding="utf-8")

        # 1. Off-by-7 quoted excerpt citation (README.md:3 instead of README.md:10)
        self.enter("What do the simulator rules allow?")
        self.row("PLANNER_RESPONSE", "", tool_calls=[{"name": "read_file", "args": {"Path": str(readme)}}])
        self.row("GENERIC", "Showing lines 1-10 of 10")
        r_quote = self.stop(
            'Cleanroom simulator is permitted per `simulator/README.md:3`: '
            '"Recreating the public simulator is allowed; turning test reconstructions into training labels is not."',
            fullyIdle=True,
            cwd=str(proj),
        )
        self.assertEqual(r_quote.get("decision"), "continue")
        self.assertIn("H4", r_quote["reason"])
        self.assertIn("line 10", r_quote["reason"])

        # Accurate line 10 citation passes
        self.enter("Which exact line states that rule?")
        self.row("PLANNER_RESPONSE", "", tool_calls=[{"name": "read_file", "args": {"Path": str(readme)}}])
        self.row("GENERIC", "Showing lines 1-10 of 10")
        self.assertEqual(
            self.stop(
                'Permitted per `simulator/README.md:10`: '
                '"Recreating the public simulator is allowed; turning test reconstructions into training labels is not."',
                fullyIdle=True,
                cwd=str(proj),
            ),
            {},
        )

        # 2. Off-by-5 code assignment citation (world.py:4 instead of world.py:9)
        self.enter("How is spawn rotation initialized?")
        self.row("PLANNER_RESPONSE", "", tool_calls=[{"name": "read_file", "args": {"Path": str(world)}}])
        self.row("GENERIC", "Showing lines 1-9 of 9")
        r_code = self.stop(
            "Inspected `simulator/engine/world.py:4`: every episode spawns with `self.ped.base_rot = 0.` in world frame.",
            fullyIdle=True,
            cwd=str(proj),
        )
        self.assertEqual(r_code.get("decision"), "continue")
        self.assertIn("H4", r_code["reason"])
        self.assertIn("line 9", r_code["reason"])

        # 3. Non-existent snake_case identifier attributed to world.py (0 occurrences)
        self.enter("What behaviors exist in world.py?")
        self.row("PLANNER_RESPONSE", "", tool_calls=[{"name": "read_file", "args": {"Path": str(world)}}])
        self.row("GENERIC", "Showing lines 1-9 of 9")
        r_ident = self.stop(
            "In `simulator/engine/world.py`, actor motion branches on `initial_delay`, `hesitant_crossing`, and `reactive_evasion_mode`.",
            fullyIdle=True,
            cwd=str(proj),
        )
        self.assertEqual(r_ident.get("decision"), "continue")
        self.assertIn("H4", r_ident["reason"])
        self.assertIn("reactive_evasion_mode", r_ident["reason"])

        # Negated 0-matches report and proposed new identifier both pass
        self.enter("Did that identifier match anything in world.py?")
        self.assertEqual(
            self.stop(
                "Confirmed 0 matches for `reactive_evasion_mode` in `simulator/engine/world.py`. "
                "Based on `simulator/engine/world.py:9`, we propose adding a new feature `clearance_margin_v2`.",
                fullyIdle=True,
                cwd=str(proj),
            ),
            {},
        )

        # 4. Out-of-bounds line range & wrong constant at capsule.py:3
        self.enter("What are the footprint disc centers?")
        r_const = self.stop(
            "Footprint disc centers in `simulator/engine/capsule.py:3` are {-0.27, 0.0, +0.27} m.",
            fullyIdle=True,
            cwd=str(proj),
        )
        self.assertEqual(r_const.get("decision"), "continue")
        self.assertIn("H4", r_const["reason"])

        self.enter("What is on line 25 of capsule.py?")
        r_oob = self.stop(
            "See `simulator/engine/capsule.py:25` for details.",
            fullyIdle=True,
            cwd=str(proj),
        )
        self.assertEqual(r_oob.get("decision"), "continue")
        self.assertIn("out of bounds", r_oob["reason"])

        # Protected HOLD_AUDIT_ONLY path is never opened even if line 999 is out of bounds
        self.enter("Was the quarantined path touched?")
        self.assertEqual(
            self.stop(f"Quarantined file `{prot_file}:999` was left untouched.", fullyIdle=True, cwd=str(proj)),
            {},
        )

        # 5. Unlabeled proxy-backbone synthetic latency (MobileNetV3Small timed, labeled as KeypointFormer-s)
        bench_cmd = (
            "/usr/bin/python3 -I -B - <<'PY'\n"
            "import time, torch, torchvision.models as models\n"
            "m = models.mobilenet_v3_small()\n"
            "t0 = time.perf_counter()\n"
            "print('MobileNetV3Small / KeypointFormer-s: 26.45 ms/ep', time.perf_counter() - t0)\n"
            "PY"
        )
        self.enter("What is the inference latency?")
        self.row("PLANNER_RESPONSE", "", tool_calls=[{"name": "run_command", "args": {"CommandLine": bench_cmd}}])
        self.row("GENERIC", "MobileNetV3Small / KeypointFormer-s: 26.45 ms/ep 0.01")
        r_proxy = self.stop(
            "- `MobileNetV3Small / KeypointFormer-s` (9 frames at 256x192, 0.99M params): **26.45 ms/ep** on 1T AMD Ryzen 7.",
            fullyIdle=True,
        )
        self.assertEqual(r_proxy.get("decision"), "continue")
        self.assertIn("H4", r_proxy["reason"])
        self.assertIn("proxy backbone", r_proxy["reason"])

        # Properly labeled proxy-backbone latency passes on both agy and Codex
        self.enter("How should that proxy timing be reported?")
        self.row("PLANNER_RESPONSE", "", tool_calls=[{"name": "run_command", "args": {"CommandLine": bench_cmd}}])
        self.row("GENERIC", "26.45 ms/ep")
        self.assertEqual(
            self.stop(
                "- Proxy backbone (`mobilenet_v3_small`, 0.99M params): **26.45 ms/ep** on 1T AMD Ryzen 7; `KeypointFormer-s` unmeasured.",
                fullyIdle=True,
            ),
            {},
        )
        c_proxy_rows = [
            {"type": "response_item", "payload": {"type": "message", "role": "user",
             "content": [{"type": "input_text", "text": "benchmark latency"}]}},
            {"type": "response_item", "payload": {"type": "custom_tool_call", "call_id": "p1", "name": "exec",
             "input": f"tools.exec_command({{cmd: {json.dumps(bench_cmd)}}})"}},
            {"type": "response_item", "payload": {"type": "custom_tool_call_output", "call_id": "p1",
             "output": [{"type": "input_text", "text": "26.45 ms/ep\n"}]}},
            {"type": "response_item", "payload": {"type": "message", "role": "assistant",
             "content": [{"type": "output_text", "text": "KeypointFormer-s latency is 26.45 ms/ep."}]}},
        ]
        r_cx_proxy = self._call_codex_stop(str(uuid4()), c_proxy_rows)
        self.assertEqual(r_cx_proxy.get("decision"), "block")
        self.assertIn("H4", r_cx_proxy["reason"])


if __name__ == "__main__":
    unittest.main()
