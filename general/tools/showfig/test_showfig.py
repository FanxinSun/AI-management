#!/usr/bin/env python3
"""Unit tests for showfig tab-targeting, fail-closed guards, and helper logic."""

from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

SHOWFIG_PATH = Path(__file__).resolve().with_name("showfig")


def load_showfig_module():
    loader = importlib.machinery.SourceFileLoader("showfig_mod", str(SHOWFIG_PATH))
    spec = importlib.util.spec_from_loader("showfig_mod", loader)
    assert spec is not None
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


class ShowfigTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mod = load_showfig_module()

    def test_pid_file_uses_wt_session_when_present(self) -> None:
        p = self.mod._pid_file_for_tab("abc-123_XYZ", 999, 2)
        self.assertTrue(p.endswith("showfig_pane_abc-123_XYZ.pid"))

    def test_pid_file_falls_back_to_hwnd_and_tab(self) -> None:
        p = self.mod._pid_file_for_tab("", 393716, 3)
        self.assertTrue(p.endswith("showfig_pane_h393716_t3.pid"))

    def test_fail_closed_when_no_interop_socket(self) -> None:
        with mock.patch.object(self.mod, "find_tab_interop", return_value=("", "")):
            rc = self.mod.open_pane(["/tmp/nonexistent_dummy.png"])
        self.assertEqual(rc, 1)

    def test_wslenv_propagates_custom_vars_to_powershell(self) -> None:
        captured_env = {}

        def fake_run(cmd, env=None, **kwargs):
            captured_env.update(env or {})
            return subprocess.CompletedProcess(cmd, 0, stdout='{"ok":true,"action":"locate"}\n', stderr="")

        with mock.patch.object(self.mod.subprocess, "run", side_effect=fake_run):
            rc, data = self.mod._run_ps_helper(
                "/run/WSL/1234_interop",
                "split",
                extra_env={"SHOWFIG_PAYLOAD_B64": "e30="},
            )
        self.assertEqual(rc, 0)
        self.assertTrue(data["ok"])
        wslenv_parts = captured_env.get("WSLENV", "").split(":")
        self.assertIn("SHOWFIG_PS_ACTION", wslenv_parts)
        self.assertIn("SHOWFIG_PAYLOAD_B64", wslenv_parts)

    def test_help_exits_zero(self) -> None:
        res = subprocess.run([sys.executable, str(SHOWFIG_PATH), "--help"], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0)
        self.assertIn("--locate", res.stdout)
        self.assertIn("--target-pid", res.stdout)

    def test_live_locate_on_wsl_if_wt_present(self) -> None:
        if not os.environ.get("WSL_INTEROP"):
            self.skipTest("Not running under WSL_INTEROP")
        res = subprocess.run([sys.executable, str(SHOWFIG_PATH), "--locate"], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        data = json.loads(res.stdout.strip())
        self.assertTrue(data["ok"])
        self.assertGreater(data["hwnd"], 0)
        self.assertGreaterEqual(data["tab_index"], 0)


if __name__ == "__main__":
    unittest.main()
