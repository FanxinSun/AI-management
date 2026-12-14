# Playbook 02 · Pipeline Architecture, Upgrades & Versioning

**When to read:** Designing, refactoring, accelerating, upgrading, or versioning multi-stage data, simulation, ML, or build pipelines (skip heavy scaffolding on simple single-script tasks).  
**Prevents:** `D5` (scope/history destruction, downstream band-aids), `D6` (broken `env.sh` upgrades), `D7` (stale/partial version deliveries).  
**Automates:** `G1` (modular detachment, upstream causal injection, side-by-side stack gates), `G4` (sealed negative runs).

---

## 1. Detach Frozen Monoliths & Cache Expensive Upstream Stages (`+G1`)

- When an outer legacy framework or monolithic driver spends `>80%` of wall-clock time recomputing invariant upstream stages during inner-loop tuning, factor out the invariant upstream output into a checksum-pinned intermediate cache/library and run the downstream stage standalone (`10x–100x` faster iteration).
- Validate equivalence once at the detachment boundary (matching inputs/outputs on a pinned seed/sample) before sweeping parameters.
- Keep reusable validation/diagnostic suites decoupled from production runner scripts (their own directory or submodule) so validation code never mutates production state.

## 2. Causal-Stage Injection & Off-Path Byte-Identity Guard (`¬D5`, `+G1`)

- **Inject at the physical/causal stage, never downstream:** Model physical, sensor, systemic, or preprocessing effects **where they occur in the real data-generating process** — upstream of quantization, ADC clipping, zero-suppression, thresholding, clustering, or aggregation. Never apply a downstream post-hoc coordinate shift ("Photoshop" fix) to final reconstructed summaries to mimic an upstream effect.
- **Mandatory off-path byte-identity test:** Every newly added feature knob or correction path must include an off-mode test (`knob = 0` or `enabled = false`) proving bit-for-bit (or exact schema/value) identity against the prior accepted baseline.

## 3. Producer-Tested Gates & Single-Sourced Configs (`¬D1`, `¬D7`)

- **Gates must fail non-zero on real producer edge cases (`E8`, `E23`):** Every validation gate must exit non-zero on out-of-tolerance or malformed input and be tested against the **actual upstream producer's output**, including sparse, empty, or truncated records.
- **Zero duplicated config literals:** Smoke tests, demos, plotting scripts, and batch drivers must import parameters, thresholds, and paths from one shared configuration module rather than hardcoding stale copies.

## 4. Atomic Version Delivery (`vN`) (`¬D7`, `+G6`)

A pipeline or model version `vN` is **not complete** until all four ship together on persistent storage (never `/tmp`, `E29`):
1. Code/config state committed cleanly;
2. Fresh `vN` outputs generated through the logged runner (`E7`) with full `N/N` schema parity (never dropping columns/branches for a quick subset export without explicit authorization);
3. All validation figures and residual summary tables regenerated on `vN` inputs and audited via `E37` / [`checklists/pre-plot-delivery.md`](../checklists/pre-plot-delivery.md) (never deferring plots to an unscheduled future tune);
4. `SHA256SUMS` and append/retire-only ledger entries updated (`E5`, `E19`).

## 5. Side-by-Side Toolchain & Dependency Upgrades (`¬D5`, `¬D6`, `+G1`)

- Never overwrite a working `env.sh`, lockfile, or build tree in place during a compiler, library, or Python/C++ stack upgrade.
- Stage the candidate stack side by side (`env_new.sh`, `build_new/`), run cross-consumer binary and numerical equivalence gates against the active stack, and preserve a verified 1-command rollback to `env.sh` until the new stack passes all gates.

## 6. Pre-Registered Rewinds & Sealed Negative Experiments (`¬D5`, `+G4`)

- Before launching an uncertain tuning or architectural campaign, state the acceptance criteria and baseline fallback rule up front.
- **Seal negative runs — never erase them (`E5`):** When `v_candidate` underperforms the baseline:
  1. Record the exact configuration, metrics, and failure diagnosis in the append-only experiment ledger with tag `NEGATIVE / RETIRED (kept as reference)` so no future session re-runs the same dead end;
  2. Clean up only unsealed multi-GB scratch build/temp artifacts after metrics and small reproduction configs are archived;
  3. Restore the active baseline via a clean forward state commit rather than rewriting git history.
