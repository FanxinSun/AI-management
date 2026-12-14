# Playbook 04 · Visual QA, Plot Integrity & Tabular Consistency

**When to read:** Before generating, restyling, comparing, or delivering any plot, multi-panel figure, summary `.csv`/`.tsv`, or 3D/GUI view (complements mandatory gate `E37`/`P34` and `viz/docs/DESIGN.md`).  
**Fast gate:** Run [`checklists/pre-plot-delivery.md`](../checklists/pre-plot-delivery.md) before showing or citing any figure.  
**Prevents:** `D2` (blind plot delivery, drifted cuts, comb binning, clipped tails, washed-out contrast), `D7` (`/tmp` figure paths).  
**Automates:** `G5` (shared canonical cut modules, ghost baselines, luminance-capped density ramps, single-canvas decision plots).

---

## 1. Single Canonical Selection & Unit Module (`E37`, `+G1`, `+G5`)

- Keep all fiducial selection cuts, quality vetoes, unit conversion factors, axis labels, and frozen reference-anchor loaders in **one shared module/header** imported by every analysis and plotting script.
- Never copy-paste cut literals (`pt > ...`, `abs(eta) < ...`, window bounds) across individual plot scripts where one figure silently drifts out of sync with the rest of the suite.

## 2. Six-Point Self-Audit Before Showing Any Figure (`E37`, `P34`, `¬D2`)

1. **Open the rendered image with your own eyes (`E37`):** Inspect the actual saved `.png`/`.pdf` (and display via `showfig --target-pid <viewer_pid>` only in the user's designated viewer tab per `E35`!). Script exit code `0` proves nothing about overlapping labels, empty panels, wrong log scales, or clipped curves.
2. **Freshness & explicit CLI inputs:** Pass input file paths and version tags explicitly on the command line (never rely on hardcoded default paths inside plotting functions). After an upstream change, verify `sha256sum` / mtime to confirm `plot_vN.png` is **not** byte-identical to a cached `plot_v(N-1).png`.
3. **Reference-anchor invariance & full-sample accounting:**
   - Confirm frozen reference/data curves on shared axes match prior verified figures point-for-point;
   - Print/verify `N_total` vs `N_in_frame` (`N_underflow`, `N_overflow`) so `xlim`/`ylim` or histogram range limits never silently discard outlier tails;
   - State exact normalization (`density`, `per-event`, `peak-normalized`, or raw counts) and physical units on axes whenever overlaying unequal-`N` cohorts.
4. **Granularity-matched binning:** Match histogram bin widths to the underlying data quantization. For integer counts or discrete ADC/channel steps, align bin edges at half-integers (`k - 0.5` to `k + 0.5`) or exact integer multiples so alternating empty bins never create fake log-scale "comb" teeth.
5. **Cohort & legend completeness:** Confirm every expected cohort, station, or regime appears in both the plotted artists and the legend — never silently drop or alias a curve under an unverified symmetry assumption.
6. **Companion table read-back (`E37`):** Programmatically parse every exported `.csv`/`.tsv` summary table to verify row/column counts, delimiter escaping, `NaN`/inf absence, and exact numerical agreement with annotations printed on the figure canvas.

## 3. Visual Hierarchy, Ghost Baselines & Perceptual Invariance (`+G5`)

- **Foreground active comparison, demote legacy baselines to ghost curves:** Draw Reference Data and the Active Candidate Model with high-contrast primary strokes/markers; render stock, legacy, or pre-upgrade baselines as **thin gray dashed "ghost" curves** (`alpha ~ 0.5–0.7`, thin linewidth) so the reader sees historical improvement without visual clutter.
- **Luminance-capped background density ramps:** When plotting 2D density heatmaps or scatter clouds behind foreground profile curves or markers, cap the background colormap's maximum luminance/saturation so foreground curves maintain clear perceptual contrast (`ΔE >= 15–20`).
- **Perceptual invariance in automated shape/pattern detectors:** When building automated peak, bump (`凸`), or morphological detectors on 2D/3D fields, test rotation invariance, local spatial isolation, and background-brightness normalization so visual artifacts do not trigger false detections.

## 4. Persistent Figure Paths, Invariant Filenames & Single-Canvas Decision Plots (`E29`, `¬D7`, `+G5`)

- **Zero `/tmp` plots (`E29`):** Always write figures to persistent versioned project/output directories (or `<appDataDir>/brain/<id>/` when embedding in artifacts).
- **One filename = one invariant scientific question:** Do not overwrite an existing figure filename with a different observable or cohort definition; mint a new descriptive filename for a new view.
- **Single-canvas residual overview:** For multi-metric campaigns, maintain one compact **single-canvas residual decision overview** showing each tracked metric's current value, reference target band, and previous-version ghost marker on one page (matching `viz/docs/DESIGN.md` principles even in non-`viz` scripts).
