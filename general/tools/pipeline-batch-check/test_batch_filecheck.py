#!/usr/bin/env python3
"""Offline tests for batch_filecheck.py: per-file evidence/verdicts, corrupt retention, HOLD, and zero waiting."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "batch_filecheck.py"


class BatchFilecheckTest(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root = Path(td.name)
        self.runs = self.root / "runs/ST"
        self.rundir = self.runs / "splitA"
        self.rundir.mkdir(parents=True)
        self.data = self.root / "downloads"
        self.data.mkdir()
        self.checker = self.root / "check_one.py"
        self.checker.write_text(
            "import pathlib, sys\n"
            "fid = sys.argv[1]\n"
            "p = pathlib.Path(sys.argv[2]) / (fid + '.dat')\n"
            "txt = p.read_text()\n"
            "if 'CORRUPT' in txt:\n"
            "    sys.stderr.write(f'corrupt payload in {fid}\\n')\n"
            "    sys.exit(7)\n"
            "print(f'verified {fid} bytes={len(txt)}')\n"
        )

    def write_files_tsv(self, rows):
        lines = ["id\tstatus\tstep\tutc"]
        for fid, st in rows:
            lines.append(f"{fid}\t{st}\tS2\t2026-12-15T12:00:00Z")
        (self.rundir / "files.tsv").write_text("\n".join(lines) + "\n")

    def make_payload(self, fid, body):
        p = self.data / f"{fid}.dat"
        p.write_text(body)
        return p

    def run_tool(self, *args):
        cmd = [sys.executable, "-I", "-B", str(SCRIPT), "--rundir", str(self.rundir), *args,
               "--", sys.executable, "-I", "-B", str(self.checker), "{fid}", str(self.data)]
        return subprocess.run(cmd, text=True, capture_output=True, timeout=10)

    def test_mixed_batch_flags_and_retains_corrupt_file_with_separate_verdicts(self):
        f1 = self.make_payload("aaaa1111", "OK_ONE")
        f2 = self.make_payload("bbbb2222", "CORRUPT_TWO")
        f3 = self.make_payload("cccc3333", "OK_THREE")
        f4 = self.make_payload("dddd4444", "IN_PROGRESS_IGNORED")
        self.write_files_tsv([
            ("aaaa1111", "DONE"),
            ("bbbb2222", "DONE"),
            ("cccc3333", "DONE"),
            ("dddd4444", "RUNNING"),
        ])

        t0 = time.monotonic()
        res = self.run_tool("--accept")
        elapsed = time.monotonic() - t0
        self.assertLess(elapsed, 2.0)  # zero waiting for RUNNING dddd4444
        self.assertEqual(res.returncode, 1)

        # Every ready DONE file got its own separate verdict receipt and evidence hash
        vdir = self.rundir / "verdicts"
        r1 = json.loads((vdir / "aaaa1111.verdict.json").read_text())
        r2 = json.loads((vdir / "bbbb2222.verdict.json").read_text())
        r3 = json.loads((vdir / "cccc3333.verdict.json").read_text())
        self.assertFalse((vdir / "dddd4444.verdict.json").exists())

        self.assertEqual(r1["verdict"], "PASS")
        self.assertTrue(r1["accepted"])
        self.assertIn("verified aaaa1111", r1["stdout"])
        self.assertEqual(r2["verdict"], "FAIL")
        self.assertFalse(r2["accepted"])
        self.assertEqual(r2["exit_code"], 7)
        self.assertIn("corrupt payload in bbbb2222", r2["stderr"])
        self.assertEqual(r3["verdict"], "PASS")
        self.assertTrue(r3["accepted"])
        self.assertEqual(len({r1["evidence_sha256"], r2["evidence_sha256"], r3["evidence_sha256"]}), 3)

        # accepted-files.tsv contains ONLY aaaa1111 and cccc3333, never corrupt bbbb2222 or RUNNING dddd4444
        acc = (self.rundir / "accepted-files.tsv").read_text()
        self.assertIn("aaaa1111\t", acc)
        self.assertIn("cccc3333\t", acc)
        self.assertNotIn("bbbb2222", acc)
        self.assertNotIn("dddd4444", acc)

        # All files (especially corrupt bbbb2222) are retained on disk; batch_filecheck never deletes files
        for fp in (f1, f2, f3, f4):
            self.assertTrue(fp.is_file())

    def test_hold_on_fail_sets_hold_and_blocks_further_acceptances(self):
        self.make_payload("1111aaaa", "VALID_1")
        self.make_payload("2222bbbb", "CORRUPT_2")
        self.make_payload("3333cccc", "VALID_3")
        self.write_files_tsv([("1111aaaa", "DONE"), ("2222bbbb", "DONE"), ("3333cccc", "DONE")])

        res = self.run_tool("--accept", "--hold-on-fail")
        self.assertEqual(res.returncode, 1)
        hold_file = self.runs / "HOLD"
        self.assertTrue(hold_file.is_file())
        self.assertIn("2222bbbb", hold_file.read_text())
        self.assertIn("User direct instruction lifts any hold", hold_file.read_text())

        # 1111aaaa (before failure) was accepted; 2222bbbb (failed) and 3333cccc (after HOLD tripped) were NOT accepted
        acc = (self.rundir / "accepted-files.tsv").read_text()
        self.assertIn("1111aaaa\t", acc)
        self.assertNotIn("2222bbbb", acc)
        self.assertNotIn("3333cccc", acc)
        # Yet 3333cccc still received its own check receipt showing accepted=False
        r3 = json.loads((self.rundir / "verdicts/3333cccc.verdict.json").read_text())
        self.assertEqual(r3["verdict"], "PASS")
        self.assertFalse(r3["accepted"])

        # Subsequent --accept call while HOLD exists is refused with exit code 4
        res2 = self.run_tool("--accept")
        self.assertEqual(res2.returncode, 4)

    def test_dry_run_and_max_files_pilot_gate_and_idempotency(self):
        self.make_payload("aaaa0001", "VALID_A")
        self.make_payload("aaaa0002", "VALID_B")
        self.write_files_tsv([("aaaa0001", "DONE"), ("aaaa0002", "DONE")])

        # Audit-only mode (no --accept) writes verdicts without creating accepted-files.tsv
        r_dry = self.run_tool("--max-files", "1")
        self.assertEqual(r_dry.returncode, 0)
        self.assertFalse((self.rundir / "accepted-files.tsv").exists())
        self.assertTrue((self.rundir / "verdicts/aaaa0001.verdict.json").is_file())
        self.assertFalse((self.rundir / "verdicts/aaaa0002.verdict.json").exists())

        # Pilot 1-file accept, then full drain skips already-accepted aaaa0001
        r_p1 = self.run_tool("--accept", "--max-files", "1")
        self.assertEqual(r_p1.returncode, 0)
        r_rest = self.run_tool("--accept")
        self.assertEqual(r_rest.returncode, 0)
        acc_lines = [l for l in (self.rundir / "accepted-files.tsv").read_text().split("\n") if l and not l.startswith("#")]
        self.assertEqual([l.split("\t")[0] for l in acc_lines], ["aaaa0001", "aaaa0002"])

    def test_rejects_non_done_explicit_fid(self):
        self.make_payload("ffff9999", "PARTIAL")
        self.write_files_tsv([("ffff9999", "RUNNING")])
        res = self.run_tool("--fid", "ffff9999", "--accept")
        self.assertEqual(res.returncode, 2)
        self.assertFalse((self.rundir / "accepted-files.tsv").exists())



    def test_standard_holds_effective_even_with_custom_hold_file(self):
        self.make_payload("aaaa0001", "VALID_A")
        self.write_files_tsv([("aaaa0001", "DONE")])
        # Parent runs/<ST>/HOLD must still block --accept even when --hold-file points elsewhere
        parent_hold = self.runs / "HOLD"
        parent_hold.write_text("hold")
        custom_hold = self.rundir / "ANOTHER-HOLD"
        r1 = self.run_tool("--accept", "--hold-file", str(custom_hold))
        self.assertEqual(r1.returncode, 4)
        self.assertFalse((self.rundir / "accepted-files.tsv").exists())

        # Rundir-local HOLD must also block --accept when --hold-file points elsewhere
        parent_hold.unlink()
        local_hold = self.rundir / "HOLD"
        local_hold.write_text("hold")
        r2 = self.run_tool("--accept", "--hold-file", str(custom_hold))
        self.assertEqual(r2.returncode, 4)
        self.assertFalse((self.rundir / "accepted-files.tsv").exists())

        # Custom --hold-file itself also blocks --accept when present alone
        local_hold.unlink()
        custom_hold.write_text("hold")
        r3 = self.run_tool("--accept", "--hold-file", str(custom_hold))
        self.assertEqual(r3.returncode, 4)
        self.assertFalse((self.rundir / "accepted-files.tsv").exists())

    def test_rejects_constant_checker_template_lacking_fid_placeholder(self):
        p_ok = self.make_payload("aaaa0001", "VALID_A")
        self.make_payload("bbbb0002", "CORRUPT_B")
        self.write_files_tsv([("aaaa0001", "DONE"), ("bbbb0002", "DONE")])
        cmd = [
            sys.executable, "-I", "-B", str(SCRIPT),
            "--rundir", str(self.rundir), "--accept",
            "--", sys.executable, "-I", "-B", str(self.checker), "aaaa0001", str(self.data),
        ]
        res = subprocess.run(cmd, text=True, capture_output=True, timeout=10)
        self.assertEqual(res.returncode, 2)
        self.assertIn("{fid}", res.stderr)
        self.assertFalse((self.rundir / "accepted-files.tsv").exists())
        self.assertTrue(p_ok.is_file())


if __name__ == "__main__":
    unittest.main()
