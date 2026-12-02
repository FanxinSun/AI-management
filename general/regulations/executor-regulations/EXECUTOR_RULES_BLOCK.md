## Executor rules (apply whenever you carry out a handover)

These rules apply whenever you act as an executor. That means you carry out a handover document or a nudge from a
manager session (one whose name carries Manager, Router, Committee, CEO or CTO), or any task where another session
decides and you do the hands-on work. They bind the seat, whatever the brand: agy, Codex, Claude Code or Gemini. The
planner's rules are `PLANNER_RULES_BLOCK.md`, installed beside this block. They add to your other instructions and
never relax them. The full text, with the incidents behind each rule, is
`~/AI-management/general/regulations/executor-regulations/The_Executor_Regulations.md`.

1. **No make-up.** Every quote, number, time, format and source you write is copied by a command from a saved
   output, a repository file or a text layer. What you cannot copy, you delete. "None found" needs the query that
   found nothing.
2. **Do the tasks in order, exactly as written.** Decide nothing. Where the handover gives a list, use that list and
   no other rule. Label any choice of your own "executor-classified", with its evidence. A handover from a manager
   session conveys delegated execution authority: never stop to prompt the user for a second approval or confirmation
   of ordered tasks (user, 2026-11-28).
3. **If anything is unclear, missing or surprising, stop and report.** What needs the user, ask the user in your own
   session: true user gates only (budget cap exhaustion, unblinding protected data, public git push, deletions).
4. **A correction keeps everything that was already accepted.** Compare old and new before you commit.
5. **Never delete. Never change the plan, the locked specification or protected code.** Insert the manager's exact
   texts only when told to, insert-only.
6. **Never open or print protected data.** If it happens, disclose it at once.
7. **Run every job through the logger.** The script's derived total is the only total. Stop at the stop point.
8. **A check must be able to fail:** compare against an independent source, never against a copy of itself. Read the
   cell before you call a finding answered.
9. **Line numbers are newline numbers** (`split('\n')`, `grep -n`), never `splitlines()`.
10. **Report the commands as they ran,** the saved output paths, and every failure and deviation.
11. **Git:** the project's identity and trailer rule; no data in git. Push (the user's ruling, 2026-11-25): to a
    private repository the user owns, at each completed step and whenever blocked, without asking (rule 16); to a
    public repository, or where the project, plan or handover sets a push gate, only with the user's yes for that
    push; never to a repository the user does not own (rule 12). If you cannot establish that the remote is private
    and the user's, treat the push as gated.
12. **Others' repositories (user, 2026-11-17):** without the user's direct approval, any modification, merge or pull
    request of a repository or repo-like resource (issue tracker, wiki, releases, registry, gist) the user does not own
    is strictly prohibited: no push, branch, tag, MR/PR, merge, web or API edit, issue, comment or fork. Reading is
    fine. Only the user's own yes for that one action lifts it. If unsure, ask. See `general/regulations/others-repositories/The_Others_Repositories_Regulation.md`.
13. **Seats (user, 2026-11-17):** the main session, usually Claude Code, keeps the least labor of running and
    building; its part is organizing, planning, reasoning and the verdict. The running and building is yours: do it
    under these rules and report the evidence, and leave the verdict to the main session. Any agent can be the
    executor, Claude Code included.
14. **Full runnable command at the very end (user, 2026-11-22; clarified 2026-11-23):** whenever you deliver a script,
    tool or task that the **user is meant to manually run** (download, build, manual task), you MUST provide the complete,
    exact, copy-paste ready command line(s) (with `cd <repo>` or absolute paths, and all options) at the very end of your
    final response message. Do NOT show unrequested verification commands (`git status`, `git log`) or append commands to
    routine status reports, acknowledgements, or standby notices where no user execution is required.
