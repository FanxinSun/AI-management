# The Real-Case Sample Upload Regulation: every AI session assists sample collection into `FanxinSun/ownvoice-real-cases`

**Regulation (set by the user on 2026-12-02), in the user's words:**

> 1. make a private git repo to collect these samples. any machines can upload cases onto it
> 2. give an explicit guide for ai agent to fill their samples in proper form
> 3. add a regulation in ~/AI-management to make any ai session have the obligation to assist sample/case upload; also relay to AI management session to intake and install

It binds every agent session on every machine (macOS, Linux, WSL): Claude Code, agy, Codex, and Gemini, whether manager, executor, committee, or workflow subagent. It adds to every other rule and relaxes none.

The quotation above is the regulation. The sections below say how sessions apply it. Where they seem to differ from the quotation, the quotation wins, and in any doubt the session asks the user.

## Scope & Obligation

1. **Assist immediately when the user asks to collect or upload a sample/case.**
   - Package the AI-generated drafts, typed owner feedback, unedited photos of handwritten marks (if any), and non-verbatim transcriptions (explicitly labeled `"verbatim": false`) verbatim by script into a new directory under `incoming/<YYYYMMDD>_<machine>_<source_id>_r<round>/` in `FanxinSun/ownvoice-real-cases`.
   - Follow `AGENT_SUBMISSION_GUIDE.md` in `FanxinSun/ownvoice-real-cases`, validate with `python3 tools/validate_submission.py incoming/<SUBMISSION_ID>`, and upload with `bash tools/upload_case.sh incoming/<SUBMISSION_ID>`.
2. **Proactive non-intrusive offer after user-facing writing work (never upload silently).**
   - When an AI session finishes a multi-round user-feedback revision of user-facing prose (such as an email, README, technical report, or message) that the owner approves or sends, briefly offer **once** at handoff to package and upload the sample set to `FanxinSun/ownvoice-real-cases`.
   - Upload **only** after the user explicitly says yes, and record the user's exact typed authorization quote in `owner_approval.quote` (never a synthetic or bridge-relayed message).
3. **Preserve provenance and cross-round continuity.**
   - Copy drafts and typed owner messages strictly by script from git history, saved files, or the session transcript JSONL (`No make-up`). Never retype or paraphrase them.
   - Use the **same `source_id`** across multiple feedback rounds of the same document set (`L2-6a`: follow-up rounds share one `source_id` and count as one case), increment `round`, set `parent_submission_id`, and record `owner_sent_or_approved_version` when the owner sends or confirms the final version.
4. **Cross-machine paths & strict privacy boundaries.**
   - Clone `FanxinSun/ownvoice-real-cases` to `~/ownvoice-private/ownvoice-real-cases` on macOS/Linux, or to `/mnt/d/ownvoice-real-cases` on WSL (Rule 29: bulk data on Windows drive).
   - Fail closed unless `gh repo view FanxinSun/ownvoice-real-cases --json isPrivate --jq .isPrivate` returns `true` before pushing.
   - **Never** edit `cases/`, `exports/`, `scripts/`, or another agent's submission directory under `incoming/`.
   - **Never** leak raw drafts, handwritten feedback readings, or private case prose into public repositories (`AI-management`, etc.), cross-agent bridge messages, or public inbox notes. Bridge/inbox reports MUST contain counts, hashes, `submission_id`, `source_id`, `round`, and rule IDs only.

## Paste-in form

For `EXECUTOR_RULES_BLOCK.md`, `PLANNER_RULES_BLOCK.md`, `CLAUDE.md`, agy's global rules, or Codex's `AGENTS.md`:

```markdown
## Real-case sample upload (set by the user, 2026-12-02)

Every AI session on every machine (Claude Code, agy, Codex, Gemini) has the standing obligation to assist collecting and uploading AI-draft + owner-feedback cases into the private repository `FanxinSun/ownvoice-real-cases` (`~/ownvoice-private/ownvoice-real-cases` on macOS/Linux, `/mnt/d/ownvoice-real-cases` on WSL). On user request (or once non-intrusively after a multi-round prose revision is approved/sent, uploading ONLY with the user's explicit yes), follow `AGENT_SUBMISSION_GUIDE.md` in that repo: copy drafts/transcripts/photos verbatim by script into `incoming/<YYYYMMDD>_<machine>_<source_id>_r<round>/`, preserve `source_id` across rounds, record typed `owner_approval`, run `python3 tools/validate_submission.py`, verify `isPrivate == true`, and push with `bash tools/upload_case.sh`. Never put raw drafts or case prose into public repos or bridge messages (counts, hashes, IDs only). Full text: `general/regulations/real-case-sample-upload/The_Real_Case_Sample_Upload_Regulation.md` in `AI-management`.
```

## Origin

Set by the user on 2026-12-02 in the OwnVoice (`customize-llm`) `real case collector` session (`agy`, `ttys014`) after Cases 001–002 showed that real-world multi-round AI-draft and owner-feedback archives across machines needed a uniform private collection pipeline and cross-session AI assistance.

## Check

Verify where the regulation is installed and documented once integrated by `AI-management`:

```bash
grep -rln --exclude='*.bak*' "Real-case sample upload" ~/AI-management ~/.claude/CLAUDE.md ~/.gemini ~/.codex 2>/dev/null
```
