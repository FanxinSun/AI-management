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
