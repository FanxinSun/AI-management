#!/usr/bin/env python3
"""VM-side resumable fetcher executed inside a Google Colab runtime.

Downloads URLs one by one inside Colab, verifies size and SHA-256, pushes each
file to Google Drive via rclone, updates a persistent ledger on Drive, and
deletes local scratch copies immediately after verified upload.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

RCLONE_PINNED_VERSION = "v1.76.0"
RCLONE_PINNED_SHA256 = "b00f00b3266c3764413afe599d3ec316f6f43b3e0ea8a0bc1d186d2133e46df7"
LEDGER_COLUMNS = [
    "timestamp_utc",
    "status",
    "rel_path",
    "url",
    "bytes",
    "sha256",
    "mode",
    "detail",
]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_utc_epoch(ts: str) -> float:
    dt = datetime.strptime(ts.strip(), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    return dt.timestamp()


def ensure_rclone(bin_dir: Path) -> Path:
    """Return path to verified rclone binary, downloading pinned release if needed."""
    existing = shutil.which("rclone")
    if existing:
        return Path(existing)
    target = bin_dir / "rclone"
    if target.is_file():
        return target

    bin_dir.mkdir(parents=True, exist_ok=True)
    zip_name = f"rclone-{RCLONE_PINNED_VERSION}-linux-amd64.zip"
    zip_url = f"https://downloads.rclone.org/{RCLONE_PINNED_VERSION}/{zip_name}"
    zip_path = bin_dir / zip_name

    subprocess.run(["curl", "-fsSL", "--retry", "3", "-o", str(zip_path), zip_url], check=True)
    h = hashlib.sha256()
    with zip_path.open("rb") as fh:
        while chunk := fh.read(1024 * 1024):
            h.update(chunk)
    digest = h.hexdigest().lower()
    if digest != RCLONE_PINNED_SHA256:
        zip_path.unlink(missing_ok=True)
        raise RuntimeError(f"rclone sha256 mismatch: got {digest}, expected {RCLONE_PINNED_SHA256}")

    extract_dir = bin_dir / "extract"
    shutil.rmtree(extract_dir, ignore_errors=True)
    subprocess.run(["unzip", "-q", "-o", str(zip_path), "-d", str(extract_dir)], check=True)
    extracted = extract_dir / f"rclone-{RCLONE_PINNED_VERSION}-linux-amd64" / "rclone"
    if not extracted.is_file():
        raise RuntimeError(f"rclone binary missing after unzip at {extracted}")
    os.replace(extracted, target)
    target.chmod(0o755)
    shutil.rmtree(extract_dir, ignore_errors=True)
    zip_path.unlink(missing_ok=True)
    return target


def read_ledger(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        return []
    with path.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def write_ledger_atomic(path: Path, rows: list[dict[str, str]]) -> None:
    tmp = path.with_name(path.name + ".partial")
    with tmp.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=LEDGER_COLUMNS, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in LEDGER_COLUMNS})
    os.replace(tmp, path)


def rolling_24h_bytes(rows: list[dict[str, str]], now_epoch: float | None = None) -> int:
    now = time.time() if now_epoch is None else now_epoch
    cutoff = now - 86400.0
    total = 0
    for row in rows:
        if row.get("status") != "VERIFIED":
            continue
        ts = row.get("timestamp_utc", "")
        try:
            ep = parse_utc_epoch(ts)
        except ValueError:
            continue
        if ep >= cutoff:
            try:
                total += int(row.get("bytes", "0") or 0)
            except ValueError:
                pass
    return total


def remote_file_size(rclone: Path, cfg: Path, remote_path: str) -> int | None:
    res = subprocess.run(
        [str(rclone), "lsjson", "--config", str(cfg), remote_path],
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        return None
    try:
        items = json.loads(res.stdout or "[]")
    except json.JSONDecodeError:
        return None
    if len(items) == 1 and not items[0].get("IsDir", False):
        return int(items[0].get("Size", -1))
    return None


def push_ledger(rclone: Path, cfg: Path, ledger_path: Path, remote_ledger: str) -> None:
    subprocess.run(
        [str(rclone), "copyto", "--config", str(cfg), str(ledger_path), remote_ledger],
        check=True,
    )


def download_buffered(url: str, dest_partial: Path, expected_size: int | None, expected_sha256: str) -> tuple[int, str]:
    dest_partial.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["curl", "-fSL", "--retry", "3", "--retry-delay", "3", "-o", str(dest_partial), url],
        check=True,
    )
    actual_size = dest_partial.stat().st_size
    if expected_size and expected_size > 0 and actual_size != expected_size:
        raise RuntimeError(f"size mismatch for {url}: got {actual_size}, expected {expected_size}")
    h = hashlib.sha256()
    with dest_partial.open("rb") as fh:
        while chunk := fh.read(4 * 1024 * 1024):
            h.update(chunk)
    actual_sha = h.hexdigest().lower()
    if expected_sha256 and actual_sha != expected_sha256.lower():
        raise RuntimeError(f"sha256 mismatch for {url}: got {actual_sha}, expected {expected_sha256}")
    return actual_size, actual_sha


def stream_to_rclone(
    url: str,
    rclone: Path,
    cfg: Path,
    remote_target: str,
    expected_size: int | None,
    expected_sha256: str,
) -> tuple[int, str]:
    """Stream curl stdout through SHA-256 hasher directly into `rclone rcat` (minimal VM disk)."""
    dl_proc = subprocess.Popen(
        ["curl", "-fSL", "--retry", "3", "--retry-delay", "3", url],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    up_proc = subprocess.Popen(
        [str(rclone), "rcat", "--config", str(cfg), "--drive-chunk-size", "64M", remote_target],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    h = hashlib.sha256()
    actual_size = 0
    try:
        assert dl_proc.stdout is not None and up_proc.stdin is not None
        while chunk := dl_proc.stdout.read(1024 * 1024):
            up_proc.stdin.write(chunk)
            h.update(chunk)
            actual_size += len(chunk)
        up_proc.stdin.close()
        dl_err = dl_proc.stderr.read().decode("utf-8", errors="replace") if dl_proc.stderr else ""
        dl_rc = dl_proc.wait()
        up_err = up_proc.stderr.read().decode("utf-8", errors="replace") if up_proc.stderr else ""
        up_rc = up_proc.wait()
        if dl_rc != 0:
            raise RuntimeError(f"curl stream failed (rc={dl_rc}): {dl_err.strip()}")
        if up_rc != 0:
            raise RuntimeError(f"rclone rcat failed (rc={up_rc}): {up_err.strip()}")
    except Exception:
        for p in (dl_proc, up_proc):
            if p.poll() is None:
                p.kill()
        subprocess.run([str(rclone), "deletefile", "--config", str(cfg), remote_target], check=False)
        raise

    actual_sha = h.hexdigest().lower()
    if expected_size and expected_size > 0 and actual_size != expected_size:
        subprocess.run([str(rclone), "deletefile", "--config", str(cfg), remote_target], check=False)
        raise RuntimeError(f"streamed size mismatch: got {actual_size}, expected {expected_size}")
    if expected_sha256 and actual_sha != expected_sha256.lower():
        subprocess.run([str(rclone), "deletefile", "--config", str(cfg), remote_target], check=False)
        raise RuntimeError(f"streamed sha256 mismatch: got {actual_sha}, expected {expected_sha256}")
    return actual_size, actual_sha


def write_done_atomic(done_path: Path, payload: dict) -> None:
    tmp = done_path.with_name(done_path.name + ".partial")
    tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, done_path)


def run_worker(args: argparse.Namespace) -> int:
    cfg = Path(args.rclone_conf)
    manifest_path = Path(args.manifest)
    ledger_path = Path(args.ledger)
    done_path = Path(args.done_json)
    scratch_root = Path("/tmp/colab_fetch_scratch")
    scratch_root.mkdir(parents=True, exist_ok=True)

    ledger_rows = read_ledger(ledger_path)
    verified_keys = {
        (r.get("url", ""), r.get("rel_path", ""))
        for r in ledger_rows
        if r.get("status") == "VERIFIED"
    }

    ok_count = 0
    skipped_count = 0
    fail_count = 0
    bytes_uploaded = 0
    daily_budget_stop = False
    errors: list[str] = []

    try:
        rclone = ensure_rclone(Path("/tmp/colab_fetch_bin"))
        with manifest_path.open("r", encoding="utf-8", newline="") as fh:
            items = list(csv.DictReader(fh, delimiter="\t"))

        dest_base = args.dest.rstrip("/")
        remote_ledger = f"{dest_base}/_state/{args.job}_ledger.tsv"

        for item in items:
            url = item["url"].strip()
            rel_path = item["rel_path"].strip().lstrip("/")
            expected_size_raw = (item.get("size_bytes") or "").strip()
            expected_size = int(expected_size_raw) if expected_size_raw else 0
            expected_sha = (item.get("sha256") or "").strip().lower()

            if (url, rel_path) in verified_keys:
                skipped_count += 1
                continue

            used_24h = rolling_24h_bytes(ledger_rows)
            projected = used_24h + (expected_size if expected_size > 0 else 0)
            if used_24h >= args.daily_budget_bytes or (expected_size > 0 and projected > args.daily_budget_bytes):
                daily_budget_stop = True
                break

            remote_target = f"{dest_base}/{rel_path}"
            free_vm_bytes = shutil.disk_usage("/tmp").free
            use_stream = (expected_size > args.vm_scratch_bytes) or (
                expected_size > 0 and expected_size > int(free_vm_bytes * 0.70)
            )
            mode = "stream_pipe" if use_stream else "buffered_verify"
            partial_file = scratch_root / (Path(rel_path).name + ".partial")

            try:
                if use_stream:
                    actual_size, actual_sha = stream_to_rclone(
                        url, rclone, cfg, remote_target, expected_size or None, expected_sha
                    )
                else:
                    actual_size, actual_sha = download_buffered(
                        url, partial_file, expected_size or None, expected_sha
                    )
                    subprocess.run(
                        [
                            str(rclone),
                            "copyto",
                            "--config",
                            str(cfg),
                            "--drive-chunk-size",
                            "64M",
                            str(partial_file),
                            remote_target,
                        ],
                        check=True,
                    )

                rsize = remote_file_size(rclone, cfg, remote_target)
                if rsize != actual_size:
                    raise RuntimeError(f"remote size verify failed for {remote_target}: remote={rsize}, local={actual_size}")

                ledger_rows.append(
                    {
                        "timestamp_utc": utc_now_iso(),
                        "status": "VERIFIED",
                        "rel_path": rel_path,
                        "url": url,
                        "bytes": str(actual_size),
                        "sha256": actual_sha,
                        "mode": mode,
                        "detail": "ok",
                    }
                )
                write_ledger_atomic(ledger_path, ledger_rows)
                push_ledger(rclone, cfg, ledger_path, remote_ledger)
                verified_keys.add((url, rel_path))
                ok_count += 1
                bytes_uploaded += actual_size
            except Exception as exc:
                fail_count += 1
                msg = f"{rel_path}: {exc}"
                errors.append(msg)
                ledger_rows.append(
                    {
                        "timestamp_utc": utc_now_iso(),
                        "status": "FAILED",
                        "rel_path": rel_path,
                        "url": url,
                        "bytes": str(expected_size),
                        "sha256": "",
                        "mode": mode,
                        "detail": str(exc)[:300],
                    }
                )
                write_ledger_atomic(ledger_path, ledger_rows)
                try:
                    push_ledger(rclone, cfg, ledger_path, remote_ledger)
                except Exception:
                    pass
            finally:
                partial_file.unlink(missing_ok=True)

        status = "daily_budget_stop" if daily_budget_stop else ("ok" if fail_count == 0 else "partial_failed")
        write_done_atomic(
            done_path,
            {
                "status": status,
                "job": args.job,
                "dest": args.dest,
                "ok_count": ok_count,
                "skipped_count": skipped_count,
                "fail_count": fail_count,
                "bytes_uploaded_this_run": bytes_uploaded,
                "bytes_uploaded_24h": rolling_24h_bytes(ledger_rows),
                "daily_budget_bytes": args.daily_budget_bytes,
                "daily_budget_stop": daily_budget_stop,
                "errors": errors,
                "finished_utc": utc_now_iso(),
            },
        )
        return 0 if status in ("ok", "daily_budget_stop") else 1
    except Exception as exc:
        write_done_atomic(
            done_path,
            {
                "status": "error",
                "job": args.job,
                "dest": args.dest,
                "ok_count": ok_count,
                "skipped_count": skipped_count,
                "fail_count": fail_count + 1,
                "bytes_uploaded_this_run": bytes_uploaded,
                "bytes_uploaded_24h": rolling_24h_bytes(ledger_rows),
                "daily_budget_bytes": args.daily_budget_bytes,
                "daily_budget_stop": daily_budget_stop,
                "errors": errors + [f"fatal: {exc}"],
                "finished_utc": utc_now_iso(),
            },
        )
        return 1
    finally:
        cfg.unlink(missing_ok=True)
        shutil.rmtree(scratch_root, ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Colab VM worker for remote URL->Drive fetch")
    parser.add_argument("--job", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--ledger", required=True)
    parser.add_argument("--dest", required=True)
    parser.add_argument("--rclone-conf", required=True)
    parser.add_argument("--done-json", default="/content/DONE.json")
    parser.add_argument("--daily-budget-bytes", type=int, default=int(650 * 1024**3))
    parser.add_argument("--vm-scratch-bytes", type=int, default=int(150 * 1024**3))
    return run_worker(parser.parse_args())


if __name__ == "__main__":
    sys.exit(main())
