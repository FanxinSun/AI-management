# Playbook 06 · Multi-Agent Coordination, Ledger Hygiene & Milestone Sealing

**When to read:** Running background/batch jobs, sealing milestones (`ok2seal`), organizing project ledgers and plan steps, handling host friction, or running cross-brand peer audits.  
**Fast gate:** Run [`checklists/pre-seal-and-handoff.md`](../checklists/pre-seal-and-handoff.md) before sealing a step or reporting completion.  
**Prevents:** `D4` (premature "done", zombie processes, `[NO-REPLY]` chatter, host hand-backs), `D5` (destructive ledger rewrites, mixed `DONE`/`NOT YET` step reruns), `D6` (oversized binaries in git).  
**Automates:** `G6` (`ok2seal` gate, per-role append-only ledgers, sequential replanning, approval-blind cross-brand audits).

---

## 1. Pre-Seal Gate (`ok2seal`) (`E7`, `E11`, `E34`, `¬D4`, `¬D6`, `+G6`)

Before declaring any step, handover, or milestone `DONE` / sealed:

1. **Zero orphaned processes (`E7`):** Check `ps` / `pgrep` to confirm zero lingering background workers, hung container children, or stale lockfiles remain from aborted or timed-out runs.
2. **Unmasked exit codes & persistent full logs (`E7`, `E29`):** Never pipe commands through `2>&1 | grep ...` or `| tail` without `set -o pipefail` and saving the full raw stdout/stderr log to persistent disk (never `/tmp`).
3. **Git cleanliness & `<100 MB` binary guard (`E11`, `E34`):** Run `changed_paths.py` and `git status`; verify zero data files, core dumps, scratch build trees, or large binaries (`>= 100 MB`, or any binary artifact excluded from git) are staged.
4. **Full `N/N` output schema parity (`¬D7`):** Confirm produced tables/trees contain `100%` of required columns/branches and expected record counts (never silently substitute a 10-column quick dump for a 69-column production schema).
5. **Explicit open-items tail:** Conclude every milestone seal with `Pending Probes`, `Known Non-Blocking Residuals`, and `Open User Gates` (or `none`).
6. **Cross-brand Stop-time claim & provenance parity (`E21`, `CS-008`):** `Codex`, `Claude Code`, and `agy` Stop hooks run the shared `general/tools/_claim_provenance.py` checks (`H1` censored-count causal leaps, `H2` `HTTP 401/403/404` vs unattributed positive metrics, `H3` coordination/process/shape overstatements, and `H4` local `split('\n')` `path:line` quote/identifier mismatches and unlabeled proxy-backbone timings), bounded to at most one text-only correction per turn without editing already-sealed `R0` ballots (`E41`).

## 2. Territory Isolation & Append/Retire-Only Structured Ledgers (`E5`, `E20`, `P15`, `¬D5`, `+G6`)

- **One working ledger per role:** Keep builder/executor logs, read-only data-probe ledgers, and independent auditor ledgers in separate role-owned files so parallel sessions never clobber each other's state or pollute another role's action queue.
- **Strictly append/retire-only (`E5`, `P15`):** Never delete, renumber, or compact away numbered items when reorganizing any ledger, probe table, or decision log. Retain every historical entry with an explicit status (`OPEN`, `SOLVED`, `RETIRED`, `SUPERSEDED BY <ID>`), tag cross-entry resolutions parenthetically (e.g., `E4.10 (resolving E1.24)`), and place a concise live summary index at the top or bottom without erasing the historical rows.
- **Sequential step creation — never mix `DONE` and `NOT YET` (`E20`, `+G6`):**
  - When a closed plan step requires follow-up tuning or an unexpected fix, **mint the next sequential sub-plan step** (preserving increase-only `PLAN.md` history) rather than reopening a `DONE` step into an ambiguous half-`DONE` / half-`NOT YET` state.
  - Fence each executor handover to a clear single step/scope, and isolate git/housekeeping cleanups from scientific/algorithmic changes.

**Reconcile records at milestones (CS-007, `E16`, `E38`/`P35`).** CS-007 found 138 external audit reports missing from the role ledger. On receipt and at milestones, index audit and research reports under `/mnt/<drive>/` in the owning role's in-repo ledger, including holds and retirements. Record the actual run roots in `PLAN.md`. Start `STATUS.md` with fewer than 15 lines covering the live decision, current metric, active wave and latest receipt. Mark obsolete headers and footers retired in place with a date and reason (`E5`). Use these events without setting a manager timer.

## 3. Token-Silent Relays & Host/Sibling Self-Reliance (`E36`, `P28`, `P33`, `¬D4`, `+G6`)

- **Zero idle polling (`P28`) & `[NO-REPLY]` silence:** Managers set zero polling timers on themselves (`P28`). When an incoming bridge broadcast or notice explicitly states `[NO-REPLY]` or `"no reply needed"`, apply any required rule/tool check locally (`E35`) and send **zero** `"ACK"` message back over `send_to_tty` unless blocked or reporting a defect — saving tokens and avoiding interruption of the sender's active turn.
- **Exhaust host planes & sibling knowledge before asking the user (`E36`, `P33`):** Before claiming a host, mount, browser, cloud, or environment step needs manual user intervention, check every non-interactive control plane on the machine (e.g., elevated Windows `powershell.exe -NoProfile </dev/null` alongside WSL2 Linux, `colab-acct`, `chrome-ai --slot 1|2`, `gcp-cpu-ctl`) and check whether a sibling session/guide in `~/AI-management` has already solved that exact host pattern.
- **Separate direct answers from bridge traffic (CS-007).** Answer the user's question immediately in its own visible turn. Process routine `[from ...]` reports separately. Verify that `seat-lock check` recognizes the supervisor as `SEAT = manager`. In eligible supervisor tabs, [showreply](../../general/tools/showreply/README.md) is reserved for direct user requests and pending user decisions or approvals. Open silently when the user returns to the tab. AI-management sessions never open a sidebar.

