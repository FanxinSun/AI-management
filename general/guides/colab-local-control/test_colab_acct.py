#!/usr/bin/env python3
"""Unit tests for general/guides/colab-local-control/colab-acct."""

from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT_PATH = Path(__file__).resolve().parent / "colab-acct"


def _load_module():
    loader = importlib.machinery.SourceFileLoader("colab_acct", str(SCRIPT_PATH))
    spec = importlib.util.spec_from_loader("colab_acct", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


ca = _load_module()


class TestColabAcct(unittest.TestCase):
    def _setup_profiles(self, tmp: str):
        real_home = Path(tmp) / "real_home"
        accts_dir = Path(tmp) / "accts"
        real_home.mkdir()
        (real_home / ".local" / "share" / "python_keyring").mkdir(parents=True)
        (real_home / ".local" / "share" / "python_keyring" / "keyring_pass.cfg").write_text(
            "[google-colab-cli]\noauth_token = tok_default\n"
        )
        (real_home / ".config" / "colab-cli").mkdir(parents=True)
        (real_home / ".config" / "colab-cli" / "sessions.json").write_text(json.dumps({"s_def": {}}))
        (real_home / ".ssh").mkdir()
        (real_home / ".config" / "rclone").mkdir(parents=True)

        orig = (ca.REAL_HOME, ca.ACCTS_BASE, ca.PROFILES_DIR, ca.run_colab_for)
        ca.REAL_HOME = real_home
        ca.ACCTS_BASE = accts_dir
        ca.PROFILES_DIR = accts_dir / "profiles"
        return real_home, accts_dir, orig

    def test_profile_isolation_and_discovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            real_home, _, orig = self._setup_profiles(tmp)
            try:
                ph = ca.ensure_profile_home("primary")
                self.assertEqual(ca.discover_accounts(), ["primary", "default"])
                self.assertTrue(ca.has_credentials("default"))
                self.assertFalse(ca.has_credentials("primary"))
                self.assertTrue((ph / ".config" / "colab-cli" / "settings.json").exists())
                # Symlinks keep ssh/rclone shared while isolating colab-cli & keyring
                self.assertTrue((ph / ".ssh").is_symlink())
                self.assertFalse((ph / ".config" / "colab-cli").is_symlink())

                # Adding encoded PlaintextKeyring token (real format on WSL2) activates 'primary'
                (ph / ".local" / "share" / "python_keyring").mkdir(parents=True)
                (ph / ".local" / "share" / "python_keyring" / "keyring_pass.cfg").write_text(
                    "[google_2Dcolab_2Dcli]\noauth_5ftoken = tok_primary\n"
                )
                self.assertTrue(ca.has_credentials("primary"))

                # Invalid alias rejected
                with self.assertRaises(ValueError):
                    ca.profile_home_for("../evil")
            finally:
                ca.REAL_HOME, ca.ACCTS_BASE, ca.PROFILES_DIR, ca.run_colab_for = orig

    def test_parallel_probe_skips_unauth_without_hanging(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, _, orig = self._setup_profiles(tmp)
            try:
                ca.ensure_profile_home("primary")  # unauthenticated

                calls = []

                def fake_run(alias, args, timeout=30, interactive=False):
                    calls.append((alias, list(args)))
                    if args == ["whoami"]:
                        return subprocess.CompletedProcess(args, 0, "Email: secondary@example.com\n", "")
                    if args == ["usage"]:
                        return subprocess.CompletedProcess(args, 0, "Current balance: 1933.07 compute units\nUsage rate: 6.78/hr\nActive assignments: 1\n", "")
                    if args == ["sessions"]:
                        banner = (
                            "[colab] A new version of Colab CLI is available: 0.8.1 (current: 0.8.0)\n"
                            "[colab] Run 'colab update' to update.\n"
                            "[colab] To silence this check, set \"enable_update_check\": false in ~/.config/colab-cli/settings.json\n\n"
                            "[run1] ep | Hardware: L4 | Shape: Standard | Variant: GPU\n"
                        )
                        return subprocess.CompletedProcess(args, 0, banner, "")
                    return subprocess.CompletedProcess(args, 0, "", "")

                ca.run_colab_for = fake_run
                r_unauth = ca.probe_one_account("primary")
                self.assertFalse(r_unauth["auth_ready"])
                self.assertEqual(r_unauth["error"], "NEEDS_AUTH")
                self.assertEqual(calls, [])  # MUST NOT invoke colab whoami on unauthenticated slot!

                r_auth = ca.probe_one_account("default")
                self.assertTrue(r_auth["auth_ready"])
                self.assertEqual(r_auth["email"], "secondary@example.com")
                self.assertAlmostEqual(r_auth["balance"], 1933.07)
                self.assertEqual(r_auth["active_assignments"], 1)
                self.assertNotIn("A new version of Colab CLI", r_auth["sessions_raw"])
                self.assertEqual(
                    r_auth["sessions"],
                    [{"name": "run1", "endpoint": "ep", "hardware": "L4"}],
                )
                self.assertEqual(ca.cmd_probe(["primary", "default"], as_json=True), 0)
            finally:
                ca.REAL_HOME, ca.ACCTS_BASE, ca.PROFILES_DIR, ca.run_colab_for = orig

    def test_lottery_picks_strongest_tier_and_stops_spares(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, _, orig = self._setup_profiles(tmp)
            try:
                ph = ca.ensure_profile_home("primary")
                (ph / ".local" / "share" / "python_keyring").mkdir(parents=True)
                (ph / ".local" / "share" / "python_keyring" / "keyring_pass.cfg").write_text(
                    "[google-colab-cli]\noauth_token = tok_primary\n"
                )
                stopped = []

                def fake_run(alias, args, timeout=30, interactive=False):
                    if args[0] == "new":
                        gpu = args[args.index("--gpu") + 1]
                        sname = args[args.index("-s") + 1]
                        # Simulate BOTH default(L4) and primary(A100) succeeding; A100 must win and L4 must stop!
                        if (alias, gpu) in {("primary", "A100"), ("default", "L4")}:
                            return subprocess.CompletedProcess(args, 0, f"Created {sname}", "")
                        return subprocess.CompletedProcess(args, 1, "", "503 Service Unavailable")
                    if args[0] == "stop":
                        sname = args[args.index("-s") + 1]
                        stopped.append((alias, sname))
                        return subprocess.CompletedProcess(args, 0, "Stopped", "")
                    return subprocess.CompletedProcess(args, 0, "", "")

                ca.run_colab_for = fake_run
                rc = ca.cmd_lottery(["primary", "default"], ["A100", "L4"], "lot", dry_run=False)
                self.assertEqual(rc, 0)
                # Spare L4 winner on default MUST be stopped
                self.assertEqual(stopped, [("default", "lot-default-l4")])
            finally:
                ca.REAL_HOME, ca.ACCTS_BASE, ca.PROFILES_DIR, ca.run_colab_for = orig

    def test_split_account_flag_keeps_subcommand_first(self):
        acct, rest = ca._split_account_flag(["new", "--account", "primary", "--gpu", "A100"])
        self.assertEqual(acct, "primary")
        self.assertEqual(rest, ["new", "--gpu", "A100"])


if __name__ == "__main__":
    unittest.main()
