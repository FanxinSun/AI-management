#!/usr/bin/env python3
"""Drain already-ready DONE files in a chunked-pipeline split with independent per-file checks and verdicts.

Usage:
  batch_filecheck.py --rundir RUNS/<ST>/<split> [--accept] [--hold-on-fail] [--hold-file PATH]
                     [--verdict-dir DIR] [--max-files N] [--fid ID ...] [--timeout SECS] -- CMD [ARGS...]

Placeholders {fid} and {rundir} inside CMD/ARGS are substituted per file as argv tokens (no shell=True).
Never sleeps or waits to fill a batch, never deletes project files, refuses acceptance when HOLD exists,
writes a separate atomic <fid>.verdict.json + append-only verdicts.tsv row for every checked file, and
appends only verified PASS 8-char IDs to <rundir>/accepted-files.tsv when --accept is given.

Exit codes:
  0  all checked files passed (or 0 ready files to check)
  1  at least one checked file failed verification (corrupt/invalid file retained and flagged)
  2  usage error
  4  HOLD file exists (acceptance refused)
"""
import argparse
import datetime
import fcntl
import hashlib
import json
import os
import re
import subprocess
import sys

FID_RE = re.compile(r"^[A-Za-z0-9_-]{8}$")


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def atomic_write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = "%s.partial.%d" % (path, os.getpid())
    data = (json.dumps(obj, indent=2, sort_keys=True) + "\n").encode("utf-8")
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    return hashlib.sha256(data).hexdigest()


def read_file_states(files_tsv):
    states = {}
    order = []
    if not os.path.isfile(files_tsv):
        return states, order
    with open(files_tsv, encoding="utf-8") as f:
        lines = [ln for ln in f.read().split("\n") if ln.strip()]
    if not lines:
        return states, order
    head = lines[0].split("\t")
    for ln in lines[1:]:
        row = dict(zip(head, ln.split("\t")))
        fid = (row.get("id") or "").strip()
        if not fid:
            continue
        if fid not in states:
            order.append(fid)
        states[fid] = (row.get("status") or "").strip()
    return states, order


def read_accepted(acc_tsv):
    got = set()
    if not os.path.isfile(acc_tsv):
        return got
    with open(acc_tsv, encoding="utf-8") as f:
        for ln in f.read().split("\n"):
            s = ln.strip()
            if s and not s.startswith("#"):
                tok = s.split("\t")[0].strip()
                if FID_RE.match(tok):
                    got.add(tok)
    return got


def active_hold_paths(rundir, explicit_hold):
    """Always enforce both standard pipeline HOLD locations, plus any extra --hold-file path."""
    std = [
        os.path.join(os.path.dirname(os.path.abspath(rundir)), "HOLD"),
        os.path.join(os.path.abspath(rundir), "HOLD"),
    ]
    raw = ([os.path.abspath(explicit_hold)] if explicit_hold else []) + std
    cands = list(dict.fromkeys(p for p in raw if p))
    return cands, [p for p in cands if os.path.exists(p)]


def append_accepted(acc_tsv, fid, stamp, digest):
    os.makedirs(os.path.dirname(acc_tsv), exist_ok=True)
    lock_path = acc_tsv + ".lock"
    with open(lock_path, "a", encoding="utf-8") as lk:
        fcntl.flock(lk.fileno(), fcntl.LOCK_EX)
        try:
            existing = read_accepted(acc_tsv)
            if fid in existing:
                return False
            need_hdr = not os.path.exists(acc_tsv) or os.path.getsize(acc_tsv) == 0
            with open(acc_tsv, "a", encoding="utf-8") as out:
                if need_hdr:
                    out.write("# id\tutc\tverdict_sha256\n")
                out.write("%s\t%s\t%s\n" % (fid, stamp, digest))
                out.flush()
                os.fsync(out.fileno())
            return True
        finally:
            fcntl.flock(lk.fileno(), fcntl.LOCK_UN)


def append_ledger(ledger_tsv, row_fields):
    os.makedirs(os.path.dirname(ledger_tsv), exist_ok=True)
    need_hdr = not os.path.exists(ledger_tsv) or os.path.getsize(ledger_tsv) == 0
    with open(ledger_tsv, "a", encoding="utf-8") as out:
        if need_hdr:
            out.write("utc\tid\tverdict\texit_code\taccepted\tevidence_sha256\treceipt\n")
        clean = [str(x).replace("\t", " ").replace("\n", " ") for x in row_fields]
        out.write("\t".join(clean) + "\n")
        out.flush()
        os.fsync(out.fileno())


def parse_args(argv):
    if "--" not in argv:
        return None, None
    idx = argv.index("--")
    left, cmd_tpl = argv[:idx], argv[idx + 1:]
    if not cmd_tpl:
        return None, None
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("--rundir", required=True)
    ap.add_argument("--accept", action="store_true")
    ap.add_argument("--hold-on-fail", action="store_true")
    ap.add_argument("--hold-file", default="")
    ap.add_argument("--verdict-dir", default="")
    ap.add_argument("--max-files", type=int, default=0)
    ap.add_argument("--fid", action="append", default=[])
    ap.add_argument("--timeout", type=float, default=120.0)
    try:
        ns = ap.parse_args(left)
    except SystemExit:
        return None, None
    return ns, cmd_tpl