## 4. Approval-Blind Cross-Brand Peer Audit (`E21`, `E31`, `P5`, `+G6`)

- At major scientific, statistical, or release checkpoints — or whenever a single thread stagnates across two tuning rounds (`P14`) — commission a read-only **cross-brand** audit session (on an `audit`-tier model per `E31`/`P26`, writing to its own watermarked audit ledger).
- **Approval-blind evaluation:** Brief the auditor on the raw files, primary specification, and claims to test — **without** priming it that "the builder/user already approved this." Prior conversational agreement in the builder thread carries zero weight against independent primary-source re-derivation (`P5`).
- **Separate authorship from clearance (CS-007).** If an audit diagnostic assembles or compares candidate ensembles or specifications, have a builder independently reproduce any candidate selected for promotion. A separate independent reader then checks that reproduction cold. The originating auditor cannot clear their own candidate.
- **Check timing and identity (CS-007).** Match the cold audit verdict to the exact final artifact hashes and compare its completion time with the upload or release receipt. A replay completed afterward counts only as post-release verification. Keep any required pre-release lead vote separate (Playbook 07 §3.2).

## 5. Part II for agy on complex browser tasks

[Part I](../../agy/rules/browser/AGY_BROWSER.md) applies to every Chrome task. For routine pages, inspect once, perform the authorized action and verify the result. For complex work, choose only the tactics that save time or reduce errors. Reading this section under E17 does not require using any tactic.

| When it helps | Option |
|---|---|
| A large conversation or slow model turns delay an urgent form | A manager can use an available, authorized [browser executor](../../agy/rules/model-tier-setup/The_Agy_Model_Tier_Rule.md) with a short brief. Include the deadline, account, tab, current step, known answers, missing evidence and approval boundaries. |
| Answers depend on archives, code or several files | Prepare a field map and verified attachment paths in advance. Run independent checks in parallel with filling known fields. Keep other workers away from the live tab. |
| The form branches or spans pages | Work in page-sized batches. Save a minimal private checkpoint of the step, verified fields and pending items. Refresh the page key after navigation or a change to the available questions. |
| The interface or model stalls near a deadline | Compare time waiting for the next tool call with time inside the tool. At the 30-second mark, consider switching to an already authorized, available operator such as Codex. Transfer control only after the previous writer stops and outstanding actions are accounted for. A timeout grants no authority. |
| A response was lost | Reconcile the live draft, attachment cards and site history against the checkpoint. Resume verified missing work only. If the outcome is uncertain, keep it pending. |

## 6. Fleet Tiering, Standby Queues, Quota Horizons & Executor Care (S1–S5)

- **S1** Adjust effort only inside the seat’s explicit range. For example, where medium and high are both allowed, raise effort for synthesis and step down once it seals.
- **S2** When useful, draft at most one independent standby task per lane. Keep it undispatched until the worker finishes and is eligible and idle. Treat turnaround under two minutes as an aspiration.
- **S3** Compare remaining work with time to reset in each shared pool (Gemini Models, Claude, GPT). Adjust example warnings at 15% and 5% accordingly. Preserve uncommitted work with a patch or scoped stash during migration. Carry forward valid user permissions within scope. Never reuse expired approvals or transfer upload approval to another file.
- **S4** Coach from the first raw error or one targeted `send_to_tty --read` screen. Preserve unrelated changes (E33). Scale verification to the risk and avoid routine surveillance or elaborate cryptographic checks for simple tasks.
- **S5** Independently stress-test forecast gains and each physical device’s wall-clock schedule. Label exploratory estimates uncertain. Require primary, bit-reproducible evidence for release claims. Even reproducible full out-of-fold results cannot guarantee leaderboard gains under train/test shift.

## 7. Time-Sensitive Brand, Model & Effort Speed Selection (CS-004, S6)

**Apply Category I seat locks first** (E31, P26). Check `general/tools/seat-lock/seat-tiers.tsv` and `seat-lock check`. agy reserves Carbon and Orchestrator for managers. Normal executors are capped at Hydrogen high, runners must be below Hydrogen high and auditors above it. No brand permits low-effort audits. Check the current team reference and availability. Historical use cannot grant permission.

For live interaction, deadlines or a `<30s` form target, choose the closest workload in Table 7.2 among eligible options. Compare p90 and the share within budget before relying on a fast median. Budget separately for tools and additional steps. CS-004 covers 1,106 transcripts and 173,403 valid timed steps across 4 brands on this workstation. Valid model times run from zero through 600 s. The sample measures latency without scoring answer quality.

### Table 7.1 · Brand-Level Response & Whole-Turn Process Baselines

