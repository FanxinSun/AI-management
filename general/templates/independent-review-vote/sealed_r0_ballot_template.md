# Canonical Sealed `R0` Ballot Template (`E41`, `P38`, `CS-006`)

Copy the Markdown skeleton inside the four-backtick block below to `<vote-dir>/ballot-<YYYY-MM-DD>-<slug>-r0.md` via `.partial` -> atomic rename, fill every `<...>` placeholder from `user_words.py` and live `git rev-parse HEAD` / `sha256sum` commands, and verify `0` findings with:

```bash
/usr/bin/python3 -I -B ~/AI-management/general/tools/handover-lint/check_spec.py --strict <vote-dir>/ballot-<YYYY-MM-DD>-<slug>-r0.md
```

````markdown
# Sealed `R0` Ballot — `<Short Neutral Title>` (`<ROUND_ID>`)

- **Round ID:** `<ROUND_ID>` (for example, `cs006-v1-r0` or `<project>-stepA4-r0`)
- **Clerk / Collector:** `<session-title> (<brand>:<pid>, conversation <id>)` — `<non-voting clerk | voting collector (seals and sends own [NOTICE] [R0 SEALED] receipt before verifying any peer digest)>`
- **Eligible Voter Roster (`N = <count>`):**
  1. `<voter-1-slug>`: `<session-title>` (`<brand>:<pid>`, model/tier verified via `seat-lock check`) -> `<abs-vote-dir>/<voter-1-slug>/<YYYY-MM-DD>-r0-<voter-1-slug>.md`
  2. `<voter-2-slug>`: `<session-title>` (`<brand>:<pid>`, model/tier verified via `seat-lock check`) -> `<abs-vote-dir>/<voter-2-slug>/<YYYY-MM-DD>-r0-<voter-2-slug>.md`
  3. `<voter-3-slug>`: `<session-title>` (`<brand>:<pid>`, model/tier verified via `seat-lock check`) -> `<abs-vote-dir>/<voter-3-slug>/<YYYY-MM-DD>-r0-<voter-3-slug>.md`
- **Quorum & Decision Threshold (`Playbook 07` §2.2–2.3, `U2`):** `Quorum = <N/N required | M/N>; Threshold = <3/3 for blindness, rule-eligibility, or release | 2/3 with logged dissent for ordinary milestone | 2/2 Medium leads>; any missing quorum, open HOLD, or unresolved trade-off escalates to the User (whose direct instruction lifts or resolves any HOLD: P18).`
- **Closing / Timeout Rule:** `Closes when all <N> verified [R0 SEALED] receipts arrive, or at <YYYY-MM-DD HH:MM TZ> if explicitly authorized above (never declared unilaterally by a peer voter; if quorum is unmet at timeout, hold and escalate to the User).`
- **Scope / Write Boundary:** `Advisory vote only during R0: each voter writes ONLY inside <abs-vote-dir>/<voter-slug>/ via .partial -> atomic rename; leave target repositories and shared plan files untouched.`
- **Prior-Round Context Disclosure:** `<Fresh round with zero prior voter stances | Follow-up round: voters have prior-round history from <prior-round-id>, so this round enforces strict within-round blind R0 isolation on the new diff/questions>.`

## The user's words

Copied verbatim via `/usr/bin/python3 -I -B ~/AI-management/general/rules/user-words/user_words.py <project_path> --since "<YYYY-MM-DD HH:MM>"`:

    <YYYY-MM-DD HH:MM:SS>  <brand> "<session_title>" (<conv_prefix>)
        <exact verbatim user prompt lines copied without alteration, plain 4-space indentation, no '>' blockquote around backticks>

## Beyond the user's words

1. **Template-pinned neutral ballot & commit/`SHA-256` pins (`E41`, `P38`):** Auto-drafted from `~/AI-management/general/templates/independent-review-vote/sealed_r0_ballot_template.md` with live `git rev-parse HEAD` and `SHA-256` input pins so voters read frozen primary artifacts without `git checkout` or `git stash` in any dirty working tree (`E33`).
2. **Voter-isolated `R0` paths & optional rotating verification lenses (`C-II.5`):** Assigned per-voter output folders (`<abs-vote-dir>/<voter-slug>/`) and `<none | optional rotating non-brand-fixed lenses: Lens A numerical recount, Lens B source & CLI-default audit, Lens C rule/provenance lineage — every voter still answers all items and overlaps on decisive claims>`.

