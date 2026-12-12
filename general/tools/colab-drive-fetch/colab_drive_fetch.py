#!/usr/bin/env python3
"""Break down large URL manifests into daily Drive-safe batches and run remote Colab->Drive fetches."""

from __future__ import annotations

import argparse
import configparser
import csv
import json
import os
import posixpath
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
from pathlib import Path

try:
    from vm_worker import LEDGER_COLUMNS, rolling_24h_bytes
except ImportError:
    SCRIPT_DIR = Path(__file__).resolve().parent
    sys.path.insert(0, str(SCRIPT_DIR))
    from vm_worker import LEDGER_COLUMNS, rolling_24h_bytes

GIB = 1024**3
DEFAULT_DAILY_BUDGET_GIB = 650.0  # Safe headroom below Google Drive's 750 GB / 24h cap
DEFAULT_MAX_FILE_GIB = 4500.0  # Safe headroom below Google Drive's 5 TB single-file cap
DEFAULT_VM_SCRATCH_GIB = 150.0  # Safe ceiling inside observed ~225.7 GiB Colab /content disk
NORM_COLUMNS = ["url", "rel_path", "size_bytes", "sha256"]


def resolve_worker_path() -> Path:
    here = Path(__file__).resolve()
    candidate = here.with_name("vm_worker.py")
    if candidate.is_file():
        return candidate
    repo_candidate = Path.home() / "AI-management" / "general" / "tools" / "colab-drive-fetch" / "vm_worker.py"
    if repo_candidate.is_file():
        return repo_candidate
    raise FileNotFoundError("cannot locate vm_worker.py beside colab_drive_fetch.py or in ~/AI-management")


def derive_rel_path(url: str, row: dict[str, str]) -> str:
    explicit = (row.get("rel_path") or row.get("dest_path") or "").strip().lstrip("/")
    if explicit:
        return explicit
    final_path = (row.get("final_path") or "").strip().strip("/")
    filename = (row.get("filename") or "").strip().lstrip("/")
    if not filename:
        parsed = urllib.parse.urlparse(url)
        filename = posixpath.basename(parsed.path.rstrip("/")) or "payload.bin"
    return f"{final_path}/{filename}" if final_path else filename


def load_manifest_items(path: Path) -> list[dict[str, str]]:
    """Load generic (url, rel_path, size_bytes, sha256) or Mars asset inventory TSVs."""
    delim = "," if path.suffix.lower() == ".csv" else "\t"
    with path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh, delimiter=delim)
        if not reader.fieldnames:
            raise ValueError(f"empty manifest: {path}")
        items: list[dict[str, str]] = []
        seen_rel: set[str] = set()
        for row in reader:
            url = (row.get("url") or row.get("asset_url") or "").strip()
            if not url or url.lower() == "none":
                continue
            rel_path = derive_rel_path(url, row)
            if rel_path in seen_rel:
                raise ValueError(f"duplicate rel_path in manifest: {rel_path}")
            seen_rel.add(rel_path)

            size_raw = (row.get("size_bytes") or "").strip()
            size_val = int(size_raw) if size_raw else 0
            sha = (row.get("sha256") or "").strip().lower()
            if not sha and (row.get("checksum_algorithm") or "").strip().lower() == "sha256":
                sha = (row.get("checksum") or "").strip().lower()
            items.append(
                {
                    "url": url,
                    "rel_path": rel_path,
                    "size_bytes": str(size_val),
                    "sha256": sha,
                }
            )
    if not items:
        raise ValueError(f"manifest contained zero downloadable URLs: {path}")
    return items


def build_daily_batches(
    items: list[dict[str, str]],
    daily_budget_bytes: int,
    max_file_bytes: int,
) -> tuple[list[list[dict[str, str]]], list[dict[str, str]]]:
    """Pack manifest items sequentially into daily batches <= daily_budget_bytes."""
    batches: list[list[dict[str, str]]] = []
    oversized: list[dict[str, str]] = []
    current: list[dict[str, str]] = []
    current_bytes = 0

    for item in items:
        sz = int(item.get("size_bytes") or 0)
        if sz > max_file_bytes or sz > daily_budget_bytes:
            oversized.append(item)
            continue
        if current and (current_bytes + sz > daily_budget_bytes):
            batches.append(current)
            current = []
            current_bytes = 0
        current.append(item)
        current_bytes += sz

    if current:
        batches.append(current)
    return batches, oversized


def write_tsv(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".partial")
    with tmp.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames, delimiter="\t", lineterminator="\n")
        w.writeheader()
        for row in rows:
            w.writerow({k: row.get(k, "") for k in fieldnames})
    os.replace(tmp, path)