Step metrics use identified models. N in parentheses includes unknown models. The median is p50 and p90 is the 90th percentile. Pooled throughput divides generated tokens by paired positive model seconds. T1 covers one or two steps with under 10 s of synchronous tools, T2 covers three through ten steps and T3 covers longer turns. Turn medians span all tiers and omit aborted and asynchronous waits.

| Brand | Identified Steps N (All Valid N) | Step p50 (s) | Step p90 (s) | ≤30s (%) | Pooled tok/s | Sync Tool p50 (s) | T1 Quick Turn p50 (s) | T2 Interactive Turn p50 (s) | T3 Deep Turn p50 (s) | Clock / Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Claude Code | 61,770 (61,770) | 9.889 | 45.094 | 82.90 | 90.1 | 0.705 | 14.947 | 111.904 | 583.740 | 1 ms resolution. |
| Codex | 70,329 (70,330) | 8.263 | 35.580 | 87.65 | 34.0 | 0.360 | 10.813 | 102.276 | 458.503 | 1 ms resolution. |
| Gemini CLI | 557 (4,015) | 11.185 | 22.936 | 94.43 | 21.6 | 1.389 | 0.0 | 0.001 | 0.003 | 1 ms resolution. No live seat-lock discovery. |
| agy | 34,549 (37,288) | 12.0 | 37.0 | 85.84 | 67.0 | 2.0 | 14.0 | 108.0 | 634.0 | 1 s dispatch. Turns are lower bounds. 9,837 unbounded responses. |

agy measures time to tool dispatch. Its turn columns end at the start of the final step. Gemini CLI identified models were gemini-3.1-pro-preview (N=549, p50=11.312 s), gemini-3-flash-preview (N=8, p50=5.381 s). Many unidentified Gemini CLI history entries share timestamps with inputs. Treat the near-zero whole-turn medians as recording artifacts and exclude them from routing decisions.

### Table 7.2 · Regime-Matched Speed Leaders

- **R1** Urgent form or interaction. T1 with at most 250 generated tokens per step across seats. Rank by the fraction within 30 s, then p50 and p90. A form can require several such steps.
- **R2** Daily executor loop. Strict executor, T2 and 251–1,000 generated tokens. Compare median, p90 and throughput.
- **R3** Manager dispatch and triage. Strict manager with R1 lengths. Compare median then p90.
- **R4** Deep audit or synthesis. More than 1,000 generated tokens on manager or audit seats. Compare median, throughput and p90. Audit eligibility describes current rules, even when the observed steps came from managers.

Selected ranks retain their full-matrix positions and require at least 30 valid steps in that regime. **Ref** rows cover all steps for the indicated seat or all seats. They provide context only. No Gemini CLI tier qualified in these regimes. Apply §5 for a browser handoff. Latencies round half up to milliseconds where needed. The unrounded Opus xhigh R4 median is 21.8995 s.

