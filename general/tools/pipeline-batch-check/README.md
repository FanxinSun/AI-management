# Independent Per-File Batch Check Helper (`batch_filecheck.py`)

Coalesces already-ready `DONE` file checks in a `chunked-pipeline` split (`runs/<ST>/<split>/files.tsv`) into one invocation without waiting to fill a batch or merging per-file decisions.

## Safeguards
- **Zero waiting:** Inspects only 8-character file IDs already marked `DONE` and not yet present in `accepted-files.tsv`. Never polls or sleeps for `RUNNING` files.
- **Mandatory `{fid}` per-file placeholder & separate receipts:** Rejects checker command templates lacking `{fid}` with exit code `2` before running or accepting any file. Executes the checker argv template (`{fid}`, `{rundir}`, no `shell=True`) independently for each ready file, writing an atomic `<verdict-dir>/<fid>.verdict.json` receipt and an append-only `verdicts.tsv` ledger entry.
- **Corrupt-file retention & escalation:** Any non-zero checker exit flags `FAIL`, leaves the file out of `accepted-files.tsv` so `pipe.py` retains its artifacts on disk, and with `--hold-on-fail` atomically writes `HOLD` (naming the user's direct instruction as what lifts it per `P6`) to block further acceptances.
- **Additive HOLD, pilot & deletion rules preserved:** Always checks both standard pipeline `HOLD` locations (`<rundir>/../HOLD` and `<rundir>/HOLD`) in addition to any `--hold-file` path, refusing `--accept` with exit code `4` whenever any of them exists. Supports `--max-files 1` for pilot-file gates and omit-`--accept` for read-only audit seats, and never deletes any file on disk.
