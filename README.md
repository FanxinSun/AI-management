# AI-management

Tools, regulations, rules, templates, and configuration guides for multi-agent CLI coordination, cross-session terminal control, and CLI UI customisations for **Antigravity (`agy`)**, **Claude Code**, **Codex**, and **Gemini**.

---

## Why Let Your AI Read & Install This Repo?

Having your AI agent (or team of agents) read and install this repository fundamentally upgrades how autonomous AI sessions behave on your machine. Instead of isolated, unpredictable, and hallucination-prone agents, you get a disciplined, interconnected, and production-ready multi-agent engineering environment:

### 1. Hallucination-Free, Disciplined Agent Execution
* **Zero Make-Up (E1)**: Every number, metric, path, error, and quoted line must come directly from real tool output or files. Agents are barred from inventing facts or guessing file states.
* **Strict Plan Adherence (E2, E5)**: Agents follow ordered handover plans step-by-step. They cannot silently alter specifications, delete user code, or take unauthorized shortcuts.
* **Anti-Regression & Independent Verification (E4, E8)**: Work already verified is strictly preserved. Every test and check must be capable of failing on an independent source rather than trivially validating against a copy of itself.
* **Copy-Paste Ready Deliverables (E14)**: Whenever manual user execution is required, agents must provide the exact, full runnable command at the very end of their response.

### 2. Autonomous Cross-Terminal Multi-Agent Collaboration (`send_to_tty`)
* **Breaks Agent Silos**: Enables agents running across different terminal tabs or multiplexers (Windows Terminal, tmux, macOS Terminal) to message each other, dispatch work, and coordinate complex pipelines.
* **Manager-Executor Workflows**: Planners and managers can orchestrate specialized worker agents (runners, auditors, preparers) and receive completion signals automatically via `send_to_tty reply "<status>"`.
* **Collision-Free Terminal Injection**: Built-in dialog and state detectors check whether the target session is at an idle prompt or awaiting interactive user input before sending keystrokes, preventing corrupted sessions.

### 3. Automated Guardrails & Quality Assurance
* **Interactive Picker Blocker**: Intercepts fragile TUI selection prompts (`AskUserQuestion`), forcing verifiable plain-text approvals with clear provenance trails.
* **Numerical & Code Hygiene**: Hooks refuse edits introducing `1 - cdf` floating-point precision loss in statistical functions (enforcing `.sf`) and prevent brittle hardcoded `python3.X` site-packages paths.
* **Pre-Flight Spec Linter (`check_spec.py`)**: Automatically detects vague handover contracts, missing CLI flags, and formatting drift before handovers are executed.
* **Repository Safety (E11, E12)**: Strictly gates git push operations and protects unowned/third-party repositories from unauthorized modifications.

### 4. Production-Grade Templates & UI Telemetry
* **Standardized Download Dashboard**: Provides a battle-tested threaded downloader (`fetch_dst.py` + `download_wrapper.sh`) with in-place live redraws, `<100`-col layout, HTTP Range resumption, and POSIX exit codes.
* **Live Terminal Telemetry**: Adds Claude-style statusline pills (`[WORKING]` / `[STOPPED]`), color badges (`/color`), and live braille tab spinners for `agy`, alongside the distraction-free `codex-focus` style bundle for Codex.
* **Host Friction Fixes**: Bundles out-of-the-box fixes for fast WSL2 screenshot clipboard pasting (~80–115 ms), keyboard remapping, chassis lighting, and socket starvation.

### 5. Turnkey Installation
Running `./install-all.sh` configures hooks, skills, and `$PATH` utilities across all supported agent CLIs on your system in seconds.

---

## Repository Organization

The repository is organized at the top level by **target AI brand** (`general/`, `claude/`, `agy/`, `codex/`), **`workflow/`** (cross-brand proactive engineering, statistical, visual-QA, briefing, and multi-agent playbooks + checklists distilled from empirical user–agent debate sweeps), **`fix/`** (host/hardware/WSL fixes), the **`viz/`** submodule (the viz kit, a repository of its own) and `assets/` (images for this README), and subdivided by **usage category** (`regulations/`, `rules/`, `templates/`, `guides/`, `tools/`, `hooks/`, `skills/`, `playbooks/`, `checklists/`, `style/`, `custom-build/`), with **one case per folder**.

---

## 1. General (All AI Brands Applicable) — `general/`

Terminal and native Codex orders share verified sender attribution, handover checks and a receipt ledger.
Worker locks reject reserved models, low audit effort, above-ceiling normal executors, conflicting seat markers
and unverified post-switch state. Preserve authorized restrictions. On agy a confirmed reserved parent cannot
pass its model through `invoke_subagent` inheritance. Stop reminders use completion and active wakeup evidence.
See the [team seat rule](general/rules/team-seat-locks/The_Team_Seat_Lock_Rule.md) for limits, including Gemini CLI.