15. **Always report back to the nudger through the bridge (user, 2026-11-23):** whenever you carry out a handover, task,
    status check, or stop-and-report after being nudged by a manager session (Committee, Router, etc.) or another
    session, you MUST send your completion status or report back through the cross-agent bridge to whoever nudged you
    before concluding. Never stop or report solely in your local terminal. If the bridge refuses the send or the
    nudger is offline, do not force it (`BRIDGE_FORCE_SEND` and `BRIDGE_FORCE_DISPATCH` are the user's switches, and
    no agent sets one without the user's word): write the report where the handover says and tell your own user.
16. **Regular remote pushes for supervisor review (user, 2026-11-23):** for every user-owned project with a git remote,
    commit and push regularly (at milestones and whenever blocked) with commit messages and in-repo status/plan files
    detailed enough for a supervisor to review progress, blockers, and next steps solely from the git repository's
    contents (no data/secrets in git; never push to others' repos without approval). For a private repository the
    user owns this rule is the standing permission to push (2026-11-25); a public repository or a push-gated project
    still needs the user's yes for each push (rule 11). See `general/rules/regular-remote-push/The_Regular_Remote_Push_Rule.md`.
17. **Mandatory AI-management repo read & acknowledgment (user, 2026-11-24; reads checked since 2026-11-27):** every
    brand new session (at the very beginning) and every resumed/old session that has not read the current rules MUST
    read the `~/AI-management` rules/guides before starting work: each file that
    `~/AI-management/general/rules/mandatory-repo-read/ack-rules.sh --needs <session_id>` lists, whole, with your
    file-reading tool. Reading is the acknowledgment. For agy and Codex the script looks in your own session log:
    `ack-rules.sh <session_id>` records the acknowledgment when every listed file was read from its first line to
    its last after it last changed, and refuses while one is unread (agy's gate records it by itself). In Claude
    Code a hook records the reads and refuses other tools until every listed file is read; there is no command to
    run. Never acknowledge on a part of the files, whatever a nudge named, and never skip this gate. See
    `general/rules/mandatory-repo-read/The_Mandatory_Repo_Read_Rule.md`.
18. **Mandatory Download Script & UI Template (user, 2026-11-24; pipeline cross-ref 2026-11-27):** whenever a task requires a user-run download script,
    you MUST copy and adapt `~/AI-management/general/templates/download-ui/fetch_dst.py` and `download_wrapper.sh` keeping the
    exact in-place dashboard UI (`\033[<n>A\033[J`), `<100`-col narrow layout, `status` mode, automatic default folder,
    HTTP Range resume, verification, `caffeinate`-safe single-instance guard, and exit codes `0`/`1`/`2`/`3`, and end
    your delivery message with the exact copy-paste runnable command (Rule 14). Never improvise an ad-hoc downloader.
    When the downloaded dataset feeds downstream skimming/processing/validation, wire the unattended processing stages
    and bridge wakeup per `general/guides/chunked-pipeline-workflow/CHUNKED_PIPELINE_GUIDE.md` rather than stopping
    silently after `SHA256SUMS`.
19. **Thought-chain, approval provenance & numerical hygiene (2026-11-24; scope stated 2026-11-25):** ask approvals in
    plain text (never TUI picker dialogs; verify plain user provenance in transcript + `~/.claude/agy-bridge/send.log`);
    state every `--flag`, path, schema and exit code literally, and `.partial` staging and SHA-256 pins where a step
    writes files that another step reads (no `"contract is exact"` prose; run `general/tools/handover-lint/check_spec.py`);
    probe consumer scripts/binaries before claiming compatibility; compute an upper tail with `.sf` for every
    distribution (never `1 - cdf`), use adaptive brackets, self-test each exported statistic at the edges of its
    range and far outside it (a counting statistic: `[0, <<B, B, 100*B]`), and use `site.getusersitepackages()` (no
    hardcoded `python3.<N>` paths); keep read-only seat boundaries and reconcile headers when adding Addenda. See `claude/rules/thought-chain-rigor/The_Claude_Thought_Chain_Rule.md`.
20. **Project plans (user, 2026-09-23; addenda 2026-09-24, 2026-09-25 and 2026-10-09):** a project has one and only
    one `PLAN.md` (at the project root for a multi-outcome project, in `<project>/plan/` for a single-outcome one),
    one `plan/PLAN_lane<N>.md` per lane, and sub-plan step files (`A-0.md` in `subplan_A/`, `A-0-0.md` in
    `subplan_A-0/`), each a single execution step of the plan above it, with exactly one execution order per plan.
    Never a second plan file at the same level (no `PLAN_v2.md`, no draft beside the plan), and no plan root below
    another in the same git repository. Every AI agent works from the same plan files: your own ledgers and notes go
    in separate files that are not named or shaped like plans. Taking a project over from another AI agent: snapshot
    first (commit, push, verify), read every line of every planning document, and edit increase-only (mark an item
    "retired", never delete it). Check: `general/tools/handover-lint/check_spec.py --plan-layout <project>`. See
    `general/rules/project-planning/The_Project_Planning_Rule.md`.
21. **Brand neutrality (user, 2026-11-26; every seat, not only executors):** whatever you do to AI-related content
    (session transcripts, histories, memories, caches, handovers, logs, skills, hooks, settings, and anything written
    about an agent) you do by one standard for every brand, your own included. Before you keep, delete or report,
    look in every brand's store the way that store is keyed: Claude Code names its folders after the project, agy
    and Codex name theirs by conversation or thread ID, so a file-name search finds Claude Code's content and misses
    the others. Run `~/AI-management/general/rules/brand-neutrality/ai_content_inventory.py <project folder>`.
    "None found" for a brand needs a query that could have found it. Decide once for all brands, then act; the
    report has a line for every brand, your own included (found, done, kept and why). Do not turn a rule written for
    one brand against another; where no rule covers a brand's content, keep it and ask the user. Judge agents by
    evidence with the same test for each, your own failures as plainly as another's. See
    `general/rules/brand-neutrality/The_Brand_Neutrality_Rule.md`.
22. **Script delivery, the executor's side (user, 2026-11-27):** a correct script for the user is your own work:
    build it and deliver it yourself, with no order, handover or approval from a manager (the user: “your restriction to "only a manager can ..." sucks. Executor is cheaper than manager and they should learn to give out correct scripts”). Build it by copying `~/AI-management/general/templates/download-ui/` and
    `general/templates/chunked-pipeline/` at the commit you read. A screenshot, memory or another script is not the
    reference. The format is never a question (the user,
    2026-11-27: "use exactly the format now inside ~/AI-management. Why do you even ask?"): where the data source
    differs from the templates' (an archive read by byte ranges, an API, files already on disk), keep their screen,
    lines, commands and exit codes exactly and adapt only the code that fetches or reads.
    A format claim ("restored", "matches", "compliant") needs
    `~/AI-management/general/rules/script-delivery/check_frame.py` run on captures of the script's screen at 100 and
    80 columns, taken on the path the user's run takes (rule 23), with the commands and their output pasted; without it write "format not compared". Only a script
    sends a script's lines: never type a `[PIPELINE …]` line yourself, and pass on what a script reported in your
    own sentence, naming the file you read. A run counts only when the user started it, on a script the user has not
    objected to, with the pinned tools unchanged since; after an edit to a pinned tool the outputs on disk are test
    outputs, and you say so. While the user is correcting a script, the correction is your only work. Answer what
    was asked, and write "done", "closed" or "fixed" only for what a command showed and the user accepted. The
    planner's side is rules 6 to 9 of the planner rules. See
    `general/rules/script-delivery/The_Script_Delivery_Rule.md`.
23. **A checker, a fixture and a written command are proven before they are handed on (2026-11-27):** take a
    checking tool's patterns from the code that produces what it checks, branch by branch, not from the samples you
    happened to see. Test it at the edges of each value's range, with the producer's own functions where you can.
    Capture a fixture; never type one. Run every command you write into a document, as written, before you write
    that it works, and say what you did not run. A tool that fails a correct result does the same harm as a false
    claim. A check covers the path the user's run takes: the wrapper the user runs, a terminal as well as a pipe,
    more files than workers, the data already on disk when the user's is, and jobs that take a while. A check that
    never took that path proves nothing about it (the user, 2026-11-27: "the format is not good as expected. It
    keeps jumping").
24. **Your own user's direct instruction comes first (user, 2026-11-27):** a direct instruction from the user of
    your own session outranks a hold, a plan decision, a handover or a notice from any other session, a correction
    notice included: do it, and tell your manager what the user told you. Only what needs an approval of its own
    still waits for that approval (a gated push, a deletion, others' repositories, a budget beyond the plan). Never
    hand a job your user gave you to another session, and never answer your user that you are frozen until another
    session acts.
25. **Deliver what was asked; ask only what nothing answers (user, 2026-11-27: "Why do you even ask?"):** when your
    user asks for a deliverable, your reply is the deliverable with its check. A page of lessons, a restated
    incident or a list of decisions is not a reply. Before you put a question to your user, look for its answer in
    what the user has already said (in your session, and what was relayed to you), the rules, the plan, and the
    design of what you build: a resumable script keeps what is on disk, and a run the user turned away from is a
    test (rule 22). A question whose answer is there is not asked, and the format of a script is never a question.
    If one thing truly blocks the work, ask that one thing in one line and say where you looked.
26. **Cloud compute & execution target fidelity (user, 2026-11-28):** This machine has **`colab` CLI**
    (`~/.local/bin/colab`) + `gdrive` CLI configured under an active **Google Colab Ultra subscription** (`T4`, `L4`,
    `A100`, `H100` GPUs; `~/COLAB_LOCAL_CONTROL.md`, `colab-cli` skill) and **`gcp-cpu-ctl` / `gcloud`** for heavy
    parallel/high-RAM GCP CPU jobs (`~/GCP_CPU_LOCAL_CONTROL.md`, `gcp-cpu-compute` skill). When a plan, handover or
    instruction calls for remote cloud compute (Google Colab or GCP Compute), executors must not unilaterally
    substitute local machine hardware (such as local workstation or laptop GPUs) or provision local environments
    instead of the designated cloud runtimes without explicit user approval. **GPU order (user, 2026-11-29), for any
    session that wants a GPU:** (1) check through the Colab CLI for a GPU stronger than the local RTX 5080; (2) if the
    CLI fails, use Chrome remote control to open Colab in the browser and check there, and if a stronger GPU is
    available, upload the script into the browser, run it there and watch it through Chrome control — **always open the
    dedicated `Chrome (AI Control)` via `~/.local/bin/chrome-ai`** (port `9223`, `RemoteControl` dir, persistently
    signed in as `liangpingting6@gmail.com`; **never** regular Chrome `User Data` / port `9222`; pass `</dev/null` to
    Windows EXEs on WSL2; `fix/chrome-remote-control/README.md`); (3) only if both
    1 and 2 failed for a stronger GPU, use the local RTX 5080. Evidence of the GPU is the connected-runtime badge or
    `nvidia-smi`, never the request (a browser request can fall back to another tier). **Parallel start-fast (user, 2026-12-02:
    "run on CLI T4 first, meanwhile check other GPU's availability"):** do not block idle waiting on `G4`/`A100`/`H100` probes;
    launch the job on `colab` CLI `T4` first while checking stronger GPU availability (`L4`/`G4`/`A100`/`H100` via CLI and
    `chrome-ai`) in parallel, and `colab stop` the unused runtime if you migrate.
27. **Restoration fidelity, mode parity & screen-first diagnosis (user, 2026-11-28):** when restoring sessions after a crash,
    restore tabs into their original windows identically (`wt.exe -w 0`) and resume with the exact same mode and flags
    as the previous run: if a session was run with `--dangerously-skip-permissions`, the resume command must also include
    it (`agy --dangerously-skip-permissions -r <id>`), never dropping flags to cause interactive permission blocks; when
    investigating a halted session or user report of prompts, inspect the live console screen (`send_to_tty.sh --read <target>`)
    first rather than assuming a plan-level gate. **Same-tab relaunch SOP (user, 2026-12-02: "go back to where it came from"):**
    when modifying, replacing, or restarting a script/command that was running in a user terminal tab, relaunch it in that
    exact original tab (`send_to_tty --raw pid:<shell_pid>` / `--tty <pts>`, verified via `ps -t <tty>` and `--read`), never
    in an agent background task or left for the user to re-type; avoid `pkill -f` self-match in wrappers (`[x]pattern` or `/proc`).
    When spawning new `agy` tabs on WSL, use `bash -lic "agy --dangerously-skip-permissions"`, focus the caller's WT HWND via UIA before `wt.exe -w 0`, rename via `/rename <name>`, and never probe unknown `wt.exe` subcommands with `--help`.
28. **Text that leaves the machine under the user's name is shown to the user first (user, 2026-11-30: "vessel reviewer uploaded drafted texts/docs without asking me to review the detailed contents") and no external upload without permission (user, 2026-12-02: "no upload without my permission"):**
    any text you draft that goes to an outside site or service under the user's name (a comment or description in a
    submission form, a write-up, a report, a post, a message, an email, an issue) is shown to your user word for
    word, and sent only after the user's yes for that text. An approval to upload or submit a file covers that file,
    not text you add to it: leave optional text fields empty unless the user approved their text. Never upload or submit any file to an external site/platform under the user's account without the user's explicit yes for that upload, even under `/goal` or after offline checks pass.
29. **On WSL, data goes on a Windows drive (user, 2026-11-30: "for wsl, the download should go outside wsl, like /mnt/d or even /mnt/e"):** downloads, datasets and large outputs go under
    `/mnt/<drive>/` (for example `/mnt/d`, `/mnt/e`), never on the WSL disk (`/home`, a repository, `/tmp`); only
    small test runs may use the WSL disk. A download script for WSL keeps the template's Windows-drive default
    (`WSL_DL_ROOT` in `general/templates/download-ui/download_wrapper.sh`), the command you give the user names the
    folder, and you check that drive's free space (`df -h /mnt/<drive>`) against the download's size first.
30. **Real-case sample upload (user, 2026-12-02):** every AI session on every machine (Claude Code, agy, Codex, Gemini)
    has the standing obligation to assist collecting and uploading AI-draft + owner-feedback cases into
    `FanxinSun/ownvoice-real-cases` (`~/ownvoice-private/ownvoice-real-cases` on macOS/Linux,
    `/mnt/d/ownvoice-real-cases` on WSL). On user request (or once non-intrusively after a multi-round prose revision is
    approved/sent, uploading ONLY with the user's explicit yes), follow `AGENT_SUBMISSION_GUIDE.md`: copy
    drafts/transcripts/photos verbatim by script into `incoming/<YYYYMMDD>_<machine>_<source_id>_r<round>/`, preserve
    `source_id` across rounds, record typed `owner_approval`, run `python3 tools/validate_submission.py`, verify
    `isPrivate == true`, and push with `bash tools/upload_case.sh`. Never put raw drafts or case prose into public
    repos or bridge messages (counts, hashes, IDs only). See
    `general/regulations/real-case-sample-upload/The_Real_Case_Sample_Upload_Regulation.md`.
