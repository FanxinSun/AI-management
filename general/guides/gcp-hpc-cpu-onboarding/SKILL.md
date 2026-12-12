---
name: gcp-cpu-compute
description: Control high-core remote Google Cloud Compute Engine CPUs (C4D / H4D Zen 5, 32-384 vCPUs, up to 3 TB DDR5) from WSL2 using gcloud and gcp-cpu-ctl in ~/sw. Read /home/rog/GCP_CPU_LOCAL_CONTROL.md before provisioning or pricing cloud CPU jobs.
---

# Remote High-Core CPU Route (GCP Compute Engine)

Remote high-core, high-RAM CPU compute is configured on this machine via Google Cloud SDK (`/home/rog/sw/google-cloud-sdk`) and `/home/rog/sw/gcp-cpu-ctl.sh` (symlinked as `gcp-cpu-ctl` in `~/.local/bin`).

## When to use this vs. local CPU or Colab GPU

1. **Keep on local AMD Ryzen 7 9800X3D (WSL2):** Single jobs using 1–16 threads, single-core IPC, or L3-cache-sensitive work (`9800X3D` @ up to 5.2 GHz + 96 MB 3D V-Cache beats every cloud CPU per core at $0 cost).
2. **Mode 1 — Parallel co-execution with 9800X3D (under `CPUS_ALL_REGIONS <= 24`):** Run `c4d-highcpu-16` / `c4d-standard-16` / `c4d-highmem-16` (16 Zen 5 vCPUs, up to 128 GB RAM) **in parallel** with the local 9800X3D on independent shards/folds, or for >64 GB RAM jobs.
3. **Mode 2 — High-core scale-up (once `CPUS_ALL_REGIONS > 24` is granted):** Scale to `N4D` (48 Zen 5 vCPUs), `N4` (80 vCPUs), `H3` (`h3-standard-88`, 88 physical cores in `us-central1`), `C4D` (64–384 vCPUs, up to 3 TB DDR5), or `H4D` (192 dedicated physical Zen 5 cores + 200 Gbps RDMA). **Do NOT use Colab CPU runtimes** (2–8 slow vCPUs).
4. **Use Colab CLI (`/home/rog/COLAB_LOCAL_CONTROL.md`):** CUDA / GPU / TPU workloads (`T4` / `L4` / `A100` / `H100`).

## Before Running Commands

- Always read `/home/rog/GCP_CPU_LOCAL_CONTROL.md` first for workflows and safety rules.
- Account credentials/IDs for **both** active Google AI accounts (`200 USD` primary + `100 USD` secondary) are stored in `/home/rog/AI-management-private/general/guides/gcp-cpu-private/GCP_ACCOUNT_CREDENTIALS.md` (`restore-gcp-config.sh`).
- **Dual-Account Probing:** Run `gcp-cpu-ctl probe [region]` (parallel compact CPU+GPU summary across all authenticated `gcloud` configs), `gcp-cpu-ctl status`, and `gcp-cpu-ctl quotas [region]` (`--config <name>` targets one config) alongside `colab-acct probe`/`lottery` and `chrome-ai-watch --all --once`.
- **Hard Guardrails (Zero-Spend Policy across Both Accounts):**
  - Keep **both** Google AI accounts strictly free (`Free Trial` safety lock **ON**): **never** click Upgrade to paid Pay-As-You-Go, **never** provision VMs (`gcp-cpu-ctl up` / `gcloud compute instances create`) or upload local files/code without explicit per-action user permission, and **never** incur charges beyond free promotional credits.
  - Never upload `~/sPHENIX` or any collaboration-internal/protected data.
  - Never use Spot/Preemptible VMs when relying on promotional Cloud credits (`cloud.google.com/skus/exclusions` excludes Spot/Preemptible; prefer on-demand `C4D`).
  - Always `delete` (`gcp-cpu-ctl down <name>`) rather than merely `stop` VMs so persistent disks do not keep accruing charges.
