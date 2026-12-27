# The Reviewer Vote Independence Rule: independent review, sealed commit-reveal votes, and no bare review returns

**Rule (set by the user on 2026-12-16, ratified `3 / 3` across `Codex`, `agy`, and `Claude` Workflow MoCs in `CS-006`), in the user's words:**

> the next investigation is the vote system. There were three independent reviewer, but every time they reached
> agreements on each point without too much debate. Did they really reviewed independently, not succumbed to peer
> pressure?

> Run a sealed R0 commit-reveal vote across all three Workflow MoCs (codex:806294, agy:877342, claude:1266165) on the
> U1-U5, C-I.1-C-I.5, and C-II.1-C-II.6 proposal (advisory only; keep ~/AI-management untouched). Send one neutral
> frozen ballot with primary audit SHA-256 pins; require fresh primary checks, stance-free [R0 SEALED <brand>
> sha256=<hash> path=<file>] bridge receipts (no vote labels in bridge text), and zero peer-file, terminal-screen, or
> bridge-log reads before all 3 R0 hashes are verified on disk. Require exact amendment wording rather than bare "no".
> After simultaneous R0 reveal, run at most 1 diff-only R1 synthesis round on disputed clauses only; preserve the
> immutable R0 ballot table and bring any remaining C-I vs C-II or trade-off split back to me as a 2-option fork
> instead of forcing 3/3 union bundling.

> also need to stress, the independent reviewer should not only say yes or no, they also need to give suggestions of
> amendments on NOs

> without that unrelated issue, all three made unanimous agreements, so it's ok to intake and install them

It binds every agent session on every machine: `agy`, `Claude Code`, `Codex`, `Gemini CLI`, and any other agent,
whether `MoC`, `Manager`, `Committee`, `Audit`, or reviewer. It adds to every other rule and relaxes none.

---

## 1. Mandatory Specification (`A40`, `B45`, `E41`, `P38`; `CS-006`)

- **Trigger & Scope (`A40`, `B45`, `E41`, `P38`; `CS-006`):** Sealing applies whenever two or more peer reviewer seats (`MoC` council or parallel `audit`/reviewer seats — excluding sequential single-auditor `AUDIT-1 -> MoC` `P5` intake unless ordered as a parallel blind vote) vote or give independent positions on a question, including assessments of a frozen draft. Follow an explicit user request for open discussion, joint drafting, or circulation of proposed agreement text for negotiation under `E24`, and label those positions `collaborative`. The no-bare-verdict duty in Point 5 also binds every single independent `audit` return.

