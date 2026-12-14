# Playbook 01 · Data & Code Grounding

**When to read:** First contact with any dataset, codebase, bug diagnosis, external specification, or domain question.  
**Prevents:** `D1` (unverified assumptions, file-blind claims, AI self-citation), `D6` (wrong toolchain/wrapper), `D7` (derived-export recycling).  
**Automates:** `G2` (day-1 completeness, outlier/leverage & boundary census).

---

## 1. Open Before Theorizing (`¬D1`)

- Never propose model architectures, label taxonomies, cut thresholds, or root-cause hypotheses before opening actual files on disk and inspecting headers, column schemas, data types, missing/sentinel values, and empirical min/quantiles/max.
- Inspect local scripts, binaries, CMake/config files, or `<binary> --help` directly on disk before stating any CLI flag, default parameter, environment limit, or schema (`E1`, `E19`, `P4`).

## 2. Day-1 Per-Record Completeness & Leverage Census (`+G2`)

Before fitting, tuning, or training against reference data, run a lightweight diagnostic census on the raw dataset:

1. **Pin one canonical read-only ground-truth source (`¬D7`):** Never feed derived CSVs, binned histograms, or pre-filtered exports back into future reference comparisons when the primary raw tree/table exists.
2. **Coverage & truncation matrix (`record_id × coverage_extent`):** Tabulate per-run / per-event / per-shard span and record counts to detect truncated capture windows or partial shards on day 1. Stratify benchmarks explicitly into `all-as-recorded` vs `clean-complete` cohorts rather than discovering truncated records mid-campaign.
3. **Leave-one-record-out leverage check (`top-1` / `top-3` share):** On every prominent peak, tail, or anomaly, compute how much of the aggregate signal comes from the single largest record (`top-1`) and top 3 records (`top-3`). A 1-in-`N` calibration pulse, hardware glitch, or extreme outlier must never be modeled as bulk population behavior.
4. **Boundary & representation semantics:** Check storage type vs value domain:
   - Floating-point columns storing exact quantized integers (drives integer-aligned histogram binning in Playbook `04`);
   - Sentinel values (`0`, `-1`, `-999`, `NaN`) masquerading as physical measurements;
   - `0`-based vs `1`-based indexing and ascending vs descending coordinate/layer order across producer–consumer boundaries.

## 3. Primary-Source Provenance & Zero AI Self-Citation (`E1`, `P5`, `¬D1`, `+G6`)

- **AI prose is never a primary source:** Earlier AI-written markdown notes, ledgers, handovers, summaries, or AI-authored code comments carry zero evidentiary weight when executable code, raw command outputs, or published papers/specifications exist.
- When two internal notes or scripts disagree on a sign convention, unit, or definition, open the upstream producer code or primary external specification before repeating either claim.

## 4. Line-Verified Call Chains & Numerical Dimensional Checks (`¬D1`)

- **Complete `file:line` call chains:** Before explaining how input `A` reaches output `D`, trace and verify every intermediate hop (`A -> B -> C -> D`), including virtual dispatch, callbacks, default parameters, and environment overrides.
- **Evaluate formulas with explicit units:** Never print an order-of-magnitude claim (`"~10x smaller"`, `"≈ 0.3 mm"`) from mental arithmetic; evaluate the exact expression via Python/CLI with explicit unit conversions (`cm` vs `mm` vs `um`, `rad` vs `mrad`, `ns` vs `us`, `GeV` vs `MeV`) and copy the output.

## 5. Toolchain Parity: Pinned Project Env First, Native `PATH` Otherwise (`E23`, `P14`, `¬D6`, `+G1`)

- If the project defines a canonical container, `env.sh`, conda environment, or virtualenv, run all builds, tests, and probes inside that pinned environment rather than unpinned host defaults.
- When no project container/wrapper is mandated, probe active native `PATH` compilers and libraries (`command -v`, `--version`) before wrapping fast local jobs inside heavy container runtimes.
- On any build or runtime failure, read and quote the **first primary compiler/runtime error** from the raw saved log before changing flags or code.
