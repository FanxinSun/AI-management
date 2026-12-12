# `colab-drive-fetch` — Sharded Remote Colab → Google Drive Fetcher

`colab-drive-fetch` lets AI agents break down multi-terabyte URL manifests into daily quota-safe batches and transfer payloads inside a **Google Colab CPU runtime** directly into **Google Drive (`rclone` `gdrive:`)**, without staging terabytes on the local WSL/macOS disk or home bandwidth.

## Why It Works Around Both Colab and Drive Limits

1. **Google Drive `750 GB / 24h` Upload Cap & `5 TB` Single-File Cap**  
   `colab-drive-fetch plan` splits any large manifest into sequential daily batches (`batch_001.tsv`, `batch_002.tsv`, ..., defaulting to `--daily-budget-gib 650`), isolates files exceeding `--max-file-gib` (default `4500 GiB`) or `--daily-budget-gib`, and skips already-verified assets using a persistent remote ledger `<dest>/_state/<job>_ledger.tsv` that tracks rolling 24-hour uploaded bytes.
2. **Colab VM Scratch Space (~`225.7 GiB` `/content` free on CPU runtime)**  
   * **Buffered + verified (`size <= --vm-scratch-gib`, default `150 GiB`):** `curl -fSL` fetches one `.partial` file into `/tmp/colab_fetch_scratch`, verifies exact byte length and SHA-256, uploads via `rclone copyto --drive-chunk-size 64M`, confirms remote size via `rclone lsjson`, updates the Drive ledger, and deletes the local VM copy before starting the next item.
   * **Streaming fallback (`size > --vm-scratch-gib` or `> 70%` free VM disk):** streams `curl` stdout through an in-memory SHA-256 hasher directly into `rclone rcat`, deleting partial remote objects on size/checksum mismatch.
3. **Colab Reliability & Security**  
   * `rclone v1.76.0` is fetched inside the VM from `downloads.rclone.org` and verified against its pinned SHA-256 (`b00f00b3266c3764413afe599d3ec316f6f43b3e0ea8a0bc1d186d2133e46df7`).
   * Only the target `[remote]` section from `~/.config/rclone/rclone.conf` is staged (`0600`) for the run and removed inside both `vm_worker.py`'s `finally:` block and the orchestrator's `finally:` cleanup (`colab rm` + `colab stop`).
   * Follows `COLAB_LOCAL_CONTROL.md`: waits 15 s after `colab new`, chunks uploads `<= 8 MiB` under `content/`, and verifies `/content/DONE.json` instead of trusting `colab exec` exit `0`.

## Usage

```bash
# 1. Break a manifest into <= 650 GiB daily batches
colab-drive-fetch plan --manifest resources_or_urls.tsv --out-dir /tmp/batches

# 2. Dry-run preflight against the Drive ledger
colab-drive-fetch run --job mars_batch1 --manifest /tmp/batches/batch_001.tsv --dest gdrive:Datasets/mars --dry-run

# 3. Execute batch remotely in a Colab CPU VM (auto-tears down on finish; --account selects colab-acct slot)
colab-drive-fetch run --job mars_batch1 --manifest /tmp/batches/batch_001.tsv --dest gdrive:Datasets/mars --account primary

# 4. Inspect verified count and rolling 24h Drive usage
colab-drive-fetch status --job mars_batch1 --dest gdrive:Datasets/mars
```

## Installation & Tests

```bash
bash general/tools/colab-drive-fetch/install-colab-drive-fetch.sh
python3 -m unittest -v general/tools/colab-drive-fetch/test_colab_drive_fetch.py
```
