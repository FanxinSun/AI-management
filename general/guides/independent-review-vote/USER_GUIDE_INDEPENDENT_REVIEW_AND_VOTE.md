# User Guide: How to Run an Independent Review or Sealed Multi-Reviewer Vote (`E41`, `P38`)

**You do not need to copy, fill in, or format a long vote prompt yourself.** Simply tell an existing project `MoC` in plain everyday words what you want reviewed or voted on (for example, `Have the 3 MoCs independently review and vote on Option A vs Option B` or `Run a sealed review on whether Step A-4 is ready to seal`), and the receiving `MoC` automatically drafts and freezes the formal `R0` ballot from the saved repository template.

- **Mandatory rule (`A40`, `B45`, `E41`, `P38`):** [`../../rules/reviewer-vote-independence/The_Reviewer_Vote_Independence_Rule.md`](../../rules/reviewer-vote-independence/The_Reviewer_Vote_Independence_Rule.md)
- **Saved templates (`R0` ballot, `R1` diff/tally, optional user prompts):** [`../../templates/independent-review-vote/README.md`](../../templates/independent-review-vote/README.md)
- **Playbook tactics & project charts:** [`../../../workflow/playbooks/06-multi-agent-and-session-hygiene.md`](../../../workflow/playbooks/06-multi-agent-and-session-hygiene.md) §9 and [`../../../workflow/playbooks/07-project-organizational-charts.md`](../../../workflow/playbooks/07-project-organizational-charts.md) §3.1

---

## 1. Recommended Workflow: Type Plain Words -> Let the Receiving `MoC` Auto-Draft From the Saved Template (`E41`, `P38`)

When you ask in plain everyday words for an independent review or multi-reviewer vote, the receiving `MoC` (acting as collector under `P38` and [`The_Reviewer_Vote_Independence_Rule.md`](../../rules/reviewer-vote-independence/The_Reviewer_Vote_Independence_Rule.md) Point 1) automatically executes three steps without asking you to edit a template by hand:

1. **Copies the canonical template on disk:** Copies [`../../templates/independent-review-vote/sealed_r0_ballot_template.md`](../../templates/independent-review-vote/sealed_r0_ballot_template.md) (and [`../../templates/independent-review-vote/r1_diff_synthesis_template.md`](../../templates/independent-review-vote/r1_diff_synthesis_template.md) for `R1`), never improvising an unpinned ballot from scratch.
2. **Pins primary inputs and enforces full `R0` isolation:** Pastes your exact words via `user_words.py`, computes the live repository commit SHA (`git -C <repo> rev-parse HEAD`) and file `SHA-256` digests via `git -C <repo> show <sha>:<path>` (so dirty working trees never need `git checkout` or `git stash`), and configures voter-isolated `R0` paths (`votes-<slug>/<voter>/`), private `64`-hex ballot nonces, the mandatory **No Bare Vote** `(a)` exact replacement/repair or `(b)` primary blocker + reopening-test schema, stance-free `[NOTICE] [R0 SEALED <voter> sha256=<64-hex> path=<file>]` receipts (bare `[R0 SEALED ...]` for assigned non-manager `audit` replies), pre-reveal voter and clerk isolation, `<= 1` diff-only `R1` synthesis round, and the `2`-option user fork rule.
3. **Dispatches immediately when clear (`E35`, `P32`):** Launches the `R0` round right away whenever the voter roster, candidate options, and decision threshold are clear from your message and the project chart, or shows you a **compact `< 10`-line plain-text summary** for a 1-line confirmation first **only** when the roster, candidate options, or decision threshold is genuinely ambiguous (`E25`, `P19`).

---

