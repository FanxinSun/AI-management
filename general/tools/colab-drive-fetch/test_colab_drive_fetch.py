#!/usr/bin/env python3
"""Unit tests for colab_drive_fetch batch planning, oversized guards, and 24h quota ledger."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import colab_drive_fetch as cdf  # noqa: E402
import vm_worker  # noqa: E402


class ColabDriveFetchTests(unittest.TestCase):
    def test_plan_breaks_40tb_into_daily_batches(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            manifest = td_path / "huge.tsv"
            # 160 files x 250 GiB = 40,000 GiB (~42.95 TB)
            lines = ["url\trel_path\tsize_bytes\tsha256"]
            file_bytes = 250 * (1024**3)
            for idx in range(160):
                lines.append(f"https://example.org/tile_{idx:03d}.tif\tctx/tile_{idx:03d}.tif\t{file_bytes}\t")
            manifest.write_text("\n".join(lines) + "\n", encoding="utf-8")

            out_dir = td_path / "batches"
            rc = cdf.main(
                [
                    "plan",
                    "--manifest",
                    str(manifest),
                    "--out-dir",
                    str(out_dir),
                    "--daily-budget-gib",
                    "650",
                ]
            )
            self.assertEqual(rc, 0)
            summary = json.loads((out_dir / "plan_summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["total_items"], 160)
            self.assertEqual(summary["oversized_count"], 0)
            # Each batch packs 2 x 250 GiB = 500 GiB <= 650 GiB -> 80 batches
            self.assertEqual(summary["batch_count"], 80)
            for b in summary["batches"]:
                self.assertLessEqual(b["total_gib"], 650.0)
                self.assertEqual(b["stream_pipe_items"], 2)

    def test_oversized_file_rejected(self) -> None:
        items = [
            {"url": "https://example.org/ok.bin", "rel_path": "ok.bin", "size_bytes": str(10 * (1024**3)), "sha256": ""},
            {"url": "https://example.org/huge.bin", "rel_path": "huge.bin", "size_bytes": str(4600 * (1024**3)), "sha256": ""},
        ]
        batches, oversized = cdf.build_daily_batches(items, int(650 * (1024**3)), int(4500 * (1024**3)))
        self.assertEqual(len(batches), 1)
        self.assertEqual(batches[0][0]["rel_path"], "ok.bin")
        self.assertEqual(len(oversized), 1)
        self.assertEqual(oversized[0]["rel_path"], "huge.bin")

    def test_rolling_24h_ledger_budget(self) -> None:
        now = datetime(2026, 12, 4, 8, 0, 0, tzinfo=timezone.utc)
        rows = [
            {
                "timestamp_utc": (now - timedelta(hours=26)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "status": "VERIFIED",
                "bytes": "500000000000",
            },
            {
                "timestamp_utc": (now - timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "status": "VERIFIED",
                "bytes": "200000000000",
            },
            {
                "timestamp_utc": (now - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "status": "FAILED",
                "bytes": "100000000000",
            },
        ]
        self.assertEqual(vm_worker.rolling_24h_bytes(rows, now_epoch=now.timestamp()), 200000000000)

    def test_load_mars_rad03_inventory_if_present(self) -> None:
        rad03 = Path("/home/rog/Mars_Habitality_Unblocker/Mars_waterFinder/downloads/inventories/rad03_labeled_core_assets.tsv")
        if not rad03.is_file():
            self.skipTest("Mars_waterFinder inventory not present")
        items = cdf.load_manifest_items(rad03)
        self.assertEqual(len(items), 81)
        batches, oversized = cdf.build_daily_batches(items, int(650 * (1024**3)), int(4500 * (1024**3)))
        self.assertEqual(len(oversized), 0)
        self.assertEqual(len(batches), 1)


    def test_resolve_colab_cmd_and_account_flag(self) -> None:
        base_default = cdf.resolve_colab_cmd("")
        self.assertTrue(base_default[0].endswith("colab"))
        if shutil_path := (Path.home() / ".local" / "bin" / "colab-acct"):
            if shutil_path.is_file():
                cmd_primary = cdf.resolve_colab_cmd("primary")
                self.assertEqual(cmd_primary[-2:], ["--account", "primary"])
                self.assertTrue(cmd_primary[0].endswith("colab-acct"))
        parser = cdf.build_parser()
        ns = parser.parse_args(["run", "--job", "j1", "--manifest", "m.tsv", "--dest", "gdrive:x", "--account", "primary"])
        self.assertEqual(ns.account, "primary")


if __name__ == "__main__":
    unittest.main()