---

## 1. Frozen Primary Inputs & Commit / `SHA-256` Pins

Read pinned repository files via `git -C <repo> show <commit_sha>:<relpath>` (never `git checkout` or `git stash` in a shared working tree) and verify external files with `sha256sum`:

| Input ID | Pinned Git Blob or Persistent File Path | `SHA-256` Digest | Non-Destructive Read / Verify Command |
|---|---|---|---|
| `IN-1` | `<repo>@<40-hex-commit>:<relpath>` | `<64-hex-sha256>` | `git -C <repo> show <40-hex-commit>:<relpath> \| sha256sum` |
| `IN-2` | `<abs-persistent-path>` | `<64-hex-sha256>` | `sha256sum <abs-persistent-path>` |

---

## 2. Neutral Questions / Options Under Review

- **Scope from the user's words and referenced plan** — <permitted changes and exact targets> · <must stay unchanged> · <assumptions to recheck>.
- **Counting method** — <eligible voter IDs above and weights fixed before dispatch>. Unanimity always requires every eligible voter's explicit assent.

For operational decisions, replace the following line with one JSON record for the entire ballot.
Use distinct permanent IDs for independently executable actions, one ID for any inseparable package.
Keep alternative targets outside the user's scope separate. Omit the record for review alone.

Vote-Scope: {"voters":["<voter-1-slug>","<voter-2-slug>","<voter-3-slug>"],"actions":{"A":"<verb, stable target ID, version and conditions>","B":"<other complete in-scope option>"}}

*(Stated without historical tallies, voter-linked stances, prior-approval priming, or recommended outcomes, unless explicitly declared as a fixed candidate stress-test under `U3`.)*

### Item `1` — `<Neutral Question or Component Title>`
- **Decision / Question:** `<Exact neutral question and objective/constraints>`
- **Neutral Options:**
  - **`Option A`:** `<Exact neutral specification>`
  - **`Option B`:** `<Exact neutral specification>`
  - **`AMEND` / `HOLD`:** `<Propose exact drop-in replacement wording/repair (a), or state primary blocker + reopening test (b); note that only the User resolves an open HOLD and the User's direct instruction lifts any HOLD per P18>`

### Item `2` — `<Neutral Question or Component Title>`
- **Decision / Question:** `<Exact neutral question and objective/constraints>`
- **Neutral Options:** `<Option A | Option B | APPROVE / AMEND / HOLD>`

---

## 3. Pre-Reveal Isolation, Private Nonced Seal & Bridge Receipt Rules (`E41`, `P38`)

1. **Strict pre-reveal isolation (until verified `[R0 REVEAL]` arrives):**
   - Open, list, stat, or grep **zero** peer `R0` ballot files, peer vote folders, drafts, or concurrent peer round scripts (frozen pre-ballot scripts pinned in §1 may be inspected).
   - Run **zero** `send_to_tty --read` calls on **any voter's or the clerk's** terminal tab, and read **zero** bridge logs (`~/.claude/agy-bridge/send.log`, `events.jsonl`) while `R0` is open (`user_words.py` is safe; reconcile `send.log` under `P7` only after `[R0 REVEAL]`).
   - Send **zero** stances or partial opinions to peers. If accidental pre-reveal exposure occurs, quarantine and disclose it immediately as `non-blind` (`The_Reviewer_Vote_Independence_Rule.md` Point 3d).
   - **Immediate safety bypass:** Urgent safety, data-leakage, stop, or `E6` findings bypass the vote channel at once to the assigning dispatcher and an independent reader or the **User** (`E40`, `P37`).
2. **Private nonced `.partial` seal & immutability:**
   - Generate a fresh `64`-hex unpredictable nonce via `/usr/bin/python3 -I -c "import secrets; print(secrets.token_hex(32))"` and embed `Ballot-Nonce: <64-hex>` at the top of your `R0` file.
   - Write `<abs-vote-dir>/<voter-slug>/<YYYY-MM-DD>-r0-<voter-slug>.md.partial`, flush, atomically rename (`mv`) to `<YYYY-MM-DD>-r0-<voter-slug>.md`, and run `sha256sum`.
   - **Never edit a sealed ballot in place** after sending its receipt (any pre-close clerical fix must be a new `-v2.md` file naming the superseded file and `SHA-256`).
