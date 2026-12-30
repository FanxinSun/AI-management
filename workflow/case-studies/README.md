# Workflow Empirical Case-Study Provenance Index

In accordance with `E11` (no bulk data in git) and `E29` / `P24` (WSL bulk datasets and sweep catalogs live on Windows drives), all raw conversation sweep windows, machine-readable episode catalogs (`.jsonl` / `.tsv`), byte-offset transcript verifiers, and `SHA256SUMS` manifests behind `~/AI-management/workflow/` are stored outside git under:

- **Master Archive Root (WSL2):** `/mnt/d/workflow-case-studies/`
- **Cross-Project Registry & Index:** `/mnt/d/workflow-case-studies/INDEX.md` and `/mnt/d/workflow-case-studies/case_studies_registry.tsv` (`SHA256SUMS` verified)

---

## Indexed Case Studies Feeding `workflow/` & Category I Promotions

| Case ID | Project / Domain | Scope Audited | Episodes & Taxonomy | Primary Archive Dossier (Outside Git) | Resulting `AI-management` Additions |
|---|---|---|---|---|---|
| `CS-001` | `sPHENIX` Simulation & Reconstruction Pipelines (`TPC_Sim_Pipeline`, `sim_validation`, `3D_ClusterFindingML`) | `176` multi-brand conversations, `11,793` turns, `941` debate windows, `28` bridge relays | `50` closed episodes (`DEB-001`..`DEB-050`): `44` user-dissatisfaction episodes (`D1`–`D7`) + `43` accepted user insights (`G1`–`G7`) | `/mnt/d/workflow-case-studies/sphenix-conversation-sweep/` (`data/debates/SHA256SUMS` `54/54` `OK`) | 6 Category I mandatory updates (`A1`/`A13`/`A16`/`A28`/`A33`/`A36`/`A37`, `E1`/`E5`/`E7`/`E19`/`E20`/`E23`/`E29`/`E37`/`E38`, `P4`/`P5`/`P14`/`P15`/`P24`/`P34`/`P35`) + `workflow/playbooks/01..06-*.md` + `workflow/checklists/*.md` |
| `CS-002` | `odl20Lite` WSL2-to-M1-Mac Migration & External USB SSD Safe Eject (`agy "odl Committee"` `c841a6cd`) | 4-brand `/home/rog/odl20Lite` inventory (`Claude Code` `6` transcripts, `agy` `c841a6cd` + `07ef0e80`, `Codex` `0`, `Gemini CLI` `0`), lines `3023`–`3216` | `1` multi-push episode (`ODL-DEB-001`): `4` premature hand-back stops (`01:48:33`–`02:01:24`) despite `Windows Admin: True`, resolved autonomously in `47s` after `5` user pushes | `/mnt/d/workflow-case-studies/odl-committee-unmount-20261215/` (`data/SHA256SUMS` `8/8` `OK`, `25/25` raw turn byte-matches) | Category I `A35`/`B40`/`E36`/`P33` (non-interactive host control-plane exhaustion) + WSL2 zero-`sudo` USB safe-eject section in `How_to_Control_Agent_Sessions_WSL.md` + `Playbook 06` §3 |
| `CS-003` | Zindi Vessel Noise | 36 sessions | Fleet audit | `/mnt/d/workflow-case-studies/zindi-vessel-noise-conversation-sweep/report-2026-12-15-vessel-executor-model-and-care-audit.md` | M1–M5 and Playbook 06 S1–S5 |
| `CS-004` | Cross-brand response and process speed | 1,106 transcripts and 173,403 valid timed steps across 4 brands | Speed benchmark | `/mnt/d/workflow-case-studies/cross-brand-speed-benchmark/report-2026-12-15-cross-brand-model-effort-speed-benchmark.md` | Playbook 06 §7 and S6 |
| `CS-005` | Zindi Vessel Noise fleet efficiency, queueing fan-out & organizational topologies | 36 sessions (`54,931` steps across `30` active files), `1,491` inbound worker messages, `154` Committee sends (`92` planner relays), `23` pivots (`CS-005 pivot 1..23`) | Fleet efficiency audit & `3/3` Workflow MoC `Revision 2.1` org-chart vote | `/mnt/d/workflow-case-studies/vessel-fleet-efficiency-audit/report-2026-12-15-vessel-fleet-efficiency-and-team-composition.md` | Category I `A39`/`B44`/`E40`/`P37` (mandatory project-start org-chart gate + on-demand roster adjustment) + Playbook 07 + Playbook 06 §8 + S7 |
| `CS-006` | Three-Reviewer Vote Independence, Sealed Commit-Reveal & No-Bare-Vote Protocol | `29` historical multi-reviewer episodes (`251` reviewer-point rows: `191` Corpus A + `60` Corpus B) + `2` live sealed `CS-006` commit-reveal rounds (`v1-R0/R1` `48` cells, `v2-R0/R1` `12` cells) | Vote-independence audit & `2` live sealed `3/3` Workflow MoC commit-reveal rounds | `/mnt/d/workflow-case-studies/three-reviewer-vote-independence-audit/report-2026-12-16-three-reviewer-vote-independence-audit.md` | Category I `A40`/`B45`/`E41`/`P38` (`The_Reviewer_Vote_Independence_Rule.md`) + Playbook 06 §9 + Playbook 07 §3.1 + S8 (plus separate `E28`/`P23`/`E39`/`P36`/`AGY_BROWSER.md` explicit automatic-upload clause) |
| `CS-007` | Two-lead Medium-fleet governance, wave handoffs & sealed blind verdict review | 9 agy conversations and 8 Codex threads across a four-brand inventory | One sealed `2/2` review with 8 blind item cards | `/mnt/d/workflow-case-studies/ai-safety-medium-fleet-verdict-review-20261226/2026-12-26-collected-r0-r1-tally.md` | Category II playbooks 03, 05, 06, 07 and S9 |
| `CS-008` | Cross-brand investigative, causal-provenance & primary-code hallucination audit | 4-brand inventory + 2 active MoCs (`Codex` major `C1–C4`, `agy` minor `A1–A3` + inherited ballot citation) | 7 verified primary defects (`H1–H4`) | `/mnt/d/workflow-case-studies/ai-safety-external-routes-review-20261230/report-2026-12-30-repair-codex-and-agy-moc-hallucinations.md` | Category I `A1`/`A19`/`A31`/`A37`/`B8`/`B42`, `E1`/`E9`/`E25`/`E38`, `P5`/`P35` + multi-brand `general/tools/_claim_provenance.py` (`Codex`/`Claude Code`/`agy` Stop parity) + Playbooks 01, 05, 06 |