**What “apply the unanimous items” means.** The collector checks the named actions against the original
ballot and each voter's actual return. For example, two votes to retire session A and one vote to retire
either A or B give A only two explicit votes. Both sessions stay open under a unanimity-only instruction.
If a session resumes, the collector can reassess the reason for retirement. A different retirement target
stays a separate proposal. Other authorized actions can continue. The [exact assent check](../../templates/independent-review-vote/README.md#exact-assent)
runs on the collector's side.

## 2. Which Tab to Type In (`Playbook 07` §3.1 — Zero Extra `Vote Council` Tab Needed)

Always type your request in an **existing** project `MoC` tab from [`../../../workflow/playbooks/07-project-organizational-charts.md`](../../../workflow/playbooks/07-project-organizational-charts.md) (`E40`, `P37`):

| Project Scale | Tab to Type Your Prompt In | Collector Role & How Sealing Works |
|---|---|---|
| **Large (`5+` lanes)** | **`Div-A MoC`** (modeling/compute) or **`Div-B MoC`** (manuscript/release) | **Non-voting collector:** `Div-A MoC` and `Div-B MoC` sit outside the `3` voting strategic council seats (`MoC-P1..P3`), freeze the neutral ballot (getting any private-baseline `SHA-256` pin from the master `PLAN.md` council custodian), verify `R0` digests after closure, and release `[R0 REVEAL]`. |
| **Medium (`3–4` lanes)** | **`MoC-T`** (required whenever `AUDIT-1` is ordered), or either **`MoC-T` / `MoC-S`** for a `2/2` Medium lead gate | **Voting collector:** Because the receiving lead is on the voter roster, it freezes the neutral ballot, **seals its own `R0` ballot and sends its `[NOTICE] [R0 SEALED]` receipt to peers before verifying any peer digest**, runs digest-only verification after closure, and reads zero peer ballot content until `[R0 REVEAL]`. |
| **Small (`1–2` lanes)** | **`MoC-1`** (when `MoC-Peer` or a parallel blind `AUDIT-1` vote is active) | **Voting collector** when running a `2+` reviewer blind vote. Routine sequential single-auditor `AUDIT-1 -> MoC-1` `P5` checks need no vote panel (though `AUDIT-1` still obeys **No Bare Vote**). |

- **Why you do not need to open a new `Vote Council` tab:** A tab named `Vote Council` alone lacks a recognized manager seat marker (`MoC`, `Manager`, `Router`, `Committee`, `CEO`, `CTO`, or `Planner`), so `seat_lock.py` assigns `seat = None`, and any brand-new session pays a `38`-file cold-start `E17` rules read before it can dispatch. If you ever do open a separate non-voting clerk tab, include `MoC` or `Manager` in its title (for example, `Vote Clerk MoC`).

---

## 3. Four Plain-Word Prompts You Can Type As-Is (Plus Optional Explicit Templates)

Copy or adapt any of these short prompts directly into the `MoC` tab from §2 (additional explicit-threshold and preview-first variants live in [`../../templates/independent-review-vote/user_prompt_templates.md`](../../templates/independent-review-vote/user_prompt_templates.md)):

1. **Standard blind multi-reviewer comparison (plain words):**

```text
Run a sealed vote across the MoCs on Option A vs Option B for <step/question>, and bring me a 2-option fork if a trade-off remains after R1.
```

2. **Medium 2-lead milestone or release gate:**

```text
Run a sealed 2/2 gate review between MoC-T and MoC-S (plus AUDIT-1 ledger check) on whether <step> passes all primary gates.
```

3. **Stress-testing a preselected candidate for disconfirming primary evidence:**

```text
Candidate <X> is our current pick; run a sealed review asking each reviewer for disconfirming primary evidence, exact repairs on any defect, or primary blockers.
```

4. **Explicit open collaborative brainstorm (opts out of sealing under `E24` / `E41`):**

```text
Discuss <topic> openly together as a collaborative round across the MoCs and propose options.
```

---

## 4. Five Habits That Keep Reviews Truly Independent (`U1`, `U2`, `U3`, `U5` from `CS-006`)

1. **No `git checkout` in live dirty repos:** Let the collector pin `git -C <repo> show <sha>:<path>` and `SHA-256` digests (or a read-only detached `git worktree`), never `git checkout` or `git stash` over active uncommitted edits (`E33`).
2. **Stay quiet with individual voters while `R0` is open:** Ask only the collector for seal counts (`how many R0 receipts are in?`), wait for all required `SHA-256` receipts before reveal, and do not relay one voter's early thought to another (you may always stop work or flag a safety issue at any time).
3. **Frame comparisons neutrally:** State your goal, constraints, and risk appetite without telling voters which option you lean toward or who agreed earlier — unless you are explicitly running Prompt 3 above to stress-test a fixed candidate for disconfirming evidence.
4. **Expect concrete amendments, never a bare refusal (`E41`/`P38` Point 5):** Every rejected option, `NO`, `DISAGREE`, `AMEND`, abstention, or `HOLD` (which the user's direct instruction can always lift: `P18`) must supply **(a) exact drop-in replacement wording or concrete technical repair + resolving test**, or **(b) the exact primary blocker + falsifiable reopening test/evidence**.
5. **One `R1` round max, `2`-option forks on real trade-offs, and `6` User Gates intact:** After `R0` reveal, reviewers run at most `1` diff-only `R1` round on disputed clauses (no `R2`/`R2.1` unanimity-grinding rounds). Compatible defect repairs merge; real policy or risk trade-offs return to you as a `2`-option fork (`Strict` vs `Balanced`) in `< 15` lines. Neither a `2/3` nor a `3/3` vote clears an open safety/leakage/blindness `HOLD` without the user's decision or grants any of the `6` User Gates.

---

## 5. What Happens Under the Hood (4-Step Visual Summary)

```text
[1. Plain User Prompt]
    User types 1-2 plain sentences in existing MoC tab (Div-A/B MoC, MoC-T/S, or MoC-1)
    -> Collector copies sealed_r0_ballot_template.md, pins commit SHA + file SHA-256s,
       assigns voter-isolated R0 paths, and dispatches identical neutral ballot.
          │
          ▼
[2. Sealed Blind R0 (Zero Cross-Talk)]
    Each voter runs fresh primary checks (no peer files, no voter/clerk screen reads,
    no bridge-log reads), embeds a 64-hex nonce in .partial -> atomic rename, and sends:
    [NOTICE] [R0 SEALED <voter> sha256=<64-hex> path=<file>] (bare [R0 SEALED ...] for audit worker).
    (If collector is also a voter, it seals & sends its own R0 receipt BEFORE checking peer hashes.)
          │
          ▼
[3. Digest-Only Check & Simultaneous Reveal]
    After all required receipts (or authorized timeout), collector verifies sha256sum
    without printing ballot bodies, then broadcasts all paths + digests in [R0 REVEAL].
    Voters re-verify hashes before reading peer ballots.
          │
          ▼
[4. <= 1 Diff-Only R1 -> Immutable R0 Table + Outcome to User]
    At most 1 diff-only R1 round tests disputed clauses only (uncontested R0 items carry forward).
    Tally preserves original R0 files + immutable (item, voter, version) R0 Ballot & Dissent Table:
    merges compatible repairs, or returns a <15-line 2-option fork (or open HOLD) to the User.
```
