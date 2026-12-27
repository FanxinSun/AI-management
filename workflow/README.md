# `workflow/` — Proactive Engineering, Analytical, Visual & Multi-Agent Playbooks

Synthesized on **2026-12-15** from `51` closed multi-brand user–agent debate episodes across `177` audited conversations (`CS-001` `sPHENIX` `50` episodes across `D1`–`D7` & `G1`–`G7`; `CS-002` `odl` `ODL-DEB-001`; archived under `/mnt/d/workflow-case-studies/`). The separate `CS-003` Zindi Vessel Noise fleet audit covers 36 sessions and informs Playbook 06 and the pre-seal checklist. The CS-004 speed benchmark covers 1,106 transcripts and 173,403 valid timed steps across 4 brands and informs time-sensitive routing in Playbook 06 §7. The `CS-005` 36-session fleet efficiency & queueing fan-out audit (`54,931` steps across `30` active files, `1,491` inbound worker messages) and unanimous `3 / 3` Workflow MoC `Revision 2.1` vote inform Playbook 07, Playbook 06 §8, checklist `S7`, and Category I `A39`/`B44`/`E40`/`P37`. The `CS-006` three-reviewer vote-independence audit (`29` historical episodes, `251` reviewer-point rows, plus `2` live sealed `3 / 3` commit-reveal rounds) informs Playbook 06 §9, Playbook 07 §3.1, checklist `S8`, and Category I `A40`/`B45`/`E41`/`P38`.
The `CS-007` two-lead Medium-fleet audit informs wave handoffs, independent release checks and holdout reuse in Playbooks 03, 05, 06 and 07 and checklist `S9`.

While **Category I** (`general/regulations/`, `general/rules/`, `general/templates/`, `viz/`, and `E1`–`E41` / `P1`–`P38`) enforces **unconditional mandatory rules** (honesty, primary-source grounding, seat locks, user gates, append/retire-only ledgers, universal plot/table verification `E37`/`P34`, sentence-1 answers `E38`/`P35`, host control-plane exhaustion `E36`/`P33`, swift single-tab browser form execution `E39`/`P36`, mandatory project-start `small`/`medium`/`large` organizational chart selection with on-demand roster adjustment `E40`/`P37`, and independent review with sealed multi-reviewer commit-reveal votes & no bare review returns `E41`/`P38`), **`workflow/`** provides **task-phase playbooks and fast pre-delivery checklists** so AI agents (`agy`, `Claude Code`, `Codex`, `Gemini CLI`) apply strong scientific, architectural, visual, and communicative judgment **on their own without waiting for user pushes** — without imposing multi-stage scaffolding on simple one-file tasks.

Reading `workflow/` is **mandatory** for every session (listed in `general/rules/mandatory-repo-read/reading-list.txt` under `E17`; after any playbook update from ongoing case studies such as `Vessel Noise`, `e1`–`e11`, `odl`, or `sPHENIX`, `ack-rules.sh` and `rules-gate` ask only for the changed file(s)), while **whether and how strictly to apply individual `workflow/` tactics is the agent's judgment call by task fit** — unlike Category I regulations and rules (`E1`–`E41`, `P1`–`P38`), which bind unconditionally. The cross-brand `workflow-playbook` skill (`workflow/skills/workflow-playbook/install-workflow-skill.sh`) also routes agents directly to the matching task-phase playbook.

---

## 1. Phase Router: Which Playbook & Checklist to Read