def extract_single_rclone_section(remote_name: str, dst_path: Path) -> None:
    """Extract only [remote_name] from local rclone.conf without printing secrets."""
    cfg_path = Path(os.environ.get("RCLONE_CONFIG", Path.home() / ".config/rclone/rclone.conf"))
    if not cfg_path.is_file():
        raise FileNotFoundError(f"rclone config not found: {cfg_path}")
    cp = configparser.RawConfigParser()
    cp.optionxform = str  # preserve exact key case
    cp.read(cfg_path, encoding="utf-8")
    if not cp.has_section(remote_name):
        raise KeyError(f"remote section [{remote_name}] not found in {cfg_path}")
    out = configparser.RawConfigParser()
    out.optionxform = str
    out.add_section(remote_name)
    for k, v in cp.items(remote_name):
        out.set(remote_name, k, v)
    fd = os.open(dst_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        out.write(fh)


def fetch_remote_ledger(dest: str, job: str) -> list[dict[str, str]]:
    rclone_bin = shutil.which("rclone") or str(Path.home() / ".local/bin/rclone")
    remote_ledger = f"{dest.rstrip('/')}/_state/{job}_ledger.tsv"
    res = subprocess.run([rclone_bin, "cat", remote_ledger], capture_output=True, text=True, check=False)
    if res.returncode != 0 or not res.stdout.strip():
        return []
    return list(csv.DictReader(res.stdout.splitlines(), delimiter="\t"))


def resolve_colab_cmd(account: str = "") -> list[str]:
    acct = (account or os.environ.get("COLAB_ACCOUNT", "")).strip()
    if acct:
        acct_bin = shutil.which("colab-acct")
        if not acct_bin:
            for cand in (
                Path.home() / ".local" / "bin" / "colab-acct",
                Path.home() / "AI-management" / "general" / "guides" / "colab-local-control" / "colab-acct",
            ):
                if cand.is_file():
                    acct_bin = str(cand)
                    break
        if not acct_bin:
            raise FileNotFoundError("cannot locate colab-acct for --account selection")
        return [acct_bin, "--account", acct]
    colab_bin = shutil.which("colab") or str(Path.home() / ".local/bin/colab")
    return [colab_bin]


def run_colab(cmd: list[str], capture: bool = False, account: str = "") -> subprocess.CompletedProcess[str]:
    base = resolve_colab_cmd(account)
    return subprocess.run(base + cmd, capture_output=capture, text=True, check=True)


def upload_chunked_file(session: str, local_path: Path, remote_content_name: str, account: str = "") -> None:
    """Upload file to /content/<remote_content_name> respecting COLAB_LOCAL_CONTROL 8 MiB rule."""
    clean_name = remote_content_name.lstrip("/")
    if not clean_name.startswith("content/"):
        clean_name = f"content/{clean_name}"
    size = local_path.stat().st_size
    chunk_limit = 8 * 1024 * 1024
    if size <= chunk_limit:
        for attempt in range(3):
            try:
                run_colab(["upload", "-s", session, str(local_path), clean_name], account=account)
                return
            except subprocess.CalledProcessError:
                if attempt == 2:
                    raise
                time.sleep(5)
        return

    with tempfile.TemporaryDirectory(prefix="colab_split_") as td:
        parts: list[str] = []
        with local_path.open("rb") as fh:
            idx = 0
            while chunk := fh.read(chunk_limit):
                part_name = f"{Path(clean_name).name}.part{idx:04d}"
                part_local = Path(td) / part_name
                part_local.write_bytes(chunk)
                for attempt in range(3):
                    try:
                        run_colab(["upload", "-s", session, str(part_local), f"content/{part_name}"], account=account)
                        break
                    except subprocess.CalledProcessError:
                        if attempt == 2:
                            raise
                        time.sleep(5)
                parts.append(f"/content/{part_name}")
                idx += 1
        assemble_py = (
            f"parts = {parts!r}; target = '/{clean_name}';\n"
            "with open(target, 'wb') as out:\n"
            "    for p in parts:\n"
            "        out.write(open(p, 'rb').read())\n"
            "import os\n"
            "for p in parts:\n"
            "    os.unlink(p)\n"
        )
        subprocess.run(resolve_colab_cmd(account) + ["exec", "-s", session, "--timeout", "300"], input=assemble_py, text=True, check=True)


def cmd_plan(args: argparse.Namespace) -> int:
    manifest = Path(args.manifest).expanduser().resolve()
    items = load_manifest_items(manifest)
    budget_bytes = int(args.daily_budget_gib * GIB)
    max_file_bytes = int(args.max_file_gib * GIB)
    vm_scratch_bytes = int(args.vm_scratch_gib * GIB)
    batches, oversized = build_daily_batches(items, budget_bytes, max_file_bytes)

    out_dir = Path(args.out_dir).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    batch_summaries = []
    for idx, batch in enumerate(batches, start=1):
        bpath = out_dir / f"batch_{idx:03d}.tsv"
        write_tsv(bpath, NORM_COLUMNS, batch)
        batch_bytes = sum(int(r.get("size_bytes") or 0) for r in batch)
        stream_count = sum(1 for r in batch if int(r.get("size_bytes") or 0) > vm_scratch_bytes)
        batch_summaries.append(
            {
                "batch_file": str(bpath),
                "item_count": len(batch),
                "total_bytes": batch_bytes,
                "total_gib": round(batch_bytes / GIB, 3),
                "stream_pipe_items": stream_count,
            }
        )

    oversized_path = None
    if oversized:
        oversized_path = str(out_dir / "oversized_or_exceeds_daily_budget.tsv")
        write_tsv(Path(oversized_path), NORM_COLUMNS, oversized)

    total_bytes = sum(int(r.get("size_bytes") or 0) for r in items)
    summary = {
        "source_manifest": str(manifest),
        "total_items": len(items),
        "total_bytes": total_bytes,
        "total_gib": round(total_bytes / GIB, 3),
        "daily_budget_gib": args.daily_budget_gib,
        "max_file_gib": args.max_file_gib,
        "vm_scratch_gib": args.vm_scratch_gib,
        "batch_count": len(batches),
        "oversized_count": len(oversized),
        "oversized_file": oversized_path,
        "batches": batch_summaries,
    }
    (out_dir / "plan_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    rows = fetch_remote_ledger(args.dest, args.job)
    verified = [r for r in rows if r.get("status") == "VERIFIED"]
    failed = [r for r in rows if r.get("status") == "FAILED"]
    total_bytes = sum(int(r.get("bytes") or 0) for r in verified)
    used_24h = rolling_24h_bytes(rows)
    budget_bytes = int(args.daily_budget_gib * GIB)
    out = {
        "job": args.job,
        "dest": args.dest,
        "verified_files": len(verified),
        "verified_bytes": total_bytes,
        "verified_gib": round(total_bytes / GIB, 4),
        "rolling_24h_bytes": used_24h,
        "rolling_24h_gib": round(used_24h / GIB, 4),
        "daily_budget_remaining_bytes": max(0, budget_bytes - used_24h),
        "failed_events": len(failed),
    }
    print(json.dumps(out, indent=2))
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    manifest = Path(args.manifest).expanduser().resolve()
    items = load_manifest_items(manifest)
    remote_name = args.remote or args.dest.split(":", 1)[0]
    if ":" not in args.dest:
        raise ValueError(f"--dest must be <rclone_remote>:<Folder>, got: {args.dest}")

    budget_bytes = int(args.daily_budget_gib * GIB)
    vm_scratch_bytes = int(args.vm_scratch_gib * GIB)
    ledger_rows = fetch_remote_ledger(args.dest, args.job)
    verified_keys = {(r.get("url", ""), r.get("rel_path", "")) for r in ledger_rows if r.get("status") == "VERIFIED"}
    pending = [r for r in items if (r["url"], r["rel_path"]) not in verified_keys]
    used_24h = rolling_24h_bytes(ledger_rows)

    print(
        f"[colab-drive-fetch] job={args.job} dest={args.dest} total={len(items)} "
        f"verified={len(items)-len(pending)} pending={len(pending)} "
        f"used_24h={used_24h}B/{budget_bytes}B"
    )
    if not pending:
        print("[colab-drive-fetch] nothing pending; all manifest entries already VERIFIED on Drive.")
        return 0
    if used_24h >= budget_bytes:
        print("[colab-drive-fetch] rolling 24h budget already reached; wait for window reset.", file=sys.stderr)
        return 3
    if args.dry_run:
        return 0

    worker_src = resolve_worker_path()
    session = args.session or f"fetch-{args.job}"
    account = getattr(args, "account", "") or ""
    colab_base = resolve_colab_cmd(account)

    with tempfile.TemporaryDirectory(prefix="colab_drive_fetch_") as td:
        tmp_dir = Path(td)
        pending_tsv = tmp_dir / "pending_manifest.tsv"
        ledger_tsv = tmp_dir / "ledger_seed.tsv"
        rclone_conf_tmp = tmp_dir / "rclone_remote.conf"
        done_local = tmp_dir / "DONE.json"

        write_tsv(pending_tsv, NORM_COLUMNS, pending)
        write_tsv(ledger_tsv, LEDGER_COLUMNS, ledger_rows)
        extract_single_rclone_section(remote_name, rclone_conf_tmp)

        new_cmd = ["new", "-s", session]
        if args.gpu:
            new_cmd += ["--gpu", args.gpu]
        if args.high_mem:
            new_cmd.append("--high-mem")
        run_colab(new_cmd, account=account)
        try:
            time.sleep(15)  # Post-allocation proxy warmup per COLAB_LOCAL_CONTROL.md
            upload_chunked_file(session, worker_src, "content/vm_worker.py", account=account)
            upload_chunked_file(session, pending_tsv, "content/pending_manifest.tsv", account=account)
            upload_chunked_file(session, ledger_tsv, "content/ledger_seed.tsv", account=account)
            upload_chunked_file(session, rclone_conf_tmp, "content/.rclone_remote.conf", account=account)
            rclone_conf_tmp.unlink(missing_ok=True)

            exec_script = (
                "import subprocess, sys\n"
                "cmd = [\n"
                "    sys.executable, '/content/vm_worker.py',\n"
                f"    '--job', {args.job!r},\n"
                "    '--manifest', '/content/pending_manifest.tsv',\n"
                "    '--ledger', '/content/ledger_seed.tsv',\n"
                f"    '--dest', {args.dest!r},\n"
                "    '--rclone-conf', '/content/.rclone_remote.conf',\n"
                "    '--done-json', '/content/DONE.json',\n"
                f"    '--daily-budget-bytes', '{budget_bytes}',\n"
                f"    '--vm-scratch-bytes', '{vm_scratch_bytes}',\n"
                "]\n"
                "res = subprocess.run(cmd, capture_output=True, text=True)\n"
                "if res.stdout:\n"
                "    print(res.stdout)\n"
                "if res.stderr:\n"
                "    print(res.stderr, file=sys.stderr)\n"
                "print('WORKER_EXIT=' + str(res.returncode))\n"
            )
            subprocess.run(
                colab_base + ["exec", "-s", session, "--timeout", str(args.timeout)],
                input=exec_script,
                text=True,
                check=False,
            )
            subprocess.run(
                colab_base + ["download", "-s", session, "content/DONE.json", str(done_local)],
                check=False,
            )
        finally:
            rclone_conf_tmp.unlink(missing_ok=True)
            subprocess.run(
                colab_base + ["rm", "-s", session, "content/.rclone_remote.conf"],
                capture_output=True,
                check=False,
            )
            if not args.keep_session:
                subprocess.run(colab_base + ["stop", "-s", session], check=False)

        if not done_local.is_file():
            print("[colab-drive-fetch] error: missing /content/DONE.json sentinel", file=sys.stderr)
            return 1

        sentinel = json.loads(done_local.read_text(encoding="utf-8"))
        print(json.dumps(sentinel, indent=2))
        st = sentinel.get("status")
        if st == "ok":
            return 0
        if st == "daily_budget_stop":
            return 3
        return 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="colab-drive-fetch", description="Colab->Google Drive remote fetch orchestrator")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("plan", help="Break a large URL manifest into daily <=650 GiB Drive batches")
    sp.add_argument("--manifest", required=True)
    sp.add_argument("--out-dir", required=True)
    sp.add_argument("--daily-budget-gib", type=float, default=DEFAULT_DAILY_BUDGET_GIB)
    sp.add_argument("--max-file-gib", type=float, default=DEFAULT_MAX_FILE_GIB)
    sp.add_argument("--vm-scratch-gib", type=float, default=DEFAULT_VM_SCRATCH_GIB)
    sp.set_defaults(func=cmd_plan)

    sr = sub.add_parser("run", help="Run a resumable remote fetch in Colab saving directly to Google Drive")
    sr.add_argument("--job", required=True)
    sr.add_argument("--manifest", required=True)
    sr.add_argument("--dest", required=True, help="e.g. gdrive:ColabFetch/mars_rad03")
    sr.add_argument("--remote", default="", help="rclone remote section (default inferred from --dest)")
    sr.add_argument("--daily-budget-gib", type=float, default=DEFAULT_DAILY_BUDGET_GIB)
    sr.add_argument("--vm-scratch-gib", type=float, default=DEFAULT_VM_SCRATCH_GIB)
    sr.add_argument("--session", default="")
    sr.add_argument("--account", default="", help="Optional colab-acct alias (e.g. primary, default)")
    sr.add_argument("--gpu", default="", help="Optional Colab GPU (defaults to CPU runtime)")
    sr.add_argument("--high-mem", action="store_true")
    sr.add_argument("--timeout", type=int, default=7200)
    sr.add_argument("--dry-run", action="store_true")
    sr.add_argument("--keep-session", action="store_true")
    sr.set_defaults(func=cmd_run)

    ss = sub.add_parser("status", help="Inspect verified progress and 24h Drive quota usage from remote ledger")
    ss.add_argument("--job", required=True)
    ss.add_argument("--dest", required=True)
    ss.add_argument("--daily-budget-gib", type=float, default=DEFAULT_DAILY_BUDGET_GIB)
    ss.set_defaults(func=cmd_status)
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