| Use / rank | Sample or allowance | Brand | Model | Effort | N | p50 s | p90 s | ≤30 s % | tok/s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R1 #1 | matched | Claude Code | claude-opus-5-5 | medium | 33 | 2.987 | 4.296 | 100.00 | 47.6 |
| R1 #2 | matched | Codex | gpt-6.2-sol | medium | 37 | 3.811 | 11.176 | 100.00 | 15.2 |
| R1 #3 | matched | Codex | gpt-6.3-astra | ultra | 76 | 5.219 | 9.589 | 100.00 | 20.7 |
| R1 #6 | matched | Claude Code | claude-opus-5-5 | max | 114 | 3.228 | 6.404 | 97.37 | 22.3 |
| R1 #12 | matched | Claude Code | claude-sonnet-5-5 | medium | 142 | 3.341 | 19.937 | 94.37 | 13.5 |
| R1 #9 | matched | agy | gemini-4-neon-high | high | 1,298 | 9.0 | 22.0 | 94.92 | 16.3 |
| R1 ref | runner | Codex | gpt-6.1-terra | medium | 3,633 | 4.119 | 12.327 | 96.26 | 37.3 |
| R1 ref | all | agy | gemini-4-hydrogen-low | low | 162 | 4.0 | 8.0 | 99.38 | 25.0 |
| R1 ref | runner | agy | gemini-4-hydrogen-medium | medium | 1,083 | 13.0 | 55.0 | 78.86 | 33.8 |
| R1 ref | all · small N | Claude Code | claude-haiku-5-5 | medium | 26 | 4.341 | 11.780 | 96.15 | 97.2 |
| R2 #1 | matched | Claude Code | claude-sonnet-5-5 | high | 54 | 4.814 | 7.531 | 100.00 | 89.6 |
| R2 #2 | matched | Claude Code | claude-sonnet-5-5 | xhigh | 35 | 5.011 | 7.853 | 100.00 | 93.2 |
| R2 #3 | matched | Claude Code | claude-sonnet-5-5 | medium | 429 | 5.186 | 9.192 | 99.53 | 83.9 |
| R2 #4 | matched | Claude Code | claude-sonnet-5-5 | max | 96 | 6.010 | 9.477 | 96.88 | 81.5 |
| R2 #6 | matched | agy | gemini-4-hydrogen-high | high | 268 | 9.0 | 23.0 | 93.66 | 43.4 |
| R2 #7 | matched | Codex | gpt-6.2-sol | medium | 88 | 9.552 | 18.081 | 98.86 | 39.2 |
| R2 #8 | matched | Codex | gpt-6.2-sol | high | 47 | 10.158 | 16.806 | 100.00 | 37.7 |
| R2 ref | executor | agy | gemini-4-hydrogen-high | high | 11,978 | 9.0 | 26.0 | 92.52 | 100.8 |
| R2 ref | executor | Codex | gpt-6.2-sol | medium | 8,757 | 6.737 | 33.215 | 89.20 | 38.1 |
| R2 ref | executor | Codex | gpt-6.2-sol | high | 3,985 | 7.399 | 36.592 | 88.73 | 40.3 |
| R2 ref | executor | Codex | gpt-6.3-astra | high | 155 | 7.157 | 33.180 | 88.39 | 29.3 |
| R3 #1 | matched | Claude Code | claude-opus-5-5 | max | 113 | 3.221 | 6.144 | 98.23 | 23.9 |
| R3 #2 | matched | Codex | gpt-6.3-astra | ultra | 34 | 4.829 | 8.200 | 100.00 | 20.0 |
| R3 #4 | matched | Codex | gpt-6.2-astra | ultra | 59 | 7.545 | 11.344 | 100.00 | 10.0 |
| R3 ref | manager | Claude Code | claude-opus-5-5 | max | 6,040 | 10.302 | 49.658 | 80.50 | 94.0 |
| R3 ref | manager | Claude Code | claude-opus-5-5 | medium | 275 | 6.088 | 16.823 | 97.09 | 77.7 |
| R3 ref | manager | Claude Code | claude-fable-5-2 | high | 90 | 6.740 | 34.414 | 85.56 | 93.7 |
| R3 ref | manager | Codex | gpt-6.3-astra | ultra | 1,001 | 8.241 | 23.590 | 93.31 | 29.1 |
| R3 ref | manager | Codex | gpt-6.2-astra | ultra | 2,645 | 10.068 | 27.596 | 92.14 | 25.1 |
| R3 ref | manager | agy | gemini-4-hydrogen-high | high | 950 | 12.0 | 27.0 | 92.21 | 80.2 |
| R3 ref | manager | agy | gemini-4-neon-high | high | 1,184 | 15.0 | 40.0 | 82.69 | 62.7 |
| R3 ref | manager | agy | gemini-4-carbon-high | high | 4,490 | 22.0 | 56.0 | 67.93 | 46.1 |
| R4 #1 | manager only | agy | gemini-4-hydrogen-medium | medium | 37 | 12.0 | 36.400 | 86.49 | 205.8 |
| R4 #2 | matched | Claude Code | claude-opus-5-5 | medium | 53 | 15.543 | 28.901 | 90.57 | 89.6 |
| R4 #4 | audit eligible | agy | gemini-4-hydrogen-xhigh | xhigh | 73 | 19.0 | 32.200 | 89.04 | 166.2 |
| R4 #6 | matched | Claude Code | claude-opus-5-5 | xhigh | 44 | 21.900 | 60.070 | 68.18 | 103.4 |
| R4 #7 | matched | Claude Code | claude-fable-5-2 | high | 33 | 22.880 | 54.324 | 60.61 | 99.5 |
| R4 #8 | matched | Claude Code | claude-opus-5-5 | high | 64 | 22.916 | 46.383 | 71.88 | 99.1 |
| R4 #9 | matched | Claude Code | claude-opus-5-5 | max | 2,729 | 24.709 | 76.748 | 58.45 | 101.0 |
| R4 #10 | audit eligible | agy | gemini-4-neon-xhigh | xhigh | 394 | 26.0 | 60.0 | 58.63 | 102.5 |
| R4 #11 | audit eligible | agy | gemini-4-neon-high | high | 623 | 27.0 | 65.0 | 57.46 | 96.1 |
| R4 ref | audit | agy | gemini-4-neon-high | high | 2,327 | 11.0 | 32.0 | 88.87 | 35.4 |
| R4 ref | audit | Codex | gpt-6.3-astra | high | 770 | 8.027 | 36.361 | 88.31 | 34.8 |
| R4 ref | audit | Codex | gpt-6.2-astra | high | 1,015 | 8.993 | 39.922 | 86.11 | 35.7 |

### Table 7.3 · Reference All-Step Speed Table for Active Model/Effort Tiers

All seats and workloads combined for the selected families. Read N below 30 cautiously. The table includes every selected tier with at least 8 valid steps. The same model name on a different brand can use a different clock.

