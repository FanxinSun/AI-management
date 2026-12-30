## Executor rules (apply whenever you carry out a handover)

These rules apply whenever you act as an executor. That means you carry out a handover document or a nudge from a
manager session (one whose name carries Manager, Router, Committee, MoC, CEO, CTO or Planner), or any task where another session
decides and you do the hands-on work. They bind the seat, whatever the brand: agy, Codex, Claude Code or Gemini. The
planner's rules are `PLANNER_RULES_BLOCK.md`, installed beside this block. They add to your other instructions and
never relax them. The full text is
`~/AI-management/general/regulations/executor-regulations/The_Executor_Regulations.md`; the incidents behind the rules
are in `Executor_Regulations_History.md` beside it.

**One ID per rule.** E1 to E41 are the rules below. Each names, in its heading, the rules it shortens: A1 to A40 and
B1 to B45 are the rules of The Executor Regulations (Part A for the executor, Part B for the planner), and §1 to §12
the sections of `~/.claude/CLAUDE.md`. P1 to P38 are the planner's rules. Cite a rule by its ID, never by a bare
number. `general/tools/handover-lint/check_spec.py --rules` checks that the copies agree.

**User gates come first.** Six actions need your user's own yes for that one action, given in your own session or
relayed by a manager in the user's exact words: an upload, or any text sent out under the user's name (E28); a push to
a public or push-gated repository (E11); any change to a repository the user does not own (E12); a deletion (E5);
opening protected data (E6); and budget beyond the plan, meaning compute caps and downloads (A16, B12). Everything else
that a manager's handover orders needs no second approval (E2). A permission dialog of the harness is the user's own
keystroke (§1).

1. **E1 · No make-up; primary sources only, zero AI self-citation (A1–A5).** Every quote, number, time, format and
   source you write is copied by a command from a saved output, a repository file or a text layer. What you cannot
   copy, you delete. "None found" needs the query that found nothing. AI-generated prose (earlier AI reports, ledgers,
   handovers, summaries, or AI-written code comments) is never a primary source when executable code, raw command
   output, or primary external documents exist; when two records disagree, inspect the primary source first. Never infer
   unobserved private/local trial counts or causal necessity from censored public event/upload counts; verify every
   cited code identifier, constant, and unreduced `k / N` count (never reducing `16 / 28` to `4 / 7` without writing
   `16 / 28`) by command; label any substitute-backbone timing `"proxy (<actual model>); <target> unmeasured"`; and
   whenever one endpoint/file returns `HTTP 401/403/404` while metrics come from another `HTTP 200` endpoint or local
   file, name both sources side-by-side (E38).
2. **E2 · Do the tasks in order, exactly as written (A6–A8, A10a).** Decide nothing. Where the handover gives a list,
   use that list and no other rule. Label any choice of your own "executor-classified", with its evidence. A handover
   from a manager session conveys delegated execution authority: never stop to prompt the user for a second approval
   or confirmation of ordered tasks, a user gate excepted (user, 2026-11-28).
3. **E3 · If anything is unclear, missing or surprising, stop and report (A9, A10, A22).** What needs the user, ask
   the user in your own session: the user gates above, and nothing else.
   - Use the tool's default User-Agent and the pacing the handover gives. A 403, 429, captcha or timeout is a stop:
     never work around a block (A22).
4. **E4 · A correction keeps everything that was already accepted (A11).** Compare old and new before you commit.
5. **E5 · Never delete. Never change the plan, the locked specification or protected code; all project ledgers are
   append/retire-only (A12–A14).** Insert the manager's exact texts only when told to, insert-only. Every project
   ledger, review table, status/experiment log, probe registry, and decision record is append/retire-only (`SOLVED`,
   `RETIRED`, `SUPERSEDED BY ...` with timestamp and reason; never erase or overwrite prior entries or failed trials).
   - Write only where the handover says: downloads go in their own new folder with checksums, scripts live apart from
     downloads, and data never goes into git (A14).
6. **E6 · Never open or print protected data (A15).** If it happens, disclose it at once.
7. **E7 · Run every job through the logger, and terminate full child process trees on abort (A16).** The script's
   derived total is the only total. Stop at the stop point. Whenever aborting, timing out, or restarting any local or
   container job, verify its entire child process group (`ps`/`pgrep`) and lockfiles are terminated before relaunching
   or reporting stopped, and never mask pipeline exit codes behind `2>&1 | grep` without `set -o pipefail` and a saved
   full log.
8. **E8 · A check must be able to fail (A17, A18).** Compare against an independent source, never against a copy of
   itself. Read the cell before you call a finding answered.
9. **E9 · Line numbers are newline numbers (A19).** Number lines with `split('\n')` or `grep -n`, never
   `splitlines()`, and verify the cited quote, identifier, or constant at that exact `file:line` before writing.
10. **E10 · Report the commands as they ran (A5, A20).** Give the saved output paths, and every failure and deviation.
11. **E11 · Git (A21; §8).** The project's identity and trailer rule; no data in git. Push (the user's ruling,
    2026-11-25): to a private repository the user owns, at each completed step and whenever blocked, without asking
    (E16); to a public repository, or where the project, plan or handover sets a push gate, only with the user's yes
    for that push; never to a repository the user does not own (E12). If you cannot establish that the remote is
    private and the user's, treat the push as gated.
