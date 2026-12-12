# Colab local control guide (Colab CLI, dual Google AI accounts)

Run code on Google Colab GPU VMs across **both** active Google AI subscriptions, driving/debugging everything from this WSL terminal:
- **Primary (`200 USD` plan):** isolated profile `primary` via `colab-acct` (`~/.local/bin/colab-acct`) and `chrome-ai --slot 2` (port `9224`).
- **Secondary (`100 USD` plan):** existing `default` profile (`~/.config/colab-cli/`) and `chrome-ai` slot `1` (port `9223`).
Exact account emails, Chrome profile mappings, and one-time sign-in steps live in the private repo (`~/AI-management-private/general/guides/gcp-cpu-private/GCP_ACCOUNT_CREDENTIALS.md`).

Verified working: Tesla T4 / L4 / A100 / H100, torch 2.11+cu130, CUDA OK, Drive mount OK.
For heavy parallel CPU / high-RAM workloads (32–384 vCPUs, up to 3 TB DDR5), probe both accounts on GCP Compute Engine (`C4D` / `H4D`) via `/home/rog/GCP_CPU_LOCAL_CONTROL.md`.

## Setup & Dual-Account Isolation (`colab` + `colab-acct`)
- Base tool: `google-colab-cli` v0.8.0+, installed via `uv tool install google-colab-cli` -> `~/.local/bin/colab`
- **Multi-account wrapper:** `~/.local/bin/colab-acct` isolates each account's OAuth keyring + `sessions.json` under `~/.config/colab-accounts/profiles/<alias>` while leaving `default` (`~/.config/colab-cli/`) untouched (never mixing `sessions.json`, which would cause `colab sessions` on one account to prune active sessions of the other).
- **Always** first: `export PATH=$HOME/.local/bin:$PATH`
- Linux/macOS only. Needs Python 3.12+ (uv manages its own env; do not pip install into `torch_env`, py3.11).
- Upgraded to 0.8.0 on 2026-11-26 (requires `RUST_MIN_STACK=67108864 uv tool upgrade google-colab-cli` to avoid uv-resolver stack overflow with deep dependency trees). Note: `colab version` reports the version; silence update banner with `"enable_update_check": false` in `~/.config/colab-cli/settings.json` if needed.
- State/logs: `~/.config/colab-cli/` (`default`), `~/.config/colab-accounts/profiles/<alias>/.config/colab-cli/` (`primary`, etc.).
- Quick multi-account commands:
  ```bash
  colab-acct list                                         # show configured slots and auth state (no interactive prompt)
  colab-acct login primary                                # human runs once to authenticate the 200 USD primary account
  colab-acct probe                                        # probe whoami/usage/sessions across BOTH accounts in parallel
  colab-acct lottery --gpus A100,H100,G4,L4 -s myrun      # race both accounts in parallel & stop any spare winners
  colab-acct exec --account primary -s myrun -f train.py --timeout 7200
  ```

## Google Drive CLI (`gdrive`)
- Pre-installed at `/home/rog/.local/bin/gdrive` (v3.9.1, Rust-based).
- Direct local sync/upload/download with Google Drive alongside Colab's VM `colab drivemount /content/drive`.
- Initial authentication: run `gdrive account add` (prints OAuth URL for human browser approval).
- Useful commands:
  - `gdrive account list`
  - `gdrive files list`
  - `gdrive files upload <local_path>`
  - `gdrive files download <file_id>`

## Authentication (needs the human)
- Login token expires (`invalid_grant`). On expiry, `colab new` prints a Google OAuth URL; the USER must open it in a
  browser, approve, and paste back the authorization code. Feed it to the waiting process (e.g. manage_task send_input
  with trailing newline). Agents cannot do this step alone.
- Drive: `colab drivemount /content/drive` prints a second URL; user approves in browser, then send an empty Enter to
  the waiting process. (When piping through `tail`, output is hidden until exit; read the task log instead.)
- Never paste/log tokens or the `colab-runtime-proxy-token` URLs shared outside the session.

## Lifecycle
```bash
colab new [-s NAME] [--gpu T4|L4|G4|A100|H100] [--tpu v5e1|v6e1]   # provision (CPU if no flag)
colab sessions | colab status                                        # inspect
colab stop [-s NAME]                                                 # RELEASE VM (consumes compute units while running!)
```
With a single active session `-s` can be omitted.

## Running code
```bash
echo 'print(1)' | colab exec                 # stdin
colab exec -f script.py [--timeout 3600]     # default timeout only 30s -> raise it for real jobs
colab exec -f notebook.ipynb                 # notebooks supported per README (not tested here)
colab repl | colab console                   # interactive python / raw shell
colab install pkg1 pkg2 | -r requirements.txt   # uv-based; retry if "Connection was lost"
colab run script.py                          # one-shot: fresh VM, run, fetch outputs, auto-teardown
colab restart-kernel
colab log                                    # export history to ipynb/md/jsonl
```
VM sessions are ephemeral: packages installed with `colab install` are lost after `colab stop`; reinstall per session
(torch is preinstalled on the VM; a GPU VM had torch 2.11+cu130).

