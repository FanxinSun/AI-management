# Playbook 03 · Metrics, Fitting, Calibration & Literature Benchmarks

**When to read:** Designing evaluation metrics, fitting models/simulations, tuning selection cuts, running parameter scans, or benchmarking against published papers.  
**Prevents:** `D1` (flawed estimators, binned-quantile distortion, circular cut tuning, upstream-error laundering), `D5` (toy-MC detours).  
**Automates:** `G3` (multi-axis residual batteries, symmetric association), `G4` (factorized scans, arXiv/vector-PDF curve extraction), `G5` (PU closure gates).

---

## 1. Multi-Axis Diagnostic Battery — Never Trust a Single Unsigned Scalar (`+G3`)

A single unsigned aggregate scalar (such as unpaired global fit RMS or overall accuracy/AUC) hides coherent biases, overfitting, and cohort mismatches. Pair four complementary views automatically:

1. **Multi-scale residuals on paired cohorts:** Evaluate both **global full-span** and **local short-window** residuals on the **exact same paired record cohort** so scale-dependent drift is separated from local jitter.
2. **Signed & coordinate-resolved residual profiles:** Plot signed mean/median residuals versus spatial, temporal, or kinematic coordinates to expose step discontinuities, sawtooth quantization, or asymmetric tails that cancel in unsigned RMS.
3. **Out-of-sample / leave-element-out prediction error:** Measure residuals on held-out points/stations/layers excluded from the fit so over-flexible local fits (lower training RMS, worse interpolation/extrapolation error) are caught immediately.
4. **Symmetric association & selection (`+G3`):** Apply the **identical** association road, clustering finder, and quality filter to both model/simulation and reference data. Asymmetric selection (e.g., truth-matching simulation while road-matching real data) masquerades background pickup changes as model fidelity shifts.

## 2. Unbinned Estimators & Honest Uncertainty Propagation (`¬D1`, `+G3`)

- **Unbinned quantiles:** Compute percentiles/quantiles (`q50`, `q68`, `q90`, `q95`, `q99`) directly on **raw unbinned arrays** — never from histogram bin centers or rebinned summaries.
- **Cluster/event-preserving resampling:** Bootstrap or cross-validate at the independent event/run/station level rather than iid row level when rows share event/track correlations.
- **Operator-consistent noise subtraction:** Never subtract squared medians as if they were additive Gaussian variances without checking tail non-Gaussianity, and pass synthetic noise through the **exact same fit/trim projection operator `(I - H)`** before claiming an intrinsic residual floor.
- **Conservative boundary scans (`¬D5`, `+G3`):** When choosing regime split boundaries or operating points, scan across the boundary grid and report the **worst-case conservative point** rather than cherry-picking the single most flattering split. Prefer direct empirical measurements on real/existing outputs over unrequested toy Monte Carlos.

## 3. Factorized Anti-Laundering Parameter Scans & Non-Circular Cuts (`¬D1`, `+G3`, `+G4`)

When calibrating physical or model parameters (`theta`) against data:

- **Partition observables into three disjoint roles before scanning:**
  1. **Lever-shaped observables (fit here):** Observables whose *shape* or derivative responds directly and uniquely to `theta`.
  2. **Scale-confounded observables (report only — never fit):** Observables where tuning `theta` would absorb unrelated upstream normalization, gain, or nuisance mismodeling (*Upstream-Error Laundering*).
  3. **Lever-free holdouts (invariance guard):** Observables physically independent of `theta` — any shift here during a `theta` scan immediately flags a pipeline bug or selection leak.
- **Non-circular cut tuning:** Optimize outlier/background rejection cuts against independent truth/oracle fake-rejection curves or physical stability plateaus — **never** by tuning cuts until the test data-to-model ratio hits `1.0`.
- **Sim-to-Real & Positive-Unlabeled (`PU`) closure gates (`+G5`):** Before training downstream ML models on synthetic data, run a quantitative feature-distribution closure check against unlabeled real data, and treat incomplete heuristic/reference labelers as **Positive-Unlabeled (`PU`)** rather than assuming `"unlabeled == pure negative/background"`.

## 4. Self-Reliant Attribution & Primary-Literature Curve Extraction (`¬D4`, `+G4`)

- **Internal ablation before external deferral:** Run controlled internal ablations (`ideal` vs `single-perturbation-on` vs `full`) to attribute each residual component quantitatively before suggesting that an effect requires external team meetings.
- **Exact extraction from published papers (`+G4`):** When a benchmark paper provides no public CSV/HEPData table:
  1. Download the arXiv LaTeX source tarball and inspect `.tex` / `.bbl` / data macro files for exact tabulated numbers;
  2. Parse vector-PDF drawing instructions (`pdfplumber` / `pypdf` path & glyph coordinates mapped against axis tick positions) rather than eyeballing raster screenshots, and cross-check extracted curves against published summary statistics in the text.
