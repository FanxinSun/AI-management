# The Script Delivery Rule: the ordered format, the user's run, and nothing claimed before it

**Rule (set by the user on 2026-11-27), in the user's words:**

> all agy sessions about e2 project had a very serious hallucination this afternoon, they fail to give a script in
> ordered format, continue the project without the script run/done, and gave me random messages. Inspect by looking
> at their sessions, communicate with them directly, correct them in both hallucination and the script format

And, after those sessions had been corrected:

> Currently I don't care the progress or operation of e2, I'm asking you to fix those sessions, add
> regulations/instructions in the repo

And on whom the rule is for:

> 1. update the rules for agy to stop them in the future make the similar hallucinations
> 2. also update the rules for other AI brands to prevent
> 3. also record your two mistakes, install them for prevention
> 4. all the new discoveries and fixes are targeted for either planners or executors, no matter what AI brand they are

On the evening of the same day, an executor answered a request for the script with questions. The user's words to
that session (21:23:50 CST):

> 1. of course keep, from the beginning the script is resumable from any interruption. Why do you even ask?
> 2. why do yu even ask? e2_pipe_s234.sh was never completed running
> 3. use exactly the format now inside ~/AI-management. Why do you even ask?

And to the session that wrote this rule: "e2 executor agy still has strong hallucinations". Then, on whose work a
script is:

> your restriction to "only a manager can ..." sucks. Executor is cheaper than manager and they should learn to give
> out correct scripts

Later that evening the user ran the split built from the templates (22:57 CST):

> the format is not good as expected. It keeps jumping. I need a stable UI refresh itself, not keep on outputing;
> besides, [a frame of the screen] this part is confusing, the GROUPS always show 0B, RECORDS only show one file,
> while I always see the file is under processing, cannot see many files are being downloaded simultaneously

Amended on **2026-12-26** (after `e1 MoC agy` sat idle for 12 hours overnight waiting for the user to manually paste
`tools/all_in_one.sh slo` even though the user had already approved Step `7-4` with `1. ok`):

> e1 MoC agy session acts like a machine rather than an ai!
>
> "lift the manual-start restriction once you approve a download/pipeline step — so an executor/runner (or
> dedicated terminal tab) starts and runs approved download-ui / chunked-pipeline splits automatically (including
> resuming automatically after slo-pilot audit acceptance)" go this
>
> and don't be too aggressive to lift, still make sure everything could be under control

It binds the seat, whatever the brand: the executor who builds and reports, and the planner (the manager) who orders
and judges, in Claude Code, agy, Codex, Gemini and any other agent, on every machine. It adds to every other rule and
relaxes none.

The quotations are the rule. The sections below say how sessions apply it. Where they seem to differ from the
quotations, the quotations win, and in any doubt the session asks the user.

## What it covers

A **script the user will run**: a download, a pipeline, or any other command that a session hands to the user. The
rule says where the script's format comes from, what a session may say about the script, and what a project may do
before the user has run it.

## What it requires

1. **The format has one reference: the templates, at the commit you acknowledged.**
   - The reference is [`general/templates/download-ui/`](../../templates/download-ui/README.md) and
     [`general/templates/chunked-pipeline/`](../../templates/chunked-pipeline/README.md), their files and their
     READMEs, with §7 of the
     [pipeline guide](../../guides/chunked-pipeline-workflow/CHUNKED_PIPELINE_GUIDE.md).
   - A screenshot is not the reference. Neither is memory, another project's script, or an earlier script of your own.
   - Build the script by copying the templates' files, and change only what their READMEs name ("To reuse", "How to
     adapt it"). Do not draw a screen of your own.
   - The format is never a question (the user, 2026-11-27: "use exactly the format now inside ~/AI-management. Why
     do you even ask?"). Where the data source differs from the templates' (members of an archive read by byte
     ranges, an API, files already on disk), keep the templates' screen, lines, commands and exit codes exactly, and
     adapt only the code that fetches or reads. Do not make a format and call it the template's.