1. **Neutral Frozen Ballot:** Every voter receives the identical frozen ballot containing the question in the user's words, neutral options, eligible roster, quorum, timeout/closing rule, voter-isolated `R0` output paths with stance-free filenames, and verifiable commit-SHA / `SHA-256` pins for all inputs and any frozen draft or script under assessment — without historical tallies, voter-linked positions, prior-approval claims, or recommended outcomes unless those are themselves the object under review (disclose unavoidable prior-round knowledge, distinguishing within-round independence from zero prior history). A voting initiator told to reach agreement circulates only this neutral ballot first and drafts synthesis text only in the permitted `R1` after verified reveal. When the user asks in plain words for an independent review or multi-reviewer vote, the receiving collector drafts and freezes this neutral `R0` ballot automatically by copying and adapting [`general/templates/independent-review-vote/sealed_r0_ballot_template.md`](../../templates/independent-review-vote/sealed_r0_ballot_template.md) (and [`r1_diff_synthesis_template.md`](../../templates/independent-review-vote/r1_diff_synthesis_template.md) for `R1`) from the user's verified words (`user_words.py`) and live commit/`SHA-256` pins — dispatching at once when roster, options, and threshold are clear (`E35`/`P32`), or asking one plain-text confirmation with a `<10`-line summary first only when genuinely ambiguous (`E25`/`P19`); never ask the user to format a ballot template by hand.
2. **Private Seal, Nonce, Immutability & Bridge Receipt:** Finish gated worker setup before opening isolation. Each voter stages one attributed, version-bound `R0` file privately via `.partial`, embeds an unpredictable ballot nonce, publishes once by atomic rename, and sends the clerk only a stance-free one-line receipt: `[NOTICE] [R0 SEALED <voter> sha256=<64-hex> path=<file>]` (an assigned non-manager `audit` worker answering its manager's ballot order sends bare `[R0 SEALED ...]` without `[NOTICE]` so `seat_lock.py` records its owed `"reply"`, while peer/manager voters include `[NOTICE]`; never convert a worker assignment into a notice to evade gates). A file whose receipt was sent is **never edited in place** (any correction is a new versioned file naming the replaced file and digest). A voting collector seals its own ballot and sends its `[NOTICE] [R0 SEALED]` receipt to peers before verifying any peer's digest.
3. **Pre-Reveal Voter & Clerk Isolation + Immediate Safety Bypass:** Until the clerk sends the verified `[R0 REVEAL]` message (direct user instructions always govern: `E24`/`P18`): (a) no voter opens, lists, stats, or searches any peer's current ballot, draft, reply, vote folder, or concurrent round script, reads **any voter's or the clerk's** terminal screen (`send_to_tty --read`) or bridge logs (`send.log`, `events.jsonl`), or sends stances to peers; (b) the clerk (or voting collector) reads **no** peer `R0` ballot content, reads **no** voter's screen while `R0` is open (`sent+enter` is the delivery record), and displays or relays **no** partial stances or tallies; (c) verify user words via `user_words.py` and use a log-free route binding the round, live sender, recipient, and `SHA-256` pins (treating `send_to_tty --list` `LAST FROM` on the voter's own row as a hint for bridge-resolved senders only, escalating unresolved identity without opening logs or counting unverified receipts, reconciling `send.log` under `P7` post-reveal, and deferring `P12`/`B25` log-dependent approval relays until isolation ends); and (d) immediately quarantine and mark any pre-reveal exposure `non-blind` (disclosed inside the ballot before sealing, or reported to the clerk without stances and logged in a separately hashed incident file linked to the unchanged ballot digest after sealing). Urgent safety, leakage, stop, or `E6` findings bypass the vote channel at once to the assigning dispatcher and an independent reader or the **User** (`E40`/`P37`).
4. **Simultaneous Verified Reveal & Quorum:** After all required receipts arrive or an explicit closing condition authorized by the frozen ballot or the **User** triggers (never declared unilaterally by a peer voter, preserving stricter all-hash orders), the clerk or designated verifier runs digest-only verification comparing every submitted file against its receipt without displaying ballot content, then releases all verified paths and digests together in `[R0 REVEAL]`, flagging missing or mismatched submissions. Recipients recheck hashes before reading. After reveal, record abstentions and exposure disclosures separately, exclude compromised reviews from independent counts, keep required quorum unchanged, and hold/escalate to the **User** if quorum is unmet. *(Screen-read audits count session reads of voter/clerk tabs; `codex-auto-resume.timer` `30 s` `user@not a tty` quota-watcher reads are automated daemon checks.)*
5. **Primary Checks, No Bare Vote & Immutable Per-Item `R0` Record:** Every `R0` material factual, numerical, code, or eligibility judgment cites its primary input, fresh check, result, and covered claims (`E1`, `E8`, `P5`; unverified claims abstain or `HOLD`). Frozen pre-ballot scripts under assessment may be inspected in `R0`, whereas peer concurrent scripts stay closed until reveal. Every tally or synthesized document preserves the original `R0` files untouched and appends an immutable **Round-0 Ballot & Dissent Table** keyed by `(item, voter, version)` with columns `item`, `voter`, `version`, `R0 stance`, `R0 sha256`, `check`, `final stance`, and `reason for change / dissent / HOLD` (`E5`/`P15`), distinguishing panel disposition from personal votes (silence, abstention, or a redraft grants zero assent). Each voter declares `check` per item as **`own`** (sole separate confirmation), **`peer-method`** (rerun or re-implementation of shared/peer analysis logic), **`text-diff`** (used in the permitted `R1` solely when factual basis, risk, and operative meaning are unchanged, naming the diff/read check), or **`none`**. Peer-vote-conditioned switches for unanimity are prohibited (evidence-contingent reversal criteria are valid; unrefuted concessions are logged `conceded, not refuted`, and any weakened `R0` guard records its primary evidence, replacement guard, or user ruling). **No bare vote or review return (multi-reviewer votes and single `audit` returns):** Every affirmative verdict (`YES`/`PASS`/`APPROVE`) names its `check` label, primary evidence, and supporting reason; for every rejected alternative (even within an affirmative choice) and every `NO`, `DISAGREE`, `AMEND`, `HOLD`, or abstention, identify the defect and supply **(a) exact drop-in replacement wording or concrete technical repair**, with the test showing the objection resolved, or — when no safe repair can be written — **(b) the exact primary blocker and the falsifiable evidence, prerequisite fix, or permissible user ruling needed to reopen** (every `HOLD` notes that the user's direct instruction lifts it: `P18`). Flag a return incomplete in the tally (or in the issuing manager's verdict record for a single audit) if an affirmative verdict lacks `check`/evidence/reason or if an objection, rejected branch, or abstention lacks both `(a)` and `(b)`: preserve the original, grant zero assent, keep every objection and `HOLD` in immediate force until the **User** resolves it, and supply missing information in a new linked version within the permitted `R1` (or single-audit supplement), escalating to the **User** without adding a round if unavailable.
6. **User Gates, Sealed Inputs & `HOLD` Non-Waiver:** Authorized *non-gated* work under an agreed plan proceeds without a second request (`E2`/`A10a`). Neither a `2/3` nor a `3/3` reviewer vote clears a safety, blindness, data-leakage, or rule-eligibility `HOLD` (any open `HOLD` pauses the affected action at once and goes immediately to the **User**, whose direct instruction governs per `E24`/`P18`), grants any of the `6` User Gates ([`Playbook 07`](../../../workflow/playbooks/07-project-organizational-charts.md) §3 Principle 4, governed by existing `User Gates`, `E24`, and `E28`/`P23`), or authorizes reading or hashing **sealed holdout, `E6`-protected, or gate-locked artifacts** during checker/verifier dry-runs (`E23`/`P10`: dry-runs use synthetic or unsealed fixtures only until the prerequisite gate passes or the **User** explicitly authorizes access).

<a id="exact-assent"></a>

### 7. Exact assent and authority to act (2026-12-27, all brands)

**Freeze the question.** Compare the user's words with the plan they referred to. Before dispatch, record
what may change, what must stay, the eligible voters, weights, quorum and threshold. For actions that
could be carried out from a vote, freeze each independently executable option with its verb, stable target
identity, version and conditions. Give an inseparable package one ID. A session title or PID alone can
change or be reused. Bind a session to its conversation ID and verify the current process before acting.

**Keep amendments separate.** New evidence can reverse a recommendation or invalidate a premise. Reopen
only the affected clauses within the existing round limit. Leave a substitute target, expanded action,
changed condition or new counting method as a separate proposal for the user. Never import it into the
original decision or recalculate votes by brand after reveal. E21 supplies no voting weights. A user who
directly changes the scope governs that change. Preserve the previous record and do not transfer assents.

**Count exact assents.** For an operational ballot use the [ballot and return format](../../templates/independent-review-vote/README.md#exact-assent).
Each voter marks the frozen IDs they support as written. A choice of either session, agreement on a headcount,
an added condition, or agreement only as part of a package gives zero assent to the individual action.
Never infer a new common action from portions of different votes. Keep abstentions, missing, incomplete,
contradictory and compromised returns out of the numerator and keep the original denominator. A majority or
quorum can satisfy its own threshold without establishing unanimity.

**Verify twice.** After reveal, before reporting operational unanimity and again immediately before acting
on it, compare the original request and current user instructions with the frozen ballot, latest applicable
verified returns and their evidence. Run [check_unanimity.py](check_unanimity.py) for each action using
the original ballot pin and the voters' receipt pins. Report the exact action, count, dissent and remaining
conditions. Never fill in a voter's assent yourself. For legacy ballots without structured records, quote
each original vote with its source and count only explicit matches. If a premise has failed, the evidence
conflicts or a required check fails, correct any earlier claim and leave that action pending.

**Execute only within the user's instruction.** A direction to apply unanimous items covers only matching,
separable actions that satisfy all the checks above. Recheck the live target, prerequisites, outstanding
holds and user gates. Continue unrelated authorized work. A direct order for a specific action stands on
its own under E24/P18. No vote or repeat approval is required by this rule for that order.

For example, resuming one proposed retiree can remove the reason for retiring it. It does not put a
previously retained session up for retirement. If two voters name one session and the third allows
either session, report **2/3 explicit votes for that session**. Preserve both under a unanimity-only order.

---

## 2. Where It Is in Force & Related Playbooks

- **Every brand (`agy`, `Claude Code`, `Codex`, `Gemini CLI`):**
  - `A40` and `B45` of [`The_Executor_Regulations.md`](../../regulations/executor-regulations/The_Executor_Regulations.md)
  - `E41` of [`EXECUTOR_RULES_BLOCK.md`](../../regulations/executor-regulations/EXECUTOR_RULES_BLOCK.md) and [`HANDOVER_RULES.md`](../../regulations/executor-regulations/HANDOVER_RULES.md)
  - `P38` of [`PLANNER_RULES_BLOCK.md`](../../regulations/executor-regulations/PLANNER_RULES_BLOCK.md)
  - Required reading list of [`The_Mandatory_Repo_Read_Rule.md`](../mandatory-repo-read/The_Mandatory_Repo_Read_Rule.md) ([`reading-list.txt`](../mandatory-repo-read/reading-list.txt))
- **Task-fit playbook tactics & real-project entry points:**
  - [`general/guides/independent-review-vote/USER_GUIDE_INDEPENDENT_REVIEW_AND_VOTE.md`](../../guides/independent-review-vote/USER_GUIDE_INDEPENDENT_REVIEW_AND_VOTE.md) (concise user guide & plain-word prompts)
  - [`general/templates/independent-review-vote/README.md`](../../templates/independent-review-vote/README.md) (`sealed_r0_ballot_template.md`, `r1_diff_synthesis_template.md`, `user_prompt_templates.md`)
  - [`workflow/playbooks/06-multi-agent-and-session-hygiene.md`](../../../workflow/playbooks/06-multi-agent-and-session-hygiene.md) §9 (`U1, U2, U3, U5` user prompt reference and `C-II.1–C-II.6` reviewer tactics)
  - [`workflow/playbooks/07-project-organizational-charts.md`](../../../workflow/playbooks/07-project-organizational-charts.md) §3.1 (where to type a sealed-vote prompt in Small, Medium, and Large project charts)
  - [`workflow/checklists/pre-seal-and-handoff.md`](../../../workflow/checklists/pre-seal-and-handoff.md) (`S8`) and [`workflow/case-studies/README.md`](../../../workflow/case-studies/README.md) (`CS-006`)

## 3. Check

```bash
/usr/bin/python3 -I -B ~/AI-management/general/tools/handover-lint/check_spec.py --rules ~/AI-management
/usr/bin/python3 -I -B ~/AI-management/general/tools/handover-lint/check_spec.py --strict ~/AI-management/general/rules/reviewer-vote-independence/The_Reviewer_Vote_Independence_Rule.md
/usr/bin/python3 -I -B ~/AI-management/general/rules/reviewer-vote-independence/test_check_unanimity.py
```