def main(argv):
    ns, cmd_tpl = parse_args(argv)
    if ns is None:
        sys.stderr.write(__doc__)
        return 2
    if not any("{fid}" in tok for tok in cmd_tpl):
        sys.stderr.write("batch_filecheck: checker command template must include {fid} placeholder for per-file checking\n")
        return 2
    rundir = os.path.abspath(ns.rundir)
    if not os.path.isdir(rundir):
        sys.stderr.write("batch_filecheck: rundir does not exist: %s\n" % rundir)
        return 2
    if ns.max_files < 0 or ns.timeout <= 0:
        sys.stderr.write("batch_filecheck: invalid --max-files or --timeout\n")
        return 2

    hold_cands, holds = active_hold_paths(rundir, os.path.abspath(ns.hold_file) if ns.hold_file else "")
    if holds and ns.accept:
        sys.stderr.write("batch_filecheck: refused --accept while HOLD exists: %s\n" % holds[0])
        return 4

    files_tsv = os.path.join(rundir, "files.tsv")
    acc_tsv = os.path.join(rundir, "accepted-files.tsv")
    vdir = os.path.abspath(ns.verdict_dir) if ns.verdict_dir else os.path.join(rundir, "verdicts")
    states, order = read_file_states(files_tsv)
    already_accepted = read_accepted(acc_tsv)

    if ns.fid:
        ready = []
        for raw_id in ns.fid:
            fid = raw_id.strip()
            if not FID_RE.match(fid):
                sys.stderr.write("batch_filecheck: invalid 8-char file id: %r\n" % raw_id)
                return 2
            if states.get(fid) != "DONE":
                sys.stderr.write("batch_filecheck: file %s is not DONE in %s (state=%r)\n" % (
                    fid, files_tsv, states.get(fid, "missing")))
                return 2
            if fid not in already_accepted and fid not in ready:
                ready.append(fid)
    else:
        # Drain only files already DONE right now; zero sleeping or waiting to fill a batch.
        ready = [fid for fid in order if FID_RE.match(fid) and states.get(fid) == "DONE" and fid not in already_accepted]

    if ns.max_files > 0:
        ready = ready[:ns.max_files]

    any_fail = False
    hold_tripped = False
    results = []
    for fid in ready:
        # Re-check HOLD before each file so a newly placed manager HOLD takes effect immediately.
        _, live_holds = active_hold_paths(rundir, os.path.abspath(ns.hold_file) if ns.hold_file else "")
        if live_holds and ns.accept:
            hold_tripped = True

        argv_run = [tok.replace("{fid}", fid).replace("{rundir}", rundir) for tok in cmd_tpl]
        stamp = utc_now()
        try:
            proc = subprocess.run(argv_run, capture_output=True, text=True, timeout=ns.timeout)
            rc = proc.returncode
            out_s, err_s = proc.stdout, proc.stderr
        except subprocess.TimeoutExpired as e:
            rc = 124
            out_s = (e.stdout.decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or ""))
            err_s = "timeout after %gs" % ns.timeout
        except OSError as e:
            rc = 127
            out_s, err_s = "", "%s: %s" % (type(e).__name__, e)

        passed = (rc == 0)
        verdict_label = "PASS" if passed else "FAIL"
        evidence_hash = hashlib.sha256(
            json.dumps([fid, argv_run, rc, out_s, err_s], ensure_ascii=False).encode("utf-8")
        ).hexdigest()
        receipt_path = os.path.join(vdir, "%s.verdict.json" % fid)
        rec = {
            "accepted": False,
            "cmd": argv_run,
            "evidence_sha256": evidence_hash,
            "exit_code": rc,
            "fid": fid,
            "rundir": rundir,
            "stderr": err_s,
            "stdout": out_s,
            "utc": stamp,
            "verdict": verdict_label,
        }

        if not passed:
            any_fail = True
            if ns.hold_on_fail and not hold_tripped:
                std_parent = os.path.join(os.path.dirname(rundir), "HOLD")
                targets = list(dict.fromkeys(([hold_cands[0]] if ns.hold_file else []) + [std_parent]))
                for hold_target in targets:
                    os.makedirs(os.path.dirname(hold_target), exist_ok=True)
                    if not os.path.exists(hold_target):
                        tmp_h = "%s.partial.%d" % (hold_target, os.getpid())
                        with open(tmp_h, "w", encoding="utf-8") as hf:
                            hf.write("HOLD set by batch_filecheck at %s: %s failed check (exit %d; receipt %s). "
                                     "User direct instruction lifts any hold (P6).\n" % (stamp, fid, rc, receipt_path))
                            hf.flush()
                            os.fsync(hf.fileno())
                        os.replace(tmp_h, hold_target)
                hold_tripped = True

        accepted_now = False
        if passed and ns.accept and not hold_tripped:
            _, live_holds2 = active_hold_paths(rundir, os.path.abspath(ns.hold_file) if ns.hold_file else "")
            if not live_holds2:
                rec["accepted"] = True
                receipt_sha = atomic_write_json(receipt_path, rec)
                accepted_now = append_accepted(acc_tsv, fid, stamp, receipt_sha)
            else:
                hold_tripped = True
                receipt_sha = atomic_write_json(receipt_path, rec)
        else:
            receipt_sha = atomic_write_json(receipt_path, rec)

        append_ledger(os.path.join(vdir, "verdicts.tsv"),
                      [stamp, fid, verdict_label, rc, "1" if accepted_now else "0", evidence_hash, receipt_path])
        results.append((fid, verdict_label, rc, accepted_now, receipt_path))
        print("%s\t%s\texit=%d\taccepted=%d\treceipt=%s" % (
            fid, verdict_label, rc, 1 if accepted_now else 0, receipt_path))

    if hold_tripped and ns.accept and not any_fail:
        return 4
    return 1 if any_fail else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