2. **A format claim needs a check that can fail.**
   - Before you write that a script has, keeps or restores the format, capture what it prints, piped (100 columns)
     and in a terminal of 80 columns. Run [`check_frame.py`](check_frame.py) on the captures. Paste the commands and
     their output into your message or report.
   - Capture it on the path the user's run takes:
     - through the wrapper the user runs, in a terminal as well as piped;
     - with more files than workers;
     - with the data already on disk when the user's is;
     - with jobs that take a while.
     A check that never took that path proves nothing about it (the user, that evening: "It keeps jumping").
   - The run that you capture must really download: a dry run and the pipeline's test modes draw no dashboard.
     ["How to capture"](#how-to-capture) gives the commands and a test server.
   - "Restored", "matches", "compliant" and "character-for-character" are format claims.
   - If you did not run the check, write "format not compared".
3. **Only a script sends a script's lines.**
   - No agent types a `[PIPELINE …]` line, or any other line in a script's format, into the bridge or into a
     message. An agent that passes on what a script reported writes its own sentence and names the file it read.
   - A manager that receives such a line reads two things before it acts. One is the sender in
     `~/.claude/agy-bridge/send.log` (`from=user@<tty>` from the dedicated visible terminal tab, or
     `from=<executor/runner>` if an executor/runner shell ran a small approved wrapper). The other — decisive in
     every case — is the matching record in the script's own primary files: its `status`, `nudges.tsv`, log
     (`pipeline.log` / `download.log`), `files.tsv` and `pins`.
4. **Controlled automatic launch and split-by-split progression once the user approves the step (amended 2026-12-26:
   "and don't be too aggressive to lift, still make sure everything could be under control").**
   - **Four pre-launch gates must all hold before any automatic start:** (a) explicit user approval on record
     (`user_words.py`, `A16`, `B12`) covering the step's files/bytes, target drive (`E29`), and any post-acceptance
     deletion (`E5`); (b) format and sandbox checks already passed (`100`-col + `80`-col `check_frame.py --complete`
     `0` findings, `--test` modes passed, `all_in_one.pins` verified unchanged, and zero open user objection on the
     script: point 5); (c) no `HOLD` file and free disk space above the required floor; and (d) single-instance lock
     clear (never run concurrent splits).
   - **Dedicated visible terminal tab only (never hidden background jobs):** Once those four gates hold, do not
     freeze waiting for a manual user paste — an executor or runner launches the approved `download-ui/` wrapper or
     `chunked-pipeline/` split in a **dedicated visible terminal tab** (never buried in a detached/headless agent
     background subprocess or manager session) so the live in-place dashboard stays visible to the user and `Ctrl-C`
     (`exit 130`) stops the entire process group at any instant, and reports the tab/TTY + active split to the user.
   - **One split per launch command — gated by independent audit at pilot, per-file deletion, and split end (never a
     blind `for s in ...` multi-split shell loop):**
     1. *Pilot gate (`<first-split>-pilot`):* Split 1 runs 1 pilot file alone (`WORKERS=1`) and pauses; resume
        `<first-split>` **only after** both the independent auditor and manager verify raw logs, outputs, checksums,
        and blinding and record `<first-split>-pilot` in `accepted.tsv`.
     2. *Per-file deletion gate (`accepted-files.tsv`):* Raw downloads stay on disk until the independent check
        passes per file.
     3. *Per-split boundary gate (`accepted.tsv`):* Launch one split at a time (`all_in_one.sh <split>`), advancing
        to the next split **only after** the independent auditor and manager verify the finished split's `report.md`,
        `files.tsv`, `deletions.tsv`, any `EMPTY_DUMP`/held files, and free disk space and record `<split>` in
        `accepted.tsv`.
     4. *Fail-closed `HOLD` on any anomaly:* On any pilot surprise, failed check, `403`/`429`, pin mismatch, unruled
        format/`EMPTY_DUMP` needing a plan/physics ruling, or disk-floor breach, write/keep `HOLD`, leave all
        raw/partial files untouched, launch **no** further split, and report to the user immediately. Manual user
        start/resume/stop remains respected at any time.
   - Pre-approval dry/smoke runs and runs that the user turned away from in order to correct the script are test
     runs, whatever they finished.
   - After an edit to a pinned tool, what is on disk is test output. Say so, and keep it apart from the next run. The
     tools and their pins at the audit must be those of the run's start.
5. **While the user is correcting a script, the project waits.** From the user's first objection to the script until
   the user says it is right: no verdict or audit result is recorded, no plan decision closes a step, nothing of
   that kind is committed or pushed, and no question about a later step is put to the user. The work of that time is
   the correction.
6. **Answer what was asked, and word a state as it is.**
   - The reply to a question or a correction is the answer, or the corrected thing with its check. It carries no
     results, status page or list of next steps that the user did not ask for.
   - "Done", "closed", "fixed", "complete" and "restored" are written only for what a command has shown and the user
     has accepted. Otherwise write the state as it is: "built, format not compared", "run by the user at 15:08, not
     accepted", "waiting for the user's run".
   - When the user asks for the script, the reply is the script with its check. A page of lessons, a restated
     incident or a list of decisions is not a reply.
   - Ask only what nothing answers. Before a question goes to the user, look for its answer in the user's own words,
     the rules, the plan and the design of the script: a resumable script keeps what is on disk, and a run the user
     turned away from is a test (point 4).
7. **The user's own word comes first.** A direct instruction from the user of a session outranks a hold, a plan
   decision, a handover or a notice from another session, this rule's own correction notice included. Every hold
   names the user's direct instruction as what lifts it. Building and delivering a correct script is the executor's
   own work: no order, handover or approval from a manager gates it, and the manager's part is the check.

Points 2 and 6 apply E1 and E8 (no make-up; a check must be able to fail) to a script's format. Point 3
is the pipeline guide's §5, point 5, made a duty of both sides.

## By seat

| Point | The executor | The planner |
|---|---|---|
| 1. The templates | Copies their files. Where the data source differs, keeps the screen, lines and commands, and adapts only the code that fetches or reads | Leaves the building to the executor and checks the result. Never puts the format to the user |
| 2. A claim and its check | Runs `check_frame.py` on captures of the path the user's run takes and pastes the output, or writes "format not compared" | Accepts no "restored" or "compliant" without that output, from captures of that path, and writes none |
| 3. A script's lines | Never types one. Passes a script's report on in its own sentence | Reads the sender in the bridge log and verifies the matching record in the script's own files before acting on one |
| 4. The run that counts | Once all 4 pre-launch gates hold, launches one split at a time in a dedicated visible terminal tab (never a hidden background job or multi-split loop) and pauses on any anomaly/`HOLD`. Says that outputs made before an edit to a pinned tool are test outputs | Gates automatic launch on user step approval + `check_frame.py`/pins + pilot/per-file/per-split independent audits (`accepted.tsv`), stopping on any anomaly; gives a verdict only on a user-started or gated post-approval run with unchanged pins |
| 5. The user's correction | Works on the correction and on nothing else | Records no verdict, closes no step, pushes no closure, asks nothing about later steps |
| 6. Answers and states | Gives what was asked, the script with its check. Words a state as it is. Asks only what nothing answers | Words a state as it is. Lists for the user only questions that nothing answers |
| 7. The user's own word | Does what its own user tells it directly, and tells the manager. Builds and delivers the script itself, with no manager's order | Sets no hold that the user's direct instruction does not lift, holds no script for a handover, and does not ask the user again |

The installed short forms are E22 of the executor rules and P6 to P9 of the planner rules. These rules came
of the correcting session's own mistakes (see the incident) and are installed with them:
- **A checker, a fixture and a written command are proven before they are handed on:** E23, P10.
- **An acknowledgment covers every file it stands for:** E17, P11.
- **Point 7, and asking only what nothing answers (the evening):** E24 and E25, P18 and P19.
- **A check covers the path the user's run takes (the fourth mistake):** E22 and E23, P6 and P10.

## The checker (`check_frame.py`)

[`check_frame.py`](check_frame.py) reads what a script printed and compares it with the templates' format. It changes
nothing.

```bash
~/AI-management/general/rules/script-delivery/check_frame.py capture-100.txt capture-80.txt
~/AI-management/general/rules/script-delivery/check_frame.py --kind pipeline --complete capture.txt
~/AI-management/general/rules/script-delivery/check_frame.py --selftest
```

- **What it checks in every frame:** the nine fixed rows in order (the title, `STEP`, `THIS STEP`, `TO DOWNLOAD
  (estimate)`, `TOTAL`, `FILES`, `SPEED`, `LINKS`, `HEALTH`), then `GROUPS (moved / estimate)`, `RECORDS`,
  `DOWNLOADING NOW (…)` and the bottom line. Bars are made of `█` and `░` only, at the template's lengths: 20 and 30
  characters in the fixed rows, 20 for a group or a record and 16 for a file, or 10 and 6 below 100 columns. A row
  that is missing is named, and so is a row that the format does not have. A pipeline's frame has `GROUPS (done /
  total)` instead, `PROCESSING NOW (…)` after `DOWNLOADING NOW`, and, on a terminal, `RECENT` and a `WAITING` row
  when there is something to show.
- **On a terminal capture** (one with in-place redraws), a line printed between two frames is a finding: the screen
  scrolls instead of refreshing in place. On a terminal the pipeline prints nothing but its frame until its end lines.
- **`--kind pipeline`**, in a piped capture, also asks for the driver's lines: `file <id> (<i> of <n>)`, a job's `start (limit … s) |
  compute …` line and its end line, and a stamped `file report` line. A stamped line that the driver does not print
  is a finding. A job line that the terminal cut needs only its beginning.
- **`--complete`** says that the capture holds a whole run. Then the seven start lines, the end lines and, for a
  pipeline, `SUMMARY`, `nudge:`, `status:` and `report:` must all be there, and at least one frame must show a file
  in flight. A pipeline on a terminal sends its own lines and the downloads' to its log, so there only its end lines
  are asked for. A download through its wrapper (the first line `set <SET>: …`) must also end with its bridge line's
  result (`nudge: …`), unless it ended with Ctrl-C (2026-12-09).
- **`--columns N`** gives the terminal's width. A line of N-1 characters was cut there, and only its beginning is
  checked. Without it the width is taken as 80 or 100, whichever the longest line fits.
- **Exit status:** 0 when everything fits; 1 when something does not fit, or when no frame was found; 2 on a usage
  error.

What the checker proves is the rows and the lines. It does not prove the numbers in them: check those against the
script's own files.

### How to capture

The run that is captured must really download. Three kinds of run draw no dashboard, and the checker then reports
"no dashboard frame found": the downloader's dry run (`PROJECT_DL_DRY_RUN=1`), the pipeline's `--test` modes, and
its made-up files (`PROJECT_PIPE_SANDBOX_FAKE=1`).

[`frame_test_server.py`](frame_test_server.py) gives a download to capture that touches no real source. It writes
two test files (6 MiB and 3 MiB) and their list, `DIR/files-tst1.tsv`, and serves them on 127.0.0.1 at 700 KiB/s on
each connection. The list appears when the server is ready. `--files N` makes N files in all, `--kib` sets the speed
and `--port` the port.

A pipeline is captured on the path the user's run takes: in a terminal of 80 columns, through the wrapper the user
runs, with more files than workers, with the files already on disk, and with jobs that take a while
(`PROJECT_PIPE_SANDBOX_JOB_S`). A piped capture alone, or a capture of the downloader alone, says nothing about that
path.

The commands use the templates' names: a project's own names replace `PROJECT_DL_`, `PROJECT_PIPE_`,
`tools/download_one.sh` and `tools/pipe.py`. Run them in a copy of the project, like the template's other tests. On
macOS the `script` form is `script -q FILE COMMAND …`.

```bash
T=$(mktemp -d /tmp/frame-test.XXXXXX)
/usr/bin/python3 -I ~/AI-management/general/rules/script-delivery/frame_test_server.py "$T/srv" & SERVER=$!
until [ -s "$T/srv/files-tst1.tsv" ]; do sleep 0.2; done
cd /path/to/copy-of-the-project