| Brand | Model | Effort | N | p50 s | p90 s | ≤30 s % | tok/s | Median generated tokens |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Claude Code | claude-fable-5-1 | low | 26 | 8.535 | 22.622 | 100.00 | 46.6 | 322.5 |
| Claude Code | claude-fable-5-1 | medium | 118 | 12.759 | 59.295 | 77.97 | 59.4 | 624.5 |
| Claude Code | claude-fable-5-1 | high | 1,004 | 19.778 | 76.054 | 69.02 | 64.9 | 1122.0 |
| Claude Code | claude-fable-5-1 | xhigh | 62 | 19.941 | 151.601 | 59.68 | 73.1 | 1369.5 |
| Claude Code | claude-fable-5-1 | max | 2,211 | 30.270 | 103.084 | 49.66 | 62.2 | 1436.0 |
| Claude Code | claude-fable-5-2 | high | 224 | 7.125 | 32.415 | 87.50 | 98.9 | 676.5 |
| Claude Code | claude-fable-5-2 | xhigh | 482 | 7.860 | 62.107 | 77.18 | 99.8 | 745.0 |
| Claude Code | claude-fable-5-2 | max | 1,917 | 13.244 | 70.032 | 73.76 | 97.7 | 1252.0 |
| Claude Code | claude-haiku-5-5 | low | 15 | 7.310 | 17.976 | 100.00 | 195.9 | 1873.0 |
| Claude Code | claude-haiku-5-5 | medium | 26 | 4.341 | 11.780 | 96.15 | 97.2 | 608.5 |
| Claude Code | claude-haiku-5-5 | xhigh | 8 | 12.323 | 17.762 | 100.00 | 97.1 | 1165.0 |
| Claude Code | claude-opus-5-5 | low | 52 | 7.647 | 16.961 | 96.15 | 63.3 | 468.0 |
| Claude Code | claude-opus-5-5 | medium | 404 | 5.979 | 17.701 | 96.53 | 85.7 | 494.0 |
| Claude Code | claude-opus-5-5 | high | 3,352 | 9.401 | 44.143 | 84.37 | 94.0 | 840.5 |
| Claude Code | claude-opus-5-5 | xhigh | 633 | 6.945 | 30.019 | 89.89 | 96.1 | 556.0 |
| Claude Code | claude-opus-5-5 | max | 13,505 | 9.375 | 46.664 | 83.12 | 99.0 | 834.0 |
| Claude Code | claude-sonnet-5-5 | medium | 4,960 | 5.878 | 19.796 | 95.32 | 110.8 | 501.0 |
| Claude Code | claude-sonnet-5-5 | high | 1,528 | 5.343 | 18.631 | 96.47 | 121.4 | 556.5 |
| Claude Code | claude-sonnet-5-5 | xhigh | 605 | 5.966 | 22.658 | 91.90 | 122.0 | 547.0 |
| Claude Code | claude-sonnet-5-5 | max | 15,360 | 8.226 | 33.585 | 88.09 | 128.8 | 910.0 |
| Codex | gpt-6.1-terra | medium | 3,633 | 4.119 | 12.327 | 96.26 | 37.3 | 113.0 |
| Codex | gpt-6.2-astra | low | 308 | 6.056 | 28.158 | 90.58 | 34.7 | 158.5 |
| Codex | gpt-6.2-astra | medium | 69 | 8.886 | 38.832 | 88.41 | 35.1 | 223.0 |
| Codex | gpt-6.2-astra | high | 1,015 | 8.993 | 39.922 | 86.11 | 35.7 | 248.0 |
| Codex | gpt-6.2-astra | xhigh | 448 | 12.720 | 34.704 | 86.38 | 27.4 | 337.5 |
| Codex | gpt-6.2-astra | max | 3,517 | 14.677 | 45.093 | 79.93 | 31.7 | 454.0 |
| Codex | gpt-6.2-astra | ultra | 2,752 | 9.989 | 27.438 | 92.37 | 25.2 | 250.0 |
| Codex | gpt-6.2-sol | medium | 9,180 | 6.695 | 32.079 | 89.47 | 37.9 | 210.0 |
| Codex | gpt-6.2-sol | high | 3,996 | 7.396 | 36.499 | 88.76 | 40.3 | 249.5 |
| Codex | gpt-6.2-sol | xhigh | 207 | 8.599 | 47.586 | 86.47 | 38.1 | 253.0 |
| Codex | gpt-6.3-astra | high | 925 | 7.835 | 34.717 | 88.32 | 33.9 | 206.0 |
| Codex | gpt-6.3-astra | ultra | 2,172 | 7.993 | 17.918 | 95.40 | 29.1 | 236.0 |
| Gemini CLI | gemini-3-flash-preview | unspecified | 8 | 5.381 | 7.180 | 100.00 | 51.0 | 188.0 |
| Gemini CLI | gemini-3.1-pro-preview | unspecified | 549 | 11.312 | 23.078 | 94.35 | 21.4 | 207.0 |
| agy | claude-opus-5-5-low | low | 13 | 14.0 | 23.800 | 92.31 | 29.4 | 425.0 |
| agy | claude-sonnet-5-5-low | low | 49 | 8.0 | 13.200 | 100.00 | 50.3 | 343.0 |
| agy | claude-sonnet-5-5-medium | medium | 42 | 11.0 | 20.900 | 97.62 | 69.3 | 516.5 |
| agy | claude-sonnet-5-5-high | high | 50 | 16.500 | 29.500 | 90.00 | 81.3 | 612.5 |
| agy | gemini-4-carbon-low | low | 104 | 28.500 | 74.400 | 53.85 | 23.8 | 374.0 |
| agy | gemini-4-carbon-medium | medium | 59 | 33.0 | 61.800 | 35.59 | 36.1 | 915.0 |
| agy | gemini-4-carbon-high | high | 5,524 | 22.0 | 56.0 | 67.81 | 47.1 | 740.5 |
| agy | gemini-4-hydrogen-low | low | 162 | 4.0 | 8.0 | 99.38 | 25.0 | 77.5 |
| agy | gemini-4-hydrogen-medium | medium | 1,748 | 12.0 | 46.0 | 83.52 | 47.3 | 400.0 |
| agy | gemini-4-hydrogen-high | high | 14,057 | 10.0 | 29.0 | 91.13 | 91.9 | 531.0 |
| agy | gemini-4-hydrogen-xhigh | xhigh | 1,312 | 13.0 | 28.0 | 92.15 | 124.9 | 870.0 |
| agy | gemini-4-neon-low | low | 106 | 15.0 | 27.0 | 94.34 | 40.7 | 472.0 |
| agy | gemini-4-neon-medium | medium | 406 | 18.500 | 47.0 | 73.65 | 48.2 | 744.0 |
| agy | gemini-4-neon-high | high | 6,210 | 11.0 | 32.0 | 88.94 | 58.1 | 283.0 |
| agy | gemini-4-neon-xhigh | xhigh | 1,178 | 16.0 | 45.0 | 78.52 | 68.6 | 725.0 |

