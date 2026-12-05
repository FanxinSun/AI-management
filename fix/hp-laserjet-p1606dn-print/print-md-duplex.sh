#!/bin/bash
set -euo pipefail

# Render GitHub-Flavored Markdown to paginated A4/Letter PDF via pandoc + WKWebView
# and print two-sided on macOS via PrintCore (AP_D_InputSlot="" + DuplexNoTumble)
# so HP LaserJet P1606dn pulls from the main tray instead of latching Manual Feed.

PRINTER="${MD_PRINT_PRINTER:-HP_LaserJet_Professional_P1606dn}"
PAPER="A4"
SIDES="duplex"
RENDER_ONLY=0
DRY_RUN=0
PDF_INPUT=""
MD_INPUT=""
OUT_PDF=""
PREVIEW_DIR=""

usage() {
  cat <<'EOF'
Usage:
  print-md-duplex.sh [options] <input.md>
  print-md-duplex.sh [options] --pdf <input.pdf>

Options:
  --render-only         Generate PDF (and optional PNG previews) without printing
  --dry-run             Validate inputs and print resolved PrintCore job settings without submitting
  --pdf <file.pdf>      Print an existing PDF instead of rendering Markdown
  --out <file.pdf>      Output PDF path when rendering Markdown (default: /tmp/<stem>.pdf)
  --preview-dir <dir>   Export 2x page PNGs via PDFKit for visual inspection
  --printer <name>      CUPS printer name (default: HP_LaserJet_Professional_P1606dn)
  --paper <A4|Letter>   Paper size (default: A4)
  --sides <duplex|1>    duplex (two-sided long-edge, default) or 1 (simplex)
  -h, --help            Show this help
EOF
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --render-only) RENDER_ONLY=1; shift ;;
    --dry-run) DRY_RUN=1; shift ;;
    --pdf) PDF_INPUT="${2:?missing --pdf path}"; shift 2 ;;
    --out) OUT_PDF="${2:?missing --out path}"; shift 2 ;;
    --preview-dir) PREVIEW_DIR="${2:?missing --preview-dir path}"; shift 2 ;;
    --printer) PRINTER="${2:?missing --printer name}"; shift 2 ;;
    --paper) PAPER="${2:?missing --paper size}"; shift 2 ;;
    --sides) SIDES="${2:?missing --sides mode}"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    -*)
      echo "Unknown option: $1" >&2
      usage >&2
      exit 2
      ;;
    *)
      if [ -z "$MD_INPUT" ]; then
        MD_INPUT="$1"
      else
        echo "Unexpected extra argument: $1" >&2
        exit 2
      fi
      shift
      ;;
  esac
done

if [ -n "$PDF_INPUT" ] && [ -n "$MD_INPUT" ]; then
  echo "Pass either <input.md> or --pdf <input.pdf>, not both." >&2
  exit 2
fi
if [ -z "$PDF_INPUT" ] && [ -z "$MD_INPUT" ]; then
  usage >&2
  exit 2
fi

case "$PAPER" in
  A4|a4)
    PAPER="A4"
    PAPER_W="595.28"
    PAPER_H="841.89"
    PM_PAPER="iso-a4"
    ;;
  Letter|letter)
    PAPER="Letter"
    PAPER_W="612.0"
    PAPER_H="792.0"
    PM_PAPER="na-letter"
    ;;
  *)
    echo "Unsupported --paper '$PAPER' (expected A4 or Letter)" >&2
    exit 2
    ;;
esac

case "$SIDES" in
  duplex|two-sided|2) SIDES="duplex" ;;
  simplex|one-sided|1) SIDES="simplex" ;;
  *)
    echo "Unsupported --sides '$SIDES' (expected duplex or 1)" >&2
    exit 2
    ;;
esac

WORK_TMP="$(mktemp -d /tmp/md_duplex_print.XXXXXX)"
trap 'rm -rf "$WORK_TMP"' EXIT

if [ -n "$PREVIEW_DIR" ]; then
  mkdir -p "$PREVIEW_DIR"
fi

if [ -n "$MD_INPUT" ]; then
  if [ ! -f "$MD_INPUT" ]; then
    echo "Markdown file not found: $MD_INPUT" >&2
    exit 1
  fi
  PANDOC_BIN="$(command -v pandoc || true)"
  if [ -z "$PANDOC_BIN" ] && [ -x /usr/local/bin/pandoc ]; then
    PANDOC_BIN="/usr/local/bin/pandoc"
  fi
  if [ -z "$PANDOC_BIN" ]; then
    echo "pandoc is required to render Markdown -> HTML" >&2
    exit 1
  fi

  STEM="$(basename "$MD_INPUT" .md)"
  if [ -z "$OUT_PDF" ]; then
    OUT_PDF="/tmp/${STEM}.pdf"
  fi

  cat <<'CSS' > "$WORK_TMP/print.css"
