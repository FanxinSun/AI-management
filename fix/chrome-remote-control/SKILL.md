---
name: chrome-ai
description: Operate dedicated Windows "Chrome (AI Control)" browser tabs and web forms from WSL2 via `~/.local/bin/chrome-ai`, `~/.local/bin/chrome-ai-form`, and `~/.local/bin/chrome-ai-watch` (`--slot 1` port 9223 and `--slot 2` port 9224). Use whenever opening, inspecting, or filling pages/portals/forms in Chrome AI without touching the user's personal Chrome or active Colab GPU tabs.
---

# Chrome AI Browser & Web-Form Control (`chrome-ai` / `chrome-ai-form`)

On WSL2, `Chrome (AI Control)` runs on the Windows host (`--slot 1` port `9223`, `--slot 2` port `9224`).

- **NEVER** query `http://127.0.0.1:9223` or `9224` from Linux `python3` (`urllib`), `curl`, or Linux `node` — WSL2 NAT separates Linux `127.0.0.1` from Windows `127.0.0.1` (`URLError` / connection refused).
- **ALWAYS** invoke `~/.local/bin/chrome-ai` and `~/.local/bin/chrome-ai-form` directly (they bridge through Windows `node.exe` / `powershell.exe` with `</dev/null` automatically).

## Commands

- **Check running Chrome AI slots (read-only):**
  ```bash
  ~/.local/bin/chrome-ai --status --all
  ```
- **Inspect an already-open tab without stealing focus:**
  ```bash
  ~/.local/bin/chrome-ai-form inspect --slot 1 --no-focus --url-match "<substr>" --out snap.json
  ```
- **Open a target page/form once on a persistent tab (`<30s` per E39/P36):**
  ```bash
  ~/.local/bin/chrome-ai-form open "https://example.com/form" --slot 1 --no-focus --timeout-ms 15000 --out schema.json
  ```
- **Batch-fill known safe fields using the returned `--target-id` and `--page-key` (preserves user edits and untouched Colab tabs):**
  ```bash
  ~/.local/bin/chrome-ai-form fill --slot 1 --target-id <ID> --page-key <KEY> \
    --set 'Field Label=Value' --select 'Dropdown=Option' --check 'Checkbox Label' --out receipt.json
  ```
- **Clean up accidental `about:blank` tabs:**
  ```bash
  ~/.local/bin/chrome-ai-form cleanup-blanks --slot 1
  ```

## Operating Rules (`E39` / `P36` / `E28` / `P23`)

1. **Direct user orders execute immediately (`<30s`):** When the user types a browser request directly into your tab (including a Manager / MoC tab under `E24` and `P18`), run `chrome-ai-form open` / `inspect` / `fill` right away (`seat_lock.py` allows `chrome-ai*` on manager seats). Do not stall reading `planner-rules` or probing Linux `127.0.0.1`, and never close or reload active Colab GPU tabs.
2. **Preserve upload & outbound-text user gates (`E28` / `P23`):** Never attach/upload files, send outbound text under the user's name, or pass `--submit` without explicit user approval (`Phase A` -> approval -> `Phase B` inspect).
3. **Mixed requests with restricted third-party exams:** If a multi-part request combines permitted steps (account registration, program enrollment, opening course modules, study preparation, or opening badge verification pages) with a scored certification exam whose binding program agreement prohibits AI or impersonation during evaluations, immediately complete every permitted browser setup/navigation step and state the exam boundary in one plain, humble line instead of stalling the whole turn.
