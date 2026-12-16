# Optional User Prompt Templates for Independent Reviews & Votes (`E41`, `P38`)

In normal daily work, **you can type plain everyday words** and let the receiving `MoC` auto-draft the formal frozen ballot from [`sealed_r0_ballot_template.md`](sealed_r0_ballot_template.md) (see [`../../guides/independent-review-vote/USER_GUIDE_INDEPENDENT_REVIEW_AND_VOTE.md`](../../guides/independent-review-vote/USER_GUIDE_INDEPENDENT_REVIEW_AND_VOTE.md)). Copy any of the prompts below when you want a ready-made one-liner or explicit threshold/preview controls.

---

## 1. Four Everyday Plain-Word Prompts

### 1.1 Standard blind multi-reviewer option comparison

```text
Run a sealed vote across the MoCs on Option A vs Option B for <step/question>, and bring me a 2-option fork if a trade-off remains after R1.
```

### 1.2 Medium project `2/2` lead milestone or release gate

```text
Run a sealed 2/2 gate review between MoC-T and MoC-S (plus AUDIT-1 ledger check) on whether <step> passes all primary gates.
```

### 1.3 Stress-testing a preselected candidate for disconfirming primary evidence

```text
Candidate <X> is our current pick; run a sealed review asking each reviewer for disconfirming primary evidence, exact repairs on any defect, or primary blockers.
```

### 1.4 Explicit open collaborative deliberation (opts out of sealing under `E24` / `E41`)

```text
Discuss <topic> openly together as a collaborative round across the MoCs and propose options.
```

---

## 2. Two Explicit-Control Prompt Templates (Custom Quorum/Deadline or Preview-First)

### 2.1 Explicit roster, quorum, threshold, and deadline

```text
Run a sealed R0 vote across <voter-1, voter-2, voter-3> on <question / Option A vs Option B>:
- Quorum & threshold: <3/3 required for blindness/eligibility/release | 2/3 with logged dissent for milestone | 2/2 Medium leads>, closing after all receipts arrive or at <HH:MM / +30 min> (hold for me if quorum is unmet).
- Require fresh primary checks, nonced R0 files, stance-free [R0 SEALED] receipts, and exact replacement wording/repair or primary blocker + reopening test on every NO/AMEND/HOLD or rejected option.
- After simultaneous [R0 REVEAL], run at most 1 diff-only R1 round on disputed clauses only, keep the immutable R0 table, and bring any remaining trade-off to me as a <15-line 2-option fork.
```

### 2.2 Ask the `MoC` to show a `< 10`-line ballot preview before dispatching `R0`

```text
Draft a sealed R0 ballot from sealed_r0_ballot_template.md on <question> across <roster>, and show me a <10-line summary of the neutral options, pins, and threshold for my ok before dispatching to voters.
```