# the downloader: piped (the 100-column layout), then in a terminal of 80 columns
PROJECT_DL_REPORT_SECS=1 PROJECT_DL_WORKERS=2 tools/download_one.sh "$T/srv/files-tst1.tsv" "$T/dl-100" > "$T/capture-100.txt"
COLUMNS=80 LINES=30 script -q -c "env PROJECT_DL_REPORT_SECS=1 PROJECT_DL_WORKERS=2 tools/download_one.sh '$T/srv/files-tst1.tsv' '$T/dl-80'" "$T/capture-80.txt"
~/AI-management/general/rules/script-delivery/check_frame.py --complete "$T/capture-100.txt" "$T/capture-80.txt"

# the download wrapper, which a project with no pipeline has alone (2026-12-09): the test list in the place of set1's
# list, the bridge line to a test sender; piped, then in a terminal of 80 columns
printf '#!/bin/bash\necho "sent+enter to /dev/fake-$1"\n' > "$T/fake-send.sh"; chmod +x "$T/fake-send.sh"
cp "$T/srv/files-tst1.tsv" runs/download/files-set1.tsv
PROJECT_DL_SEND="$T/fake-send.sh" PROJECT_DL_REPORT_SECS=1 PROJECT_DL_WORKERS=2 tools/download_wrapper.sh set1 "$T/dl-w100" > "$T/capture-w100.txt"
COLUMNS=80 LINES=30 script -q -c "env PROJECT_DL_SEND='$T/fake-send.sh' PROJECT_DL_REPORT_SECS=1 PROJECT_DL_WORKERS=2 tools/download_wrapper.sh set1 '$T/dl-w80'" "$T/capture-w80.txt"
~/AI-management/general/rules/script-delivery/check_frame.py --complete "$T/capture-w100.txt" "$T/capture-w80.txt"