## CS-003 · Zindi Vessel Noise fleet audit

The index has 55 rows across four brands. The 36 extracted sessions comprise 17 agy, 13 Codex, 6 Claude Code and 0 Gemini CLI sessions. They contain 21,212 turns, 154,143 process events, 32,308 model/effort/mode records and 3,600 care events. The audit adds no closed debate episodes.

- Eight Codex sessions received 1,099 `codex_agent_ipc` turns, including 523 at Planner `01a25444`. In the other direction that planner received 555 distinct outgoing `codex-session-send` queue acknowledgments (556 queued `event_msg/item_completed` records, 478 visible in truncated `custom_tool_call_output`).
- Of 220 planner anti-idling reminders (125 agy, 95 Codex), 14 had a bridge follow-up within five minutes. This excludes 15 executor unanswered-order reminders and one phantom timer. Among Codex reminders, 89/95 named `vessel-committee`. The name alone cannot establish a false positive. Within five minutes 31/95 had a native queue send, 30 without a bridge send. Bridge-only accounting missed activity. Same-worker resolution remains unproven.
- `MC-01419`, `MC-01455` and `MC-01480` document launch-mode correction. `MC-01561` records a 2.4% quota warning. Session `71a136b3` had one step in a `/model` race. Replacement `631848dd` had 1,283 `gemini-4-neon-high` steps.
- R15’s field read `Comment (optional)` (`R15_AGY_REPORT.md:45`). `MC-01717` and `MC-01718` concern confusing communication about an empty comment while the upload remained on hold. `MC-00098` records the separate earlier unauthorized comment complaint.

---