### Regulations (`general/regulations/`)
* **[Executor Regulations](general/regulations/executor-regulations/The_Executor_Regulations.md)**  
  Strict rules for `agy`, Codex, Claude Code, and Gemini CLI sessions acting as executors (no made-up facts, primary-source grounding with zero AI self-citation, apply given lists exactly, append/retire-only ledgers, child-tree cleanup, non-interactive host control-plane exhaustion `E36`, universal plot/table gate `E37`, sentence-1 answers & cold-reader briefings `E38`, swift single-tab web-form execution `E39`, mandatory project-start `small`/`medium`/`large` organizational chart & on-demand roster adjustment `E40`/`P37`, independent review & sealed multi-reviewer commit-reveal votes `E41`/`P38`), and rules for the manager who orders them; the agent profiles and the incident history are in [`Executor_Regulations_History.md`](general/regulations/executor-regulations/Executor_Regulations_History.md). Every rule has one ID (A and B in the Regulations, E and P in the short forms; since 2026-12-03), and `check_spec.py --rules` keeps the copies in step. The rules bind the seat, whatever the brand: [`EXECUTOR_RULES_BLOCK.md`](general/regulations/executor-regulations/EXECUTOR_RULES_BLOCK.md) for the executor and [`PLANNER_RULES_BLOCK.md`](general/regulations/executor-regulations/PLANNER_RULES_BLOCK.md) for the planner are installed for agy, Codex, Claude Code, and Gemini CLI by [`install-executor-rules.sh`](general/regulations/executor-regulations/install-executor-rules.sh), and [`HANDOVER_RULES.md`](general/regulations/executor-regulations/HANDOVER_RULES.md), built from the executor block by `build_handover_block.py`, is the block to paste into a handover.