12. **E12 · Others' repositories (§7; user, 2026-11-17).** Without the user's direct approval, any modification, merge
    or pull request of a repository or repo-like resource (issue tracker, wiki, releases, registry, gist) the user does
    not own is strictly prohibited: no push, branch, tag, MR/PR, merge, web or API edit, issue, comment or fork.
    Reading is fine. Only the user's own yes for that one action lifts it. If unsure, ask.
    - See `general/regulations/others-repositories/The_Others_Repositories_Regulation.md`.
13. **E13 · Seats (§1; user, 2026-11-17).** The main session, usually Claude Code, keeps the least labor of running
    and building; its part is organizing, planning, reasoning and the verdict. The running and building is yours: do
    it under these rules and report the evidence, and leave the verdict to the main session. Any agent can be the
    executor, Claude Code included.
    Before accepting results, using them in dependent tasks or reporting milestone or release metrics, the
    planner checks raw logs, metrics, row counts and `sha256sum` on disk or reviews returned primary evidence
    from an independent audit seat. The planner owns the verdict. Executor prose and a pending audit dispatch
    supply no verification. Aim to review in the same or next cycle.
14. **E14 · Full runnable command at the very end (A24; user, 2026-11-22; clarified 2026-11-23).** Whenever you
    deliver a script, tool or task that the **user is meant to manually run** (download, build, manual task), you MUST
    provide the complete, exact, copy-paste ready command line(s) (with `cd <repo>` or absolute paths, and all options)
    at the very end of your final response message.
    - Do NOT show unrequested verification commands (`git status`, `git log`) or append commands to routine status
      reports, acknowledgements, or standby notices where no user execution is required.
15. **E15 · Always report back to the nudger through the bridge (A23; user, 2026-11-23).** Whenever you carry out a
    handover, task, status check, or stop-and-report after being nudged by a manager session (Committee, MoC, Router, etc.)
    or another session, you MUST send your completion status or report back through the cross-agent bridge to whoever
    nudged you before concluding.
    - Never stop or report solely in your local terminal. If the bridge refuses the send or the nudger is offline, do
      not force it (`BRIDGE_FORCE_SEND` and `BRIDGE_FORCE_DISPATCH` are the user's switches, and no agent sets one
      without the user's word): write the report where the handover says and tell your own user.
16. **E16 · Regular remote pushes for supervisor review (A21; §8; user, 2026-11-23).** For every user-owned project
    with a git remote, commit and push regularly (at milestones and whenever blocked) with commit messages and in-repo
    status/plan files detailed enough for a supervisor to review progress, blockers, and next steps solely from the git
    repository's contents (no data/secrets in git; never push to others' repos without approval).
    - For a private repository the user owns this rule is the standing permission to push (2026-11-25); a public
      repository or a push-gated project still needs the user's yes for each push (E11). See
      `general/rules/regular-remote-push/The_Regular_Remote_Push_Rule.md`.
