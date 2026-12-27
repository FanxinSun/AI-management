# Canonical `[R0 REVEAL]`, Diff-Only `R1` Ballot & Final Collected Tally Templates (`E41`, `P38`)

Copy Template **A** below when releasing verified `R0` ballots (and opening at most `1` diff-only `R1` round if contested clauses exist), and copy Template **B** below when writing the final collected `R0`/`R1` tally and User decision brief. Stage every file via `.partial` -> atomic rename and verify `0` findings with:

```bash
/usr/bin/python3 -I -B ~/AI-management/general/tools/handover-lint/check_spec.py --strict <drafted-r1-or-tally.md>
```

---

## Template A — Simultaneous `[R0 REVEAL]` & Diff-Only `R1` Synthesis Ballot (`r1-reveal-and-diff-ballot-<YYYY-MM-DD>.md`)

Before opening any peer `R0` ballot body, write `<abs-vote-dir>/R0_SHA256SUMS` from the received `[R0 SEALED ...]` digests and run digest-only verification:

```bash
(cd <abs-vote-dir> && sha256sum --check --strict --quiet R0_SHA256SUMS)
```

Only after `sha256sum --check` exits `0` across all required receipts, release `[R0 REVEAL]` (and, if disputed clauses exist, the single diff-only `R1` prompt):

````markdown
# `[R0 REVEAL]` & Diff-Only `R1` Synthesis Ballot — `<Short Neutral Title>` (`<ROUND_ID>-r1`)

- **Round ID:** `<ROUND_ID>-r1` (at most `1` diff-only `R1` round permitted under `E41`/`P38` and `C-II.4`)
- **Clerk / Collector:** `<session-title> (<brand>:<pid>, conversation <id>)`
- **Digest-Only Verification Result:** `(cd <abs-vote-dir> && sha256sum --check --strict R0_SHA256SUMS)` -> `<N>/<N> OK` (`R0_SHA256SUMS` `SHA-256`: `<64-hex>`). Voters must re-run `sha256sum --check --strict R0_SHA256SUMS` before reading peer `R0` files.
- **Post-Reveal `send.log` & Isolation Audit (`P7`):** `<0 pre-reveal peer-file, voter/clerk screen, or bridge-log reads; all N voters confirmed blind | list any quarantined non-blind exposure incident + digest>`.

## The user's words

Copied verbatim via `/usr/bin/python3 -I -B ~/AI-management/general/rules/user-words/user_words.py <project_path> --since "<YYYY-MM-DD HH:MM>"`:

    <YYYY-MM-DD HH:MM:SS>  <brand> "<session_title>" (<conv_prefix>)
        <exact verbatim user prompt lines>

## Beyond the user's words

1. **Simultaneous `R0` reveal & diff-only `R1` scope fence (`E41`, `P38`, `C-II.4`):** Carries uncontested `R0` items (`<list uncontested item IDs>`) forward unchanged by version and restricts `R1` responses strictly to contested items (`<list contested item IDs>`) and their direct dependencies.

## 1. Verified `R0` Ballots Released Together (`R0_SHA256SUMS`)

| Voter | `R0` File Path | Verified `SHA-256` Digest | Pre-Reveal Exposure Status |
|---|---|---|---|
| `<voter-1-slug>` | `<abs-r0-path-1>` | `<64-hex-1>` | `blind` |
| `<voter-2-slug>` | `<abs-r0-path-2>` | `<64-hex-2>` | `blind` |
| `<voter-3-slug>` | `<abs-r0-path-3>` | `<64-hex-3>` | `blind` |

## 2. Uncontested `R0` Items Carried Forward Unchanged

- `<Item IDs and unanimous R0 disposition — zero R1 re-voting needed>`

## 3. Contested Clauses / Candidate Reconciled Diff for `R1` (`<= 1` Round)

- **Original R0 ballot path and SHA-256** — <path and original pin>. Retain its roster, counting method,
  scope and exact action definitions. Record changed facts and the items they affect here.
- **Proposals outside the decision** — <new targets, dependencies or changed conditions, or none>.
  Keep them out of the vote and show them separately for the user.
- For operational items each voter includes one unindented line for all disputed items. Use only
  frozen IDs you still support exactly. Omit alternatives and conditional additions from `yes`.
  Never carry an R0 assent into a disputed item in place of a missing R1 response.

Vote-Assent: {"ballot":"<original R0 ballot SHA-256>","round":"R1","voter":"<your-slug>","yes":[]}

*(Address urgent safety/leakage/blindness `HOLD`s first, then test lone minority counterexamples per `C-II.4`. Peer-vote-conditioned switches for unanimity are prohibited.)*

### Disputed Item `<K>` — `<Title>`
- **`R0` Split Summary:** `<voter-1>: <stance + key check>; <voter-2>: <stance + key check>; <voter-3>: <stance + key check>`
- **Candidate Reconciled Diff / `2`-Option Fork Check:**
  - `<Exact reconciled diff combining compatible R0 repairs, OR clean 2-option fork (Option Strict vs Option Balanced) if two R0 amendments genuinely trade off>`