### Four operational tactics for time-sensitive work (S6)

1. **Keep slow tiers off live critical paths.** For a `<30s` target, avoid agy Carbon (medians 22.0–33.0 s, p90 56.0–74.4 s), Orchestrator and claude-fable-5-1 max (median 30.270 s, p90 103.084 s). Examples of median substeps in inferred alternating windows were gemini-4-hydrogen-high 18.0 s (N=225), gemini-4-neon-high 23.0 s (N=11). These are proxies for Orchestrator activity. A manager can use an authorized, eligible worker under §5.
2. **Limit output when raising effort.** With context above 150,000 tokens and 251–1,000 generated tokens, median changes were claude-opus-5-5 medium → high +0.4280 s, claude-sonnet-5-5 medium → high -0.3085 s, gpt-6.2-sol medium → high -0.1615 s, gpt-6.3-astra high → ultra -0.2715 s. The small changes are specific to these transitions. For example, gpt-6.2-sol high → xhigh +2.5960 s. Across workloads, Hydrogen medium, high and xhigh pooled 47.3, 91.9, 124.9 tok/s respectively. High and xhigh ran at 1.94× and 2.64× the medium rate. Longer answers can offset the gain. Median output at max versus medium was 1.7× for Opus 5.5 and 2.3× for Fable 5.1.
3. **Batch independent calls.** Model time accounted for 62%–86% of model plus synchronous tool time in 13 of 16 seat groups outside Gemini CLI. T1 → T2 → T3 medians spanned about 11–15 → 102–112 → 459–634 s across those brands, including agy lower bounds. Reduce `steps_per_turn` by batching independent reads, checks or authorized `chrome-ai-form fill` fields before tuning subsecond commands. Keep verification and approval boundaries intact.
4. **Keep dispatch moving.** Manager versus executor raw medians differed by +3.8 to +8.0 s per step (Claude Code 15.361 vs 8.006 s, Codex 11.162 vs 7.408 s, agy 17.0 vs 9.0 s). In shared cells, Claude’s tier mix contributed +10.083 s to the mean gap and Codex output mix +1.394 s. agy managers used Carbon, and output mix and within-cell differences also mattered. These are observational mean components, separate from raw median gaps. Prepare one standby brief under S2 or choose a lighter eligible R3 tier. Wait for completion and idle status before dispatch.

Source data and all rankings are in `/mnt/d/workflow-case-studies/cross-brand-speed-benchmark/data/`. See the [case index](../case-studies/README.md) for scope and limitations.

---

## 8. Project-Start Organizational Charts, Dispatcher Capacity & On-Demand Roster Adjustment (`E40`, `P37`, `CS-005`, `S7`)

Full sanitized Small (`1–2` lanes), Medium (`3–4` lanes), and Large (`5+` lanes) ASCII organizational charts, seat ownership/reporting matrices, and `Revision 2.1` rules live in **[`07-project-organizational-charts.md`](07-project-organizational-charts.md)**:

1. **Mandatory project-start scale gate & adaptive progression (`A39`, `B44`, `E40`, `P37`):** Start from the canonical **Small**, **Medium**, or **Large** organizational chart whenever the user explicitly states `small`, `medium`, or `large`; if omitted at project start (after checking `user_words.py <project>` and the transcript per `E25`/`P19`), ask the user in **one concise plain-text line** (never a TUI picker: `E19`/`P12`) before staffing the team. Once processing and progressing on the real case, adjust the seat roster on demand while preserving one shared `PLAN.md` (`E20`/`P15`), separate `<project>/viz/` sidecar governance (`README.md` §6), `E31`/`P26` seat-tier locks, and all `6` User Gates.
2. **Tiers & Capacity (`Revision 2.1 V4`):** Check `E31`/`P26` brand tier locks before consulting §7 (`CS-004` short-step `R3` timings do not measure dispatcher capacity; use whole word `Runner`, same exact Codex model ID with strictly ordered efforts, and same-brand Claude references, keeping `unknown`/`no-reference` unchecked). Start any unmeasured dispatcher at **`2` active reporting workers** (including active runners and auditors; `2` and `4` are historical workload examples); consider `+1` at milestones only with `>= 60%` broad linkage, `< 35%` batching, timely `P5` checks, and zero backlog, and scale down or adjust seats on demand if waits or checks degrade.
3. **Four Operating Principles & `CS-005` trade-off (`V4`–`V5`):** Enforce **One owner** (routine reports to assigning dispatcher; safety/gate-fail/stop/leak/eligibility findings to dispatcher **and at once** to auditor, gate reviewer, or `User`), **Four scheduled reviews**, **Independent audit** (`0%` production and `0` unrelated research during open audits; `PASS/HOLD` in auditor's own ledger; `0.0%` mixed-seat vs `82.9%–84.4%` dedicated audit purity and `5` external/auditor/council safety rows `13, 15, 18, 19, 22` vs `0` endogenous single-planner catches; majority cannot waive a `HOLD` without the `User`), and **User authority** (`6` User Gates + two-phase `chrome-ai-form`). Balance fan-out against turnaround: from `E2b` to `E3`, batching fell `40.7% -> 30.1%` while median redispatch rose `9.24 -> 25.44 min` and utilization fell `33.3% -> 7.6%` (observational across distinct phases, non-causal).

---

## 9. Multi-Reviewer Vote Independence, Sealed Commit-Reveal & Constructive Amendments (`E41`, `P38`, `CS-006`, `S8`)

Mandatory sealing, voter/clerk isolation, immutable `(item, voter, version)` `R0` tables, and the no-bare-vote rule live in **[`general/rules/reviewer-vote-independence/The_Reviewer_Vote_Independence_Rule.md`](../../general/rules/reviewer-vote-independence/The_Reviewer_Vote_Independence_Rule.md)** (`A40`, `B45`, `E41`, `P38`). In `CS-006` (`29` historical multi-reviewer episodes + `2` live sealed commit-reveal rounds; `251` historical reviewer-point rows [`191` Corpus A + `60` Corpus B]), unsealed Corpus A had `11.5%` (`22/191`) blind stances and `0/47` all-blind three-reviewer points, whereas sealed commit-reveal achieved `100%` (`48/48` in `v1-R0` and `12/12` in `v2-R0`) zero-exposure blind opening stances.

### 9.1 User Prompt & Commit-Reveal Reference (`U1`, `U2`, `U3`, `U5`; `U4` Merged Into `U1`)

1. **`U1` (Type plain words or `"sealed"`, dispatch via one collector who auto-drafts from the saved template, pin inputs, and stay quiet until reveal):** You only need plain everyday words (concise guide: [`general/guides/independent-review-vote/USER_GUIDE_INDEPENDENT_REVIEW_AND_VOTE.md`](../../general/guides/independent-review-vote/USER_GUIDE_INDEPENDENT_REVIEW_AND_VOTE.md)) because the receiving collector automatically copies and fills [`general/templates/independent-review-vote/sealed_r0_ballot_template.md`](../../general/templates/independent-review-vote/sealed_r0_ballot_template.md) ([`r1_diff_synthesis_template.md`](../../general/templates/independent-review-vote/r1_diff_synthesis_template.md) for `R1`) rather than asking you to format a template. When you want unanchored positions, say **`sealed`** (`Run a sealed R0 vote on <topic>, then at most 1 diff-only R1 synthesis round`) and send it to **one collector under [`Playbook 07` §3.1](07-project-organizational-charts.md#31-where-to-type-a-sealed-vote-prompt-in-a-real-project-e41-p38-cs-006), either a non-voting manager or a designated voter who sends their seal first** (`Div-A/B MoC` in Large charts, a separate recognized-title manager clerk, or a voting collector in Medium/Small where `MoC-T` is a voting co-lead alongside `MoC-S`), pinning the reviewed state by **commit SHA (`git -C <repo> show <sha>:<path>`) and input `SHA-256` digests** (or a detached read-only `git worktree` — never `git checkout`/`stash` in a shared dirty working tree: `E33`) along with the roster, quorum, and deadline. Typed into a voter's tab, a `"sealed"` prompt makes that voter a voting collector who freezes the neutral ballot, seals its own ballot and sends its `[NOTICE] [R0 SEALED]` receipt before verifying any peer's digest, permits digest-only verification after authorized closure, and reads no peer ballot content until `[R0 REVEAL]`. Ask explicitly for open deliberation (for example, `discuss this openly together`) when you want a `collaborative` round — omitting the word `"sealed"` alone leaves the independent-review trigger in force. While `R0` is open, ask only the collector for seal counts, defer tallying until every required digest is verified on disk, add no voter through another voter, and issue a new versioned ballot if scope, evidence, or roster changes materially (you may always stop work or raise a safety issue at any time; `CS-006`).
2. **`U2` (Name decision thresholds and split escalation aligned with `Playbook 07`):** State what decides before voting, defaulting to `Playbook 07` §2.2–2.3: for three strategic reviewers, `2/3` with logged dissent on ordinary milestones and `3/3` on blindness, rule-eligibility, and release; for Medium gates, `2/2` agreement of both leads; routine tactical choices remain with their authorized owner. Missing quorum, a safety objection, or an open `HOLD` pauses the affected action for you, and providing a route for unresolved dissent (`if still split after 1 R1 synthesis round, bring both options to me`) avoids unanimity pressure (`CS-006`).
3. **`U3` (State objectives and ask to rank or falsify neutral options):** State the objective, constraint, or risk appetite and ask reviewers to rank or falsify neutral options before naming a winner; when intentionally testing a preselected candidate, state the fixed choice explicitly and ask for disconfirming primary evidence rather than treating preference as evidence (`CS-006`).
4. **`U5` (Require constructive repairs or blockers and 2-option forks on real trade-offs):** Per `E41`/`P38` Point 5, require `(a)` exact drop-in replacement wording or concrete technical repair with its resolving test, or `(b)` the exact primary blocker and falsifiable reopening test/evidence instead of a bare refusal, paired with `combine compatible repairs, and if two amendments trade off against each other, bring me a 2-option fork with costs and the deciding test` (if neither option clears a mandatory gate, reviewers report the blocker and the evidence needed to reopen it; `CS-006`).

### 9.2 Reviewer Judgment-Call Tactics (`C-II.1`–`C-II.6`)

1. **`C-II.1` (Stakes & Clock Triage):** Choose review depth by stakes, required panel, and remaining clock while preserving required quorum, primary checks, and immediate safety escalation. Use sealed `R0` with at most one diff-only `R1` on disputes at the `4` scheduled project reviews (`Playbook 07` §3) and contested forks; for routine fixes or deadlines shorter than a full checked panel round (in `CS-006`, `BR0` checked voter turns took `229 s`, `250 s`, and `1,272 s` over a recorded `21.3 min` episode excluding later delivery, while the two live sealed `CS-006` rounds took `v1-R0`: `6.0`, `13.7`, and `39.1 min` per voter with `45.5 min` first-dispatch-to-reveal, and `v2-R0`: `7.4`, `9.1`, and `24.7 min` per voter with `28.0 min` dispatch-to-reveal — treat `20 min` purely as an illustrative horizon, never an exemption), prefer one eligible cross-brand `AUDIT-1` primary check or a single `R0` blind poll whose split goes straight to the user, rather than multi-round `R2`/`R2.1` text ratifications (`0/15` fresh primary checks and `9/15` [`60.0%`] / `10/15` [`66.7%`] zero-check endorsements lasting `2.8` and `2.3 min` in `CS-006`).
2. **`C-II.2` (4-Field Falsifiable Ballot Card):** Structure each `R0` item as `Stance (+ Point 5 (a) Exact Replacement Wording/Repair or (b) Primary Blocker + Reopening Test if != APPROVE or for rejected options) | Confidence | Primary Check (+ check label) | Exact Reversal Trigger`, stating up front what measurement or source line would reverse the judgment so `R1` tests disputed assumptions directly (`CS-006`).
3. **`C-II.3` (Compound-Gate Calibration & 2-Option Trade-Off Fork):** Combine compatible defect repairs when each passes its own check. Because `k` independent quantitative pass lines with per-line sound-candidate pass rate `p` pass jointly at `p^k` (`0.95^8 = 0.6634`), before stacking discretionary quantitative thresholds evaluate each guard and their conjunction on the same authorized unsealed validation cases (reporting `N`, individual and joint pass rates/spread or `unmeasured`, incremental loss, and whether a live fail stops the run or returns to the user; leave sealed data untouched). When evidence is thin or two guards trade performance against caution, present **two feasible options (`Strict` vs `Balanced`)** sharing mandatory protections alongside their risks and deciding measurement (if `< 2` feasible safe options exist, report the sole safe option or the primary blocker to the user; `CS-006`).
4. **`C-II.4` (Safety-First / Minority-First Reveal, Hashed Diff-Only `R1`, 2-Round Cap & Clerical Erratum):** After common reveal, address urgent safety objections first, then test the strongest lone minority counterexample. Limit synthesis to **one `R1` diff** against pinned `R0` covering contested clauses and their direct dependencies (carrying uncontested `R0` positions forward by version and recording each `R1` response as a new hashed file). Return any unresolved trade-off after `R1` to the user in `< 15` lines as two concise alternatives with consequences (or report the blocker if no safe option exists); a pure clerical copy/stale-clause error in synthesized text may be fixed once and confirmed by diff without opening a third debate round (`CS-006`).
5. **`C-II.5` (Rotating Ballot-Suggested Lenses With Decisive-Claim Overlap):** Because blind `R0` voters cannot inspect peers' checks, the neutral `R0` ballot may suggest optional verification lenses **by rotation and never fixed to brand** (`E21`: e.g., from-scratch numerical recount, source & CLI-default audit, provenance & rule-lineage audit), while preserving independent overlap on decisive claims and requiring every voter to answer all items and distinguish `own`-checked items from unchecked items (`CS-006`).
6. **`C-II.6` (Tier-Lock-Compliant Round Budgeting & Compact Final-Hour Cards, `CS-004` `S6`):** Select tiers strictly within **`E31`/`P26` seat-tier locks** (`Playbook 07` §3 — never dropping an `audit` or `MoC` seat onto an ineligible worker/runner tier or `low` effort from `CS-004`) and budget the **entire round** (slowest required check, dispatch, hash verification, and reveal; escalate missing evidence or splits to the user without silently cutting quorum if a deadline is at risk). Use full `R4` memos (`Playbook 06` §7) when time permits; under deadline pressure aim for compact `<= 15`-line / `< 1,500 B` cards (linking a hashed annex if needed) and batch independent checks in one parallel turn. In `CS-006`, single-voter Vessel stance records under `1,500 B` (`N = 24`) had `p50 = 47.6 s`, Type-7 `p90 = 167.8 s` versus `208.3 s` / `550.9 s` at `>= 1,500 B` (`N = 51`), while across both corpora the `16` primary-checked records under `1,536 B` had `p50 = 64.7 s`, Type-7 `p90 = 424.9 s` (`14` in `18–229 s`, `2` at `621 s` and `1,467 s` carrying `21` and `20` checks — observational transcript records do not establish a causal ballot-size effect or end-to-end panel deadline: compact cards stay fast only while required checks are few, and round completion waits for the slowest voter before reveal unless the user authorizes an earlier closure).