## CS-004 · Cross-brand model, effort & seat response/process speed benchmark

CS-004 covers 1,106 transcripts and 173,403 valid timed steps across 4 brands. It contributes speed guidance to Playbook 06 §7 and checklist S6. It adds no closed debate episodes or mandatory tier changes.

- **Claude Code** · 61,770 identified steps out of 61,770 valid. Median 9.889 s, p90 45.094 s, 82.90% within 30 s. 1 ms resolution.
- **Codex** · 70,329 identified steps out of 70,330 valid. Median 8.263 s, p90 35.580 s, 87.65% within 30 s. 1 ms resolution.
- **Gemini CLI** · 557 identified steps out of 4,015 valid. Median 11.185 s, p90 22.936 s, 94.43% within 30 s. 1 ms resolution. No live seat-lock discovery.
- **agy** · 34,549 identified steps out of 37,288 valid. Median 12.0 s, p90 37.0 s, 85.84% within 30 s. 1 s dispatch. Turns are lower bounds. 9,837 unbounded responses.

For urgent interaction, executor loops, manager dispatch and long synthesis respectively, the leading observed medians were R1 claude-opus-5-5 medium (2.987 s), R2 claude-sonnet-5-5 high (4.814 s), R3 claude-opus-5-5 max (3.221 s), R4 gemini-4-hydrogen medium (12.0 s). R4 Hydrogen medium is a manager example only. Apply seat locks before using historical results. Gemini CLI turn clocks include replay artifacts.

Benchmark report `/mnt/d/workflow-case-studies/cross-brand-speed-benchmark/report-2026-12-15-cross-brand-model-effort-speed-benchmark.md`. Tables and checksums `/mnt/d/workflow-case-studies/cross-brand-speed-benchmark/data/SHA256SUMS`.

---

## CS-005 · Zindi Vessel Noise fleet efficiency, queueing fan-out & organizational topologies

CS-005 analyzes dispatcher queueing capacity, audit separation, and multi-brand governance across the 36-session Vessel fleet (`54,931` steps across `30` active files, `1,491` inbound worker messages, and `154` inbound Committee sends, of which `92` were planner relays) and `23` cataloged pivots (`CS-005 pivot 1`..`CS-005 pivot 23`, with `CS-005 pivot 14` a gap). It adds no closed debate episodes; public material in `~/AI-management` records sanitized aggregate counts and organizational guidance only (`Revision 2.1`, ratified `3 / 3` across Codex, `agy`, and Claude Workflow MoCs at `/mnt/d/workflow-case-studies/vessel-fleet-efficiency-audit/votes/2026-12-16-moc-amendments-r2.1.md`), paired with the user's `2026-12-16` mandatory project-start org-chart and on-demand roster-adjustment ruling (`A39`, `B44`, `E40`, `P37`, `Playbook 07`, `Playbook 06` §8, and `S7`).

- **Audit separation & safety catches:** Single-planner endogenous review recorded `0` safety catches on its own worker stream, whereas `5` safety rows (`CS-005` rows `13`, `15`, `18`, `19`, and `22`) came from external, auditor, or council checks. Dedicated cold audit seats sustained `82.9%–84.4%` audit purity versus `0.0%` on mixed production-plus-audit seats.
- **Regime caveats & observed `E2b -> E3` trade-off:** Phase `E1` mixed `agy` `Carbon` and `Neon`, while Phase `E2a` ran on `Codex GPT-6.2 Astra` (`CS-004` short-step `R3` medians do not measure dispatcher queue capacity). Across half-hour fleet windows and direct-return distinct-sender half-hour recounts (`2` and `4` active reporters as historical examples; unmeasured setups start at `2`), moving from `E2b` to `E3` reduced planner batching from `40.7%` to `30.1%`, while median redispatch latency increased from `9.24 min` to `25.44 min` and worker utilization fell from `33.3%` to `7.6%` (the phases differed, so this comparison does not establish causation).