| Task Phase / Shape | Read This Playbook First | Fast Pre-Delivery Gate |
|---|---|---|
| First contact with a dataset, codebase, bug report, or technical question | [`playbooks/01-data-and-code-grounding.md`](playbooks/01-data-and-code-grounding.md) | [`checklists/pre-briefing-and-reply.md`](checklists/pre-briefing-and-reply.md) |
| Designing, refactoring, upgrading, or versioning a multi-stage pipeline or toolchain | [`playbooks/02-pipeline-architecture-and-versioning.md`](playbooks/02-pipeline-architecture-and-versioning.md) | [`checklists/pre-seal-and-handoff.md`](checklists/pre-seal-and-handoff.md) |
| Evaluating model/simulation fidelity, fitting curves, tuning cuts, or benchmarking papers | [`playbooks/03-metrics-fitting-and-diagnostics.md`](playbooks/03-metrics-fitting-and-diagnostics.md) | [`checklists/pre-seal-and-handoff.md`](checklists/pre-seal-and-handoff.md) |
| Generating, restyling, comparing, or displaying plots, summary tables, or 3D/GUI views | [`playbooks/04-visual-qa-and-plot-integrity.md`](playbooks/04-visual-qa-and-plot-integrity.md) | [`checklists/pre-plot-delivery.md`](checklists/pre-plot-delivery.md) |
| Answering direct user questions or preparing status pages, slides, or external briefings | [`playbooks/05-communication-and-briefing-craft.md`](playbooks/05-communication-and-briefing-craft.md) | [`checklists/pre-briefing-and-reply.md`](checklists/pre-briefing-and-reply.md) |
| Running background jobs, sealing milestones, maintaining ledgers, or multi-agent/host ops | [`playbooks/06-multi-agent-and-session-hygiene.md`](playbooks/06-multi-agent-and-session-hygiene.md) | [`checklists/pre-seal-and-handoff.md`](checklists/pre-seal-and-handoff.md) |
| Complex agy browser tasks, deadlines or lost responses | [Playbook 06, §5](playbooks/06-multi-agent-and-session-hygiene.md#5-part-ii-for-agy-on-complex-browser-tasks) · Part II is selective | [Part I](../agy/rules/browser/AGY_BROWSER.md) applies on every page |
| Choosing brand, model, or effort for time-sensitive tasks, `<30s` forms, or fast dispatch/audit loops | [Playbook 06, §7](playbooks/06-multi-agent-and-session-hygiene.md#7-time-sensitive-brand-model--effort-speed-selection-cs-004-s6) | [checklists/pre-seal-and-handoff.md](checklists/pre-seal-and-handoff.md) |
| Starting a `small` / `medium` / `large` project team (`E40`/`P37`) or adjusting seat rosters on demand | [`playbooks/07-project-organizational-charts.md`](playbooks/07-project-organizational-charts.md) & [Playbook 06, §8](playbooks/06-multi-agent-and-session-hygiene.md#8-project-start-organizational-charts-dispatcher-capacity--on-demand-roster-adjustment-e40-p37-cs-005-s7) | [`checklists/pre-seal-and-handoff.md`](checklists/pre-seal-and-handoff.md) (`S7`) |
| Running a multi-reviewer independent vote (`E41`/`P38`), sealed `R0` commit-reveal, or constructive `audit` return | [Playbook 06, §9](playbooks/06-multi-agent-and-session-hygiene.md#9-multi-reviewer-vote-independence-sealed-commit-reveal--constructive-amendments-e41-p38-cs-006-s8), [Playbook 07, §3.1](playbooks/07-project-organizational-charts.md#31-where-to-type-a-sealed-vote-prompt-in-a-real-project-e41-p38-cs-006), & [`The_Reviewer_Vote_Independence_Rule.md`](../general/rules/reviewer-vote-independence/The_Reviewer_Vote_Independence_Rule.md) | [`checklists/pre-seal-and-handoff.md`](checklists/pre-seal-and-handoff.md) (`S8`) |
| Coordinating two leads, nominating a release or checking a reused holdout (`CS-007`) | [Playbook 07 §3.2](playbooks/07-project-organizational-charts.md#32-two-lead-phase-separated-collaboration-bounded-research-queues--zero-meta-council-cs-007-s9) and [Playbook 03 §5](playbooks/03-metrics-fitting-and-diagnostics.md#5-reused-holdout-decay-anti-shopping-single-shot-blind-holdouts--end-to-end-stack-pruning-cs-007-s9) | [S9](checklists/pre-seal-and-handoff.md) |

---

## 2. Quick Matrix: Dissatisfaction Classes Prevented (`¬D1`–`¬D7`) & User Insights Automated (`+G1`–`+G7`)

| Pattern Class | Never Do (`¬D` — Causes User Pushback) | Do Proactively Without Being Pushed (`+G`) | Where Covered |
|---|---|---|---|
| **Data & Code Grounding (`D1`, `G2`)** | Theorize before opening files; cite prior AI prose/comments as ground truth; miss single-record outliers or truncated records | Open raw headers/ranges on day 1; run `record_id × coverage` truncation & leave-one-out leverage census; trace every `file:line` hop | `E1`, `E19`, `P4`–`P5`, [`playbooks/01`](playbooks/01-data-and-code-grounding.md) |
| **Pipeline & Upgrades (`D5`–`D7`, `G1`, `G4`)** | Nudge downstream outputs ("Photoshop" fixes); overwrite working `env.sh`; ship `vN` while deferring `vN` plots; drop negative runs | Detach bottlenecks with cached upstream stages; inject effects upstream of quantization + off-path byte-identity test; side-by-side `env_new.sh`; seal negative runs | `E23`, `E29`, `P14`, [`playbooks/02`](playbooks/02-pipeline-architecture-and-versioning.md) |
| **Metrics & Calibration (`D1`, `D5`, `G3`–`G5`)** | Trust a single unsigned scalar (unpaired RMS); compute quantiles from histogram bins; fit scale-confounded observables; tune cuts to target ratios | Pair global + local + signed + held-out residual batteries with symmetric association roads; unbinned quantiles; factorized anti-laundering scans; arXiv `.tex` + vector-PDF extraction | [`playbooks/03`](playbooks/03-metrics-fitting-and-diagnostics.md) |
| **Visual QA & Tables (`D2`, `D7`, `G5`)** | Deliver plots blind on exit `0`; hardcode drifted cuts; silently clip tails; let background ramps outshine foreground curves; stage in `/tmp` | Visually open every `.png`/`.pdf`; import canonical shared cuts; report total `N` vs plotted `N`; demote stock baselines to thin gray dashed ghost curves; verify CSVs | `E29`, `E37`, `P34`, [`playbooks/04`](playbooks/04-visual-qa-and-plot-integrity.md), [`checklists/pre-plot-delivery.md`](checklists/pre-plot-delivery.md) |
| **Answers & Briefings (`D3`, `G7`)** | Bury a `yes/no` or count under paragraphs; dump internal version ladders/ledger IDs on external readers; silently swap earlier numbers | Answer in sentence 1; front-load actionable user decisions + single-canvas residual overview; state `Previously X -> Now Y (because Z)` | `E38`, `P35`, [`playbooks/05`](playbooks/05-communication-and-briefing-craft.md), [`checklists/pre-briefing-and-reply.md`](checklists/pre-briefing-and-reply.md) |
| **Multi-Agent & Host Ops (`D4`–`D6`, `G6`)** | Punt first-route friction (`sudo -n`, veto codes) to user; leave zombie child trees; erase ledger history; reply to `[NO-REPLY]` notices | Exhaust every non-interactive host plane (`E36`/`P33`); run `ok2seal` zero-zombie/`pipefail`/schema gate; keep ledgers append/retire-only; run approval-blind cross-brand peer audits | `E5`, `E7`, `E20`, `E36`, `P15`, `P33`, [`playbooks/06`](playbooks/06-multi-agent-and-session-hygiene.md), [`checklists/pre-seal-and-handoff.md`](checklists/pre-seal-and-handoff.md) |

---

## 3. Cross-Brand Installation

```bash
bash ~/AI-management/workflow/skills/workflow-playbook/install-workflow-skill.sh
```

Installs `workflow-playbook/SKILL.md` across **Antigravity (`agy`)** (`~/.gemini/config/skills/`), **Claude Code** (`~/.claude/skills/`), **Codex** (`~/.codex/skills/`), **Gemini CLI** (`~/.gemini/skills/`), and `~/.agents/skills/` (also wired into `./install-all.sh`).

---

## 4. Directory Layout

```text
workflow/
├── README.md
├── playbooks/
│   ├── 01-data-and-code-grounding.md
│   ├── 02-pipeline-architecture-and-versioning.md
│   ├── 03-metrics-fitting-and-diagnostics.md
│   ├── 04-visual-qa-and-plot-integrity.md
│   ├── 05-communication-and-briefing-craft.md
│   ├── 06-multi-agent-and-session-hygiene.md
│   └── 07-project-organizational-charts.md
├── checklists/
│   ├── pre-briefing-and-reply.md
│   ├── pre-plot-delivery.md
│   └── pre-seal-and-handoff.md
├── skills/
│   └── workflow-playbook/
│       ├── SKILL.md
│       └── install-workflow-skill.sh
└── case-studies/
    └── README.md
```
