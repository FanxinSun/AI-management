# HP LaserJet Professional P1606dn (macOS USB): Duplex Markdown Printing & Fake `Manual Feed` Latch Fix

Root-cause analysis, native macOS `PrintCore` workaround, Markdown-to-PDF rendering workflow, and diagnostics recorded on `2026-12-05` for USB printing on **HP LaserJet Professional P1606dn** (`macOS 15.8.2`).

---

## 1. Symptoms & Root Causes

### 1.1 `lp` Stalls on Fake `Manual Feed` (`media-needed-error`)
- **Symptom:** Sending a duplex PDF job with plain `lp`:
  ```bash
  lp -d HP_LaserJet_Professional_P1606dn -o sides=two-sided-long-edge -o Duplex=DuplexNoTumble -o fit-to-page doc.pdf
  ```
  stalls in `processing` with nothing printed while `lpstat -p` reports:
  ```text
  Manual Feed: Load paper in the manual feed tray and press the Go button.
  ```
  and `ipptool` reports `printer-state-reasons = media-needed-error`.
- **Root Cause:** `/etc/cups/ppd/HP_LaserJet_Professional_P1606dn.ppd` defines:
  - `*DefaultPageSize: Letter` (`[612 792]`)
  - `*DefaultDuplex: None`
  - `*DefaultInputSlot: Manual` (`*InputSlot Manual/Manual Feed: "<</MediaPosition 4>>setpagedevice"`), with no Auto-Select or Main Tray option under `*OpenUI *InputSlot`.
  Sending `lp` without clearing `InputSlot` and setting `A4` causes the job to request Manual Feed (`Letter`), so the printer waits on Tray 1 manual feed.
- **Firmware Latch ("Fake Warning"):** Once `media-needed-error` / Manual Feed is latched by the printer firmware, cancelling the job and immediately sending a corrected job can still leave the printer waiting at the panel (or leave CUPS status slow to clear) until the physical **Go** button on the printer is pressed once to clear/continue the latched state, after which valid Auto-Select A4 duplex sheets print normally (`job-state = completed`, `job-printer-state-reasons = none`).

### 1.2 Do Not Run `rastertozjs` Directly Outside `cupsd` (`SIGSEGV`)
- **Symptom:** Running `/Library/Printers/hp/laserjet/p1100_1560_1600series/hpRaster.bundle/Contents/MacOS/rastertozjs` directly in a terminal crashes immediately in `initReadThread` (`strncasecmp_l` dereferencing `0x0`, `EXC_BAD_ACCESS / SIGSEGV`) and triggers macOS **Problem Reporter**.
- **Rule:** Never invoke `rastertozjs` manually outside `cupsd`. Inspect CUPS raster headers with `cupsfilter` or IPP attributes with `ipptool` instead:
  ```bash
  # Inspect IPP printer state & active job attributes
  ipptool -tv ipp://localhost:631/printers/HP_LaserJet_Professional_P1606dn get-printer-attributes.test
  ipptool -tv ipp://localhost:631/jobs/<JOB_ID> get-job-attributes.test

  # Inspect CUPS raster flags without touching the USB device
  /usr/sbin/cupsfilter -P /etc/cups/ppd/HP_LaserJet_Professional_P1606dn.ppd \
    -m application/vnd.cups-raster \
    -o "AP_D_InputSlot= Duplex=DuplexNoTumble PageSize=A4" doc.pdf > /dev/null
  ```

---

## 2. Working Solution

Compare working GUI-printed IPP jobs vs failing CLI jobs via `ipptool`: GUI apps (Safari/Preview) submit through macOS **PrintCore** with:
- `AP_D_InputSlot = ""` (empty string -> Auto-Select cassette instead of PPD `Manual`)
- `media = A4` (`595 x 842` pt)
- `Duplex = DuplexNoTumble`, `sides = two-sided-long-edge`, `PMDuplexing = 2`, `DuplexBindingEdge = 2`

The helper script [`print-md-duplex.sh`](print-md-duplex.sh) implements both:
1. **Clean Markdown -> PDF (`pandoc` GFM + embedded CSS + headless `WKWebView` + `NSPrintOperation`):**
   Renders GitHub-flavored Markdown tables cleanly (repeating `<thead>`, `tr { break-inside: avoid; }`, compact table font sizing so wide numerical columns stay aligned) without requiring Chrome or WeasyPrint, and optionally exports 2x page PNG previews via `PDFKit` for visual inspection before printing.
2. **Duplex Auto-Select Printing via `PrintCore` (`PDFDocument.printOperation`):**
   Applies `PMSetDuplex(..., kPMDuplexNoTumble)`, `AP_D_InputSlot = ""`, and explicit paper size (`A4` by default) to avoid triggering the P1606dn Manual Feed latch.

---

## 3. Usage

```bash
# 1. Render Markdown -> PDF and export page PNGs to preview layout first (no paper used)
~/AI-management/fix/hp-laserjet-p1606dn-print/print-md-duplex.sh \
  --render-only notes.md --out /tmp/notes.pdf --preview-dir /tmp/notes_pages

# 2. Dry-run print configuration check (verifies printer, paper size, AP_D_InputSlot="", DuplexNoTumble)
~/AI-management/fix/hp-laserjet-p1606dn-print/print-md-duplex.sh \
  --dry-run --pdf /tmp/notes.pdf

# 3. Render Markdown and print two-sided on HP_LaserJet_Professional_P1606dn (A4, main tray)
~/AI-management/fix/hp-laserjet-p1606dn-print/print-md-duplex.sh notes.md
```

### Queue Recovery If Stalled on Manual Feed
```bash
# Inspect stuck jobs and state reasons
lpstat -t
ipptool -tv ipp://localhost:631/printers/HP_LaserJet_Professional_P1606dn get-printer-attributes.test | grep -iE 'printer-state|reason'

# Cancel only the stuck job that requested Manual Feed, press the printer's Go button if blinking,
# then re-submit via print-md-duplex.sh
cancel <JOB_ID>
```
