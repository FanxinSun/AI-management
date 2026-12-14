# Pre-Plot & Table Delivery Checklist (`E37` / `P34`)

Run all 6 checks before displaying, delivering, or citing **any** figure, chart, summary `.csv`/`.tsv`, or 3D/GUI view (with or without `viz/`):

- [ ] **1. Opened Rendered Image Visually (`E37`):** Opened the actual saved `.png`/`.pdf` file and verified zero overlapping text, empty panels, clipped legends, or broken log axes (script exit `0` is never proof; show only in the user's designated viewer tab via `showfig --target-pid <pid>` per `E35`).
- [ ] **2. Fresh Explicit Inputs & Persistent Path (`E29`, `E37`):** Passed input paths and version tags explicitly via CLI flags (no stale default args), verified `sha256sum`/mtime differs from cached prior version after upstream edits, and saved to a persistent repo or `/mnt/<drive>/` path (never `/tmp`).
- [ ] **3. Shared Canonical Cuts & Reference Invariance (`E37`):** Imported selection cuts, unit conversions, and quality vetoes from one shared canonical module (zero copy-pasted literals), and verified frozen reference/data anchor curves match prior baselines on shared axes.
- [ ] **4. Full-Sample Tail & Normalization Accounting (`E37`):** Printed and verified `N_total` vs `N_in_frame` (`N_underflow`, `N_overflow` — zero silent `xlim`/`ylim` tail clipping), aligned bin widths to data quantization (integer bins for integer counts), and labeled normalization + physical units explicitly on unequal-`N` overlays.
- [ ] **5. Visual Hierarchy & Cohort Completeness (`Playbook 04`):** Rendered all expected cohorts/markers in plot + legend, foregrounded active Data vs Candidate Model, demoted legacy/stock baselines to thin gray dashed ghost curves, and capped background heatmap luminance so foreground curves stand out cleanly.
- [ ] **6. Companion Table Read-Back (`E37`):** Programmatically parsed every exported `.csv`/`.tsv` table to confirm row/column counts, delimiter escaping, `NaN`/inf absence, and exact numerical match with values printed on the figure canvas.