## Files
```bash
colab ls [path]                       # defaults to path="content" (lists /content on the VM)
colab upload LOCAL content/REMOTE     # Contents API targets '/'; use content/<name> so /content/<name> matches exec cwd!
colab download content/REMOTE [LOCAL] # download from /content/<name>
colab rm content/REMOTE               # remove /content/<name>
```
- **Critical path rule (`files.py`, `contents.py`, `execution.py` in `google-colab-cli` 0.8.0):**
  - `colab ls` defaults `path="content"` (listing `/content/`), and `colab exec` / `colab repl` explicitly `os.chdir('/content')`.
  - However, `colab upload`, `colab download`, `colab rm`, and `colab edit` send the `remote_path` argument straight to `/api/contents/{path.strip("/")}` (**Jupyter root `/`**)!
  - Passing a bare name (`colab upload bundle.tar.gz bundle.tar.gz`) uploads to **`/bundle.tar.gz`**, NOT `/content/bundle.tar.gz` — causing `FileNotFoundError` inside `colab exec`! **Always include the `content/` prefix** (`colab upload local.tar.gz content/local.tar.gz`).
- **Chunking limit & proxy timeout (`HTTP 408` / `400`, verified 2026-11-28):**
  - `contents.py` Base64-encodes the entire file inside a single JSON `PUT` request (`+33%` size expansion). A `30 MB` chunk produces a `~40 MB` Base64 JSON payload, which exceeded the Colab runtime proxy timeout (`~30–36s`) and returned **HTTP `408 Request Timeout`** (`16:27:03` on `gpu-l4`), while a single 461 MB upload returned HTTP `400`.
  - **Safe per-chunk limit & sequence:** Keep every `colab upload` file/chunk **`5M–10M`** (`split -b 8M` or `<= 10M`, giving `<= 13.3 MB` Base64 JSON), sleep **`15s`** after `colab new` VM allocation for proxy warmup before uploading, and wrap each chunk upload in a **3-attempt per-chunk retry loop** (re-assemble with `cat` and verify SHA-256 on `/content`), OR put larger datasets on Google Drive (`gdrive files upload ...`) and `colab drivemount`, then read `/content/drive/MyDrive/...`.
  - **Direct remote URL → Google Drive without local staging (`colab-drive-fetch`):** To ingest large multi-hundred-GB or multi-TB URL datasets straight into `gdrive:` without passing payloads through local WSL/workstation disk, use `~/.local/bin/colab-drive-fetch` ([`general/tools/colab-drive-fetch/README.md`](../../tools/colab-drive-fetch/README.md)): `colab-drive-fetch plan` breaks manifests into `<= 650 GiB/day` slices (safely below Drive's `750 GB / 24h` cap and `5 TB/file` limit), and `colab-drive-fetch run` executes resumable SHA-256-verified transfers inside a Colab CPU VM (`buffered_verify` <= 150 GiB scratch, `stream_pipe` above) with a persistent `_state/<job>_ledger.tsv` checkpoint on Drive.
- **GPU order (user, 2026-11-29) & Dual-Account Simultaneous Lottery (user, 2026-12-12):**
  Both Google AI accounts (`200 USD` primary + `100 USD` secondary) are available and **should be probed at the same time** to maximize stronger GPU/CPU lottery odds:
  1. Probe **both** accounts through Colab CLI (`colab-acct lottery --gpus A100,H100,G4,L4 -s <name>`, or parallel `colab new` / `colab-acct new --account primary` calls) for a GPU stronger than local RTX 5080, immediately stopping any spare duplicate runtimes beyond the chosen winner.
  2. If the CLI fails, open Colab across **both** dedicated Chrome AI Control instances (`~/.local/bin/chrome-ai --open https://colab.research.google.com` on port `9223`, and `~/.local/bin/chrome-ai --slot 2 --open https://colab.research.google.com` on port `9224` — never regular `User Data` Chrome), upload the script where a stronger GPU allocates, run it, and watch it (`chrome-ai-watch --port <9223|9224>`).
  3. Only if both 1 and 2 fail across both accounts, use the local RTX 5080. Confirm the GPU received by the runtime badge or `nvidia-smi`, never the request.
  - **Parallel start-fast rule (user, 2026-12-02: "my suggestion is: run on CLI T4 first, meanwhile check other GPU's availability. This should be relay to AI management session as a rule of GPU usage"):** Do not block idle on slow/failing `G4`/`A100`/`H100` allocations. Start the job immediately on `colab` / `colab-acct` CLI `T4` while probing stronger GPUs (`L4`/`G4`/`A100`/`H100`) simultaneously across **both** accounts (CLI + `chrome-ai` ports `9223`/`9224`); if a stronger GPU allocates (verified by runtime badge / `nvidia-smi`), migrate or dispatch remaining work there and run `colab stop` / `colab-acct stop` on any unused runtime. (Evidence 2026-12-02, `claude:2941` vessel R17C: CLI `G4`/`A100`/`H100` timed out or was rejected, browser `G4`/`A100`/`H100` stayed at `Allocating runtime` for 90 s to 6 min, and CLI `L4` allocated on the 2nd try.)
  - **Dual Chrome AI Control endpoints (`chrome-ai`, 2026-12-01; `--slot 1|2` 2026-12-12):** On WSL2, **always open and use dedicated `Chrome (AI Control)` instances** via `~/.local/bin/chrome-ai`:
    - Slot `1` (default): `http://127.0.0.1:9223/json/version`, `--user-data-dir="C:\Users\<WinUser>\AppData\Local\Google\Chrome\RemoteControl"` (secondary `100 USD` account, persistently signed in).
    - Slot `2` (`--slot 2`): `http://127.0.0.1:9224/json/version`, `--user-data-dir="C:\Users\<WinUser>\AppData\Local\Google\Chrome\RemoteControl-2"` (primary `200 USD` account; zero `"Allow remote debugging?"` prompts).
    - See `~/AI-management/fix/chrome-remote-control/README.md`. **Never** connect to regular Chrome `User Data` (`9222` / `DevToolsActivePort`, which forces an interactive `"Allow remote debugging?"` click on every new WebSocket connection) or invent another `--user-data-dir`. Use Windows `node.exe` (`/mnt/c/Program Files/nodejs/node.exe`) or `powershell.exe` on `127.0.0.1:<port>` from WSL2, always passing `</dev/null` so Windows binaries do not hang on stdin.
  - **Zero-gap browser watching (`chrome-ai-watch`, 2026-12-08):** When watching a Colab upload, cell execution, or download in `chrome-ai`, run `~/.local/bin/chrome-ai-watch --port <9223|9224>` in a background `run_command` (e.g. `--interval 30 --until-file ... --fail-on-disconnect` or `--until-upload-done` / `--until-idle` / `--until-text ...`) instead of chaining `schedule` turns or writing ad-hoc `.mjs` polling scripts. It polls on a real wall-clock timer, sends a keepalive ping, avoids Windows Node 24 `ws.close()` `exit 9` crashes, and wakes you immediately on completion or disconnect.
- **Allocation findings, 2026-11-29 (report from `codex:3036`, sender checked in `send.log`; table rows copied from `/tmp/colab-premium.rJmiFT/allocation-results.tsv`; browser results are the report's own, from the user's screenshot, not re-run here):**
  - CLI v0.8.0, standard RAM: G4 / H100 / A100 each `GET 200`, then `POST /assign 503` after 30.54 / 30.59 / 30.57 s (17:18-17:19 SGT), even with zero active assignments and a positive balance.
  - CLI High RAM: G4 and H100 got `GET 400` before any allocation; A100 got `POST 503` after 30.48 s.
  - L4 and T4 allocated through the CLI and ran Python in the same window.
  - Browser: G4 allocated; a direct A100 request fell back to L4; a later H100 request fell back to A100 High RAM. So G4 and A100 High RAM did allocate, H100 did not on the tested attempt, and there is no blanket Singapore restriction on G4 or A100.
  - **A browser fallback can look like success for the requested tier: take the connected-runtime badge or the actual GPU (`nvidia-smi` via `colab exec`) as evidence, never the request.**
  - The ~30.5 s timing suggests a server-side allocation timeout; the generic responses give no confirmed capacity, routing or quota cause. Upstream: https://github.com/googlecolab/google-colab-cli/issues/282 and https://github.com/googlecolab/google-colab-cli/issues/236. Practical order stays: fall back across tiers (L4, T4) and verify the GPU actually received.
- **Distinguish upload `408` from GPU capacity `503`:** Never misclassify a post-allocation `colab upload` HTTP `408` timeout as GPU capacity exhaustion (`503`) or prematurely downgrade GPU tiers (e.g. L4 -> T4); only `/tun/m/assign` `503` indicates GPU capacity shortage.

## Gotchas
- **`colab exec` always returns exit code `0` even on unhandled Python tracebacks (`commands/execution.py`, `runtime.py`):**
  `display_output` streams remote tracebacks to stderr, but `exec_command` never inspects outputs for `output_type == "error"` and does not exit non-zero on kernel exceptions. **Never rely on `$? == 0` alone** (`colab exec ... && ...`); always inspect stderr/stdout logs or verify an explicit output artifact / sentinel file (`colab download content/DONE.json` + SHA-256 check).
- Interactive widget notebooks (ipywidgets / Plotly FigureWidget, etc.) do NOT work via `colab exec` (no front end).
  Run those locally (e.g. VS Code Jupyter) instead.
- Always `colab stop` when done; sessions bill compute units. Keep-alive daemon prevents idle shutdown otherwise.
- The VM cannot see local files: upload them under `content/` (small) or use Drive (large). Results written to `/content/` must be downloaded via `colab download content/...` or written to Drive.

## Applies to any project on this machine
This guide is project-agnostic. Typical flow for any script/notebook:
1. `colab new --gpu L4` (user does OAuth if prompted) -> 2. `colab install <deps>` -> 3. `colab upload <file> content/<file>` / mount Drive ->
4. `colab exec -f job.py --timeout N` -> 5. `colab download content/<out> <out>` (verify non-error sentinel + hashes) -> 6. `colab stop`.
