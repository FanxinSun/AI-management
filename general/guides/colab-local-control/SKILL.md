---
name: colab-cli
description: Operate remote Google Colab cloud GPU/TPU runtimes (T4, L4, A100, H100 GPUs and TPUs) and Google Drive (`gdrive` CLI) from WSL/terminal across BOTH active Google AI subscriptions (200 USD primary + 100 USD secondary), probing both simultaneously via `colab-acct` and `chrome-ai` (`--slot 1|2`). Use whenever planning or executing neural/deep-learning/GPU workloads, choosing compute targets, encountering Colab/L4/A100/H100 in plans or specs, or scaling beyond lightweight local tests.
---

# Google Colab CLI (Dual-Account Colab Control)

Use `colab` (`~/.local/bin/colab`, v0.8.0+) and multi-account wrapper `colab-acct` (`~/.local/bin/colab-acct`) to control remote Google Colab GPU/TPU runtimes from WSL/terminal. The user holds **two active Google AI subscriptions** (**200 USD primary account** + **100 USD secondary account**; exact emails/profile bindings in `~/AI-management-private/general/guides/gcp-cpu-private/GCP_ACCOUNT_CREDENTIALS.md`) supporting **T4**, **L4**, **A100**, and **H100** cloud GPUs and TPUs (`v5e1`, `v6e1`), alongside `gdrive` CLI (`~/.local/bin/gdrive`, v3.9.1+).

**Mandatory Dual-Account Probing Rule (user, 2026-12-12):** Both Google AI accounts are available for Colab and Cloud GPU/CPU and **should be probed at the same time** to improve stronger GPU/CPU lottery odds. Keep their CLI/Chrome profiles isolated (`colab-acct` / `chrome-ai --slot 1|2`) so one account's commands never prune or log out the other's live sessions.

Before provisioning or running Colab jobs, read [`references/COLAB_LOCAL_CONTROL.md`](references/COLAB_LOCAL_CONTROL.md) (or `~/COLAB_LOCAL_CONTROL.md`).

## Governance & Golden Rules
1. **Cloud Compute Target Fidelity:** When a project plan, step specification, or user instruction designates remote cloud compute (Colab or GCP), **never** unilaterally substitute local workstation/laptop hardware (e.g., local RTX 5080) or install heavy local CUDA packages instead of using `colab-acct` / `colab` CLI / `gcp-cpu-ctl`, unless the user explicitly approves switching locally.
2. **Pre-Flight Discovery (Both Accounts Simultaneously):** Never claim Colab is unavailable or browser-only without probing both configured slots:
   ```bash
   export PATH="$HOME/.local/bin:$PATH"
   colab version
   colab-acct probe    # parallel whoami + usage + sessions across all authenticated slots
   ```
3. **Capacity Fallback & Dual-Account GPU Lottery:** If one GPU tier (e.g., `A100`) returns `HTTP 503 Service Unavailable` or capacity exhaustion on one account, probe across **both** accounts and GPU tiers simultaneously (`colab-acct lottery --gpus A100,H100,G4,L4 -s my-run`). **Parallel start-fast (user, 2026-12-02):** do not sit idle while probing `G4`/`A100`/`H100`—start the job immediately on `T4` while probing stronger GPU availability across both accounts via `colab-acct` and `chrome-ai` (`--slot 1` port `9223` / `--slot 2` port `9224`) in parallel, and immediately `colab stop` / `colab-acct stop` any unused or spare runtime.
4. **Compute-Unit Hygiene:** VM sessions consume Compute Units while alive. Always pair `colab new` / `colab-acct` workflows with an explicit cleanup trap or `stop` when finished (`colab run` auto-tears down unless `--keep` is passed).

## Common Workflows

### 1. Provisioning & Racing Dual-Account GPU Sessions
```bash
export PATH="$HOME/.local/bin:$PATH"
colab-acct list                                   # check authenticated slots (primary / default)
colab-acct lottery --gpus A100,H100,G4,L4 -s run  # probe both accounts simultaneously & stop spares
colab-acct new --account primary --gpu L4 -s run  # target explicit isolated account slot
colab-acct probe                                  # verify active sessions & CU balances across both accounts
```

### 2. Dependency Installation & Remote Execution (`colab exec` exit-0 trap!)
- **Default timeout is 30s:** Always pass `--timeout` (e.g. `7200`) for training runs.
- **`colab exec` always returns exit code `0` even on Python tracebacks!** Verify an explicit completion sentinel (`content/DONE.json`), stderr output, and downloaded artifact hashes rather than trusting `$? == 0`.
```bash
colab-acct install --account primary -s run -r requirements.txt
colab-acct exec --account primary -s run -f train.py --timeout 7200
```

### 3. File Transfer (`content/` prefix REQUIRED & `5M–10M` chunk ceiling!)
- **Small files / bundles (always prefix `content/...` & keep `<= 10 MB` per file!):** `colab ls` defaults to `content/` and `colab exec` runs in `/content`, **but `colab upload` / `download` / `rm` target Jupyter root `/`!** Passing a bare filename writes to `/` and causes `FileNotFoundError` in `colab exec`. Moreover, `contents.py` Base64-encodes uploads into a single JSON `PUT` (`+33%` expansion): `>= 30 MB` (`~40 MB` Base64) triggers a proxy **HTTP `408` timeout** (~30s). Split bundles with `split -b 8M` (`5M–10M`, `<= 13 MB` Base64), wait `15s` post-allocation before uploading, retry each chunk up to 3x, and never confuse upload `408` with GPU capacity `503`.
  ```bash
  colab upload local_bundle.tar.gz content/bundle.tar.gz
  colab download content/output_preds.parquet local_preds.parquet
  ```
- **Large datasets:** Put files on Google Drive (`gdrive files upload ...`) and mount inside Colab with `colab drivemount /content/drive`, OR fetch remote multi-GB/TB URL manifests straight into `gdrive:` from a Colab CPU runtime (broken into `<= 650 GiB/day` slices under Drive's `750 GB/24h` quota) using `~/.local/bin/colab-drive-fetch` (`plan` / `run` / `status`; see the `colab-drive-fetch` skill).

### 4. Browser Fallback via Dedicated Chrome (`chrome-ai`, ports `9223` & `9224`)
When CLI allocation fails for a GPU stronger than the local RTX 5080 and you use Chrome remote control:
- **Probe BOTH dedicated zero-prompt Chrome (`Chrome (AI Control)`) instances:**
  - Slot `1` (default, port `9223`, `RemoteControl`): `~/.local/bin/chrome-ai --open https://colab.research.google.com`
  - Slot `2` (`200 USD` primary, port `9224`, `RemoteControl-2`): `~/.local/bin/chrome-ai --slot 2 --open https://colab.research.google.com`
  - Check both simultaneously: `~/.local/bin/chrome-ai --all --status`, and watch active tabs with `~/.local/bin/chrome-ai-watch --port <9223|9224>`.
- **Never** attach to regular Chrome (`User Data` / port `9222` / `DevToolsActivePort`, which prompts `"Allow remote debugging?"` per connection) or create a separate `--user-data-dir`.
- Fetch `http://127.0.0.1:<9223|9224>/json/version` (`webSocketDebuggerUrl`) using Windows `node.exe` (`/mnt/c/Program Files/nodejs/node.exe`) or `powershell.exe` with **`</dev/null`** so stdin never hangs from WSL2.

### 5. Teardown
```bash
colab stop -s run                      # default account
colab-acct stop --account primary -s run  # isolated primary account
```
