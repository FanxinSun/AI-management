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

## 2. Territory Isolation & Append/Retire-Only Structured Ledgers (`E5`, `E20`, `P15`, `¬D5`, `+G6`)

- **One working ledger per role:** Keep builder/executor logs, read-only data-probe ledgers, and independent auditor ledgers in separate role-owned files so parallel sessions never clobber each other's state or pollute another role's action queue.
- **Strictly append/retire-only (`E5`, `P15`):** Never delete, renumber, or compact away numbered items when reorganizing any ledger, probe table, or decision log. Retain every historical entry with an explicit status (`OPEN`, `SOLVED`, `RETIRED`, `SUPERSEDED BY <ID>`), tag cross-entry resolutions parenthetically (e.g., `E4.10 (resolving E1.24)`), and place a concise live summary index at the top or bottom without erasing the historical rows.
- **Sequential step creation — never mix `DONE` and `NOT YET` (`E20`, `+G6`):**
  - When a closed plan step requires follow-up tuning or an unexpected fix, **mint the next sequential sub-plan step** (preserving increase-only `PLAN.md` history) rather than reopening a `DONE` step into an ambiguous half-`DONE` / half-`NOT YET` state.
  - Fence each executor handover to a clear single step/scope, and isolate git/housekeeping cleanups from scientific/algorithmic changes.

## 3. Token-Silent Relays & Host/Sibling Self-Reliance (`E36`, `P28`, `P33`, `¬D4`, `+G6`)

- **Zero idle polling (`P28`) & `[NO-REPLY]` silence:** Managers set zero polling timers on themselves (`P28`). When an incoming bridge broadcast or notice explicitly states `[NO-REPLY]` or `"no reply needed"`, apply any required rule/tool check locally (`E35`) and send **zero** `"ACK"` message back over `send_to_tty` unless blocked or reporting a defect — saving tokens and avoiding interruption of the sender's active turn.
- **Exhaust host planes & sibling knowledge before asking the user (`E36`, `P33`):** Before claiming a host, mount, browser, cloud, or environment step needs manual user intervention, check every non-interactive control plane on the machine (e.g., elevated Windows `powershell.exe -NoProfile </dev/null` alongside WSL2 Linux, `colab-acct`, `chrome-ai --slot 1|2`, `gcp-cpu-ctl`) and check whether a sibling session/guide in `~/AI-management` has already solved that exact host pattern.

## 4. Approval-Blind Cross-Brand Peer Audit (`E21`, `E31`, `P5`, `+G6`)

- At major scientific, statistical, or release checkpoints — or whenever a single thread stagnates across two tuning rounds (`P14`) — commission a read-only **cross-brand** audit session (on an `audit`-tier model per `E31`/`P26`, writing to its own watermarked audit ledger).
- **Approval-blind evaluation:** Brief the auditor on the raw files, primary specification, and claims to test — **without** priming it that "the builder/user already approved this." Prior conversational agreement in the builder thread carries zero weight against independent primary-source re-derivation (`P5`).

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