Efficiency report `/mnt/d/workflow-case-studies/vessel-fleet-efficiency-audit/report-2026-12-15-vessel-fleet-efficiency-and-team-composition.md`. Votes `/mnt/d/workflow-case-studies/vessel-fleet-efficiency-audit/votes/2026-12-16-collected-votes-and-amendments.md`. Tables and checksums `/mnt/d/workflow-case-studies/vessel-fleet-efficiency-audit/data/SHA256SUMS`.

---

## CS-006 · Three-reviewer vote independence, sealed commit-reveal & no-bare-vote protocol

CS-006 audits pre-stance peer exposure, primary-check rates, and convergence mechanisms across `29` historical multi-reviewer episodes (`251` reviewer-point rows across `4` brands: `191` Corpus A + `60` Corpus B) plus `2` live sealed `3/3` Workflow MoC commit-reveal rounds (`v1-R0/R1` `48` voter-item rows and `v2-R0/R1` `12` voter-item rows). It adds no closed debate episodes; public material in `~/AI-management` records sanitized aggregate counts and protocol rules only (`A40`, `B45`, `E41`, `P38`, `The_Reviewer_Vote_Independence_Rule.md`, `Playbook 06` §9, `Playbook 07` §3.1, and `S8`).

- **Historical exposure vs sealed commit-reveal:** Reviewers often ran primary evidence checks, and historical transcripts cannot establish subjective peer pressure; however, unsealed Corpus A had only `11.5%` (`22/191`) blind stances and `0/47` all-blind three-reviewer points (`BR2`/`BR2.1` text ratifications had `0/15` fresh primary checks and `9/15` [`60.0%`] / `10/15` [`66.7%`] zero-check endorsements over `2.8` and `2.3 min`). Under sealed commit-reveal (`[NOTICE] [R0 SEALED ...]` receipts, voter + clerk pre-reveal isolation, simultaneous `[R0 REVEAL]`), pre-reveal blind stances rose to **`100%` (`48/48` in `v1-R0`, `45.5 min` dispatch-to-reveal; `12/12` in `v2-R0`, `28.0 min` dispatch-to-reveal)** with `0` pre-reveal peer-file, voter/clerk screen, or bridge-log reads.
- **Constructive no-bare-vote convergence & timing distributions:** Requiring `(a)` exact drop-in replacement wording/repair or `(b)` primary blocker + falsifiable reopening test on every rejected option or `NO`/`AMEND`/`HOLD` enabled `3/3` blind convergence in `1` diff-only `R1` round while preserving `2–1` policy trade-offs as explicit user forks. Single-voter Corpus A stance records `< 1,500 B` (`N = 24`) had `p50 = 47.6 s`, Type-7 `p90 = 167.8 s` vs `208.3 s` / `550.9 s` at `>= 1,500 B` (`N = 51`); across both corpora, the `16` primary-checked records `< 1,536 B` had `p50 = 64.7 s`, Type-7 `p90 = 424.9 s` (observational, non-causal).

Audit report `/mnt/d/workflow-case-studies/three-reviewer-vote-independence-audit/report-2026-12-16-three-reviewer-vote-independence-audit.md`. Sealed tallies `/mnt/d/workflow-case-studies/three-reviewer-vote-independence-audit/votes-cs006/2026-12-16-collected-r0-r1-tally-and-final-proposal.md` (`R1_SHA256SUMS` `9/9 OK`) and `/mnt/d/workflow-case-studies/three-reviewer-vote-independence-audit/votes-cs006-v2/2026-12-16-v2-collected-tally-and-final-reconciled-package.md` (`V2_R1_SHA256SUMS` `9/9 OK`). Tables and checksums `/mnt/d/workflow-case-studies/three-reviewer-vote-independence-audit/data/SHA256SUMS` (`4/4 OK`).

---

## CS-007 · Two-lead Medium-fleet governance, wave handoffs & sealed blind verdict review

The four-brand inventory recorded 9 agy conversations and 8 Codex threads. The Codex inventory included one visible lead tab and four `app-server` research threads. The inventory does not measure concurrent jobs. Claude Code had 0 project transcripts. A separate Gemini CLI workspace check found 0 matching histories.