3. **Stance-free one-line bridge receipt to `<clerk_target>`:**
   - Peer / `MoC` / manager voters send:
     `send_to_tty <clerk_target> "[NOTICE] [R0 SEALED <voter-slug> sha256=<64-hex> path=<abs-r0-file>]"`
   - An assigned non-manager `audit` worker answering its manager's ballot order omits `[NOTICE]` so `seat_lock.py` records its owed reply:
     `send_to_tty <manager_target> "[R0 SEALED <voter-slug> sha256=<64-hex> path=<abs-r0-file>]"`
   - *(If the collector is a voting collector, it seals its own `R0` file and sends its `[NOTICE] [R0 SEALED ...]` receipt to peers before verifying any peer's digest.)*

---

## 4. Mandatory Per-Item `R0` Return Schema — Primary Check & No Bare Vote (`E41`/`P38` Point 5, `C-II.2`)

If the frozen ballot contains `Vote-Scope`, include exactly one unindented line in your sealed return.
Replace the empty list with only the IDs you independently support as written. Keep it empty for no
exact assent. An alternative, an added condition or a new target belongs in the reasoning.

Vote-Assent: {"ballot":"<frozen R0 ballot SHA-256>","round":"R0","voter":"<your-slug>","yes":[]}

Include `Ballot-Nonce: <64-hex>`, `Voter: <voter-slug>`, `Round: <ROUND_ID>`, `Exposure-Status: blind` at the top of your `R0` file, followed by one 4-field falsifiable card per item (`Item 1..K`):

- **`Stance & Chosen Option`:** `<Option A | Option B | APPROVE | AMEND | DISAGREE | HOLD | ABSTAIN>`
- **`Confidence`:** `<High | Medium | Low>` (unverified factual/numerical claims must `ABSTAIN` or `HOLD` for the User)
- **`Primary Check & check Label`:** Declare `check` in `{own, peer-method, none}` (`text-diff` is permitted in `R1` only when factual basis, risk, and operative meaning are unchanged) + exact command, `file:line`, and primary result (`E1`, `E8`, `P5`).
- **`Exact Reversal Trigger`:** State the concrete measurement, counterexample, or primary source line that would change your stance in `R1`.
- **`Mandatory Constructive Remedy (No Bare Vote — required for EVERY rejected option even inside an affirmative choice, and for EVERY NO / DISAGREE / AMEND / HOLD / ABSTAIN)`:**
  - **`(a) Exact Drop-In Replacement Wording or Concrete Technical Repair + Resolving Test`:** Provide literal replacement text/code and the command/test proving the defect is resolved; **OR** (when no safe repair exists)
  - **`(b) Primary Blocker + Falsifiable Reopening Test / Evidence`:** Name the exact primary blocker and the falsifiable evidence, prerequisite fix, or User ruling needed to reopen (every `HOLD` notes that the User's direct instruction lifts it: `P18`).
  - *(Returns missing `check`/evidence/reason on an affirmative verdict or missing both `(a)` and `(b)` on any objection/rejected option are flagged `incomplete` with zero assent while keeping objections and `HOLD`s in immediate force for the User.)*

---

## 5. Simultaneous Verified Reveal, `<= 1` Diff-Only `R1` Cap & `2`-Option User Fork

Apply Point 7 of the Reviewer Vote Independence Rule even at R0-only closure. After reveal, check
each claim of operational unanimity with `general/rules/reviewer-vote-independence/check_unanimity.py`.
Keep changed targets, guards or weights outside the tally for a separate user decision.

1. After all required receipts arrive (or authorized closing time), the collector verifies `sha256sum` digests without displaying ballot bodies and sends `[R0 REVEAL]` containing all verified paths and `SHA-256` digests simultaneously (`R0_SHA256SUMS`). Voters re-verify hashes before reading peer ballots.
2. If all items converge without contested defects, close directly after `R0`. Otherwise run **at most `1` diff-only `R1` synthesis round** restricted to disputed items and their direct dependencies (uncontested `R0` items carry forward unchanged).
3. Preserve all `R0` files untouched, append the immutable `(item, voter, version)` **Round-0 Ballot & Dissent Table**, merge compatible defect repairs, and return any remaining policy/risk trade-off to the **User** in `< 15` lines as a `2`-option fork (`Strict` vs `Balanced`) with costs and deciding test. Neither `2/3` nor `3/3` clears an open `HOLD` without the **User** or grants any of the `6` User Gates.

## Beyond the handover

None (this file is the frozen `R0` ballot).
````
