# Playbook 07 — Project-Start Organizational Charts & On-Demand Roster Adjustment (`E40`, `P37`, `CS-005`, `S7`)

Distilled from the 36-session `CS-005` fleet efficiency and queueing fan-out audit (`/mnt/d/workflow-case-studies/vessel-fleet-efficiency-audit/`), ratified unanimously (`3 / 3`) across the `Codex`, `agy`, and `Claude` Workflow MoCs (`Revision 2.1`), and anchored by the user's mandatory project-start and adaptive-roster ruling (`2026-12-16`).

---

## 1. Mandatory Project-Start Scale Gate & On-Demand Roster Adjustment (`A39`, `B44`, `E40`, `P37`)

Per the user's mandatory `2026-12-16` bottom-line rule (`"a project should mandatorily start from the organizational charts if user explicitly stated use which one, small/medium/large; if user forgot to state, should ask user for the answer; after the processing and progressing on the real case, the agents can adjust the seat roster on demand"`):

1. **Start from the stated chart (`small` / `medium` / `large`):** At project start, if the user explicitly states `small`, `medium`, or `large`, initialize the team from the matching **Small (`1–2` lanes)**, **Medium (`3–4` lanes)**, or **Large (`5+` lanes)** canonical organizational chart in §2 below (preserving MoC/Council plan custodianship, single-dispatcher worker reporting lines, independent audit separation, whole-word `Runner` naming, and `E31`/`P26` seat-tier locks).
2. **Ask in plain text when omitted (`E19`, `E25`, `P12`, `P19`):** At project start, if the user forgot to state `small`, `medium`, or `large`, check `user_words.py <project>` and the session transcript first; if no prior user prompt states the scale, ask the user in **one concise plain-text line** (never an interactive TUI picker) which scale (`small`, `medium`, or `large`) to start from before staffing or launching the team.
3. **Adjust the seat roster on demand during real execution:** Once the project has started from the chosen chart and is processing and progressing on the real workload, agents **may adjust the seat roster on demand** (adding, rotating, consolidating, or retiring builder, runner, or auditor seats by observed workload, linkage, batching, `P5` verification pace, and quota or hardware realities; `seat_lock.py` enforces per-seat tier/labour/timer locks with no hard active-reporter count cap). Every adjustment keeps one shared canonical `PLAN.md` (`E20`/`P15`), any `<project>/viz/` repository in its own separate sidecar session reporting directly to the user (`README.md` §6), `E31`/`P26` seat-tier locks, and all `6` User Gates intact.

---

## 2. Canonical Small, Medium & Large Organizational Charts (`Revision 2.1`)

*(For all scales, project figures and tables stay with the project; any separate `<project>/viz/` repository has its own sidecar session and `viz/plan/PLAN.md` reporting directly to the User, outside the project hierarchy and seat counts.)*

### 2.1 Small Project (`1–2` Lanes · `2–3` Core Seats; `3–4` with Seal Auditor; `4–5` with Optional Peer)

