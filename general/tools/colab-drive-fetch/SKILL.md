---
name: colab-drive-fetch
description: Break down large multi-TB datasets into daily Google Drive-safe batches (<=650 GiB/24h) and execute resumable remote URL->Drive transfers inside a Google Colab runtime (`colab-drive-fetch`) without staging bulk payloads on local workstation disk. Use when large datasets exceed local disk/bandwidth and need sharded remote download directly to Google Drive.
---

# `colab-drive-fetch` — Sharded Remote Colab → Google Drive Fetcher

Use `colab-drive-fetch` (`~/.local/bin/colab-drive-fetch`, implemented in `~/AI-management/general/tools/colab-drive-fetch/`) to break large URL manifests into daily quota-safe slices and transfer them inside an ephemeral Google Colab CPU runtime directly to `gdrive:`.

## Hard Quotas & Design Guards

* **Google Drive daily upload cap:** `750 GB / 24h` per Google user across all transfers (`5 TB` max single file). `colab-drive-fetch` defaults to `--daily-budget-gib 650` and enforces a persistent rolling-24h ledger (`<dest>/_state/<job>_ledger.tsv` on `gdrive:`).
* **Colab VM scratch (~`225.7 GiB` observed `/content` free disk):** Files `<= --vm-scratch-gib` (default `150` GiB) download via `curl`, verify size + SHA-256 locally on the VM, upload via `rclone copyto --drive-chunk-size 64M`, verify remote size via `rclone lsjson`, and delete the VM scratch copy immediately. Larger single files automatically stream (`curl | sha256 | rclone rcat`) without touching VM disk.
* **No local workstation payload staging & automatic teardown:** Only the manifest, worker script, and isolated `[gdrive]` stanza (deleted inside VM `finally:` + `colab stop`) touch Colab. Sentinel `/content/DONE.json` is verified directly instead of trusting `colab exec` exit `0`.

## Workflow

### 1. Break down a large manifest into `<= 650 GiB` daily batches

Accepts TSV/CSV with `(url, rel_path, size_bytes, sha256)` or Mars `asset_url`/`final_path`/`filename`/`size_bytes` inventories:

```bash
colab-drive-fetch plan \
  --manifest path/to/manifest.tsv \
  --out-dir /tmp/fetch_batches \
  --daily-budget-gib 650
```

Produces `batch_001.tsv`, `batch_002.tsv`, ..., `plan_summary.json`, and `oversized_or_exceeds_daily_budget.tsv` (if any file exceeds `--daily-budget-gib` or `--max-file-gib 4500`).

### 2. Run one batch remotely in Colab → Google Drive

```bash
colab-drive-fetch run \
  --job my_job_batch1 \
  --manifest /tmp/fetch_batches/batch_001.tsv \
  --dest gdrive:RemoteDatasets/my_job \
  --account primary \
  --timeout 7200
```

Exit codes: `0` all pending items verified on Drive; `3` paused cleanly at rolling 24h daily budget (`<= 650 GiB`); `1` failure or missing `DONE.json` sentinel.

### 3. Check progress & remaining 24h Drive quota

```bash
colab-drive-fetch status --job my_job_batch1 --dest gdrive:RemoteDatasets/my_job
```