- **Traffic and attribution.** One lead received 28 `[NO-REPLY]` updates and 5 `[COLLABORATIVE]` notices in one afternoon. Separately, 28 advisory `codex_queue` warnings covered 18 orders without a defined Codex tier ceiling and 10 notices with an unverified `:0` sender.
- **Automation and records.** Of 1,853 non-terminal reads targeting the exact process ID, 1,852 matched service starts for the 30-second `codex-auto-resume.timer` within five seconds. The remaining read was unmatched. The role ledgers had stopped updating while 138 external audit files remained unindexed.
- **Blind review.** One live sealed `2/2` Workflow MoC review covered four items per voter and one diff-only `R1`. All 8/8 `R0` item cards were blind with 0 reported pre-reveal exposures. Reviewers falsified three initial claims and caught three omissions. Two concerned live defects (unrecognized manager role and potential auditor self-review). The third corrected the timing of a replay completed after upload.

Local evidence outside Git includes the [sealed tally](/mnt/d/workflow-case-studies/ai-safety-medium-fleet-verdict-review-20261226/2026-12-26-collected-r0-r1-tally.md) and [checksum manifest](/mnt/d/workflow-case-studies/ai-safety-medium-fleet-verdict-review-20261226/SHA256SUMS).

---

## CS-008 · Cross-brand investigative, causal-provenance & primary-code hallucination audit

CS-008 audits two concurrent manager-level (`MoC`) sessions across `Codex` and `agy` during an external-evidence and codebase-architecture review (`4`-brand inventory checked under `E21`), pairing Category I/II provenance guardrails with a shared multi-brand Stop-time claim checker (`general/tools/_claim_provenance.py` wired across `Codex`, `Claude Code`, and `agy`).

- **Major `Codex` investigative & endpoint-provenance failures (`C1–C4`):** (1) Inferred an unobserved offline causal law from censored public upload counts (claiming `2`-upload score jumps proved stepwise progression was unnecessary, ignoring private local iteration); (2) skipped testing the literal requested file endpoint on Turn 1, rationalized that file contents were unneeded, and prematurely declared external evidence exhausted before decomposing `3,924` per-column error values already present on the public summary endpoint; (3) opened a corrected reply with `HTTP 401` (`0` peer files accessible) followed immediately by positive percentage gap decompositions without naming the `HTTP 200` summary endpoint that supplied them; and (4) exposed a multi-brand hook gap where post-turn claim checking ran only in `agy`'s Stop path and not in `Codex` or `Claude Code`.
- **Minor `agy` code-grounding, proxy-labeling & citation failures (`A1–A3`):** (1) Cited a non-existent snake_case behavioral identifier three times (`0` matches in the local engine tree, whose labeler proved `100%` non-reactive actors); (2) timed generic synthetic backbones (`0.99M` and `11.23M` params) while labeling the latency rows with an unmeasured `3.34M`-param target external architecture; and (3) cited memory constants (`0.27` vs `0.25`), off-by-`5..7` `split('\n')` line numbers (including one off-by-`7` line citation inherited unverified from the frozen `R0` ballot), reduced `16 / 28` to `4 / 7`, and buried a `1`-line `HTTP 401` finding inside a `146`-line Turn-1 table dump.

Local evidence outside Git: `/mnt/d/workflow-case-studies/ai-safety-external-routes-review-20261230/report-2026-12-30-repair-codex-and-agy-moc-hallucinations.md`.

## Adding Future Case Studies (`e1`–`e11`, HPC/Cloud Campaigns)

1. Store all raw transcript slices, `.jsonl`/`.tsv` episode catalogs, verification scripts, and `SHA256SUMS` under `/mnt/d/workflow-case-studies/<case-slug>/` (`E29`), auditing all 4 AI agent brands uniformly with `~/AI-management/general/rules/brand-neutrality/ai_content_inventory.py` (`E21`) and verifying user quotes with `~/AI-management/general/rules/user-words/user_words.py` (`E33`, `P29`).
2. Promote **only strictly unconditional, task-size-independent invariants** ("always wrong when violated, zero over-engineering risk") to Category I (`general/regulations/` or `general/rules/`).
3. Fold domain-general engineering, statistical, visual, and orchestration heuristics into `workflow/playbooks/01..07-*.md` and `workflow/checklists/*.md`, and add one provenance row to the table above.