@page { margin: 10mm 9mm 10mm 9mm; }
* { box-sizing: border-box; }
html, body {
  font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Helvetica Neue", Arial, "PingFang SC", sans-serif;
  font-size: 9.3pt;
  line-height: 1.40;
  color: #111111;
  background: #ffffff;
  margin: 0;
  padding: 0;
  max-width: 100%;
}
h1 { font-size: 14.5pt; font-weight: 700; border-bottom: 1.5px solid #222; padding-bottom: 4pt; margin: 0 0 8pt 0; break-after: avoid; }
h2 { font-size: 11.8pt; font-weight: 700; border-bottom: 1px solid #bbb; padding-bottom: 3pt; margin: 11pt 0 6pt 0; break-after: avoid; }
h3 { font-size: 10.2pt; font-weight: 700; margin: 8pt 0 4pt 0; break-after: avoid; }
h4 { font-size: 9.2pt; font-weight: 600; color: #333; margin: 6pt 0 3pt 0; break-after: avoid; }
p, ul, ol { margin: 3.5pt 0; }
li { margin: 2pt 0; }
blockquote { margin: 5pt 0 6pt 0; padding: 4pt 8pt; border-left: 3px solid #555; background: #f5f5f5; color: #222; font-size: 8.8pt; }
code { font-family: "SF Mono", Menlo, Monaco, Consolas, monospace; font-size: 8pt; background: #f0f0f0; border: 0.5px solid #ddd; border-radius: 2px; padding: 0.5pt 2pt; overflow-wrap: break-word; }
a { color: #111; text-decoration: underline; overflow-wrap: break-word; }
hr { border: none; border-top: 1px solid #ccc; margin: 9pt 0; }
table { width: 100%; border-collapse: collapse; margin: 6pt 0 8pt 0; font-size: 6.8pt; line-height: 1.25; }
thead { display: table-header-group; }
th, td { border: 0.6px solid #666; padding: 2.2pt 2.8pt; text-align: left; vertical-align: top; overflow-wrap: break-word; }
th { background: #eaeaea; font-weight: 700; }
tr:nth-child(even) td { background: #fafafa; }
tr { break-inside: avoid; }
table code { font-size: inherit; padding: 0 1pt; background: transparent; border: none; }
CSS

  "$PANDOC_BIN" -f gfm -t html5 --standalone \
    --metadata "pagetitle=${STEM}" \
    --css="$WORK_TMP/print.css" \
    --embed-resources \
    "$MD_INPUT" \
    -o "$WORK_TMP/doc.html"

  cat <<'SWIFT' > "$WORK_TMP/html2pdf.swift"
import AppKit
import WebKit
import PDFKit

let args = CommandLine.arguments
let htmlURL = URL(fileURLWithPath: args[1])
let pdfURL = URL(fileURLWithPath: args[2])
let wPt = Double(args[3])!
let hPt = Double(args[4])!
let previewDir = args.count > 5 ? args[5] : ""

let app = NSApplication.shared
app.setActivationPolicy(.prohibited)

class RenderDelegate: NSObject, WKNavigationDelegate {
    var webView: WKWebView!
    func start() {
        webView = WKWebView(frame: NSRect(x: 0, y: 0, width: wPt, height: hPt))
        webView.navigationDelegate = self
        webView.loadFileURL(htmlURL, allowingReadAccessTo: htmlURL.deletingLastPathComponent())
    }
    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.35) {
            let pInfo = NSPrintInfo(dictionary: [
                .jobDisposition: NSPrintInfo.JobDisposition.save,
                .jobSavingURL: pdfURL
            ])
            pInfo.paperSize = NSSize(width: wPt, height: hPt)
            pInfo.topMargin = 28.0
            pInfo.bottomMargin = 28.0
            pInfo.leftMargin = 26.0
            pInfo.rightMargin = 26.0
            pInfo.isHorizontallyCentered = false
            pInfo.isVerticallyCentered = false
            pInfo.scalingFactor = 1.0

            let op = webView.printOperation(with: pInfo)
            op.showsPrintPanel = false
            op.showsProgressPanel = false
            op.runModal(for: NSWindow(), delegate: self, didRun: #selector(self.done(_:success:ctx:)), contextInfo: nil)
        }
    }
    @objc func done(_ op: NSPrintOperation, success: Bool, ctx: UnsafeMutableRawPointer?) {
        var pages = 0
        if let doc = PDFDocument(url: pdfURL) {
            pages = doc.pageCount
            if !previewDir.isEmpty {
                let pdirURL = URL(fileURLWithPath: previewDir)
                for i in 0..<pages {
                    if let page = doc.page(at: i) {
                        let b = page.bounds(for: .mediaBox)
                        let img = page.thumbnail(of: NSSize(width: b.width * 2.0, height: b.height * 2.0), for: .mediaBox)
                        if let tiff = img.tiffRepresentation,
                           let rep = NSBitmapImageRep(data: tiff),
                           let png = rep.representation(using: .png, properties: [:]) {
                            try? png.write(to: pdirURL.appendingPathComponent(String(format: "page_%02d.png", i + 1)))
                        }
                    }
                }
            }
        }
        print("RENDER_OK=\(success) PAGES=\(pages) PDF=\(pdfURL.path)")
        exit(success ? 0 : 1)
    }
}

let d = RenderDelegate()
d.start()
app.run()
SWIFT

  /usr/bin/swift "$WORK_TMP/html2pdf.swift" "$WORK_TMP/doc.html" "$OUT_PDF" "$PAPER_W" "$PAPER_H" "$PREVIEW_DIR"
  TARGET_PDF="$OUT_PDF"
else
  if [ ! -f "$PDF_INPUT" ]; then
    echo "PDF file not found: $PDF_INPUT" >&2
    exit 1
  fi
  TARGET_PDF="$PDF_INPUT"
fi

if [ "$RENDER_ONLY" -eq 1 ]; then
  exit 0
fi

cat <<'SWIFT' > "$WORK_TMP/print_native.swift"
import AppKit
import PDFKit
import ApplicationServices

let pdfURL = URL(fileURLWithPath: CommandLine.arguments[1])
let printerId = CommandLine.arguments[2]
let pmPaperName = CommandLine.arguments[3]
let sides = CommandLine.arguments[4]
let dryRun = CommandLine.arguments[5] == "1"

guard let doc = PDFDocument(url: pdfURL) else {
    fputs("ERR: cannot open PDF: \(pdfURL.path)\n", stderr)
    exit(1)
}

let app = NSApplication.shared
app.setActivationPolicy(.prohibited)

let printerSpace = printerId.replacingOccurrences(of: "_", with: " ")
let pInfo = NSPrintInfo.shared.copy() as! NSPrintInfo
guard let targetPrinter = NSPrinter(name: printerId) ?? NSPrinter(name: printerSpace) else {
    fputs("ERR: printer not found: \(printerId)\n", stderr)
    exit(1)
}
pInfo.printer = targetPrinter
pInfo.paperName = NSPrinter.PaperName(pmPaperName)

let pmSettings = OpaquePointer(pInfo.pmPrintSettings())
let duplexMode = (sides == "duplex") ? PMDuplexMode(kPMDuplexNoTumble) : PMDuplexMode(kPMDuplexNone)
PMSetDuplex(pmSettings, duplexMode)
pInfo.updateFromPMPrintSettings()

// Override PPD *DefaultInputSlot: Manual so printer pulls from Auto-Select / Main Tray
pInfo.printSettings["AP_D_InputSlot"] = ""
if sides == "duplex" {
    pInfo.printSettings["Duplex"] = "DuplexNoTumble"
    pInfo.printSettings["DuplexBindingEdge"] = 2
    pInfo.printSettings["com.apple.print.PrintSettings.PMDuplexing"] = 2
} else {
    pInfo.printSettings["Duplex"] = "None"
    pInfo.printSettings["com.apple.print.PrintSettings.PMDuplexing"] = 1
}

let summary = "PRINTER=\(pInfo.printer.name) PAGES=\(doc.pageCount) PAPER=\(pInfo.paperName?.rawValue ?? "nil") SIDES=\(sides) AP_D_InputSlot=\"\" DUPLEX=\(pInfo.printSettings["Duplex"] ?? "nil")"
if dryRun {
    print("DRY_RUN \(summary)")
    exit(0)
}

guard let op = doc.printOperation(for: pInfo, scalingMode: .pageScaleToFit, autoRotate: false) else {
    fputs("ERR: cannot create PDFDocument printOperation\n", stderr)
    exit(2)
}
op.jobTitle = pdfURL.deletingPathExtension().lastPathComponent
op.showsPrintPanel = false
op.showsProgressPanel = false
let ok = op.run()
print("PRINT_OK=\(ok) \(summary)")
exit(ok ? 0 : 1)
SWIFT

/usr/bin/swift "$WORK_TMP/print_native.swift" "$TARGET_PDF" "$PRINTER" "$PM_PAPER" "$SIDES" "$DRY_RUN"