```text
       ┌────────────────────────────────────┐     ┌─────────────────────────┐
       │                USER                │◄───►│ Sidecar viz Session     │
       │ 6 User Gates & Pre-Seal Safety Rdr │     │ (<project>/viz/ ONLY;   │
       └─────────────────┬──────────────────┘     │  outside project seats) │
                orders ▲ │ ▼ gate approvals       └─────────────────────────┘
        ┌────────────────┴─────────────────┐
        │   SINGLE-MoC GOVERNANCE UNIT     │      ┌─────────────────────────┐
        │                                  │      │ MoC-Peer (Optional)     │
        │  ┌────────────────────────────┐  │      │ Contested decision,     │
        │  │ MoC-1 · Lead MoC           │◄─┼─────►│ high-stakes gate, or    │
        │  │ Owns: Shared PLAN.md,      │  │      │ 2 stalled rounds (P14)  │
        │  │ baseline & worker dispatch │  │      └─────────────────────────┘
        │  │ [Start Cap: K <= 2 active] │  │
        │  └─────────────┬──────────────┘  │
        └────────────────┼─────────────────┘
                         │ orders / ▲ reports (rotate builder out so K <= 2)
         ┌───────────────┼───────────────────┐
         ▼               ▼                   ▼ (on-call at seal; 0% prod)
┌─────────────────┐ ┌─────────────────┐ ┌─────────────────────────┐
│ EXEC-1 · Core   │ │ EXEC-2 (Opt.)   │ │ AUDIT-1 · Cold Seal     │
│ Builder         │ │ Eval, Report    │ │ Auditor (Cross-Brand)   │
│ Impl & Tests    │ │ Figures/Tables  │ │ Owns: Auditor ledger;   │
│ (Belongs: MoC-1 │ │ (E37) & Writeup │ │ Verdict+path -> MoC-1   │
│  Reports: MoC-1*│ │ (Belongs: MoC-1 │ │ (included in User seal) │
└─────────────────┘ │  Reports: MoC-1*│ └─────────────────────────┘
                    └─────────────────┘
  (*Safety/leak/stop findings go to MoC-1 AND at once to AUDIT-1/MoC-Peer,
    or directly to USER when neither is active.)
```

- **Seats & reporting (`V1`):** One lead (`MoC-1`) owns the shared `PLAN.md`, private baseline, worker dispatch, and `P5` primary checks, reporting to the `User`. One builder (`EXEC-1`) owns implementation and tests; a second optional builder (`EXEC-2`) owns evaluation, in-project report figures/tables (`E37`), `E18`/`E22` scripts, and writeup; each belongs to and reports to `MoC-1`. At seal, `MoC-1` can call a single independent cross-brand auditor (`AUDIT-1`) who does no production work (`0%` prod, `0` unrelated research) and returns an evidence-linked verdict recorded in the auditor's own ledger to `MoC-1` (include the verdict and path in the seal report). A further peer (`MoC-Peer`) is optional for a contested decision, two stalled rounds (`P14`), or a high-stakes gate. Count `2–3` core seats, `3–4` with the auditor, and `4–5` if also using the peer. Start with at most `2` active reporters, rotating a builder out when needed.

### 2.2 Medium Project (`3–4` Lanes · `7` Rostered Seats; Unmeasured Setups Start at `K = 2` Active Reporters)

```text
       ┌────────────────────────────────────┐     ┌─────────────────────────┐
       │                USER                │◄───►│ Sidecar viz Session     │
       │ 6 User Gates & Split/HOLD Arbiter  │     │ (<project>/viz/ ONLY)   │
       └─────────────────┬──────────────────┘     └─────────────────────────┘
             escalates ▲ │ ▼ rulings (both leads must agree; HOLD -> User)
   ┌─────────────────────┴──────────────────────────────────────────────────┐
   │                  2-BRAND PROJECT COUNCIL (7-SEAT ROSTER)               │
   │                                                                        │
   │  ┌────────────────────────────────┐  4 gates  ┌─────────────────────┐  │
   │  │ MoC-T · Tactical Execution MoC │◄─────────►│ MoC-S · Strategic & │  │
   │  │ Sole PLAN.md custodian; sends  │   agree   │ Safety Gate MoC     │  │
   │  │ all worker & AUDIT-1 briefs    │           │ Different brand; 0  │  │
   │  │ [Start K=2; K=4 ex. 6.2-Astra] │           │ worker queue; sets  │  │
   │  │ & runs P5 acceptance checks    │           │ blind gate criteria │  │
   │  └───────────────┬────────────────┘           └──────────┬──────────┘  │
   └──────────────────┼───────────────────────────────────────┼─────────────┘
             orders │ ▲ reports                               ▲
                    ▼ │                                       │ reads
   ┌──────────────────────────────────────────┐               │ auditor's
   │   TACTICAL WORKFORCE (Belongs: MoC-T)    │               │ own ledger
   │  [Rotate non-active seats <= MoC-T cap]  │               │ + immediate
   │                                          │               │ worker/audit
   │ • EXEC-1  : Data & Core Pipeline         │               │ safety
   │ • EXEC-2  : Modeling & Experiments       │               │ escalations
   │ • EXEC-3  : Report Figs/Tables, Scripts  │               │
   │ • RUNNER-1: Procedural/Cloud Ops (events)│               │
   │ • AUDIT-1 : Cold Auditor (0% prod, 0 res │───────────────┘
   │     during audit; ordered ONLY by MoC-T; │
   │     own ledger -> MoC-T & read by MoC-S) │
   └──────────────────────────────────────────┘
```

