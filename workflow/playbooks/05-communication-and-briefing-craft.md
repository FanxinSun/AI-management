# Playbook 05 · Communication & Cold-Reader Briefing Craft

**When to read:** Answering direct technical questions from the user, reporting revised numbers, or authoring status pages, slide decks, and external supervisor/client/stakeholder briefings (complements mandatory rule `E38`/`P35`).  
**Fast gate:** Run [`checklists/pre-briefing-and-reply.md`](../checklists/pre-briefing-and-reply.md) before sending replies or briefings.  
**Prevents:** `D3` (buried answers, self-justifying bug diaries, silent number swaps, internal agent jargon in external decks).  
**Automates:** `G7` (sentence-1 answers, decision-first cold-reader architecture).

---

## 1. Sentence-1 Direct Answer Rule (`E38`, `P35`, `¬D3`, `+G7`)

- When the user asks a direct question (`yes/no`, `how many`, `which file:line`, `is A larger than B`, `what formula is used`, `what does acronym X stand for`), **sentence 1 states the literal answer/verdict and key number** in the user's own terms.
- Supporting `file:line` links, command receipts, and concise derivation follow in sentence 2+.
- Never make the user read three paragraphs of methodology to excavate a single number, and never pad an answer with defensive narratives about earlier agent-caused bugs — state the root cause in one plain sentence and show the verified fix.
- **Dedicated direct-answer turns in multi-agent supervisors (CS-007).** Answer the user first in a separate visible turn. Never fold a delayed answer into a reply processing multiple `[from ...]` worker reports. Sidebar extractors can keep a mixed message together or suppress the entire routine bridge turn.
- **Lead with the verdict before tables, and attribute blocked vs valid sources side-by-side (`E1`, `E38`, `P35`, `CS-008`):** Never bury a `1`-line negative access finding (`HTTP 401/403/404`, `0` accessible files) inside a `100+`-line table dump. Whenever one endpoint or artifact class is blocked (`HTTP 401/403/404`) while quantitative metrics in the same reply come from a distinct `HTTP 200` summary endpoint or local file, name both sources side-by-side (`"/files/<id> returned HTTP 401 (0 files accessible); the 35.6% 1s gap comes from per-column fields on HTTP 200 /summary"`) and state unreduced `k / N` counts alongside percentages.

## 2. Explicit Self-Correction Diffs (`E38`, `P35`, `¬D3`)

- Before stating any metric, count, threshold, or verdict, check whether an earlier turn, briefing, or slide in the project quoted a different value for the same quantity.
- Whenever a value or conclusion changes, write an explicit one-line diff up front:
  `Previously X -> Now Y (because Z: e.g., bug fix in file.py:L42 / updated cohort filter)`.
- Never silently replace a previously stated number and leave the reader wondering which version is right.

## 3. Cold-Reader Briefing & External Deck Architecture (`E38`, `P35`, `¬D3`, `+G7`)

A status briefing, PDF brief, or slide deck for the user, a PI/supervisor, or an external reviewer is written for a **cold domain reader**, never as an internal AI execution diary:

1. **Front-load actionable decisions and blockers:**
   - Section 1 lists **only** decisions and blockers that genuinely require the target reader's judgment or authorization (scoped to that reader's role — never ask an external scientific reviewer about internal script plumbing, and never ask the user what the code/plan already answers per `E25`/`P19`), paired immediately with the **Single-Canvas Residual / Status Overview Figure**.
2. **Present current verified reality, not internal version drama:**
   - Lead with the current verified baseline, its physical/algorithmic meaning, and quantitative distance to target.
   - Strip internal AI session names, handover numbers, private ledger codes (`TREE-35E`, `R280E`, `v14b_fix2`), and intermediate failed trial narratives from external-facing slides/briefs (keep full history in the append-only project ledger per `E5`/`E20`). Where an internal term must appear, define it in plain domain words on first mention (`E38`).
3. **Self-contained figure annotations:**
   - Label published world/literature benchmarks, real measured states, and hypothetical sensitivity-scan points directly on the figure canvas so a cold reader cannot confuse a hypothetical scan point with measured data.