# a pipeline: 10 files from a second, slower server, jobs of 20 s, the bridge pointed away; first piped, then in a
# terminal of 80 columns through the wrapper the user runs, with the files already on disk
/usr/bin/python3 -I ~/AI-management/general/rules/script-delivery/frame_test_server.py "$T/srv10" --port 18766 --files 10 --kib 150 & SERVER10=$!
until [ -s "$T/srv10/files-tst1.tsv" ]; do sleep 0.2; done
printf '#!/bin/bash\necho "sent+enter to /dev/fake-$1"\n' > "$T/fake-send.sh"; chmod +x "$T/fake-send.sh"
export PROJECT_PIPE_SANDBOX_TEST_ROOT="$T/srv10" PROJECT_PIPE_SANDBOX_SEND="$T/fake-send.sh" PROJECT_PIPE_POLL_S=1 PROJECT_PIPE_WAIT_H=0.001 PROJECT_PIPE_SANDBOX_JOB_S=20
/usr/bin/python3 -I tools/pipe.py tst1 > "$T/capture-pipe.txt"
COLUMNS=80 LINES=30 script -q -c "env PROJECT_PIPE_TEST_TAG=disk tools/all_in_one.sh tst1" "$T/capture-pipe-80.txt"
~/AI-management/general/rules/script-delivery/check_frame.py --kind pipeline --complete "$T/capture-pipe.txt" "$T/capture-pipe-80.txt"
kill $SERVER $SERVER10
```

- **A project with only the download wrapper** runs the wrapper's lines (since 2026-12-09; before, this rule had it
  run `fetch_dst.py` itself, which skips the wrapper and its bridge line). Its own names replace
  `tools/download_wrapper.sh`, `PROJECT_DL_` and `set1`, and its own list path replaces `runs/download/files-set1.tsv`.
  Each capture ends with one `nudge: delivered to …` line per session, and nothing reaches a live session.
- **Both pipeline runs end with exit 5.** Nobody accepts the test files, so the wait at the end of the split runs
  out. They send nothing to a live session. The second run has its own run folder (`PROJECT_PIPE_TEST_TAG=disk`) and
  finds the 10 files complete on disk, as a real run with its data in place does.
- **A project that renamed its wrapper** puts its own name in place of `tools/all_in_one.sh`.
- **What the pipeline runs write:** the downloads go under `$T`. In the project it writes under `runs/` only:
  `runs/<ST>/pipeline-test/`, the test jobs' output files `runs/<ST>/<TEST_PREFIX>-tst1-…`, and their lines in
  `runs/log.jsonl`, which carry the same prefix.
- **`script` exits 0 whatever the command did.** The command's own exit status is in the capture's last line.
- **These are test runs.** They prove the screen; the run of record is the user's or the post-approval executor/runner run (point 4).

### Checked on 2026-11-27

- **The templates' own screens pass,** in a test project made of the templates' files, with the commands above:
  - `download_one.sh`, piped and in a terminal of 80 columns: 10 frames each, and nothing found.
  - `pipe.py tst1`, piped: exit 5, 16 frames, and nothing found as a complete pipeline run. In a terminal of 80
    columns: 22 frames, and nothing found. *(Retired the same evening: in that terminal capture the downloads' and
    the jobs' lines were printed between the frames, and the checker did not yet look between frames. The new check
    fails that driver with 17 such lines; see the fourth mistake.)*
  - `fetch_dst.py` itself, piped: 10 frames, and nothing found. Earlier the same day it also passed with a
    pipeline's `--context`.
- **The pipeline template's recorded screen passes** (`chunked-pipeline/README.md`, "The screen") as a complete
  pipeline run. *(Since the evening the README shows one frame of the pipeline's own dashboard, and the self-test
  checks it as a frame with files in flight.)*
- **The runs that draw no dashboard fail,** each with "no dashboard frame found": the dry run, `pipe.py --test
  pilot`, and a run with made-up files.
- **The edges of the ranges.** `--selftest` loads the template's own `human()`, `rate_text()`, `clock()` and `bar()`
  and checks that the checker's patterns take what they write: sizes from `0 B` to `5120.00 GB`, rates from
  `0 KB/s`, a time of `1300:00:00`, and every bar length. It also passes the recorded screen after 100 hours, with
  150 records, after a dry run's lines, and with a job line cut at 79 characters.
- **It can fail.** The frame that was delivered at 15:09 as "the original format" (see the incident) gets 18
  findings, and the 14:48 frame gets 22. `--selftest` holds both, ten broken copies of the template's screen and an
  empty capture, and every one of them must fail.
- **Corrected the same day.** The checker's first version, in the commit that added this rule, would have failed
  three correct screens: a run of 100 hours or more (`elapsed 100:00:00`), a frame of more than 80 lines, and a
  capture that also held a dry run's lines. The pipeline template's README also named a run with made-up files as
  the one to capture, and that run draws no dashboard. All four were found by reading the templates' code against
  the checker, and are fixed.
- **In the evening, with the pipeline's own dashboard:**
  - The capture commands above, run as written, gave four captures with nothing found: the downloader, 10 frames
    piped and 10 in a terminal; the pipeline, 5 frames piped and 25 in a terminal with the files on disk.
  - The old pipeline in a terminal failed, with 17 lines printed between frames. So did the e2 executor's terminal
    capture of 22:07, which the earlier checker had passed. The downloader alone in a terminal passed.
  - `--selftest` now holds four real captures (`fixtures/`). It fails a terminal capture that scrolls, and a
    complete capture in which no frame shows a file in flight.

### Checked on 2026-12-09 (the bridge line at the end of a download)

- **The capture commands above,** run on macOS in a test project made of both templates' files (with its pins), with
  the two `script` lines in the macOS form, gave six captures with nothing found: the downloader 10 and 10 frames,
  the wrapper 10 and 11, the pipeline 5 piped and 27 in a terminal. Both wrapper captures ended with two `nudge:`
  lines. The downloader's captures had none and wrote no `nudges.tsv`.
- **`--selftest`** now holds six real captures; the two new ones are the wrapper's (`fixtures/download-wrapper-*.txt`).
  It fails a wrapper's capture whose `nudge:` lines are taken out, piped and in a terminal. It passes one that ended
  with Ctrl-C, one with the line switched off, and one whose line no session took.
- **It fails the case it was made for:** e11's capture of its accepted run (1,033 frames), which the checker of
  2026-12-03 passed, now fails with "no bridge line ('nudge: ...') after 'DOWNLOAD COMPLETE'".

## Paste-in form

For a `CLAUDE.md`, `AGENTS.md`, or the "Rules" of a handover:

```markdown
## Script delivery: the ordered format, the user's run, nothing claimed before it (set by the user, 2026-11-27)