- **Seats & reporting (`V2`):** Seven rostered seats. `MoC-T` maintains the shared `PLAN.md`, dispatches all workers including `AUDIT-1`, and verifies returns (`P5`) before acceptance. Three builders cover data (`EXEC-1`), modeling (`EXEC-2`), and report figures/tables/scripts/writeup (`EXEC-3`) respectively. `RUNNER-1` (using the whole word `Runner`) handles procedural and cloud jobs. `AUDIT-1` delivers its independent result to `MoC-T` and makes the same signed or attributed verdict in its own ledger available to `MoC-S`. `MoC-S` is a different-brand gate reviewer who sets acceptance criteria without revealing a preferred outcome and has no routine worker queue, while `MoC-T` handles routine work within scope. Both leads must agree at a gate; any split or unresolved `HOLD` pauses that decision for the `User` (and the user's direct instruction always governs). Active reporters follow the Capacity guidance in §3: an unmeasured setup starts at `2`; `4` is the workload example from the measured `Codex GPT-6.2 Astra` setup (such as two builders, the runner, and the auditor), rotating the remaining seats.

**When the roster changes (CS-007).** The chart shows the starting team. If a separate research lane is authorized during execution, apply §3.2 and [S9](../checklists/pre-seal-and-handoff.md). `MoC-S` may then direct its own research workers between gates. `MoC-T` retains sole responsibility for production, the plan and commissioning `AUDIT-1`.

### 2.3 Large Project (`5+` Lanes · `10–11` Baseline Seats [`5` Leads + `3–4` Builders + `1` Runner + `1` Auditor]; `13–14` Scale-Out)

```text
       ┌────────────────────────────────────┐     ┌─────────────────────────┐
       │                USER                │◄───►│ Sidecar viz Session     │
       │ 6 User Gates & Dissent/HOLD Rule   │     │ (<project>/viz/ ONLY)   │
       └─────────────────┬──────────────────┘     └─────────────────────────┘
             escalates ▲ │ ▼ gate approvals (missing quorum/HOLD/dissent -> User)
   ┌─────────────────────┴──────────────────────────────────────────────────────┐
   │         3-BRAND STRATEGIC MoC COUNCIL (0 ROUTINE WORKER TRAFFIC)           │
   │   agy + Claude + Codex Assigned Per Project (No Portfolio Fixed to Brand)  │
   │   Votes at 4 Reviews: 2/3 Milestones (log dissent) · 3/3 Blind/Elig/Rel    │
   │                                                                            │
   │  ┌──────────────────────┐  ┌────────────────────────┐  ┌────────────────┐  │
   │  │ MoC-P1 (Brand A/B/C) │  │ MoC-P2 (Brand B/C/A)   │  │ MoC-P3 (C/A/B) │  │
   │  │ Theory & Eligibility │◄►│ Master PLAN.md &       │◄►│ Synthesis,     │  │
   │  │ Stats Equivalence,   │  │ Private Baseline Lock, │  │ Report Framing │  │
   │  │ Blindness & Rules    │  │ Architecture & Schedule│  │ & Presentation │  │
   │  └──────────┬───────────┘  └───────────┬────────────┘  └────────┬───────┘  │
   └─────────────┼──────────────────────────▲────────────────────────┼──────────┘
      charters & │ ▲ milestone              │ reads auditor's own    │ ▲ release
      gate locks ▼ │ synthesis              │ ledger + safety alerts ▼ │ package
   ┌─────────────────────────────┐          │          ┌────────────────────────┐
   │ DIV-A MoC · Modeling &      │          │          │ DIV-B MoC · Manuscript │
   │ Compute Dispatcher          │          │          │ & Release Dispatcher   │
   │ Owns: PLAN_laneA, Div-A Q & │          │          │ Owns: PLAN_laneB &     │
   │ coordinates AUDIT-1 queue   │          │          │ isolated Div-B Q       │
   │ [Start K=2; ex. K=4]        │          │          │ [Start K=2; ex. K=2]   │
   └──────────────┬──────────────┘          │          └───────────┬────────────┘
         orders │ ▲ reports                 │             orders │ ▲ reports
                ▼ │                         │                    ▼ │
   ┌─────────────────────────────┐          │          ┌────────────────────────┐
   │    DIVISION A WORKFORCE     │          │          │  DIVISION B WORKFORCE  │
   │   (Belongs: Div-A MoC)      │          │          │ (Belongs: Div-B MoC)   │
   │ [Rotate active <= Div-A cap]│          │          │ [Rotate <= Div-B cap]  │
   │                             │          │          │                        │
   │ • EXEC-A1  : Data & Features│          │          │ • EXEC-B1: Isolated    │
   │ • EXEC-A2  : Model Family A │          │          │   Manuscript & Figures │
   │ • EXEC-A3* : Model Family B │          │          │ • EXEC-B2** (Scale-out)│
   │ • EXEC-A4**: Clean Ensemble │          │          │   Tables (E37) & Two-  │
   │ • RUNNER-A1: Cloud/Batch Ops│          │          │   Phase Portal Prep    │
   │ • AUDIT-1  : Cold Auditor   │──────────┴─────────►│ • AUDIT-2** (Optional  │
   │   (1 issuer/task: Div-A for │  serialized issuer  │   for simultaneous     │
   │    models, Div-B for release│  handoff when idle  │   release audit)       │
   └─────────────────────────────┘                     └────────────────────────┘
   (*3-4 builders baseline = 10-11 seats; **6 builders + AUDIT-2 = 13-14 seats)
```

- **Seats & reporting (`V3`):** Three strategic reviewers across `agy`, `Claude`, and `Codex` divide theory/eligibility (`MoC-P1`), architecture/schedule (`MoC-P2`), and synthesis/presentation (`MoC-P3`) per project with no portfolio fixed to a brand; one designated member maintains the master `PLAN.md` and private baseline, and the council takes `0` routine worker traffic. Two division dispatchers maintain only their assigned lane plans within that shared plan: `Div-A MoC` owns `plan/PLAN_laneA.md` (modeling, compute, `RUNNER-A1`, and coordinates the `AUDIT-1` queue), while `Div-B MoC` owns `plan/PLAN_laneB.md` (isolated manuscript, in-project figures/tables, and two-phase portal preparation). Each builder or runner reports only to its division dispatcher. Start with `3–4` builders across both divisions, `1` runner, and `1` independent auditor (`10–11` seats with `5` leads; `6` builders make `13`, or `14` with `AUDIT-2`; a `9`-seat layout requires a distinct two-reviewer variant outside this three-vote chart).
- **Serialized audit issuer & council voting (`V3`):** `Div-A` commissions modeling checks and `Div-B` commissions release checks, with **only one issuer per assignment**. Serialize any change of issuer only after the current audit is complete, its report returned, and the auditor confirmed idle (or add `AUDIT-2` for simultaneous independent checks; direct user instructions always take priority). The issuing dispatcher receives the unedited verdict, and all other affected leads can read the same record; count a live report against each dispatcher who must act on it, while counting a shared seat only once on the roster. Active reporters for `Div-A` and `Div-B` start at `2` on unmeasured setups (`4` for `Div-A` and `2` for `Div-B` are historical examples). Use `2/3` for ordinary milestones (logging dissent) and `3/3` for blindness, eligibility, and release; missing quorum, a safety objection, or an unresolved audit `HOLD` pauses the affected decision for the `User`, and any unresolved issue or safety dissent goes to the `User`.

---

## 3. Tiers, Dispatcher Capacity & Four Operating Principles (`Revision 2.1 V4`)

- **Tiers:** Follow `E31`/`P26` and current brand tier locks ([`The_Team_Seat_Lock_Rule.md`](../../general/rules/team-seat-locks/The_Team_Seat_Lock_Rule.md), [`The_Agy_Model_Tier_Rule.md`](../../agy/rules/model-tier-setup/The_Agy_Model_Tier_Rule.md)) before consulting `CS-004` speed tables. `agy` leads use `Carbon high`, `Neon xhigh`, or `Orchestrator`; normal workers `Hydrogen high`; runners `Hydrogen medium` or `low`; audits `Neon high` (or `Neon medium` for lighter checks). Use the whole word `Runner` in worker titles and registrations. For `Codex`, use the **same exact model ID** with strictly ordered supported efforts (for example `low` runner, `medium` executor, `high` audit); different Codex model IDs are unranked. For `Claude`, use its ranked models (`haiku < sonnet < opus < fable`) against actual same-brand team references. Check each audit or runner against all applicable normal executors of the issuing team or its brand default. A cross-brand review can be independent without establishing relative tier across brands. Preserve `unknown` and `no-reference` as unchecked, and never infer a tier pass from a successful send or a speed measurement.
- **Capacity:** Count active reporting workers per dispatcher, including active runners and auditors while excluding unsent standby briefs and passive verdict copies. In `CS-005`, fleet activity was counted in half-hour windows and direct-return recounts counted distinct senders per planner per half-hour; neither measures exact simultaneous assignments. Treat `2` and `4` as historical workload examples and **start any unmeasured setup at `2` active reporters**. At milestones, consider adding `+1` only with adequate evidence of `>= 60%` broad linkage, `< 35%` batching, timely `P5` checks, and zero unresolved backlog; if evidence is thin, hold steady, and reduce or adjust load on demand if checks or waits deteriorate. These are planning signals — every acceptance still requires its own primary `P5` check.
- **Four Operating Principles:**
  1. **One owner.** Return routine reports to the assigning dispatcher while preserving direct user instructions (`E24`) and offline pending delivery. Any worker gate failure, stop, leak, or eligibility finding goes to its assigning dispatcher **and at once** to an independent reader: the auditor, a gate reviewer, or — where the team has neither — the `User`. At quota exhaustion, the dispatcher auto-resumes (`B22`) or one replacement takes its queue: a lead the user has already named, or a session the user names for it. Prepare at most `1` unsent standby brief per lane (`S2`), sending it only after worker completion and confirmed idle (unless the user directs otherwise; `< 2 min` turnaround is an aspiration). A quiet runner maintains an active wakeup (`E32`) and reports completion, errors, blockers, or material changes.
  2. **Four scheduled reviews.** Cover (i) direction and private baseline, (ii) plateau or quota pivot, (iii) pre-release lineage, blindness, forecast, and physical device-budget stress tests (`S5`), and (iv) the release decision. Pin the stage, meaningful row counts, `SHA-256` digests, and applicable public identifier in the private baseline. Keep strategic leads out of routine worker dispatch; urgent safety findings interrupt the cadence at once.
  3. **Independent audit.** Zero production work (`0%`) and zero unrelated research (`0`) during an open audit. Record `PASS` or `HOLD` with primary evidence in the auditor's own append/retire-only ledger (`E5`), readable by every lead. The tactical owner receives the unedited result and strategic reviewers read it at gates. Escalate safety issues immediately to an independent reader and the `User` as needed. A passive verdict copy conveys no assignment, and a council majority cannot waive an audit `HOLD` (only the `User` resolves an open `HOLD` or split).
  4. **User authority.** Preserve all `6` User Gates (`E28`/`P23` external uploads and exact outbound text, `E11` public or push-gated pushes, `E12` others' repositories, `E5` deletions, `E6` protected data, and `A16`/`B12` extra compute or download budget) plus two-phase `chrome-ai-form` inspection, approval, and receipt verification (`E39`/`P36`). An agent or MoC vote supplies zero user consent.

### 3.1 Where to Type a Sealed-Vote Prompt in a Real Project (`E41`, `P38`, `CS-006`)

Start in an existing project `MoC` tab in plain everyday words — the receiving `MoC` automatically drafts and freezes the `R0` ballot from [`general/templates/independent-review-vote/sealed_r0_ballot_template.md`](../../general/templates/independent-review-vote/sealed_r0_ballot_template.md) (`sequential single-auditor P5 intake alone needs no panel`; user guide: [`USER_GUIDE_INDEPENDENT_REVIEW_AND_VOTE.md`](../../general/guides/independent-review-vote/USER_GUIDE_INDEPENDENT_REVIEW_AND_VOTE.md); templates: [`general/templates/independent-review-vote/`](../../general/templates/independent-review-vote/README.md); full rule: [`The_Reviewer_Vote_Independence_Rule.md`](../../general/rules/reviewer-vote-independence/The_Reviewer_Vote_Independence_Rule.md)):

- **Large (`5+` lanes, §2.3):** Type the prompt in **`Div-A MoC`** (modeling/compute) or **`Div-B MoC`** (manuscript/release), naming one issuer for cross-division questions; they are non-voting dispatchers outside the three voting council seats (`MoC-P1..P3`), and the council custodian of the master `PLAN.md` and private baseline supplies any required baseline digest.
- **Medium (`3–4` lanes, §2.2) & Small with `MoC-Peer` active (§2.1):** When the receiving lead is on the frozen voter roster, that lead acts as **voting collector** (`E41`/`P38` Points 2–4): it freezes the neutral ballot (preferring `git show <sha>:<path>` + input `SHA-256` pins in shared dirty trees), **seals its own ballot and sends its `[NOTICE] [R0 SEALED]` receipt before verifying any peer's digest, permits digest-only verification after authorized closure, and reads no peer ballot content until `[R0 REVEAL]`**. In Medium, use `MoC-T` when `AUDIT-1` is ordered (`only MoC-T orders AUDIT-1`), or either `MoC-T` or `MoC-S` (`MoC-S` has no worker queue and takes pins from `PLAN.md`) for a 2-lead gate (`both Medium leads must agree`; any extra review is advisory unless the `User` changes the decision threshold). In Small, use `MoC-1`. *(No voting-collector round has been run yet — both sealed `CS-006` votes used a non-voting clerk — so record the first one as a case.)*
- **Optional separate clerk tab:** If you ever want a non-voting clerk in a Medium or Small project, note its `E17` cold-start read cost (`38` applicable files per fresh Linux or macOS session across `39` `reading-list.txt` paths) and include a recognized manager marker (`MoC`, `Manager`, `Router`, `Committee`, `CEO`, `CTO`, or `Planner`) in its title — `"Vote Council"` alone resolves to `seat = None` in `seat_lock.py`.

---

### 3.2 Two-Lead Phase-Separated Collaboration, Bounded Research Queues & Zero Meta-Council (`CS-007`, `S9`)

**Use the existing council.** The two Medium leads are peers. Neither gives orders to the other or to the other's workers. Add no overall council above them or above the Large project's `MoC-P1..P3`. Keep the Large quorum in §2.3. In Medium, either lead can receive a global directive, a request for an explicitly `collaborative` discussion, or a sealed two-lead vote in plain words. Use `MoC-T` whenever commissioning `AUDIT-1`. Relay corrections and standing rulings in the user's exact words to every session on the task in the same turn (`P30`). Track `failed`, `queued`, `delivered` and `acknowledged` separately. A queued message provides no evidence of reading.

**Between gates, collaborate once per study wave.** In CS-007, 28 routine `[NO-REPLY]` updates reached one lead in an afternoon. Keep subtest results in the research ledger. When a wave finishes, `MoC-S` consolidates the evidence there into one brief and sends one actionable handoff. Include the owner, SHA-256 pins, hypothesis, matched baseline, [fully nested metrics](03-metrics-fitting-and-diagnostics.md) with 100% genuine predictions and zero proxies, worst-group delta, uncertainty, resource cost, exact proposed change and rollback. `MoC-T`, the sole `PLAN.md` writer and production integrator, records `INTEGRATED` with the change, `DEFERRED` with a trigger, or `REJECTED` with the primary test. Report safety, leakage, stop, gate-failure and eligibility issues immediately to the dispatcher and an independent reader or the user (§3, `E40`/`P37`). Never batch them.

**Bound any separate research queue.** When user direction or an authorized on-demand roster adjustment permits it (`E24`, `E40`/`P37`), record both divisions' responsibilities and their physical-core and GPU allocations in `PLAN.md` (`E16`, `P15`). Before issuing work, verify that the user can open the idle session, that it appears in `seat-lock check` and that the bridge identifies its sender. Issue zero orders from an unverified `:0` identity. Start this lane with one visible `--no-daemon` worker. Scale above one only when measured turn latency, queue wait, CPU and RAM use, and compaction frequency leave headroom. Keep `codex-auto-resume.timer` active (`P13`). Check service starts before attributing its 30-second `user@not a tty` screen reads to manager polling (`P28`).

**At gates, review independently.** At each of the four scheduled reviews in §3 and at every pre-release or upload nomination, pause `MoC-S` research dispatch for the entire gate. Freeze neutral inputs, disclose component authorship and prior exposure, and obtain a separate cold check for any self-authored candidate. Apply §3.1 and `E41`/`P38`. A voting collector seals and sends its own `[NOTICE] [R0 SEALED]` receipt before checking peer digests. Keep both positions private until the verified common reveal.

Before release approval, require a [cold audit PASS on the exact final artifacts](06-multi-agent-and-session-hygiene.md) and sealed `2/2` lead agreement on those same pins. A sequential single-auditor check or later replay cannot satisfy that lead gate. Escalate a split or open `HOLD` to the user. All user approvals remain separate.

---

## 4. Sanitized Empirical Provenance & Scope Caveats (`CS-005`, `Revision 2.1 V5`)

- **Audited scope (`/mnt/d/workflow-case-studies/vessel-fleet-efficiency-audit/`):** `36` sessions (`54,931` steps across `30` active files), `1,491` inbound worker messages, `154` inbound Committee sends (of which `92` were planner relays), and `23` pivots (`CS-005 pivot 1` through `CS-005 pivot 23`, where `CS-005 pivot 14` is a gap).
- **Why independent audit and cross-brand gate review exist:** Single-planner endogenous review recorded `0` safety catches on its own queue, whereas `5` safety findings (`CS-005` safety rows `13`, `15`, `18`, `19`, and `22`) came from external, auditor, or council checks; dedicated cold audit seats maintained `82.9%–84.4%` audit purity vs `0.0%` on mixed builder-auditor seats.
- **Historical phase regimes & non-causal trade-off:** Phase `E1` mixed `agy` `Carbon` and `Neon`, and Phase `E2a` ran on `Codex GPT-6.2 Astra` (`CS-004` short-step `R3` timings do not measure dispatcher queue capacity; keep timing comparisons within the same regime). Moving from `E2b` to `E3` reduced planner batching from `40.7%` to `30.1%`, while median redispatch latency rose from `9.24 min` to `25.44 min` and worker utilization fell from `33.3%` to `7.6%` (the project phases differed, so this comparison is observational and does not establish causation).