* **[Others' Repositories Regulation](general/regulations/others-repositories/The_Others_Repositories_Regulation.md)**  
  Set by the user on 2026-11-17: without the user's direct approval, no modification, merge, or pull request on a repository (or repo-like resource) that the user does not own.
* **[Real-Case Sample Upload Regulation](general/regulations/real-case-sample-upload/The_Real_Case_Sample_Upload_Regulation.md)**  
  Set by the user on 2026-12-02: every AI session across machines has the standing obligation to assist collecting and uploading AI-draft + owner-feedback cases into `FanxinSun/ownvoice-real-cases` following `AGENT_SUBMISSION_GUIDE.md` (with explicit owner approval and no raw prose leaks into public repos or bridge messages).

### Rules (`general/rules/`)
* **[Mandatory Repo-Read & Download UI Rule](general/rules/mandatory-repo-read/The_Mandatory_Repo_Read_Rule.md)**  
  Set by the user on 2026-11-24: every brand new session (at startup) and every resumed/old unacknowledged session MUST read `~/AI-management` rules before working. In Claude Code a hook records the reads and refuses other tools until every file on [`reading-list.txt`](general/rules/mandatory-repo-read/reading-list.txt) is read; for agy and Codex [`ack-rules.sh`](general/rules/mandatory-repo-read/ack-rules.sh) checks the reads in the session's own log ([`ack_reads.py`](general/rules/mandatory-repo-read/ack_reads.py)) and refuses an acknowledgment while a file is unread. Also enforces copying/adapting `general/templates/download-ui/` for all user-run download scripts.
* **[Regular Remote Push Rule](general/rules/regular-remote-push/The_Regular_Remote_Push_Rule.md)**  
  Set by the user on 2026-11-23: all user-owned projects with a git repo must push to the remote regularly (at milestones and whenever blocked) with descriptive commit messages and up-to-date in-repo status files.
* **[Multi-Agent Coordination & Dispatch Rules](general/rules/multi-agent-dispatch/MULTI_AGENT_DISPATCH_RULES.md)**  
  Hard dispatch gate: review dispatch to Claude Code is strictly gated until both Manager and Executor sessions have finished working (both in `[STOPPED]` state).
* **[Project Planning Rule](general/rules/project-planning/The_Project_Planning_Rule.md)**  
  Set by the user on 2026-09-23: a project has one and only one `PLAN.md`, one `PLAN_lane<N>.md` per lane, sub-plan files that are each a single execution step, and one execution order per plan. Every AI agent works from the same plan files; a takeover from another agent starts with a snapshot push and edits increase-only. Checked by `check_spec.py --plan-layout`.
* **[Brand Neutrality Rule](general/rules/brand-neutrality/The_Brand_Neutrality_Rule.md)**  
  Set by the user on 2026-11-26: an agent treats every AI brand's content (transcripts, histories, caches, handovers, and what is written about an agent) by one standard, its own brand included. Each brand's store is read the way it is keyed, with [`ai_content_inventory.py`](general/rules/brand-neutrality/ai_content_inventory.py); a report has a line for every brand.
* **[Script Delivery Rule](general/rules/script-delivery/The_Script_Delivery_Rule.md)**  
  Set by the user on 2026-11-27: a script the user will run is built by copying the templates; a claim about its format needs [`check_frame.py`](general/rules/script-delivery/check_frame.py) run on captures of its screen taken on the path the user's run takes; only a script sends a script's lines; a run counts only when the user started it on a script the user has not objected to; and while the user is correcting a script, the project waits.
* **[Team Seat Lock Rule](general/rules/team-seat-locks/The_Team_Seat_Lock_Rule.md)**  
  Set by the user on 2026-12-06 (bridge policy gates made advisory-only on 2026-12-23): hard locks for the manager/executor team, for every brand. A session's seat is read from its name (Manager, Router, Committee, MoC, CEO, CTO or Planner; Audit; Runner; Executor). An audit runs above the normal executor's tier and a runner below it (the bridge warns on stderr rather than blocking sends between any two sessions); a manager-seated session is refused runs, builds, installs and background jobs, and every timer or repeated check on itself; an executor is kept from stopping silently on an unanswered order. Engine, table and report: [`seat_lock.py`](general/tools/seat-lock/seat_lock.py), [`seat-tiers.tsv`](general/tools/seat-lock/seat-tiers.tsv), `seat-lock check`.
* **[User's Words Rule](general/rules/user-words/The_Users_Words_Rule.md)**  
  Requested by the user on 2026-12-07, after a planner and its sessions had kept adding to a one-sentence order through several corrections: the user's words are the order, and nothing is added to them unseen. A handover opens with the user's words, copied by [`user_words.py`](general/rules/user-words/user_words.py) from every brand's prompt history, and lists under "Beyond the user's words" whatever it adds; an order states no result in advance; a correction is applied to every instance of its kind; "done" is said against the last state the user accepted, from the difference list of [`changed_paths.py`](general/rules/user-words/changed_paths.py). `check_spec.py` fails direct linting on a handover without the words or the label, while the bridge emits an advisory warning (exit 0).
* **[Act-On-It Rule](general/rules/act-on-it/The_Act_On_It_Rule.md)**  
  Requested by the user on 2026-12-08, after a review session acknowledged a relayed viz update without applying it, lost the user's setup in a compaction, opened figures in the tab where the user types, and asked the user to confirm the obvious next step: an update is applied with its own checks in the same turn; after a compaction, where the user views output and what the user has ruled come from the transcript and [`user_words.py`](general/rules/user-words/user_words.py), not from the summary; output goes where the user looks (`showfig --target-pid`); and the next step within the user's words is done, not offered. The Stop hooks of agy, Claude Code and Codex keep a session going once when its reply ends on such an offer ([`seat_lock.py`](general/tools/seat-lock/seat_lock.py), `offer_reason`). Short forms E35 and P32.
* **[Reviewer Vote Independence Rule](general/rules/reviewer-vote-independence/The_Reviewer_Vote_Independence_Rule.md)** —
  Set by the user on 2026-12-16 and ratified `3 / 3` across `Codex`, `agy`, and `Claude` Workflow MoCs (`CS-006`): whenever two or more peer reviewer seats vote or give independent positions (including frozen-draft assessments, excluding sequential single-auditor `P5` intake), open `R0` sealed with neutral frozen inputs, private nonced `.partial` -> atomic-rename ballots, stance-free `[NOTICE] [R0 SEALED <voter> sha256=<64-hex> path=<file>]` receipts (bare `[R0 SEALED ...]` for assigned `audit` replies), pre-reveal voter + clerk isolation, simultaneous digest-verified `[R0 REVEAL]`, and an immutable `(item, voter, version)` `R0` table (`check`: `own`, `peer-method`, `text-diff`, `none`). Every independent review return (single `audit` returns included) supports its verdict and supplies exact replacement wording/repair `(a)` or primary blocker + reopening test `(b)` on every objection, `HOLD`, or rejected option; votes clear no `HOLD` and grant zero User Gates. Short forms E41 and P38.

### Templates (`general/templates/`)
* **[Download UI Template](general/templates/download-ui/README.md)**  
  Mandatory parallel threaded download interface: [`fetch_dst.py`](general/templates/download-ui/fetch_dst.py) and [`download_wrapper.sh`](general/templates/download-ui/download_wrapper.sh) with in-place dashboard redraw, `<100`-col narrow layout, `status` mode, HTTP Range resume (and byte ranges on parallel connections), verification, `caffeinate`-safe single-instance guard, and exit codes `0`/`1`/`2`/`3`. Since 2026-11-27 it is built from e7's downloader, with the dashboard the user merged row by row from e6's and e7's (guide §7).
* **[Chunked Pipeline Template](general/templates/chunked-pipeline/README.md)**  
  The AI-free all-in-one split script (2026-11-27), built from e7's: [`all_in_one.sh`](general/templates/chunked-pipeline/all_in_one.sh), [`pipe.py`](general/templates/chunked-pipeline/pipe.py), [`download_one.sh`](general/templates/chunked-pipeline/download_one.sh), [`run_logged.py`](general/templates/chunked-pipeline/run_logged.py) and [`verify_download.py`](general/templates/chunked-pipeline/verify_download.py). File by file it runs the download, the logged jobs, the keep until the manager accepts the file, and the logged deletion, with one bridge line per file; at the end of a split come the report and the nudge. It first matched e7's own driver exactly; its format is now the one the user merged row by row from e6's and e7's (guide §7).
* **[Independent Review & Sealed Vote Templates](general/templates/independent-review-vote/README.md)** —
  Canonical templates backing [`The_Reviewer_Vote_Independence_Rule.md`](general/rules/reviewer-vote-independence/The_Reviewer_Vote_Independence_Rule.md) (`E41`/`P38`): [`sealed_r0_ballot_template.md`](general/templates/independent-review-vote/sealed_r0_ballot_template.md), [`r1_diff_synthesis_template.md`](general/templates/independent-review-vote/r1_diff_synthesis_template.md), and [`user_prompt_templates.md`](general/templates/independent-review-vote/user_prompt_templates.md), copied automatically by the receiving `MoC`/collector whenever the user asks in plain words for an independent review or multi-reviewer vote.

### Tools (`general/tools/`)
* **[Agent Bridge (`send_to_tty.sh`)](general/tools/agent-bridge/send_to_tty.sh)**  
  Cross-session terminal relay (`send_to_tty.sh` + [`conin_inject.ps1`](general/tools/agent-bridge/conin_inject.ps1) + [`install-agent-bridge-tool.sh`](general/tools/agent-bridge/install-agent-bridge-tool.sh)) for sending prompts, `--raw` slash commands, and replies across `agy`, Claude Code, Codex, and Gemini tabs on macOS, WSL2/Windows Terminal, and Linux/tmux, with pre-send Claude JSONL + console (`CONOUT$`/`history`/`tmux`) dialog guards. Per the user's 2026-12-23 ruling, the three bridge policy gates (the dispatch gate to `claude`, the seat gate, and the handover gate of [The User's Words Rule](general/rules/user-words/The_Users_Words_Rule.md)) are advisory-only (`exit 0`, stderr warnings).
