"""Exercise the read-only vote checker with synthetic, digest-pinned Markdown."""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


CHECKER = Path(__file__).with_name("check_unanimity.py").resolve()
TEMPLATES = CHECKER.parents[2] / "templates/independent-review-vote"


class UnanimityTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.voters = ["aa", "bb", "cc"]
        self.actions = {"A": "Retire Council Codex after handoff", "B": "Keep the audit seat"}
        self.ballot = self.freeze(self.actions)

    def pin(self, name, text):
        data = text.encode("utf-8")
        path = self.root / name
        path.write_bytes(data)
        return hashlib.sha256(data).hexdigest(), str(path)

    def freeze(self, actions):
        scope = {"voters": self.voters, "actions": actions}
        return self.pin("ballot.md", "# R0\nVote-Scope: " + json.dumps(scope) + "\n")

    def vote(self, sender, *, note="", **changes):
        row = dict(ballot=self.ballot[0], round="R1", voter=sender, yes=["A", "B"])
        row.update(changes)
        text = note + "\nVote-Assent: " + json.dumps(row) + "\n"
        return ["--vote", sender, *self.pin(sender + ".md", text)]

    def check(self, expected, *votes, action="A", stage="R1", count=None):
        args = [sys.executable, "-I", "-B", str(CHECKER), "--ballot", *self.ballot,
                "--round", stage, "--action", action]
        for vote in votes:
            args.extend(vote)
        result = subprocess.run(args, cwd=self.root, capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        if count:
            self.assertIn(count, result.stdout)
        if expected == 0:
            self.assertIn(self.actions[action], result.stdout)

    def test_only_explicit_assent_counts_for_each_action(self):
        votes = [self.vote("aa"), self.vote("bb"),
                 self.vote("cc", note="Retain either Codex lead.", yes=["B"])]
        self.check(1, *votes, count="2/3")
        self.check(0, *votes, action="B", count="3/3")
        self.check(0, *(self.vote(v, round="R0") for v in self.voters), stage="R0", count="3/3")

    def test_cannot_substitute_a_council_for_a_moc(self):
        self.ballot = self.freeze({"M": "Retire MoC-S after handoff"})
        self.check(2, *(self.vote(v, yes=["M"]) for v in self.voters), action="A")

    def test_templates_bind_both_rounds_to_the_original_ballot(self):
        r0 = (TEMPLATES / "sealed_r0_ballot_template.md").read_text()
        r1 = (TEMPLATES / "r1_diff_synthesis_template.md").read_text()
        for i, voter in enumerate(self.voters, 1):
            r0 = r0.replace(f"<voter-{i}-slug>", voter)
        self.ballot = self.pin("ballot.md", r0)
        scope, = (s for s in r0.splitlines() if s.startswith("Vote-Scope: "))
        self.actions = json.loads(scope.split(": ", 1)[1])["actions"]
        for stage, template in (("R0", r0), ("R1", r1)):
            row, = (s for s in template.splitlines() if s.startswith("Vote-Assent: "))
            data = json.loads(row.split(": ", 1)[1])
            self.assertEqual(data["yes"], [])
            votes = []
            for voter in self.voters:
                data.update(ballot=self.ballot[0], voter=voter, yes=["A"])
                receipt = self.pin(voter + ".md", "Vote-Assent: " + json.dumps(data))
                votes.append(["--vote", voter, *receipt])
            self.check(0, *votes, stage=stage, count="3/3")

    def test_ambiguous_scope_fails(self):
        for actions in ('{"A":"Keep X","A":"Retire X"}', '{"A":"Keep X","B":"Keep X"}'):
            row = 'Vote-Scope: {"voters":["aa","bb","cc"],"actions":' + actions + '}'
            self.ballot = self.pin("ballot.md", row)
            self.check(2)
        self.voters.append("aa")
        self.ballot = self.freeze(self.actions)
        self.check(2)

    def test_frozen_roster(self):
        aa, bb = self.vote("aa"), self.vote("bb")
        self.check(1, count="0/3")
        self.check(1, aa, bb, count="2/3")
        self.check(1, aa, bb, self.vote("cc", yes=[]), count="2/3")
        self.check(2, aa, bb, aa)
        self.check(2, aa, bb, self.vote("dd"))

    def test_invalid_assent(self):
        for changes in ({"round": "R0"}, {"ballot": "0" * 64}, {"voter": "aa"},
                        {"yes": ["A", "X"]}, {"yes": ["A", "A"]}, {"yes": "A"},
                        {"note": "Vote-Assent: {}"}):
            with self.subTest(changes=changes):
                self.check(2, self.vote("aa"), self.vote("bb"), self.vote("cc", **changes))

    def test_mutated_files_fail_against_the_original_receipts(self):
        votes = [self.vote(v) for v in self.voters]
        for file in (self.ballot[-1], votes[2][-1]):
            with self.subTest(file=file):
                path = Path(file)
                original = path.read_bytes()
                path.write_bytes(original + b"changed\n")
                self.check(2, *votes)
                path.write_bytes(original)


if __name__ == "__main__":
    unittest.main()