- **Required `R1` Return (`<abs-vote-dir>/<voter-slug>/<YYYY-MM-DD>-r1-<voter-slug>.md` via `.partial` -> atomic rename):**
  - Declare `final stance`, `check` in `{own, peer-method, text-diff, none}` (`text-diff` allowed only when factual basis, risk, and operative meaning are unchanged, naming the diff/read check), and `reason for change / dissent / HOLD` (plus `(a)` exact replacement/repair or `(b)` primary blocker + reopening test on any remaining `NO`/`AMEND`/`HOLD` or rejected option; note that only the **User** lifts or resolves an open `HOLD`: `P18`).
  - Send receipt `[NOTICE] [R1 FILED <voter-slug> sha256=<64-hex> path=<abs-r1-file>]` (or bare `[R1 FILED ...]` for an assigned non-manager `audit` worker).

## Beyond the handover

None.
````

---

## Template B — Final Collected Tally, Immutable `R0` Table & User Decision Brief (`<YYYY-MM-DD>-collected-r0-r1-tally.md`)

````markdown
# Collected `R0`/`R1` Tally & Final Outcome — `<Short Neutral Title>` (`<ROUND_ID>`)

- **Verdict / Outcome Summary (Sentence 1, `E38`/`P35`):** `<N/N converged on Items ... | Panel adopted ... (M/N) with logged dissent on ... | Escalating 2-option fork / open HOLD on Item ... to the User>.`
- **Pinned Manifests:** `R0_SHA256SUMS` (`<64-hex>`, `<N>/<N> OK`) and `R1_SHA256SUMS` (`<64-hex>`, `<M>/<M> OK`; or `R0-only closure`).
- **Quorum & Blindness Count:** `<N> eligible, <N> valid blind independent returns, <0> abstentions, <0> quarantined non-blind returns (quorum <met | unmet — paused for User>).`
- **Open `HOLD`s & `6` User Gates (`E41`/`P38` Point 6):** `<None | Open HOLD on Item ... — paused immediately for the User (neither 2/3 nor 3/3 waives a HOLD or grants any of the 6 User Gates; the User's direct instruction governs per E24/P18)>.`

## The user's words

Copied verbatim via `/usr/bin/python3 -I -B ~/AI-management/general/rules/user-words/user_words.py <project_path> --since "<YYYY-MM-DD HH:MM>"`:

    <YYYY-MM-DD HH:MM:SS>  <brand> "<session_title>" (<conv_prefix>)
        <exact verbatim user prompt lines>

## Beyond the user's words

1. **Immutable `(item, voter, version)` record & `SHA-256` manifest (`E5`, `E41`, `P15`, `P38`):** Preserves all original `R0` and `R1` files untouched under `R1_SHA256SUMS` and separates panel disposition from individual votes.

---

## 1. Actionable User Fork / Open `HOLD`s (Top of Briefing, `< 15` Lines; or `None`)

- **`<None — all items resolved within authorized non-gated scope>` OR `2`-Option Trade-Off Fork for the User (`C-II.3`, `C-II.4`):**
  - **`Option 1 (Strict)`:** `<1-2 lines: guard, cost/trade-off, supporting voters/evidence>`
  - **`Option 2 (Balanced)`:** `<1-2 lines: guard, cost/trade-off, supporting voters/evidence>`
  - **Deciding Test / Why Both Share Mandatory Protections:** `<1-2 lines>`

---

## 2. Immutable Round-0 Ballot & Dissent Table (`E41`/`P38` Point 5 — Append/Retire-Only)

*(Original `R0` files remain untouched on disk; silence, abstention, incomplete returns, or redrafts grant zero assent; unrefuted concessions are logged `conceded, not refuted`.)*

| `item` | `voter` | `version` | `R0 stance` | `R0 sha256` | `check` | `final stance` | `reason for change / dissent / HOLD` |
|---|---|---|---|---|---|---|---|
| `Item 1` | `<voter-1>` | `R0->R1` | `<R0 stance>` | `<64-hex>` | `<own \| peer-method \| text-diff \| none>` | `<final stance>` | `<unchanged \| primary evidence that triggered reversal \| logged dissent / HOLD for User>` |
| `Item 1` | `<voter-2>` | `R0->R1` | `<R0 stance>` | `<64-hex>` | `<own \| peer-method \| text-diff \| none>` | `<final stance>` | `<...>` |
| `Item 1` | `<voter-3>` | `R0->R1` | `<R0 stance>` | `<64-hex>` | `<own \| peer-method \| text-diff \| none>` | `<final stance>` | `<...>` |

---

## 3. Adopted Reconciled Specification / Merged Repairs

- **Per operational action** — <frozen ID, exact text, applicable round, receipt-backed count out of
  all eligible voters, unresolved alternatives, prerequisites, live target and user authority>.
  Run `general/rules/reviewer-vote-independence/check_unanimity.py` per Point 7 before claiming
  unanimity and repeat it before acting. Use R0 for unchanged items and R1 for disputed items.
  Keep proposals and failed checks separate. Agreement on a headcount identifies no individual target.
- `<Exact adopted text, code diff, or verified step disposition with primary check citations>`

## Beyond the handover

None.
````