* **[Seat Locks (`seat-lock`)](general/tools/seat-lock/seat_lock.py)**  
  The engine behind [The Team Seat Lock Rule](general/rules/team-seat-locks/The_Team_Seat_Lock_Rule.md): one standard-library script that decides for the Claude Code, agy and Codex hooks and for the bridge's dispatch gate (`hook`, `gate`, `check`, `seat`, `classify`, `--selftest`), with the per-brand order of models and efforts in [`seat-tiers.tsv`](general/tools/seat-lock/seat-tiers.tsv). Installed to `~/.local/bin/seat-lock` by [`install-seat-lock.sh`](general/tools/seat-lock/install-seat-lock.sh); [`verify_doc_claims.py`](general/tools/seat-lock/verify_doc_claims.py) checks the rule document's claims against the code.
* **[Handover & Statistical Spec Linter (`check_spec.py`)](general/tools/handover-lint/README.md)**  
  Pre-flight checker for handovers, sub-plans, review replies, and statistical scripts: catches placeholder `"contract is exact"` specs lacking CLI flags, retired paths, `(Recommended)` picker approval patterns, Addendum/header drift, `1 - cdf` float64 tail cancellation (any distribution), hardcoded `python3.<N>` site-packages paths, `.splitlines()`, and plan files outside the layout of the Project Planning Rule (`--plan-layout`). Since 2026-12-07 also the form of handovers and reports under [The User's Words Rule](general/rules/user-words/The_Users_Words_Rule.md) (`USER_WORDS_MISSING`, `BEYOND_WORDS_MISSING`, `USER_QUOTE_NOT_FOUND`, `USER_CLAIM_UNQUOTED`, `BEYOND_HANDOVER_MISSING`, `USER_WORDS_NONE`), and `--gate-message` for the bridge's handover gate. <!-- handover-lint: allow -->
* **[Figure Side-Pane Viewer (`showfig`)](general/tools/showfig/README.md)**  
  Displays saved `.png`/`.jpg` figures in a Windows Terminal Sixel side pane (`--here`, `--inline`, `--sixel` fallbacks; `Pillow` + `NumPy`), installed via [`install-showfig.sh`](general/tools/showfig/install-showfig.sh) to `~/.local/bin/showfig` and all agent skill directories (Claude Code, Codex, `agy`, `~/.agents/skills`).
* **[Direct-Answer Sidebar (`showreply`)](general/tools/showreply/README.md)**  
  Both answer and figure sidebars wait until you return to the target tab. AI-management sessions never open the sidebar. In other projects, MoC, Committee, and Council sessions show only answers to direct user requests and pending user decisions or approvals. [`install-showreply.sh`](general/tools/showreply/install-showreply.sh) installs the Windows Terminal sidebar at `~/.local/bin/showreply` and updates the agent skills.
* **[Colab → Drive Remote Fetcher (`colab-drive-fetch`)](general/tools/colab-drive-fetch/README.md)**  
  Breaks multi-TB URL manifests into `<= 650 GiB` daily batches (`plan`) and executes resumable remote downloads inside a Colab CPU VM straight to `gdrive:` (`run` / `status`) with SHA-256 + `rclone lsjson` checks and rolling 24 h quota tracking, installed via [`install-colab-drive-fetch.sh`](general/tools/colab-drive-fetch/install-colab-drive-fetch.sh) to `~/.local/bin/colab-drive-fetch` and all agent skill directories.

### Guides (`general/guides/`)
* **[Chunked Download–Process–Delete Pipeline Guide](general/guides/chunked-pipeline-workflow/CHUNKED_PIPELINE_GUIDE.md)**  
  AI-free chunked/split pipeline pattern (from E6 & E7): bounded-disk download → verify → skim/process → independent check → logged deletion → report → bridge nudge/watch loop, standardized exit codes, gates, and field lessons.
* **[Planner-Executor Multi-Agent Operation Guide](general/guides/planner-executor-conduct/PLANNER_EXECUTOR_OPERATION_GUIDE.md)**  
  Operational guide for running 1 Planner (`committee`) + 4 specialized Executors (`tree`, `prep`, `runner`, `audit`): role boundaries, immutable snapshots, precision/audit controls, model/effort tiering, quota pause & relocation, and live failure recovery.
* **[How to Control Agent Sessions (macOS)](general/guides/agent-control-macos/How_to_Control_Agent_Sessions_macOS.md)**  
  Terminal.app AppleScript injection, conversation memory, relay correction, model/effort switching, and manual Codex resume after usage limits.
* **[How to Control Agent Sessions (WSL / Linux)](general/guides/agent-control-wsl/How_to_Control_Agent_Sessions_WSL.md)**  
  Windows Terminal console input injection, `tmux send-keys`, the dialog guard, session titles and model switching. Host fixes (clipboard paste, keyboard, Codex `app-server` socket) are in `fix/`.
* **[Muse CLI Local WSL2 Connection Guide](general/guides/muse-cli-wsl/MUSE_CLI_WSL_GUIDE.md)**  
  WSL2 installation (`muse-cli`), zero-interruption background Windows Chrome `NetworkService` memory cookie sync (`sync_muse_cookies_wsl.sh`), token lifecycle, and agent-safe commands.
* **[Google Colab Dual-Account & Drive Local Control Guide](general/guides/colab-local-control/COLAB_LOCAL_CONTROL.md)**  
  Drive Google Colab GPU runtimes (`T4`, `L4`, `A100`, `H100`) and Google Drive CLI (`gdrive`) from the terminal across **both** active Google AI subscriptions (`200 USD` primary + `100 USD` secondary) via isolated `colab-acct` profiles (`probe`/`lottery`), session lifecycle, non-interactive execution (`colab exec`), Drive mounting, and cross-brand `colab-cli` skill.
* **[Google Cloud HPC CPU Onboarding & Co-Execution Guide](general/guides/gcp-hpc-cpu-onboarding/GCP_HPC_CPU_ONBOARDING_GUIDE.md)**  
  Colab CPU vs. Zen 5 desktop vs. GCP `H4D`/`C4D`, `$0`-upfront Developer Program credit onboarding (avoiding the `$5` Prepay trap), dual-account quota probing (`gcp-cpu-ctl status`/`quotas`), SKU exclusions, WSL2 multi-profile CDP human–agent break-down workflow, and cross-brand `gcp-cpu-compute` skill installer ([`install-gcp-cpu-skill.sh`](general/guides/gcp-hpc-cpu-onboarding/install-gcp-cpu-skill.sh)).
* **[Poe.com CLI Local WSL2 Connection Guide](general/guides/poe-cli-wsl/POE_CLI_WSL_GUIDE.md)**  
  Drive Poe.com models (Claude-Fable-5.1, Claude 3.5/4.5, Gemini 3.8/4 Flash, Grok, GPT) from the terminal via points-billed execution on the user's Poe account, zero-interruption background Windows Chrome cookie sync (`sync_poe_cookies_wsl.sh`), and cross-brand `poe-cli` skill.
* **[macOS iMessage & chat.db Automation Guide](general/guides/macos-messages-automation/MACOS_MESSAGES_AUTOMATION_GUIDE.md)**  
  Reading `chat.db`, multi-image consecutive message split handling, avoiding `imagent` TCC sandbox denials, bypassing broken Sequoia AppleScript `send file`, native pasteboard compose, and rigorous delivery verification.
* **[Independent Review & Sealed Multi-Reviewer Vote User Guide](general/guides/independent-review-vote/USER_GUIDE_INDEPENDENT_REVIEW_AND_VOTE.md)** —
  Concise user guide for `E41`/`P38` (`CS-006`): type plain everyday words in an existing `MoC` tab (`Div-A/B MoC`, `MoC-T/S`, or `MoC-1`) and let the receiving `MoC` auto-draft the pinned `R0` ballot from `general/templates/independent-review-vote/sealed_r0_ballot_template.md`, plus `4` copy-paste plain-word prompts and `5` habits that keep reviews truly blind and constructive.

---

## 2. Claude Code Only — `claude/`

* **Rules (`claude/rules/`)**:
  * **[The 10 Years Rule](claude/rules/ten-years-retention/The_10_Years_Rule.md)**: Keep Claude Code session transcripts for 10 years (`"cleanupPeriodDays": 3650`).
  * **[The Ultracode Rule](claude/rules/ultracode-workflow/The_Ultracode_Rule.md)**: Self-started dynamic workflows with lower-effort subagents (`CLAUDE_md_section5.md`, `install-ultracode-rule.sh`).
  * **[The Claude Thought-Chain & Guardrail Rule](claude/rules/thought-chain-rigor/The_Claude_Thought_Chain_Rule.md)**: Plain-text approvals with provenance audits, consumer-first/binary-first checks, concrete CLI contracts, float64/bounds numerical hygiene, and Supervisor seat boundaries (`CLAUDE_md_section6.md`).
* **Hooks (`claude/hooks/`)**:
  * [`agent-bridge/`](claude/hooks/agent-bridge/install-claude-bridge-hook.sh): Injects agent-bridge instructions into Claude Code sessions/subagents (`CLAUDE_md_section4.md`).
  * [`rules-gate/`](claude/hooks/rules-gate/install-claude-rules-gate-hook.sh): Enforces the mandatory `~/AI-management` repo read (rewritten 2026-11-25): `PostToolUse` records which files of [`reading-list.txt`](general/rules/mandatory-repo-read/reading-list.txt) a session read whole, by content; `PreToolUse` refuses its other tools until all are read; after a commit only the changed files are asked for.
  * [`claude-guardrails/`](claude/hooks/claude-guardrails/install-claude-guardrails-hook.sh): Blocks `AskUserQuestion` pickers, refuses an edit of a `.py` file that adds a `1 - cdf` upper tail or a hardcoded `python3.X` path (comments, docstrings, `1 - cdf` strings, and hunks/lines that already had it are left alone), and injects the T1–T5 thought-chain summary.
  * [`seat-lock/`](claude/hooks/seat-lock/install-claude-seat-lock-hook.sh): The Team Seat Lock Rule's hook (2026-12-06): `PreToolUse` refuses a manager-seated session's timers (`ScheduleWakeup`, `CronCreate`, the `loop` and `schedule` skills, `Monitor`, sleep loops) and its runs, builds, installs and background jobs; `Stop` keeps a session from stopping silently on an unanswered order. Subagents are left alone. The installer leaves entries the user took out as they are (`--rewire` is the user's).
* **Skills (`claude/skills/`)**:
  * [`agent-bridge/SKILL.md`](claude/skills/agent-bridge/SKILL.md): Claude Code skill for cross-agent terminal messaging.

---

## 3. Antigravity CLI (`agy`) Only — `agy/`

* **Rules (`agy/rules/`)**:
  * **[The `agy` Model Tier & Single-Model Executor Setup Rule](agy/rules/model-tier-setup/The_Agy_Model_Tier_Rule.md)**: Set by the user on 2026-12-05: always run `agy` executors on an explicit single model (never dual-pass `Orchestrator` or `Carbon`, which is reserved for the Committee/MoC/Planner; `Carbon > Neon > Hydrogen`) — `gemini-4-hydrogen-high` for normal executors and `gemini-4-neon-high` (or `medium`) for audit/verifier executors.
* **Tools (`agy/tools/`)**:
  * **[Statusline & Tab Animation](agy/tools/statusline/README.md)**: `statusline.py`, `color.py`, and `/color` skill for Claude-style `[WORKING]` / `[STOPPED]` pills, colored session badges, and live terminal tab braille spinners.
  * **[agy `/resume` paths](agy/tools/agy-resume-paths/README.md)**: `patch_agy_resume_paths.py` makes agy's `/resume` group headers show folder paths (`/mnt/c/Users/ROG`, `~`, `~/Papers`) instead of the last folder name; one agy build only, refuses otherwise.
* **Hooks (`agy/hooks/`)**:
  * [`rules-gate/`](agy/hooks/rules-gate/install-agy-rules-gate-hook.sh): Enforces the mandatory `~/AI-management` repo-read gate in `~/.gemini/config/hooks.json` (`SessionStart` + `PreInvocation`). Since 2026-11-27 it lists the files a session has still to read and records the acknowledgment by itself when the session's own log holds them all.
  * [`seat-lock/`](agy/hooks/seat-lock/install-agy-seat-lock-hook.sh): The Team Seat Lock Rule's hook (2026-12-06) in `~/.gemini/config/hooks.json`: `PreToolUse` on `run_command|schedule|invoke_subagent` and `Stop`. The installer proves the hook in the real agy before it wires it or replaces a live one ([`prove-agy-seat-lock-hook.sh`](agy/hooks/seat-lock/prove-agy-seat-lock-hook.sh): two print-mode sessions in a temporary folder), leaves an entry the user took out as it is (`--rewire` is the user's), and updates an installed status line, which records each session's live title, state and model for the locks.
* **Skills (`agy/skills/`)**:
  * [`cross-agent-bridge/`](agy/skills/cross-agent-bridge/SKILL.md): `agy` skill + [`install-cross-agent-bridge.sh`](agy/skills/cross-agent-bridge/install-cross-agent-bridge.sh).

---

## 4. Codex Only — `codex/`

* **Style (`codex/style/codex-focus/`)**:
  * **[Codex Focus Style Bundle](codex/style/codex-focus/README.md)**: Portable `[tui]` appearance (`tui-settings.toml`, `themes/codex-focus.tmTheme`, `install-codex-style.sh`).
* **Custom Build (`codex/custom-build/`)**:
  * **[Full Codex Custom Build](codex/custom-build/README.md)**: Pinned 0.154.0 source patch (`source/`), reproducible build/package/rollback scripts (`tooling/`), portable launcher (`launcher/`), session helpers (`session-helpers/`), and [`PLAN.md`](codex/custom-build/PLAN.md).
* **Hooks (`codex/hooks/`)**:
  * [`seat-lock/`](codex/hooks/seat-lock/install-codex-seat-lock-hook.sh): The Team Seat Lock Rule's hook (2026-12-06). The installer writes the hook script outside `~/.codex`; `--wire` adds it to the guarded `~/.codex/hooks.json` and is run by the user, who then trusts it in Codex's `/hooks`.
* **Skills (`codex/skills/`)**:
  * [`agent-bridge/`](codex/skills/agent-bridge/SKILL.md): Codex skill + [`install-agent-bridge.sh`](codex/skills/agent-bridge/install-agent-bridge.sh).

---

## 5. Host & Hardware Fixes — `fix/`

* **[WSL Screenshot Clipboard Bridge (`wsl-clipboard`)](fix/wsl-clipboard/README.md)**: Native Win32/GDI+ `wl-paste` drop-in for WSL2 (~80–115 ms).
* **[NuPhy Air96 Keyboard Remap (`nuphy-air96`)](fix/nuphy-air96/README.md)**: PowerToys Keyboard Manager remap & registry setup for volume and Snipping Tool.
* **[ASUS Aura Sync Box Fan LEDs (`asus-aura-fans`)](fix/asus-aura-fans/README.md)**: CLI tool (`set-fan-leds.sh` / `set-fan-leds.ps1`) for chassis ARGB dimming.
* **[Samsung Odyssey G8 (`samsung-odyssey-g8`)](fix/samsung-odyssey-g8/README.md)**: Display configuration, VSS auditing, and Night Light / Iris triage.
* **[Codex `app-server` Socket Starvation (`codex-app-server-socket`)](fix/codex-app-server-socket/README.md)**: "workspace routing discovery timed out" when a supervisor floods the Codex socket; diagnosis and fix.
* **[Dedicated Chrome AI Control (`chrome-remote-control`)](fix/chrome-remote-control/README.md)**: Permanent zero-prompt multi-slot CDP Chrome profiles (`~/.local/bin/chrome-ai` slot `1` port `9223` `...\RemoteControl` and `--slot 2` port `9224` `...\RemoteControl-2`, persistently signed in per Google AI account, `chrome-ai-watch`, and `chrome-ai-form` for `<3s` single-tab web-form inspection/filling under `E39`/`P36`) with Windows shortcuts (`Chrome (AI Control).lnk`, `Chrome (AI Control 2).lnk`). AI agents must probe/attach across these dedicated slots rather than regular Chrome (`User Data` / port `9222`), avoiding `"Allow remote debugging?"` prompts.

## 6. Project Visualization Kit — `viz/` (a git submodule)

* **[viz](viz/README.md)**: lets any AI agent visualize the project it works in: each quantity against its expectation and against the previous run, what is blocked, and the few decisions that only the user can take, in plain words. It is its own public repository, [FanxinSun/viz](https://github.com/FanxinSun/viz): `git submodule update --init viz` fetches it into a clone of this repository, and `viz guide` lists its instructions.
* **A project's viz is managed by a separate session.** Set by the user on 2026-11-30, verbatim: "the viz should be generally managed in a separate ai session, the project should NOT mix viz and project's canonical plans together, especially the project Committee should NOT manage the viz part". A project's viz session works only in the project's `viz/` folder, which is a git repository of its own. No step of viz enters the project's plan, and the project's Committee, manager and executor never manage it. The kit is developed in its own repository, under its own plan (`viz/plan/PLAN.md`).

---

## 7. Proactive Engineering, Analytical & Multi-Agent Playbooks — `workflow/`

* **[`workflow/`](workflow/README.md)** (added 2026-12-15 from `51` empirical multi-agent debate episodes across `sPHENIX` and `odl20Lite`, extended by the separate 36-session `CS-003`/`CS-005` Vessel Noise fleet audits, `CS-004` speed benchmark, and `CS-006` multi-reviewer vote-independence audit): task-phase playbooks ([`01-data-and-code-grounding.md`](workflow/playbooks/01-data-and-code-grounding.md) through [`07-project-organizational-charts.md`](workflow/playbooks/07-project-organizational-charts.md)), fast pre-delivery gates ([`pre-plot-delivery.md`](workflow/checklists/pre-plot-delivery.md), [`pre-seal-and-handoff.md`](workflow/checklists/pre-seal-and-handoff.md), [`pre-briefing-and-reply.md`](workflow/checklists/pre-briefing-and-reply.md)), empirical case-study provenance ([`workflow/case-studies/README.md`](workflow/case-studies/README.md)), and the cross-brand `workflow-playbook` skill ([`install-workflow-skill.sh`](workflow/skills/workflow-playbook/install-workflow-skill.sh)) installed across `agy`, `Claude Code`, `Codex`, `Gemini CLI`, and `~/.agents/skills/`. Included in [`reading-list.txt`](general/rules/mandatory-repo-read/reading-list.txt) (`E17`) so reading `workflow/` is mandatory for every session (only changed files require re-reading after updates), while whether and how strictly to apply individual `workflow/` playbook tactics remains the agent's judgment call by task fit (unlike Category I regulations and rules outside `workflow/`, which bind unconditionally).
  The `CS-007` two-lead Medium-fleet governance and blind-review audit extends these playbooks with wave handoffs, independent release checks and checklist `S9`.

---

## Quick Start

### Install All Portable Tools, Skills & Hooks

```bash
git submodule update --init viz   # the viz kit (section 6), a submodule
./install-all.sh
./general/regulations/executor-regulations/install-executor-rules.sh
```

### Agent Bridge (`general/tools/agent-bridge/send_to_tty.sh`)

```bash
# List all running agent sessions across tabs
general/tools/agent-bridge/send_to_tty.sh --list

# Register a human-readable name for your current session
general/tools/agent-bridge/send_to_tty.sh --register reviewer

# Send a prompt to another agent session by name or kind:pid
general/tools/agent-bridge/send_to_tty.sh reviewer "Please review report.md"
general/tools/agent-bridge/send_to_tty.sh agy:8410 "Analyze recent logs"

# Reply straight back to whoever last messaged you
general/tools/agent-bridge/send_to_tty.sh reply "[AGY-FEEDBACK] All checks passed"
```

---

## Buy me a coffee

AI-management is free and open-source. If it has been useful to you, you are warmly welcome to support its continued development with a coffee. There is no obligation at all—your interest, feedback, and use of the project already mean a great deal. Thank you.

### [☕ **Buy me a coffee**](https://buymeacoffee.com/fanxinsun)

If Buy Me a Coffee is not convenient, [Alipay](assets/alipay.jpg) is also available (打开支付宝，扫一扫). Thank you for helping this work continue.

---

## Repository Structure

```text
├── README.md
├── install-all.sh
├── assets/
│   └── alipay.jpg
├── general/
│   ├── regulations/
│   │   ├── executor-regulations/      # The_Executor_Regulations.md, Executor_Regulations_History.md, EXECUTOR_RULES_BLOCK.md, PLANNER_RULES_BLOCK.md, HANDOVER_RULES.md, build_handover_block.py, installer
│   │   ├── others-repositories/       # The_Others_Repositories_Regulation.md
│   │   └── real-case-sample-upload/   # The_Real_Case_Sample_Upload_Regulation.md
│   ├── rules/
│   │   ├── act-on-it/                 # The_Act_On_It_Rule.md, CLAUDE_md_section15.md
│   │   ├── brand-neutrality/          # The_Brand_Neutrality_Rule.md, ai_content_inventory.py, CLAUDE_md_section10.md
│   │   ├── mandatory-repo-read/       # The_Mandatory_Repo_Read_Rule.md, ack-rules.sh, ack_reads.py, reading-list.txt
│   │   ├── multi-agent-dispatch/      # MULTI_AGENT_DISPATCH_RULES.md
│   │   ├── project-planning/          # The_Project_Planning_Rule.md
│   │   ├── regular-remote-push/       # The_Regular_Remote_Push_Rule.md
│   │   ├── reviewer-vote-independence/# The_Reviewer_Vote_Independence_Rule.md
│   │   ├── script-delivery/           # The_Script_Delivery_Rule.md, check_frame.py, frame_test_server.py, fixtures/, CLAUDE_md_section11.md
│   │   ├── team-seat-locks/           # The_Team_Seat_Lock_Rule.md, CLAUDE_md_section13.md
│   │   └── user-words/                # The_Users_Words_Rule.md, user_words.py, changed_paths.py, CLAUDE_md_section14.md
│   ├── templates/
│   │   ├── chunked-pipeline/          # README.md, all_in_one.sh, pipe.py, download_one.sh, run_logged.py, verify_download.py
│   │   ├── download-ui/               # README.md, fetch_dst.py, download_wrapper.sh
│   │   └── independent-review-vote/   # README.md, sealed_r0_ballot_template.md, r1_diff_synthesis_template.md, user_prompt_templates.md
│   ├── tools/
│   │   ├── agent-bridge/              # send_to_tty.sh, conin_inject.ps1, install-agent-bridge-tool.sh
│   │   ├── colab-drive-fetch/         # colab_drive_fetch.py, vm_worker.py, SKILL.md, README.md, installer, tests
│   │   ├── handover-lint/             # check_spec.py, README.md
│   │   ├── seat-lock/                 # seat_lock.py, seat-tiers.tsv, install-seat-lock.sh, verify_doc_claims.py
│   │   ├── showfig/                   # showfig, SKILL.md, README.md, install-showfig.sh
│   │   └── showreply/                 # showreply, SKILL.md, README.md, install-showreply.sh, test_showreply.py
│   └── guides/
│       ├── agent-control-macos/       # How_to_Control_Agent_Sessions_macOS.md
│       ├── agent-control-wsl/         # How_to_Control_Agent_Sessions_WSL.md
│       ├── chunked-pipeline-workflow/ # CHUNKED_PIPELINE_GUIDE.md
│       ├── colab-local-control/       # COLAB_LOCAL_CONTROL.md, SKILL.md, colab-acct, install-colab-cli-skill.sh
│       ├── gcp-hpc-cpu-onboarding/    # GCP_HPC_CPU_ONBOARDING_GUIDE.md, SKILL.md, install-gcp-cpu-skill.sh
│       ├── independent-review-vote/   # USER_GUIDE_INDEPENDENT_REVIEW_AND_VOTE.md
│       ├── macos-messages-automation/ # MACOS_MESSAGES_AUTOMATION_GUIDE.md
│       ├── muse-cli-wsl/              # MUSE_CLI_WSL_GUIDE.md, sync_muse_cookies_wsl.sh
│       ├── planner-executor-conduct/  # PLANNER_EXECUTOR_OPERATION_GUIDE.md
│       └── poe-cli-wsl/               # POE_CLI_WSL_GUIDE.md, sync_poe_cookies_wsl.sh, SKILL.md, install-poe-cli-skill.sh
├── claude/
│   ├── rules/
│   │   ├── ten-years-retention/       # The_10_Years_Rule.md
│   │   ├── thought-chain-rigor/       # The_Claude_Thought_Chain_Rule.md, CLAUDE_md_section6.md
│   │   └── ultracode-workflow/        # The_Ultracode_Rule.md, CLAUDE_md_section5.md, install-ultracode-rule.sh
│   ├── hooks/
│   │   ├── agent-bridge/              # install-claude-bridge-hook.sh, CLAUDE_md_section4.md
│   │   ├── claude-guardrails/         # install-claude-guardrails-hook.sh
│   │   ├── rules-gate/                # install-claude-rules-gate-hook.sh
│   │   └── seat-lock/                 # install-claude-seat-lock-hook.sh
│   └── skills/
│       └── agent-bridge/              # SKILL.md
├── agy/
│   ├── rules/
│   │   └── model-tier-setup/          # The_Agy_Model_Tier_Rule.md
│   ├── tools/
│   │   ├── agy-resume-paths/          # README.md, patch_agy_resume_paths.py
│   │   └── statusline/                # README.md, statusline.py, color.py, skills/color/
│   ├── hooks/
│   │   ├── rules-gate/                # install-agy-rules-gate-hook.sh
│   │   └── seat-lock/                 # install-agy-seat-lock-hook.sh, prove-agy-seat-lock-hook.sh
│   └── skills/
│       └── cross-agent-bridge/        # SKILL.md, install-cross-agent-bridge.sh
├── codex/
│   ├── style/
│   │   └── codex-focus/               # README.md, install-codex-style.sh, style-manifest.toml, tui-settings.toml, themes/
│   ├── custom-build/                  # README.md, PLAN.md, launcher/, session-helpers/, source/, tooling/
│   ├── hooks/
│   │   └── seat-lock/                 # install-codex-seat-lock-hook.sh
│   └── skills/
│       └── agent-bridge/              # SKILL.md, install-agent-bridge.sh
├── fix/
│   ├── asus-aura-fans/                # README.md, set-fan-leds.ps1, set-fan-leds.sh
│   ├── chrome-remote-control/         # README.md, chrome-ai, chrome-ai-watch, chrome-ai-form, install-chrome-remote-control.sh
│   ├── codex-app-server-socket/       # README.md
│   ├── nuphy-air96/                   # README.md, apply-nuphy-air96-mappings.sh, default.json
│   ├── samsung-odyssey-g8/            # README.md, check-display.ps1, check-display.sh
│   └── wsl-clipboard/                 # README.md, install-wsl-clipboard.sh, wl-paste, wl-paste.cpp
├── workflow/                          # README.md, playbooks/01..07-*.md, checklists/*.md, case-studies/README.md, skills/workflow-playbook/
└── viz/                               # submodule FanxinSun/viz: README.md, bin/viz, vizkit/, docs/, skill/, install-viz.sh
```