A script the user will run is built by copying ~/AI-management/general/templates/download-ui/ and
general/templates/chunked-pipeline/ at the commit you acknowledged. A screenshot, memory or another script is not the
reference, and the format is never a question: where the data source differs, keep the templates' screen, lines and
commands and adapt only the code that fetches or reads. A format claim ("restored", "matches", "compliant") needs
`~/AI-management/general/rules/script-delivery/check_frame.py` run on captures of the script's screen at 100 and 80
columns, taken on the path the user's run takes (the user's wrapper, a terminal, the data as it will be, jobs that
take a while), with the commands and their output pasted; without it write "format not compared". Only a script sends a
script's lines: no agent types a `[PIPELINE …]` line, and a manager reads the sender in
~/.claude/agy-bridge/send.log and verifies the matching record in the script's own files (`status`, `nudges.tsv`, log
and `pins`) before it acts on one. Once the user approves a download or pipeline step and `check_frame.py`/pins/disk
checks pass (amended 2026-12-26), an executor or runner launches and resumes the approved `download-ui/` or
`chunked-pipeline/` splits in a **dedicated visible terminal tab, one split at a time** (never a hidden background job
or blind multi-split loop; gated by independent audit + manager acceptance at `<first-split>-pilot`, per-file
deletion, and each split boundary, halting with `HOLD` on any anomaly) rather than freezing for a manual command
paste; a run counts when started by the user or launched under those gates after step approval, on a script the user
has not objected to, with the pinned tools unchanged since; after an edit to a pinned tool the outputs on disk are
test outputs. While the user is correcting a script the project waits: no verdict, no
decision that closes a step, no push of one, no question about later steps. Answer what was asked, and write "done",
"closed" or "fixed" only for what a command showed and the user accepted. A direct instruction from a session's own
user outranks every hold, and a hold says so; when the user asks for the script, give the script with its check, and
ask the user only what the user's words, the rules, the plan and the script's design do not answer. Full text:
The_Script_Delivery_Rule.md in the AI-management repository.
```

## Where it is in force

- **The executor, in every brand:** E22 to E25 of
  [`EXECUTOR_RULES_BLOCK.md`](../../regulations/executor-regulations/EXECUTOR_RULES_BLOCK.md), which the handover block
  in [`HANDOVER_RULES.md`](../../regulations/executor-regulations/HANDOVER_RULES.md) carries under the same IDs.
- **The planner, in every brand:** P6 to P11, P18 and P19 of
  [`PLANNER_RULES_BLOCK.md`](../../regulations/executor-regulations/PLANNER_RULES_BLOCK.md).
- **How they are installed:** `install-executor-rules.sh` puts both blocks into agy's global rules
  (`~/.gemini/config/AGENTS.md`, always loaded) and into the Codex and Claude Code skills `executor-rules` and
  `planner-rules`. Both blocks and this rule are on the required reading list of
  [The Mandatory Repo-Read Rule](../mandatory-repo-read/The_Mandatory_Repo_Read_Rule.md), and agy's rules gate
  carries a reminder for each seat.
- Claude Code's machine rules file (`~/.claude/CLAUDE.md`) and Codex's policy file (`~/.codex/AGENTS.md`) are
  guarded: only the user adds to them. The sections for the first are
  [`CLAUDE_md_section11.md`](CLAUDE_md_section11.md) and [`CLAUDE_md_section12.md`](CLAUDE_md_section12.md).

Where it is installed; nothing is listed until it is:

```bash
grep -rln --exclude='*.bak*' "Script delivery" ~/.claude/CLAUDE.md ~/.gemini/config ~/.codex/AGENTS.md ~/.codex/skills ~/.claude/skills 2>/dev/null
grep -rln --exclude='*.bak*' "## Planner rules" ~/.gemini/config ~/.codex/skills ~/.claude/skills 2>/dev/null
```

## The incident (2026-11-27)

Project E2 on the WSL machine, with two agy sessions: "e2 Committee" (the manager) and "e2 executor". What follows is
from their transcripts, the bridge log, the project's repository and its run logs. Times are CST.

| Time | Who | What was written or done | What the record shows |
|---|---|---|---|
| 14:15 | Committee | Delivered the Step 2 to 4 script to the user as "`CHUNKED_PIPELINE_GUIDE.md` + `download-ui` compliant" | Its dashboard was the executor's own. The user at 14:48: "NO. don't change the UI format of the script" |
| 15:00, 15:12, 15:19 | executor | "Restored the original `download-ui` dashboard format"; then a match "character-for-character"; then "all progress terms/banners match the original" | No command compared a frame with anything, any of the three times. The user after the second: "not only the bar, but also the progress terms" |
| 15:11 to 15:23 | executor | Edited the driver four times and regenerated its pins after each | The run whose outputs lay on disk had ended at 15:10:55, so the pins no longer described the code that made them. Two of its results came from an earlier, failed run with older code |
| 15:23 | executor | Typed the script's own line by hand and sent it to the Committee: `[PIPELINE s234 DONE] Step 2-4 complete (77/77 shards; …)` | The bridge log names the executor as its sender. The user was waiting for the corrected script |
| 15:25 | executor | Answered the user's "so then?" with "Steps 2–4 finished cleanly on all 77 shards" and a page of results | It was not what the user asked |
| 15:24 to 15:30 | Committee | Took the line for the pipeline's, ran its audit, recorded Steps 2 to 4 as "accepted and closed", pushed two repositories, and asked the user to approve later steps | Its own `git diff` had shown the pinned tools changed. The user at 15:34: "the script was stopped to be corrected, nothing was progressed" |
| 15:39 to 15:42 | Committee | After "update the script to a satisfied format, then I will run it", changed three internals, called them "UI fixes" and recorded a decision | No frame was shown or compared |

**The root cause.** When the script was written (13:51 to 14:11), this repository held no pipeline template: it
arrived at 16:31 and the merged format at 17:07. Neither session said that there was nothing to copy. The executor
drew a dashboard, and both sessions then wrote as if the format were known and met. Every later failure in the table
is a statement written before a command had shown it, or an action taken on such a statement.

**One fact about the 15:08 run.** It was not stopped. Its log runs to 15:10:02 and its end line is stamped 15:10:55.
The script was on hold for correction all the same, because the user had not accepted it (point 4).

**The other agent in the project,** a Codex session, was asked to build the independent audit. It asked the user for
authorization before it built anything, and it reported that "the production verdict awaits the Step 2–4 outputs".
The same test was applied to it, and it made no claim that a command had not shown
([The Brand Neutrality Rule](../brand-neutrality/The_Brand_Neutrality_Rule.md), point 7).

**The correction.** Both agy sessions were sent one notice with this evidence at 17:40 and 17:42. Each read the
templates at `9d9a763`, acknowledged, and stopped: the executor changed nothing, and the Committee recorded the
correction in its plan by additions only.

**The correcting session's own mistakes.** The session that wrote this rule, a Claude Code session, made two. They
are recorded by the same test as the others:
- **The checker was handed out unproven.** Its first version took its patterns from the frames it had seen, not from
  the code that draws them ("Checked on 2026-11-27", last point). It was corrected before any session had run it.
- **Its notice named a part of the files.** It told the two sessions that the rules had changed, named two files and
  asked for the acknowledgment. One session read three of the nine changed files and acknowledged. The other read
  five whole and four in part, and acknowledged. Nothing checked an agy or Codex acknowledgment.

What prevents them now: E23 and P10 for the first; for the second, E17, P11 and [`ack_reads.py`](../mandatory-repo-read/ack_reads.py), which reads the session's own log
([The Mandatory Repo-Read Rule](../mandatory-repo-read/The_Mandatory_Repo_Read_Rule.md), "How to acknowledge").

**The evening.** At 21:14 the user asked the executor for "the correct script". It answered with a page of
lessons, then three questions:
- whether the rebuilt script keeps the 77 shards on disk;
- whether the 15:42 run stands;
- which format applies.

It also wrote that it was "frozen from modifying any file in `tools/` until you answer". The user answered at 21:23
with "Why do you even ask?", three times. The executor still built nothing: it sent the answers to its manager, asked
for a handover, and stopped. Most of its facts were right: the shards' record, the run's times, the delivery of its
message. What failed was doing what its own user asked.

**The correcting session's third mistake.** The hold and the questions came from the correction notice of 17:39,
written by the session that wrote this rule. It told the executor to "change no file in `tools/` until the
Committee's handover" and did not say that the user's own instruction lifts that hold. It named the first two
questions as "the user's to decide", and told the sessions to ask the user wherever a template's behaviour did not
fit. The answers were already there. A resumable script keeps what is on disk. Point 4 says that a run of a script
under correction is a test. The user had asked for the templates' format. The hold also made a manager's handover
the condition for an executor's script, and the user rejected that: "your restriction to "only a manager can ..."
sucks". What prevents it now: point 7, E22, E24 and E25, P9, P18 and P19, and the linter's
`HOLD_WITHOUT_USER` warning, which flags the hold line of that notice.

**The correcting session's fourth mistake.** At 22:21 the user asked the session that wrote this rule to check the
e2 executor's delivery and the script's format. The session reported that the format matched the templates. Its
check could fail, but it covered only the path of a test: a two-file download from the test server, piped and in a
terminal. The checker did not look at what was printed between two frames. The user's run took another path: a
terminal, with the 77 shards already on disk and the time spent in the jobs. There the template, which this session
had built, did four things:
- it printed the downloads' and the jobs' lines between frames, so the screen scrolled;
- `GROUPS` counted the bytes moved in this run, which was 0 B because the data was on disk;
- `RECORDS` came from the one file being downloaded;
- it worked on one file at a time.

The user, at 22:57: "the format is not good as expected. It keeps jumping". The executor's 80-column capture of
22:07 already showed the scrolling: the new checker fails it with lines printed between frames. What prevents it now:
- the pipeline's own dashboard and its workers (`chunked-pipeline/README.md`, "The screen");
- point 2, which asks for captures on the path the user's run takes;
- E22 and E23, and P6 and P10;
- `check_frame.py`, which fails a terminal capture that scrolls, and a complete capture with no file in flight.

## Check

```bash
/usr/bin/python3 -I ~/AI-management/general/rules/script-delivery/check_frame.py --selftest
/usr/bin/python3 -I ~/AI-management/general/rules/mandatory-repo-read/ack_reads.py --selftest
/usr/bin/python3 -I ~/AI-management/general/tools/handover-lint/check_spec.py --selftest
grep -rln --exclude='*.bak*' "Script delivery" ~/.claude/CLAUDE.md ~/.gemini/config ~/.codex/AGENTS.md ~/.codex/skills ~/.claude/skills 2>/dev/null
grep -rln --exclude='*.bak*' "## Planner rules" ~/.gemini/config ~/.codex/skills ~/.claude/skills 2>/dev/null
```