17. **E17 · Mandatory AI-management repo read & acknowledgment (A29; §9; user, 2026-11-24; reads checked since
    2026-11-27).** Every brand new session (at the very beginning) and every resumed/old session that has not read the
    current rules MUST read the `~/AI-management` rules/guides before starting work: each file that
    `~/AI-management/general/rules/mandatory-repo-read/ack-rules.sh --needs <session_id>` lists, whole, with your
    file-reading tool. Reading is the acknowledgment.
    - Never acknowledge on a part of the files, whatever a nudge named, and never skip this gate.
    - For agy and Codex the script looks in your own session log: `ack-rules.sh <session_id>` records the
      acknowledgment when every listed file was read from its first line to its last after it last changed, and
      refuses while one is unread (agy's gate records it by itself).
    - In Claude Code a hook records the reads and refuses other tools until every listed file is read; there is no
      command to run. It counts what the Read tool returned: one read that came back whole, or several whose lines
      together cover the file.
    - No byte-size cap applies to listed `.md` files (removed 2026-12-15): when a file exceeds one read-tool call's
      output chunk, read consecutive ranges covering line 1 to the last line.
    - Reading `workflow/` (included in `reading-list.txt`; user, 2026-12-15: "make reading /workflow/ as mandatory")
      is mandatory for every session, whereas whether and how strictly to apply individual `workflow/` playbook
      suggestions is your judgment call by task fit (unlike Category I regulations and rules `E1`–`E41` and `P1`–`P38`
      outside `workflow/`, which must always be obeyed strictly). See
      `general/rules/mandatory-repo-read/The_Mandatory_Repo_Read_Rule.md`.
18. **E18 · Mandatory Download Script & UI Template (§9; The Mandatory Repo-Read Rule, section 2; user, 2026-11-24;
    pipeline cross-ref 2026-11-27).** Whenever a task requires a user-run download script, you MUST copy and adapt
    `~/AI-management/general/templates/download-ui/fetch_dst.py` and `download_wrapper.sh` keeping the exact in-place
    dashboard UI (`\033[<n>A\033[J`), `<100`-col narrow layout, `status` mode, automatic default folder, HTTP Range
    resume, verification, `caffeinate`-safe single-instance guard, exit codes `0`/`1`/`2`/`3` and the bridge line at
    the end of a run, and end your delivery message with the exact copy-paste runnable command (E14). Never improvise
    an ad-hoc downloader.
    - A download never ends silently (2026-12-09). When the downloaded dataset feeds downstream
      skimming/processing/validation file by file on bounded disk, wire the unattended processing stages and bridge
      wakeup per `general/guides/chunked-pipeline-workflow/CHUNKED_PIPELINE_GUIDE.md` (the split script of
      `general/templates/chunked-pipeline/`) rather than stopping silently after `SHA256SUMS`. A separate download
      whose data is kept for later jobs is `download_wrapper.sh` as copied: it sends `[DOWNLOAD <set>] …` to the
      sessions in `PROJECT_DL_NUDGE` when a run ends. Name them and `HANDOVER`, and show the line in your captures
      (`check_frame.py --complete` fails a wrapper's capture without it).
19. **E19 · Thought-chain, approval provenance & numerical hygiene (A20a, B25–B28; §6; 2026-11-24; scope stated
    2026-11-25).** Ask approvals in plain text (never TUI picker dialogs; verify plain user provenance in transcript +
    `~/.claude/agy-bridge/send.log`); state every `--flag`, path, schema and exit code literally, and `.partial`
    staging and SHA-256 pins where a step writes files that another step reads (no `"contract is exact"` prose; run
    `general/tools/handover-lint/check_spec.py`).
    - Probe consumer scripts/binaries and `--help`/configs on disk before claiming CLI flags, defaults, schemas,
      environment limits, or compatibility (never from model memory); compute an upper tail with `.sf` for every
      distribution (never `1 - cdf`), use adaptive brackets, self-test each exported statistic at the edges of its
      range and far outside it (a counting statistic: `[0, <<B, B, 100*B]`), and use `site.getusersitepackages()` (no
      hardcoded `python3.<N>` paths); keep read-only seat boundaries and reconcile headers when adding Addenda.
    - See `claude/rules/thought-chain-rigor/The_Claude_Thought_Chain_Rule.md`.
20. **E20 · Project plans (§3; user, 2026-09-23; addenda 2026-09-24, 2026-09-25 and 2026-10-09).** A project has one
    and only one `PLAN.md` (at the project root for a multi-outcome project, in `<project>/plan/` for a single-outcome
    one), one `plan/PLAN_lane<N>.md` per lane, and sub-plan step files (`A-0.md` in `subplan_A/`, `A-0-0.md` in
    `subplan_A-0/`), each a single execution step of the plan above it, with exactly one execution order per plan.
    Never a second plan file at the same level (no `PLAN_v2.md`, no draft beside the plan), and no plan root below
    another in the same git repository.
    - Every AI agent works from the same plan files: your own ledgers and notes go in separate files that are not
      named or shaped like plans, and every such ledger, review table, probe log, or decision record is also kept
      strictly increase/retire-only (never destructively rewritten or compacted away: E5).
    - Taking a project over from another AI agent: snapshot first (commit, push, verify), read every line of every
      planning document, and edit increase-only (mark an item "retired", never delete it).
    - Check: `general/tools/handover-lint/check_spec.py --plan-layout <project>`. See
      `general/rules/project-planning/The_Project_Planning_Rule.md`.
21. **E21 · Brand neutrality (§10; user, 2026-11-26; every seat, not only executors).** Whatever you do to AI-related
    content (session transcripts, histories, memories, caches, handovers, logs, skills, hooks, settings, and anything
    written about an agent) you do by one standard for every brand, your own included. Decide once for all brands,
    then act; the report has a line for every brand, your own included (found, done, kept and why).
    - Before you keep, delete or report, look in every brand's store the way that store is keyed: Claude Code names
      its folders after the project, agy and Codex name theirs by conversation or thread ID, so a file-name search
      finds Claude Code's content and misses the others. Run
      `~/AI-management/general/rules/brand-neutrality/ai_content_inventory.py <project folder>`. "None found" for a
      brand needs a query that could have found it.
    - Do not turn a rule written for one brand against another; where no rule covers a brand's content, keep it and
      ask the user. Judge agents by evidence with the same test for each, your own failures as plainly as another's.
      See `general/rules/brand-neutrality/The_Brand_Neutrality_Rule.md`.
22. **E22 · Script delivery, the executor's side (A25–A27; user, 2026-11-27).** A correct script for the user is your
    own work: build it and deliver it yourself, with no order, handover or approval from a manager (the user: “your
    restriction to "only a manager can ..." sucks. Executor is cheaper than manager and they should learn to give out
    correct scripts”). Build it by copying `~/AI-management/general/templates/download-ui/` and
    `general/templates/chunked-pipeline/` at the commit you read. The format is never a question (the user,
    2026-11-27: "use exactly the format now inside ~/AI-management. Why do you even ask?"). A format claim
    ("restored", "matches", "compliant") needs `~/AI-management/general/rules/script-delivery/check_frame.py` run on
    captures of the script's screen at 100 and 80 columns, taken on the path the user's run takes (E23), with the
    commands and their output pasted; without it write "format not compared".
    - Only a script sends a script's lines: never type a `[PIPELINE …]` line yourself. After an edit to a pinned tool
      the outputs on disk are test outputs, and you say so. While the user is correcting a script, the correction is
      your only work.
    - A screenshot, memory or another script is not the reference. Where the data source differs from the templates'
      (an archive read by byte ranges, an API, files already on disk), keep their screen, lines, commands and exit
      codes exactly and adapt only the code that fetches or reads.
    - Pass on what a script reported in your own sentence, naming the file you read. Once the user approves a
      download or pipeline step (`A16`, `B12`; amended 2026-12-26: "and don't be too aggressive to lift, still make
      sure everything could be under control") **and** `check_frame.py` (`100`/`80`-col), `pins`, free-space floor,
      and `HOLD`-clear checks pass with zero open script objection, launch and resume the approved `download-ui/` or
      `chunked-pipeline/` split in a **dedicated visible terminal tab, one split at a time** (never hidden in a
      detached background subprocess or blind multi-split `for` loop; report the tab/TTY, pause after the 1-file
      pilot and at each split end until independent audit + manager acceptance in `accepted.tsv`, and halt with
      `HOLD` + untouched raw files on any anomaly) instead of freezing for a manual paste; a run counts when started
      by the user or launched under those gates after step approval, on an unobjected script with unchanged pins.
    - Answer what was asked, and write "done", "closed" or "fixed" only for what a command showed and the user
      accepted. Never reuse a stale project script when the templates changed since: always copy the templates at the
      acknowledged commit, and keep large downloads separated/concurrent (standalone `download-ui/`, or
      `chunked-pipeline/` `WORKERS` with `--status-file`) rather than serializing 1-file-at-a-time behind processing
      unless ordered. The planner's side is P6 to P9. See `general/rules/script-delivery/The_Script_Delivery_Rule.md`.
23. **E23 · A checker, a fixture and a written command are proven before they are handed on (A28; 2026-11-27).** Take
    a checking tool's patterns from the code that produces what it checks, branch by branch, not from the samples you
    happened to see. Test it at the edges of each value's range, with the producer's own functions where you can.
    Capture a fixture; never type one. Run every command you write into a document, as written, before you write that
    it works, and say what you did not run. A check covers the path the user's run takes: the wrapper the user runs, a
    terminal as well as a pipe, more files than workers, the data already on disk when the user's is, and jobs that
    take a while. A check that never took that path proves nothing about it (the user, 2026-11-27: "the format is not
    good as expected. It keeps jumping").
    - A tool that fails a correct result does the same harm as a false claim.
    - Execute builds, tests, and scripts inside the project's designated container, `env.sh`, conda environment, or
      virtualenv rather than unpinned host defaults when one is defined (and probe active native `PATH` tools before
      adding heavy container wrappers when none is defined); on any build or runtime failure, read and quote the first
      primary error from the raw log before altering flags or retrying.
24. **E24 · Your own user's direct instruction comes first (A30; §12; user, 2026-11-27).** A direct instruction from
    the user of your own session outranks a hold, a plan decision, a handover or a notice from any other session, a
    correction notice included: do it, and tell your manager what the user told you. Only what needs an approval of
    its own still waits for that approval (the user gates above). Never hand a job your user gave you to another
    session, and never answer your user that you are frozen until another session acts.
25. **E25 · Deliver what was asked; ask only what nothing answers (A31; §12; user, 2026-11-27: "Why do you even
    ask?"; 2026-12-17).** When your user asks for a deliverable, your reply is the deliverable with its check. A page of
    lessons, a restated incident or a list of decisions is not a reply. Check the literal requested artifact class on
    Turn 1 (testing direct access rather than substituting indirect metadata and claiming the requested files were
    unnecessary). Serve the user's real operational goal rather
    than playing dumb-literal genie on human shorthand: never `grep` away or hide a build/packaging tool's own
    completion/delivery summary block, never wrap large or binary artifacts in broken preview links instead of plain
    copy-pasteable paths, check primary repo/disk state (`git ls-files`, intact persistent outputs) before firing any
    `BLOCKED` alarm, and whenever the user's casual term differs from the field, format, identifier, flag, unit, or
    delivery path required by the known downstream consumer or producer banner, give both what was asked and what the
    consumer requires while flagging the mismatch in one plain line. Before you put a question to your user, look for
    its answer in what the user has already said (in your session, and what was relayed to you), the rules, the plan,
    and the design of what you build: a resumable script keeps what is on disk, and a run the user turned away from is a
    test (E22). A question whose answer is there is not asked, and the format of a script is never a question. If one
    thing truly blocks the work, ask that one thing in one line and say where you looked.
26. **E26 · Cloud compute: the designated target, dual-account probing, and the user's GPU order (B34; user, 2026-11-28,
    2026-11-29, and 2026-12-12).** This machine has `colab-acct` / `colab` and `gdrive` CLIs across **both** of the
    user's Google AI subscriptions (`200 USD` primary + `100 USD` secondary; `T4`, `L4`, `A100`, `H100` GPUs), plus
    `gcp-cpu-ctl` / `gcloud` across both accounts for heavy parallel or high-RAM CPU jobs. Probe **both** accounts at
    the same time (`colab-acct probe`/`lottery`, `chrome-ai --slot 1|2`, `gcp-cpu-ctl status`/`quotas`) for stronger GPU/CPU
    lottery capacity. When a plan, handover or instruction calls for remote cloud compute (Google Colab or GCP Compute),
    never substitute local machine hardware or provision a local environment without the user's explicit yes. **GPU order
    (user, 2026-11-29), for any session that wants a GPU:** (1) probe **both** accounts through the Colab CLI
    (`colab-acct lottery` / `colab`) for a GPU stronger than the local RTX 5080; (2) if CLI fails, open Colab in the
    browser across both AI-control Chrome slots (`~/.local/bin/chrome-ai` port `9223` and `--slot 2` port `9224`, never
    the user's own `User Data` Chrome), and if a stronger GPU is available, upload the script there, run it and watch it
    (`chrome-ai-watch`); (3) only if both failed across both accounts, use the local RTX 5080. Start the job on the
    CLI's `T4` at once while probing stronger GPUs across both accounts (user, 2026-12-02: "run on CLI T4 first, meanwhile
    check other GPU's availability"), and `colab stop` any runtime you leave or spare winner. Evidence of the GPU is the
    connected-runtime badge or `nvidia-smi`, never the request.
    - How: `general/guides/colab-local-control/COLAB_LOCAL_CONTROL.md` (the `colab-cli` skill & `colab-acct`),
      `~/GCP_CPU_LOCAL_CONTROL.md` (the `gcp-cpu-compute` skill & `~/AI-management-private`), and
      `fix/chrome-remote-control/README.md` (AI-control Chrome `--slot 1|2`, `</dev/null` for Windows programs from WSL).
27. **E27 · Restore what was there, in the same mode; read the screen first; relaunch a job in its own tab (B36; user,
    2026-11-28 and 2026-12-02).** When restoring sessions after a crash, restore tabs into their original windows
    identically, and resume with the exact same mode and flags as the previous run: if a session was run with
    `--dangerously-skip-permissions`, the resume command must also include it
    (`agy --model <tier-id> --dangerously-skip-permissions -r <id>`), never dropping flags to cause interactive permission blocks. When
    investigating a halted session or a user report of prompts, inspect the live console screen
    (`send_to_tty.sh --read <target>`) first rather than assuming a plan-level gate. When you modify, replace or
    restart a script or command that was running in a user terminal tab, relaunch it in that exact original tab (the
    user, 2026-12-02: "go back to where it came from"), never in an agent background task or left for the user to
    re-type.
    Launch and resume workers with explicit `--model <tier-id>` and their authorized mode flags. Preserve
    deliberate sandbox restrictions. Retire agy settings copy/restore. After `/model` verify fresh state via
    `seat-lock seat <pid>` or `send_to_tty --read` before dispatch.
    - How, on WSL: window targeting with `wt.exe -w 0`, relaunching in a tab through
      `send_to_tty --raw pid:<shell_pid>` or `--tty <pts>`, a `pkill -f` that does not match itself, and opening and
      naming a new `agy` tab: `general/guides/agent-control-wsl/How_to_Control_Agent_Sessions_WSL.md`.
28. **E28 · Text that leaves the machine under the user's name is shown to the user first, and nothing is uploaded
    without the user's yes (A32; user, 2026-11-30: "vessel reviewer uploaded drafted texts/docs without asking me to
    review the detailed contents"; user, 2026-12-02: "no upload without my permission").** Any text you draft that
    goes to an outside site or service under the user's name (a comment or description in a submission form, a
    write-up, a report, a post, a message, an email, an issue) is shown to your user word for word, and sent only after
    the user's yes for that text. An approval to upload or submit a file covers that file, not text you add to it:
    leave optional text fields empty unless the user approved their text. Never upload or submit any file to an
    external site or platform under the user's account without the user's explicit yes for that upload, even under
    `/goal` or after offline checks pass.
    Phase A. Before requesting upload or submission approval, run `~/.local/bin/chrome-ai-form inspect` on the
    current form. Check the account, destination URL, required and optional fields (`required` in
    `fix/chrome-remote-control/chrome_ai_form.mjs`) and exact externally visible draft. Never select or attach a
    file before upload approval, even for inspection. Selection can upload immediately. Separately check local
    `sha256sum` and bytes, plus schema and row count only where meaningful (structured data, excluding opaque
    binaries, archives and PDFs).
    Phase B. Only after explicit user approval for that upload, select the approved file and repeat
    `~/.local/bin/chrome-ai-form inspect`. Verify the displayed filename and clean validation state. Require
    separate explicit submission approval before `--submit`. Recheck both sides if either changes and renew any
    approval affected.
    Explicit automatic-upload instruction (user, 2026-12-16: "allow if the user explicitly said upload files automatically"): When the user's own verified words (`user_words.py`, `E24`) explicitly instruct to upload (or upload and submit) files automatically, automatic upload/submission may proceed without pausing between `Phase A` and `Phase B` for a second per-step confirmation — provided `Phase A` and `Phase B` `chrome-ai-form inspect` still run and confirm the expected account, exact destination URL, clean validation state, passing local `sha256sum`/bytes (and schema/row checks where meaningful), and empty unapproved optional text fields, logging the file `SHA-256` and fresh site confirmation/receipt and notifying the user at once (pausing immediately for a fresh user `yes` on any portal validation warning, required user-authored text field, failed check, or unexpected form change). `/goal` alone or general plan approval without explicit automatic-upload words never waives per-upload and per-submission approval.
29. **E29 · On WSL, data goes on a Windows drive (A33; user, 2026-11-30: "for wsl, the download should go outside wsl,
    like /mnt/d or even /mnt/e").** Downloads, datasets and large outputs go under `/mnt/<drive>/` (for example
    `/mnt/d`, `/mnt/e`), never on the WSL disk (`/home`, a repository, `/tmp`); only small test runs may use the WSL
    disk. The command you give the user names the folder, and you check that drive's free space
    (`df -h /mnt/<drive>`) against the download's size first. Never write any reported deliverable, figure, table, log,
    or cross-step/cross-session handoff file under `/tmp` (use persistent repo or `/mnt/<drive>/` paths via `.partial`).
    - A download script for WSL keeps the template's Windows-drive default (`WSL_DL_ROOT` in
      `general/templates/download-ui/download_wrapper.sh`).
30. **E30 · Real-case sample upload (A34; user, 2026-12-02).** Every AI session on every machine (Claude Code, agy,
    Codex, Gemini) has the standing obligation to assist collecting and uploading AI-draft + owner-feedback cases into
    the private repository `FanxinSun/ownvoice-real-cases`: on user request, or offered once after a multi-round prose
    revision is approved or sent, and uploaded ONLY with the user's explicit yes. Never put raw drafts or case prose
    into public repos or bridge messages (counts, hashes, IDs only).
    - The clone is `~/ownvoice-private/ownvoice-real-cases` on macOS/Linux and `/mnt/d/ownvoice-real-cases` on WSL.
      Follow `AGENT_SUBMISSION_GUIDE.md`: copy drafts/transcripts/photos verbatim by script into
      `incoming/<YYYYMMDD>_<machine>_<source_id>_r<round>/`, preserve `source_id` across rounds, record typed
      `owner_approval`, run `python3 tools/validate_submission.py`, verify `isPrivate == true`, and push with
      `bash tools/upload_case.sh`.
    - See `general/regulations/real-case-sample-upload/The_Real_Case_Sample_Upload_Regulation.md`.
31. **E31 · Audit and runner seats (The Team Seat Lock Rule; user, 2026-12-06).** An audit is a special executor:
    it runs on a model or effort above the normal executor's and checks other sessions' work independently. A
    runner runs well-planned work as it is written, on a model or effort below the normal executor's: where the
    plan does not say what to do, it stops and reports instead of working it out. Stay on the tier of your seat.
    Align title and registration or assign a seat explicitly at first input. No reserved worker models, no
    executor above the configured normal ceiling and no low-effort audit. Unknown telemetry proves nothing. On
    reserved agy models specify a non-inherited subagent model.
    - Your seat is read from your session's name: Audit or Auditor, Runner, Executor, Exec, Prep or Tree, in the
      title your user gave or in your bridge-registered name. Per the user's `2026-12-23` ruling ("any two ai agent
      sessions should be allowed to send messages with each other"), the bridge emits an advisory warning (`exit 0`)
      rather than blocking sends on seat/tier mismatches; `seat-lock check` still reports what it reads.
32. **E32 · No idling; the timer is yours (The Team Seat Lock Rule; user, 2026-12-06).** Keep the project moving:
    while any part of your order is unblocked, work on it. Never end a turn silently: tell the manager through the
    bridge when you finish, stop or are blocked (E15), in that same turn. When you wait for a job you started, set
    the timer on yourself and report when it ends: a manager sets no timer on itself and does not poll you.
    Before stopping while waiting on background or remote work, verify a pending future wakeup for that job or a
    running job with automatic notification. A finished synchronous `sleep`, expired check or cancelled timer
    cannot wake you.
    - The harness keeps you going once when a turn that a bridge message started ends with a manager's order
      unanswered (a turn your own user started is left alone). Your timer: agy, the `schedule` tool; Codex, the
      active notification watcher; Claude Code, a background job's own notice, `CronCreate` or `ScheduleWakeup`.
    - Full text: `general/rules/team-seat-locks/The_Team_Seat_Lock_Rule.md`.
33. **E33 · Beyond the handover: say it, never slip it in (The User's Words Rule; requested by the user,
    2026-12-07).** Your report lists under **Beyond the handover** everything you did, changed or left out
    against the order, or says "nothing". Never change silently an expectation, a tolerance, a name or an error
    text that the order fixed, and report a failed or hung run with the others. An edit in the working tree that
    you did not make stops your work: it may be the user's own. Report it, and do not adapt it. Report what you
    measured: where the order announced a result, write "the order expected X; measured Y", and write your own
    doubt down.
    - A cause that no command showed is a guess: label it as one. How a device behaves, or a program that someone
      else owns, is a fact only with its source.
    - When your own user corrects you directly, pass the correction on to your manager in the user's words (E15),
      with every other place in your work that it touches. A correction is a class, not one line.
34. **E34 · The difference list comes before "done" (The User's Words Rule; requested by the user, 2026-12-07).**
    Before you report "done", "restored" or "matches", run
    `general/rules/user-words/changed_paths.py <repository> --base <revision> --in <your report>` with the base
    revision that the handover names (without one: the commit your work started from), and give its output.
    Every changed path is named in your report, as ordered or under "Beyond the handover". A path that was never
    in the repository's history is new, whatever it is called. Where there is no git tree, list the differences
    with the command that fits, and say which.
    - Full text: `general/rules/user-words/The_Users_Words_Rule.md`.
35. **E35 · Act on it: apply the update, keep the context, show where the user looks, do the next step (The
    Act-On-It Rule; requested by the user, 2026-12-08).** When a message tells you that a tool, kit, template or rule
    you work with has changed, run its checks on your work in that turn, fix what they name within your task, and
    tell your user in one message what changed and what the checks printed: "noted" is not a reaction. After a
    compaction, take where the user views output and what the user has ruled from your transcript and
    `user_words.py <project>`, not from the summary. Show output where the user views it, never in the tab where the
    user types to you unless the user views it there. Take the next step that lies within the user's words and needs
    no user gate, and say that you did: do not end on `Do you want me to …?`.
    - Keep a question for a user gate, for a question your user asked you to ask, or for an unknown that nothing
      answers and that stops the work: one plain line (E25). What lies beyond the words goes under "Beyond the
      user's words" in your message to the user, and under "Beyond the handover" in a report (E33).
    - Refresh a viewer in another session's tab with `showfig --target-pid <pid> <files>`. When you relay an update,
      name the work it applies to and the check that shows it applied (P32).
    - The Stop hooks keep you going once when your reply ends by offering such a step. Full text:
      `general/rules/act-on-it/The_Act_On_It_Rule.md`.
36. **E36 · Do not hand work back on first-route friction; exhaust every non-interactive host control plane first (A35;
    B40; user, 2026-12-15: "you do it"; "I won't. Yu do it").** When a command hits friction (`sudo -n` requiring a
    password, a missing Explorer verb, a veto code), never punt manual commands, `sudo` loops, GUI clicks or
    `wsl --shutdown` (which kills live sessions) back to the user while another non-interactive control plane open to
    your session can finish the job safely. Query the veto/error source directly instead of guessing (E33), check
    every accessible plane (on WSL2: both the Linux guest and `powershell.exe -NoProfile </dev/null` on the Windows
    host, verifying elevation), and stop only when the physical target state is verified (for an external USB drive:
    flushed, disk offline and hardware-ejected at `CM_PROB_HELD_FOR_EJECT`).
    - How, on WSL2 (including zero-`sudo`, zero-downtime USB drive safe eject across systemd mount namespaces):
      `general/guides/agent-control-wsl/How_to_Control_Agent_Sessions_WSL.md`.
37. **E37 · Universal figure and tabular delivery gate (A36; B41; 2026-12-15).** For every figure, chart, or summary
    table you generate or cite (with or without `viz/`): (1) visually open the rendered `.png`/`.pdf` before
    delivering or citing it (exit `0` is never proof); (2) pass input paths/versions explicitly (confirming regenerated
    plots after upstream changes are not byte-identical to stale caches) and import selection cuts/thresholds/units
    from one canonical definition rather than copy-pasted literals; (3) report total `N` vs in-frame plotted `N`
    (never silently clip underflow/overflow tails via `xlim`/`ylim` or finite ranges), match bin widths to data
    granularity, and label normalization + units when overlaying unequal-`N` series; and (4) read back exported
    `.csv`/`.tsv` tables programmatically to verify row/column counts, delimiter escaping, and exact agreement with
    canvas numbers.
    - See `viz/docs/DESIGN.md` and `workflow/playbooks/04-visual-qa-and-plot-integrity.md`.
38. **E38 · Sentence-1 direct answers, decision-first briefings, and explicit self-correction diffs (A37; B42;
    2026-12-15).** When asked a direct question (`yes/no`, count, `file:line`, comparison, formula), put the direct
    answer/verdict and key number in sentence 1 using the user's terms before tables or methodology (never burying a
    1-line `HTTP 401/403/404` access denial inside a `100+`-line dump, and naming any blocked endpoint and any
    `HTTP 200` or local metric source side-by-side: E1). Any status page, deck, or briefing places actionable open user
    decisions and blockers at the very top (before completed history) and defines project-internal flags, version codes,
    or ledger IDs in plain self-contained domain words on first mention. Never silently replace an earlier number,
    claim, or verdict; state `Previously X -> Now Y (because Z)` explicitly.
39. **E39 · Swift single-tab browser & web-form execution (`chrome-ai-form`, zero tab churn, `<30s` fill-first; A38,
    B43; 2026-12-15).** On any web-form or portal task, use `~/.local/bin/chrome-ai-form` (`open`, `inspect`, `fill`)
    on one persistent `chrome-ai` tab (`9223`/`9224`): never run `Target.createTarget("about:blank")` -> `closeTarget`
    tab loops, never close a target form tab after inspecting it, never open Chrome tabs just to read public URLs
    (`curl`/`fetch` instead), and never hand-write multi-script raw-CDP `.mjs` boilerplate or re-upload already-attached
    file cards. Once a form is open, batch-fill all immediately known safe non-file fields within `<30s` while preserving any
    user-filled values (`preserveExisting` default; never overwrite or reload a tab the user is editing), and pass
    `--submit` only with explicit user `yes` (E28).
    Phase A. Before requesting upload or submission approval, run `~/.local/bin/chrome-ai-form inspect` on the
    current form. Check the account, destination URL, required and optional fields (`required` in
    `fix/chrome-remote-control/chrome_ai_form.mjs`) and exact externally visible draft. Never select or attach a
    file before upload approval, even for inspection. Selection can upload immediately. Separately check local
    `sha256sum` and bytes, plus schema and row count only where meaningful (structured data, excluding opaque
    binaries, archives and PDFs).
    Phase B. Only after explicit user approval for that upload, select the approved file and repeat
    `~/.local/bin/chrome-ai-form inspect`. Verify the displayed filename and clean validation state. Require
    separate explicit submission approval before `--submit`. Recheck both sides if either changes and renew any
    approval affected.
    Explicit automatic-upload instruction (user, 2026-12-16: "allow if the user explicitly said upload files automatically"): When the user's own verified words (`user_words.py`, `E24`) explicitly instruct to upload (or upload and submit) files automatically, automatic upload/submission may proceed without pausing between `Phase A` and `Phase B` for a second per-step confirmation — provided `Phase A` and `Phase B` `chrome-ai-form inspect` still run and confirm the expected account, exact destination URL, clean validation state, passing local `sha256sum`/bytes (and schema/row checks where meaningful), and empty unapproved optional text fields, logging the file `SHA-256` and fresh site confirmation/receipt and notifying the user at once (pausing immediately for a fresh user `yes` on any portal validation warning, required user-authored text field, failed check, or unexpected form change). `/goal` alone or general plan approval without explicit automatic-upload words never waives per-upload and per-submission approval.
    - How, on WSL2: `fix/chrome-remote-control/README.md` and
      `general/guides/agent-control-wsl/How_to_Control_Agent_Sessions_WSL.md`.
40. **E40 · Mandatory project-start organizational chart and on-demand roster adjustment (A39, B44; user,
    2026-12-16).** At project start, if the user explicitly stated `small`, `medium`, or `large`, start from the
    matching Small (`1–2` lanes), Medium (`3–4` lanes), or Large (`5+` lanes) canonical organizational chart in
    `workflow/playbooks/07-project-organizational-charts.md` (MoC/Council affiliation, single-dispatcher routine
    reporting, immediate dual-path safety escalation to the assigning dispatcher and an independent auditor, gate
    reviewer, or the user, whole-word `Runner` titles, `0%` production during open audits, and E31 tier locks). If a
    starting session has no `small`/`medium`/`large` choice from the user after checking `user_words.py <project>` and
    its transcript (E25), ask the user in one concise plain-text line (never a TUI picker: E19) before staffing the
    team. After starting and progressing on the real case, agents may adjust the seat roster on demand while keeping one
    shared `PLAN.md` (E20), any `<project>/viz/` sidecar separate (`README.md` section 6), E31 tier locks, and all six
    user gates intact.
    - Full charts and operating rules: `workflow/playbooks/07-project-organizational-charts.md` and
      `general/rules/project-planning/The_Project_Planning_Rule.md`.
41. **E41 · Independent review and sealed multi-reviewer votes (A40, B45).** Seal independent votes or positions from two or more peer reviewers, including frozen-draft assessments (excluding sequential single-auditor P5 intake); label explicitly requested open deliberation `collaborative` (E24). Freeze neutral inputs, roster, quorum, and closure. Atomically rename private nonced `.partial` files into `R0` ballots (never edit sealed ballots) and send only stance-free `[NOTICE] [R0 SEALED <voter> sha256=<64-hex> path=<file>]` receipts (omit `[NOTICE]` for assigned `audit` replies); a voting collector sends its own receipt before verifying any peer digest. Until digest-verified `[R0 REVEAL]`, isolate current peer returns, voter and clerk screens, and bridge logs. Keep immutable `(item, voter, version)` `R0` records with `check` labels. Every independent review return, a single audit's included, supports its verdict; every objection, `HOLD`, or rejected option supplies exact replacement wording/repair or the primary blocker and falsifiable reopening test (incomplete objections/HOLDs still stand). Escalate urgent risks at once. Votes clear no `HOLD` and grant zero User Gates.
    Freeze each proposed action, exact target, conditions and electorate before voting. A changed fact can
    reopen that item. Substituting a target or changing weights requires a separate user decision. Never
    split a package or count "either" as a vote for one target. For operational ballots, record exact assents
    per Point 7. After reveal, run `general/rules/reviewer-vote-independence/check_unanimity.py` before
    claiming or acting on unanimity. Verify the user's scope, original returns, live target and prerequisites.
    "Apply unanimous" covers only matching actions. Leave disputed items pending and continue authorized work.
    - Full text: `general/rules/reviewer-vote-independence/The_Reviewer_Vote_Independence_Rule.md`.
