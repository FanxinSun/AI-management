# Canonical Templates for Independent Reviews & Sealed Multi-Reviewer Votes (`E41`, `P38`)

This directory holds the canonical templates backing [`../../rules/reviewer-vote-independence/The_Reviewer_Vote_Independence_Rule.md`](../../rules/reviewer-vote-independence/The_Reviewer_Vote_Independence_Rule.md) (`A40`, `B45`, `E41`, `P38`) and the user guide [`../../guides/independent-review-vote/USER_GUIDE_INDEPENDENT_REVIEW_AND_VOTE.md`](../../guides/independent-review-vote/USER_GUIDE_INDEPENDENT_REVIEW_AND_VOTE.md).

## 1. Agent Plain-Word Auto-Drafting Rule (`P38`, Point 1)

**Never ask the user to copy, fill in, or format a ballot template by hand.** Whenever the user requests an independent review or multi-reviewer vote in plain everyday words:

1. The receiving `MoC` / collector copies [`sealed_r0_ballot_template.md`](sealed_r0_ballot_template.md) (and [`r1_diff_synthesis_template.md`](r1_diff_synthesis_template.md) for `[R0 REVEAL]` and any `R1` diff/tally) via `.partial` -> atomic rename rather than improvising ballot prose from memory.
2. The collector populates `## The user's words` directly from `~/AI-management/general/rules/user-words/user_words.py <project> --since "<YYYY-MM-DD HH:MM>"`, pins live commit SHAs (`git -C <repo> rev-parse HEAD`) and artifact `SHA-256` digests (`git -C <repo> show <sha>:<path> | sha256sum`), assigns voter-isolated `R0` paths, and lints the drafted ballot before dispatch.
3. When the voter roster, candidate options, and decision threshold are clear from the user's message and project organizational chart (`Playbook 07` §3.1), the collector **dispatches immediately** (`E35`, `P32`); only when roster, options, or threshold is genuinely ambiguous does the collector ask a single plain-text confirmation with a `< 10`-line summary first (`E25`, `P19`).

## 2. Files in This Directory

| File | Who Uses It | Purpose |
|---|---|---|
| [`user_prompt_templates.md`](user_prompt_templates.md) | **User** (optional reference) | `4` short plain-word prompts plus `2` explicit-parameter user prompts (custom quorum/timeout and `< 10`-line ballot preview before dispatch). |
| [`sealed_r0_ballot_template.md`](sealed_r0_ballot_template.md) | **`MoC` / Collector** (mandatory copy source for `R0`) | Complete `E41`/`P38`-compliant frozen `R0` ballot skeleton: header metadata, `user_words.py` block, `Beyond the user's words`, `git show` + `SHA-256` pin table, neutral items, pre-reveal voter/clerk isolation & nonced `.partial` receipt rules, `4`-field **No Bare Vote** return schema (`C-II.2`), and reveal/fork rules. |
| [`r1_diff_synthesis_template.md`](r1_diff_synthesis_template.md) | **`MoC` / Collector** (mandatory copy source for `[R0 REVEAL]`, `R1` & final tally) | Copy-ready templates for `(A)` simultaneous `[R0 REVEAL]` + optional `1`-round diff-only `R1` ballot on disputed clauses and `(B)` final collected tally with the immutable `(item, voter, version)` **Round-0 Ballot & Dissent Table**, merged repairs, `< 15`-line `2`-option user trade-off fork, and open `HOLD` / User-Gate status (noting only the user resolves an open `HOLD`). |

## 3. Pre-Dispatch Linter Check (`E19`, `E23`, `P4`)

Run `check_spec.py --strict` on every drafted `R0` ballot, `R1` reveal/diff ballot, and collected tally report before sending bridge notices (`0` errors and `0` warnings required):

```bash
/usr/bin/python3 -I -B ~/AI-management/general/tools/handover-lint/check_spec.py --strict <drafted-ballot-or-tally.md>
```

<a id="exact-assent"></a>

## 4. Checking exact assent for actions

The collector prepares this for all brands when a vote could lead to an operational change. Ordinary
review comments and direct user orders need no extra file. Keep using the existing ballot, original
voter returns and stance-free receipts. See [Point 7](../../rules/reviewer-vote-independence/The_Reviewer_Vote_Independence_Rule.md#exact-assent).

Insert one unindented JSON line in the frozen R0 ballot. The roster must match the full eligible list.
IDs start with an ASCII letter or digit and may also contain dots, underscores and hyphens. Keep
action text on one line. Here the two actions can be carried out independently.

```text
Vote-Scope: {"voters":["lee","sam"],"actions":{"A":"Retire session sut-17 after job 81 is handed off","B":"Keep session sut-29"}}
```

Publish the R0 ballot digest with the dispatch. Each voter writes one such line in their own return,
in addition to their reasoning. Replace the example digest with the original ballot digest even in R1.
Here Lee accepts B and leaves A undecided. Use an empty array for no exact matches.

```text
Vote-Assent: {"ballot":"<R0 ballot SHA-256>","round":"R1","voter":"lee","yes":["B"]}
```

Only **after verified reveal**, read the applicable returns. Compare markers against the prose, evidence,
holds and verified sender for each receipt. Use the latest applicable version per voter. Pass the frozen
ballot digest and the original receipt digests. Never regenerate pins from the files under test. For a
carried item use R0. For a disputed item use R1 throughout. Omit missing or ineligible returns from the
command and report why. The frozen denominator stays intact.

```bash
/usr/bin/python3 -I -B ~/AI-management/general/rules/reviewer-vote-independence/check_unanimity.py \
  --ballot "$ballot_sha" "$ballot_path" --round R1 --action A \
  --vote lee "$lee_sha" "$lee_path" --vote sam "$sam_sha" "$sam_path"
```

Run once per action before reporting unanimity and again before relying on it. Exit 0 means every
eligible voter marked this exact ID. Exit 1 means incomplete support. Exit 2 means an invalid input,
changed file or action outside scope. The checker reads local files and counts only. It cannot verify
sender identity, interpret prose, detect a later instruction or authorize execution. Resolve conflicts
against the originals and keep the affected action pending.
