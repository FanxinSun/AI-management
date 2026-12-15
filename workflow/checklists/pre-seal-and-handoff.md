# Pre-Seal & Handoff Checklist (`ok2seal`)

Run all 6 checks before declaring any milestone, step, version (`vN`), or cross-session handoff complete (`E5`, `E7`, `E11`, `E23`, `E29`, `E34`, `E36`):

- [ ] **1. Zero Orphaned Processes or Stale Locks (`E7`):** Checked `ps`/`pgrep` to verify all child process groups, background watchers, and lockfiles from completed, timed-out, or aborted runs are terminated (and spare cloud runtimes stopped via `colab stop` per `E26`).
- [ ] **2. Unmasked Exit Codes, Pinned Toolchain & First-Error Proof (`E7`, `E23`):** Ran inside the project's pinned container/`env.sh`/conda/venv toolchain (if defined), used `set -o pipefail` with full raw logs saved to persistent storage (never `2>&1 | grep` masking exit status, never `/tmp` per `E29`), and verified gates fail non-zero on real producer edge cases.
- [ ] **3. Primary-Source & Off-Path Byte-Identity Verification (`E1`, `E8`, `Playbook 02`):** Verified all cited numbers/flags against executable code, raw tool outputs, or primary external documents (zero AI self-citation), and confirmed any new feature knob reproduces the baseline bit-for-bit when set to `0`/off.
- [ ] **4. Atomic `vN` Parity (`N/N` Schema, Plots & Checksums) (`E19`, `E37`):** Confirmed output files hold `100%` of required columns/branches (`N/N` schema parity), regenerated `vN` figures/tables (`pre-plot-delivery.md`), and staged outputs via `.partial` with `SHA256SUMS`.
- [ ] **5. Append/Retire-Only Ledgers & Clean Git Diff (`E5`, `E11`, `E20`, `E34`):** Updated project ledgers/decision logs strictly increase/retire-only (`SOLVED` / `RETIRED` / `NEGATIVE` with timestamp and reason — zero deleted history), ran `changed_paths.py`, and confirmed zero data files, build scratch, or oversized binaries (`>= 100 MB`) in `git status`.
- [ ] **6. Bridge & Host Self-Reliance (`E15`, `E35`, `E36`):** Exhausted every non-interactive host control plane before claiming any blocker (`E36`), respected `[NO-REPLY]` on broadcast notices while reporting back to any active nudger (`E15`), and closed with explicit `Pending Probes / Open User Gates` (zero trailing `"Do you want me to...?"` offers per `E35`).

## Fleet checks when relevant (CS-003)

- [ ] **S1** Adjust effort only inside the seat’s explicit range. For example, where medium and high are both allowed, raise effort for synthesis and step down once it seals.
- [ ] **S2** When useful, draft at most one independent standby task per lane. Keep it undispatched until the worker finishes and is eligible and idle. Treat turnaround under two minutes as an aspiration.
- [ ] **S3** Compare remaining work with time to reset in each shared pool (Gemini Models, Claude, GPT). Adjust example warnings at 15% and 5% accordingly. Preserve uncommitted work with a patch or scoped stash during migration. Carry forward valid user permissions within scope. Never reuse expired approvals or transfer upload approval to another file.
- [ ] **S4** Coach from the first raw error or one targeted `send_to_tty --read` screen. Preserve unrelated changes (E33). Scale verification to the risk and avoid routine surveillance or elaborate cryptographic checks for simple tasks.
- [ ] **S5** Independently stress-test forecast gains and each physical device’s wall-clock schedule. Label exploratory estimates uncertain. Require primary, bit-reproducible evidence for release claims. Even reproducible full out-of-fold results cannot guarantee leaderboard gains under train/test shift.
