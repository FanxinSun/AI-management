"""Run with python3 -IB codex/skills/test_install_review_skills.py."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
INSTALL = HERE / "install-review-skills.py"
SKILLS = ("auditor-claim-review", "planner-release-criteria")


class InstallTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.root = self.home / "custom-codex"
        self.policy = self.root / "AGENTS.md"

    def invoke(self, *args, status=0, root=None):
        result = subprocess.run([sys.executable, "-IB", str(INSTALL), *args],
                                env=dict(os.environ, HOME=str(self.home), CODEX_HOME=str(root or self.root)),
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)

    def test_check_and_skills_only(self):
        self.invoke("--check", status=1)
        self.assertFalse(self.root.exists())
        self.invoke()
        self.invoke("--check")
        self.assertFalse(self.policy.exists())
        for name in SKILLS:
            path = self.root / "skills" / name / "SKILL.md"
            self.assertEqual(path.read_bytes(), (HERE / name / "SKILL.md").read_bytes())
        self.assertEqual(list(self.home.iterdir()), [self.root])

    def test_policy_roundtrip(self):
        self.root.mkdir()
        self.policy.write_bytes(b"existing policy\r\n")
        self.policy.chmod(0o600)
        self.invoke("--policy")
        installed = self.policy.read_bytes()
        self.assertTrue(installed.startswith(b"existing policy\r\n"))
        self.assertEqual(self.policy.stat().st_mode & 0o777, 0o600)
        for name in SKILLS:
            self.assertEqual(installed.count(f"skills/{name}/SKILL.md".encode()), 1)
        self.policy.write_bytes(installed.replace(b"## Build", b"## Older build") + b"after\r\n")
        self.invoke("--policy", "--check", status=1)
        self.invoke("--policy")
        self.assertEqual(self.policy.read_bytes(), installed + b"after\r\n")
        before = {p: p.stat().st_mtime_ns for p in self.root.rglob("*")}
        self.invoke("--policy")
        self.invoke("--policy", "--check")
        self.assertEqual(before, {p: p.stat().st_mtime_ns for p in self.root.rglob("*")})

    def test_incomplete_policy_left_intact(self):
        self.root.mkdir()
        partial = b"<!-- BEGIN AI-management Codex build reviews -->\nkeep"
        self.policy.write_bytes(partial)
        self.invoke("--policy", status=2)
        self.assertEqual(self.policy.read_bytes(), partial)
        self.assertFalse((self.root / "skills").exists())

    def test_avoid_shared_installation(self):
        for name in (".agents", ".claude", ".gemini"):
            self.invoke("--policy", root=self.home / name, status=2)
            self.assertFalse((self.home / name).exists())
        self.root.mkdir()
        shared = self.home / ".agents" / "skills"
        shared.mkdir(parents=True)
        (self.root / "skills").symlink_to(shared, target_is_directory=True)
        self.invoke("--policy", status=2)
        self.assertFalse(self.policy.exists())
        self.assertEqual(list(shared.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
