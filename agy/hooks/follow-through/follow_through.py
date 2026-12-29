"""AGY request tracking. No tools, messages, retries or grants of authority.

Called after the AGY reading gate and by the AGY Stop handler. Store only
conversation-local step numbers, phases and digests, never prompt/response text.
"""
import fcntl
import hashlib
import itertools
import json
import os
import re
import runpy
import sys
import tempfile
import time
from pathlib import Path
from uuid import UUID

HOME = Path.home()
BRAIN = Path(os.environ.get("AGY_HOME") or HOME / ".gemini/antigravity-cli") / "brain"
CONFIG = Path(os.environ.get("AGY_CONFIG_HOME") or HOME / ".gemini/config")
GEMINI_RULES = Path(os.environ.get("GEMINI_HOME") or HOME / ".gemini") / "GEMINI.md"
STATE = Path(os.environ.get("AI_MGMT_AGY_FOLLOW_DIR") or HOME / ".ai-management/agy-follow-through")
DIRECT_ANSWERS = Path(os.environ.get("AI_MGMT_SHOWREPLY_DIR") or HOME / ".ai-management/direct-answers")
LIMIT = 24000
TAIL = 512 * 1024
MAX_TAIL = 4 * 1024 * 1024
STALE_PENDING_SEC = 7200
BRIDGE = runpy.run_path(str(Path(__file__).resolve().parents[3] / "general/tools/_bridge_tags.py"))["BRIDGE_TAG"]
COORD = runpy.run_path(str(Path(__file__).with_name("coordination.py")))
RESUME = re.compile(r"^(?:resume|continue|keep going|carry on|go on)[.! ]*$", re.I)
REPEAT = re.compile(r"^(?:still (?:not|nothing|waiting)|why (?:haven't|hasn't|isn't)|any update\b)", re.I)
CANCEL = re.compile(r"^(?:stop|cancel(?: it| that| the request)?|never mind|nevermind|forget it|do not proceed)[.! ]*$", re.I)
PAUSE = re.compile(r"^(?:hold|wait|pause|don't (?:do it|proceed)|do not (?:upload|submit|send))\b", re.I)
ACTION = re.compile(
    r"^(?:(?:please|now|then|just|you|go ahead and|can you|could you|i want you to|"
    r"i need you to|i (?:approve|authorize) you to)\s+)*(?:yes|go|proceed|do|execute|"
    r"fix|correct|repair|resolve|change|improve|implement|apply|update|replace|remove|"
    r"upload|submit|send|relay|publish|push|ship|release|deploy|install|launch|start|"
    r"init|initiali[sz]e|setup|set up|configure|scaffold|check|inspect|audit|investigate|diagnose|debug|plan|verify|test|"
    r"pull|merge|commit|sync|download|fetch|"
    r"rerun|run|open|move|rename|create|write|add|make|edit|build|generate|prepare|"
    r"assign|delegate|schedule|ask|tell|let|set|switch|refresh|turn|use|redo|restore)\b"
    r"|\b(?:your call to|on your own|go ahead with|approved to|should be fixed)\b", re.I)
QUESTION = re.compile(
    r"^(?:do (?:you|we|i)\b|did (?:you|we|i)\b|can you (?:tell|explain|describe|show)\b|"
    r"what\b|why\b|how\b|when (?:will|is|are|can|do)\b|is (?:it|there|this|that)\b|"
    r"are (?:there|we|you)\b|should (?:we|i)\b|which\b|where\b|who\b)", re.I)
APPROVAL = re.compile(r"^(?:yes|approved|go ahead|go|do it|proceed)(?: to (?:upload|submit|send))?[.! ]*$", re.I)
EXTERNAL = re.compile(r"\b(?:upload|submit|publish|send|deploy|push|release|ship)\b", re.I)
HANDOFF = re.compile(r"\b(?:handed (?:off|this|it)|handoff|dispatched|assigned|delegated|routed|forwarded|sent (?:the |a )?(?:order|handover|brief)|queued)\b", re.I)
WAIT = re.compile(r"\b(?:will report|report(?:s|ing)? back|return (?:the )?receipt|callback|awaiting (?:the |their )?(?:result|report|receipt|response)|due (?:at|by)|reports? (?:at|by|when))\b", re.I)
BLOCK = re.compile(r"\b(?:blocked (?:by|on|because)|cannot proceed (?:until|because)|need (?:your|an? explicit) (?:approval|permission|confirmation|decision|input)|requires? your (?:approval|permission)|permission denied|quota exhausted|awaiting your|HTTP 429|captcha (?:required|detected))\b", re.I)
ACK = re.compile(r"^(?:ok(?:ay)?|ack(?:ed)?|got it|understood|noted|done|yes|sure|"
                 r"i (?:recorded|noted|acknowledged?|understand|will)\b|i['’]ll\b|working on it|"
                 r"request received|on it|received|completed|verified|all set|acknowledged)\b", re.I)
DONE = re.compile(
    r"\b(?:fixed|completed|verified|passed|succeeded|confirmed|submitted|uploaded|deployed|published|delivered|sent|updated|created|installed|implemented|resolved|applied|pushed|"
    r"initiali[sz]ed|checked|inspected|audited|investigated|diagnosed|debugged|planned|configured|scaffolded|tested|pulled|merged|committed|synced|downloaded|fetched|sent\+enter)\b", re.I)
ADJECTIVAL_DONE = re.compile(
    r"\b(?:the|an?|this|that|these|those|our|your|their|its|prior|existing|previous)\s+"
    r"(?:updated|created|checked|fixed|installed|configured|planned|audited|inspected|initiali[sz]ed|merged|committed|pushed|downloaded|uploaded|submitted|deployed|published|sent|delivered|verified|passed|resolved|applied|implemented|tested)\s+(?=[a-z])",
    re.I)
UNCERTAIN = re.compile(r"\b(?:not (?:yet |been )?(?:done|verified|sent|submitted|uploaded|confirmed|complete|completed)|unverified|no receipt|still pending|awaiting confirmation|failed|unknown outcome)\b", re.I)
# Evidence must be both in a successful tool result and the reported outcome.
# An arbitrary hash of an input file is insufficient evidence of submission.
REFERENCE = re.compile(r"(?<![\w.-])(?:[A-Za-z0-9_./-]+\.(?:py|js|mjs|sh|json|md|csv|txt|pdf|zip|png|ts|rs|go|html|yaml)|[a-f0-9]{7,64}|\d+ (?:tests? )?passed|Ran \d+ tests?|exit (?:code )?0|sent\+enter)(?![\w-])", re.I)
RECEIPT = re.compile(r"\b(?:submission(?:[ _-]?id)?|receipt(?:[ _-]?id)?|transaction(?:[ _-]?id)?|message(?:[ _-]?id)?|deployment(?:[ _-]?id)?)[\s:#='\"*_~-]{1,16}([a-z0-9][a-z0-9_-]{5,63})\b", re.I)
PORTAL_TABLE_RECEIPT = re.compile(
    r"\bID\s+SUBMITTED(?:\s+SUBMITTER)?(?:\s+PUBLIC\s+SCORE)?(?:\s+COMMENT)?(?:\s+FILE)?\s+([A-Za-z0-9][A-Za-z0-9_-]{5,31})\b",
    re.I,
)
GIT_PUSH_RECEIPT = re.compile(
    r"(?:[a-f0-9]{7,40}\.\.([a-f0-9]{7,40})\s+\S+\s*->\s*\S+|\b([a-f0-9]{7,40})\s+refs/heads/\S+)",
    re.I,
)
# A progress sentence can contain evidence for a prerequisite. Test it before
# supported() can use that evidence to close the entire request.
NEXT_WORK_STRONG = re.compile(
    r"(?:^|[.!?]\s+|\n)(?:"
    r"(?:next|now)[,:]?\s+i(?:['’]m| am|['’]ll| will)\s+(?:now\s+)?(?!wait\b|await\b|report back\b|pause\b|stop\b)[a-z]+"
    r"|i(?:['’]m| am|['’]ll| will)\s+now\s+(?!wait\b|await\b|report back\b|pause\b|stop\b)[a-z]+"
    r")(?:\s(?:[^.!?\n]|\.(?=\S))*)?[.!]?\s*$",
    re.I)
NEXT_WORK_OPEN = re.compile(
    r"(?:^|[.!?]\s+|\n)(?:"
    r"(?:next|now)[,:]?\s+i(?:['’]m| am|['’]ll| will)\s+(?:now\s+)?(?!wait\b|await\b|report back\b|pause\b|stop\b)[a-z]+"
    r"|i(?:['’]m| am|['’]ll| will)\s+now\s+(?!wait\b|await\b|report back\b|pause\b|stop\b)[a-z]+"
    r"|next[,:]?\s+(?:parsing|checking|inspecting|reading|running|verifying|building|writing|updating|installing|fixing|testing|downloading|fetching|reviewing|comparing|analyzing|analysing|investigating|implementing|preparing|configuring|creating|patching|applying|probing|querying|collecting|gathering|scanning|extracting|loading|sizing)\b"
    r"|(?:i(?:['’]m| am)\s+going\s+to|proceeding\s+to|let\s+me)\s+(?!wait\b|await\b|report back\b|pause\b|stop\b|know\b)[a-z]+"
    r")(?:\s(?:[^.!?\n]|\.(?=\S))*)?[.!]?\s*$",
    re.I)
_BEYOND_RE = re.compile(r"\bbeyond\s+the\s+(?:user['’]s\s+words|handover)\b", re.I)
_LIVE_WAIT_RE = re.compile(r"\b(?:waiting|awaiting|background|approval|permission|paused)\b", re.I)
PAST_DONE_CLAUSE = re.compile(
    r"\b(?:background\s+(?:job|task|command|process|run|worker)s?\s+(?:finished|completed|exited|ended|succeeded|returned|done)|"
    r"permission\s+checks?\s+(?:passed|succeeded|cleared|ok)|"
    r"approvals?\s+(?:received|granted|already\s+given|recorded))\b",
    re.I)
POLICY_FILE_RE = re.compile(
    r"/AI-management/(?:README\.md|general/rules/|general/regulations/|claude/rules/|codex/rules/|agy/rules/|workflow/)",
    re.I)
GUIDE = (
    "Keep the user's requested outcome open through handoffs. Prepare reversible work before a decision. "
    "When authorized, prioritize the requested action. Confirm the result with concrete evidence, or name "
    "the specific blocker. If delegated, identify the owner and how the result will return. A handoff "
    "is progress only. On interruption or a repeated request, reconcile the last attempt first. "
    "Respect newer instructions, scope, deadlines, stops and required approvals. Never carry an "
    "expired approval to a new action. If the deadline or state changed, report that explicitly. "
    "Check whether any prior attempt succeeded before retrying. Never duplicate an uncertain external action. "
    "This reminder grants no authority. Do not poll, start extra timers or reassign active work."
)


def user_text(text):
    text = str(text or "").strip()
    if text.startswith("<USER_REQUEST>"):
        text = text[len("<USER_REQUEST>"):].split("</USER_REQUEST>", 1)[0].strip()
    return text


def clean_prose(text):
    text = re.sub(r"```.*?(?:```|$)", " ", str(text or ""), flags=re.S)
    text = "\n".join(line for line in text.split("\n") if not line.lstrip().startswith(">"))
    return re.sub(r"`[^`\n]+`", " ", text)


def has_done_claim(answer):
    return bool(DONE.search(ADJECTIVAL_DONE.sub(" ", clean_prose(answer))))


def progress_exempt(answer):
    text = re.sub(r"```.*?(?:```|$)", " ", str(answer or ""), flags=re.S)
    lines = [line for line in text.split("\n") if not line.lstrip().startswith(">")]
    blocks = [re.sub(r"`[^`\n]+`", " ", b).strip() for b in re.split(r"\n\s*\n", "\n".join(lines)) if b.strip()]
    if not blocks:
        return False
    if _BEYOND_RE.search("\n\n".join(blocks[-2:])):
        return True
    last_para = blocks[-1]
    sents = re.split(r"(?<=[.!?])\s+", last_para)
    tail = " ".join(sents[-2:]) if len(sents) > 2 else last_para
    tail = PAST_DONE_CLAUSE.sub(" ", tail)
    return bool(WAIT.search(tail) or _LIVE_WAIT_RE.search(tail))


def read_turn_info(path):
    """Return (current_turn_rows, latest_checkpoint_marker) from the tail window."""
    try:
        with path.open("rb") as f:
            size = f.seek(0, 2)
            window = TAIL
            while True:
                start = max(0, size - window)
                f.seek(start)
                if start > 0:
                    f.readline()
                rows = []
                last_cp = 0
                cp_count = 0
                for line in f:
                    try:
                        row = json.loads(line)
                    except (ValueError, UnicodeError):
                        continue
                    if not isinstance(row, dict):
                        continue
                    typ = row.get("type")
                    if typ == "CHECKPOINT":
                        cp_count += 1
                        si = row.get("step_index")
                        last_cp = si if isinstance(si, int) and si > 0 else cp_count
                    if typ == "USER_INPUT":
                        rows = []
                    if typ in ("GENERIC", "PLANNER_RESPONSE", "USER_INPUT"):
                        rows.append(row)
                if (rows and rows[0].get("type") == "USER_INPUT") or start == 0 or window >= MAX_TAIL:
                    return rows, last_cp
                window = min(MAX_TAIL, window * 2)
    except FileNotFoundError:
        return [], 0


def read_turn(path):
    """Use only the current input and its public answer/results. Ignore injected system rows."""
    return read_turn_info(path)[0]


def supplemental_rules(state, start, last_cp=0):
    """AGY's native loader clips rule files over 24 KB. Send each unique overflow once and after checkpoints."""
    seen_paths, seen_digests, sources = set(), set(), []
    for cand in (GEMINI_RULES, CONFIG / "AGENTS.md", CONFIG / "rules/AGENTS.md"):
        if not cand.is_file():
            continue
        try:
            resolved = cand.resolve()
            data = cand.read_bytes()
        except OSError:
            continue
        if not data or resolved in seen_paths:
            continue
        seen_paths.add(resolved)
        file_digest = hashlib.sha256(data).hexdigest()
        if file_digest in seen_digests:
            continue
        seen_digests.add(file_digest)
        sources.append((data, file_digest))
    if not sources:
        return []
    cp_marker = max(int(state.get("checkpoint") or 0), int(last_cp or 0))
    state["checkpoint"] = cp_marker
    combined = hashlib.sha256(
        "\0".join(d for _, d in sources).encode()
    ).hexdigest() + f":cp={cp_marker}"
    if not start and state.get("rules") == combined:
        return []
    state["rules"] = combined
    chunks = []
    for data, _ in sources:
        if len(data) <= LIMIT:
            continue
        # Overlap the native cut to retain the entire rule crossing it.
        cut = data.rfind(b"\n", 0, LIMIT - 1024)
        part = ""
        raw_text = data[cut + 1:].decode(errors="replace")
        raw_lines = raw_text.split("\n")
        lines = [ln + "\n" for ln in raw_lines[:-1]] + ([raw_lines[-1]] if raw_lines[-1] else [])
        for line in itertools.chain.from_iterable(
                (line[i:i+2900] for i in range(0, len(line), 2900)) for line in lines):
            if part and len((part + line).encode()) > 12000:
                chunks.append(part)
                part = ""
            part += line
        if part:
            chunks.append(part)
    return ["Continuation of installed AGY rules (native size limit).\n" + s for s in chunks]


def checklist_state(rows):
    """Use the most recent update_steps in this input only: open, closed, malformed, or none."""
    for row in reversed(rows):
        if row.get("type") != "PLANNER_RESPONSE":
            continue
        for call in reversed(row.get("tool_calls") or []):
            if not isinstance(call, dict) or call.get("name") != "update_steps":
                continue
            args = call.get("args")
            steps = args.get("steps") if isinstance(args, dict) else None
            if isinstance(steps, str):
                try:
                    steps = json.loads(steps)
                except ValueError:
                    return "malformed"
            if not isinstance(steps, list) or not steps or not all(isinstance(s, dict) for s in steps):
                return "malformed"
            if any(step.get("status") in ("pending", "in_progress") for step in steps):
                return "open"
            return "closed"
    return "none"


def _unwrap_arg(val):
    s = str(val or "").strip()
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        try:
            dec = json.loads(s)
            if isinstance(dec, str):
                return dec
        except ValueError:
            pass
        return s[1:-1]
    return s


def _strip_tool_headers(text):
    lines = str(text or "").replace("\r\n", "\n").split("\n")
    i = 0
    while i < len(lines) and lines[i].startswith(("Created At: ", "Completed At: ")):
        i += 1
    return "\n".join(lines[i:])


def supported(answer, rows, external):
    if not has_done_claim(answer) or UNCERTAIN.search(clean_prose(answer)):
        return False
    request = user_text(rows[0].get("content")) if rows and rows[0].get("type") == "USER_INPUT" else ""
    rules_request = bool(re.search(r"\b(?:ai[- ]management\b|rules\b|ack-rules|reading-list|regulations?\b)", request, re.I))
    pending_calls = []
    parts = []
    tool_paths = []
    for r in rows:
        typ = r.get("type")
        if typ == "PLANNER_RESPONSE":
            for call in (r.get("tool_calls") or []):
                if isinstance(call, dict):
                    pending_calls.append(call)
        elif typ == "GENERIC":
            call = pending_calls.pop(0) if pending_calls else None
            if r.get("status") != "DONE":
                continue
            content = str(r.get("content") or "")
            if call and call.get("name") == "update_steps":
                continue
            if _strip_tool_headers(content).strip() == "OK":
                continue
            cname = call.get("name") if call else None
            if cname in ("read_file", "write_file", "edit_file"):
                args = call.get("args") if isinstance(call.get("args"), dict) else {}
                fpath = _unwrap_arg(args.get("Path") or args.get("path"))
                if cname == "read_file" and not rules_request and POLICY_FILE_RE.search(fpath):
                    continue
                if fpath:
                    tool_paths.append(fpath)
            parts.append(content)
    results = "\n".join(parts)
    if not rules_request:
        results = re.sub(r"(?mi)^acknowledged AI-management rules at [a-f0-9]+ for session .*$", "", results)
        results = re.sub(r"(?mi)^\s*\S+\s+CURRENT\s+[a-f0-9]{7,40}\b.*$", "", results)
        results = re.sub(r"(?mi)^\[MANDATORY AI-MANAGEMENT RULES GATE.*$", "", results)
    if not (results.strip() or (not external and tool_paths)):
        return False
    if external and not re.search(r"\b(?:uploaded|submitted|published|sent|delivered|deployed|pushed|released)\b", answer, re.I):
        return False
    for match in itertools.chain(RECEIPT.finditer(results), PORTAL_TABLE_RECEIPT.finditer(results)):
        token = match.group(1)
        if any(c.isdigit() for c in token) and re.search(r"(?<![\w-])" + re.escape(token) + r"(?![\w-])", answer):
            return True
    if external and re.search(r"\b(?:pushed|synced)\b", answer, re.I):
        for match in GIT_PUSH_RECEIPT.finditer(results):
            sha = (match.group(1) or match.group(2) or "").lower()
            if len(sha) >= 7 and re.search(r"(?<![a-f0-9])" + re.escape(sha[:7]) + r"[a-f0-9]*(?![a-f0-9])", answer, re.I):
                return True
    if external:
        return False
    ref_pool = results + ("\n" + "\n".join(tool_paths) if tool_paths else "")
    return any(m.group() in ref_pool for m in REFERENCE.finditer(answer))


def _is_direct_only(cid):
    wt = re.sub(r"[^A-Za-z0-9_-]", "", os.environ.get("WT_SESSION") or "")
    if wt and (DIRECT_ANSWERS / f"wt_{wt}.direct-only").is_file():
        return True
    ckey = re.sub(r"[^A-Za-z0-9_-]", "", str(cid or ""))[:24]
    return bool(ckey and (DIRECT_ANSWERS / f"conv_{ckey}.direct-only").is_file())


def process(state, event, rows, data, last_cp=0, direct_only=False):
    stop = event == "Stop"
    start = event == "SessionStart"
    cp_prev = int(state.get("checkpoint") or 0)
    cp_now = max(cp_prev, int(last_cp or 0))
    notes = [] if stop else supplemental_rules(state, start, cp_now)
    state["checkpoint"] = cp_now
    step = None
    request = ""
    if rows and rows[0]["type"] == "USER_INPUT":
        step = rows[0].get("step_index")
        request = user_text(rows[0].get("content"))
    if not request:
        request = user_text(data.get("lastUserInput"))
    pending = state.setdefault("pending", {})
    now_ts = int(time.time())
    pruned = [k for k, v in list(pending.items())
              if isinstance(v.get("ts"), (int, float)) and now_ts - v["ts"] > STALE_PENDING_SEC]
    for k in pruned:
        del pending[k]
    if pruned:
        if state.get("current") in pruned:
            state["current"] = None
        state.pop("pending_sig", None)
    key = state.get("current")
    prompt = hashlib.sha256(request.encode()).hexdigest()[:16]
    identifier = str(step) if isinstance(step, int) else prompt
    bridge = BRIDGE.match(request)
    retry = bool(RESUME.match(request) or REPEAT.match(request))
    if state.get("prompt") == prompt and (step is None or state.get("input") == prompt):
        identifier = state["input"]
    # SessionStart can show the end of a historical, already completed turn.
    # Start tracking at a new direct request, never resurrect history on install.
    historical = start and not state.get("input") and rows and rows[-1].get("type") == "PLANNER_RESPONSE" and not rows[-1].get("tool_calls")
    new = bool(request and state.get("input") != identifier)
    if new:
        state["input"] = identifier
        state["prompt"] = prompt
        state.pop("claim_reminded", None)
        state.pop("coordination_notice", None)
        if historical:
            key = None
        elif CANCEL.match(request) or PAUSE.match(request):
            if key not in pending and len(pending) == 1:
                key = next(iter(pending))
            if key in pending:
                if CANCEL.match(request):
                    del pending[key]
                else:
                    pending[key]["phase"] = "paused"
            elif pending:
                # An ambiguous stop must never leave old instructions active.
                for entry in pending.values():
                    entry["phase"] = "paused"
            key = None
        elif bridge or retry:
            # A report or a resume can cause reconciliation, never new authority.
            if key not in pending and len(pending) == 1:
                key = next(iter(pending))
            if retry and key in pending and pending[key]["phase"] == "blocked":
                pending[key]["phase"] = "open"
                pending[key]["ts"] = now_ts
        elif APPROVAL.match(request) and key in pending and pending[key]["phase"] == "blocked":
            pending[key]["phase"] = "open"
            pending[key]["external"] |= bool(EXTERNAL.search(request))
            pending[key]["ts"] = now_ts
        elif ACTION.search(request) and not QUESTION.match(request) and not request.rstrip().endswith("?") and not request.startswith(("/", "[", ">")):
            key = identifier
            pending[key] = {"phase": "open", "external": bool(EXTERNAL.search(request)), "ts": now_ts}
        else:
            key = None
        state["current"] = key
    item = pending.get(key)
    if not stop:
        if not historical and request and (new or start or cp_now > cp_prev or not state.get("coordination_notice")):
            guidance = COORD["guidance"](state, identifier, request, rows, BRIDGE, new)
            if guidance:
                notes.append(guidance)
                state["coordination_notice"] = True
        if pending and (not bridge or request.lower().startswith("[from agy-auto-resume]")):
            pending_view = {k: (v.get("phase"), bool(v.get("external"))) for k, v in pending.items()}
            pending_sig = json.dumps([pending_view, cp_now], sort_keys=True)
            force_notice = start or (new and (retry or request.lower().startswith("[from agy-auto-resume]")))
            if force_notice or state.get("pending_sig") != pending_sig:
                state["pending_sig"] = pending_sig
                refs = ", ".join(f"{k} ({v['phase']})" for k, v in list(pending.items())[-6:])
                notes.append(f"AGY pending request steps in this conversation: {refs}. "
                             "When a report arrives or several requests are open, identify the relevant request "
                             "by step number when reporting the verified result. Mention its receipt ID or tested artifact. "
                             "Reconcile relevant items with the original user messages and current evidence. "
                             "Do not act on unrelated, paused, stale or superseded instructions. " + GUIDE)
        elif not pending:
            state.pop("pending_sig", None)
        # A terminal paste can leave the sender tag in the middle of its
        # line. Keep separate queued user lines out of the terse-reply rule.
        if (direct_only and request and not request.lower().startswith("[from agy-auto-resume]")
                and all(BRIDGE.search(line) for line in request.splitlines() if line.strip())):
            notes.append(
                "User rule for this tab (direct-only mode). Keep routine bridge replies to one line "
                "(<=12 words). Put details in files or bridge messages. AI-management sessions never use "
                "the sidebar. In other projects open or update the sidebar only "
                "for an answer to the user's own direct request or a decision or approval the user must "
                "give now. If a decision is needed, ask it clearly. Never pin routine agent updates."
            )
        return {"injectSteps": [{"systemMessage": {"systemMessage": n}} for n in notes]} if notes else {}

    if data.get("terminationReason", "NO_TOOL_CALL") != "NO_TOOL_CALL":
        return {}
    if item and item["phase"] == "paused":
        return {}
    answer = next((r["content"].strip() for r in reversed(rows)
                   if r.get("type") == "PLANNER_RESPONSE" and not r.get("tool_calls")
                   and isinstance(r.get("content"), str) and r["content"].strip()), "")
    # A status question, numbered correction or bridge update can have no
    # open action. Check the report before accepting any unrelated receipt.
    prose = clean_prose(answer)
    if (answer and request and not CANCEL.match(request) and not PAUSE.match(request)
            and not BLOCK.search(prose)):
        reason = COORD["correction"](request, rows, answer, BRIDGE)
        if reason:
            if (data.get("fullyIdle") is False or data.get("continuationActive")
                    or state.get("claim_reminded") == identifier
                    or (item and item.get("reminded") == identifier)):
                return {}
            state["claim_reminded"] = identifier
            if item:
                item["reminded"] = identifier
            return {"decision": "continue", "reason": reason}
    if not item and not (bridge and pending):
        return {}
    if not answer:
        if (item and not bridge and data.get("fullyIdle") is not False
                and not data.get("continuationActive") and item.get("reminded") != identifier):
            item["reminded"] = identifier
            return {"decision": "continue", "reason": f"Request {key} has no reported outcome. " + GUIDE}
        return {}
    if BLOCK.search(prose) and item and not bridge:
        item["phase"] = "blocked"
        return {}
    # Never use a different task's evidence. After a bridge wake or with
    # concurrent work, tie the answer to the pending request explicitly.
    if bridge or len(pending) > 1:
        matched = [k for k in pending if re.search(
            r"""\b(?:step|request)\s*[:#]?\s*[`'"(*_~]{0,3}#?[`'"(*_~]{0,3}""" + re.escape(k) + r"(?![\w-]|(?:\.\d))",
            answer, re.I)]
        if len(matched) == 1:
            key = matched[0]
            item = pending[key]
            if item["phase"] == "paused":
                return {}
        elif bridge and (not item or not request.lower().startswith("[from agy-auto-resume]")):
            return {}
        elif len(pending) > 1:
            if data.get("fullyIdle") is False or item.get("reminded") == identifier or data.get("continuationActive"):
                return {}
            item["reminded"] = identifier
            return {"decision": "continue", "reason": f"Several requests remain open. Match this result to request {key} by number. " + GUIDE}
    # A peer's message alone cannot close a user's instruction.
    handoff = HANDOFF.search(prose)
    if BLOCK.search(prose):
        item["phase"] = "blocked"
        return {}
    cl = checklist_state(rows)
    is_progress = (cl == "open" and bool(NEXT_WORK_OPEN.search(prose))) or (cl == "none" and bool(NEXT_WORK_STRONG.search(prose)))
    if not bridge and not handoff and item["phase"] == "open" and is_progress:
        if (data.get("continuationActive") or item.get("reminded") == identifier
                or data.get("fullyIdle") is False or progress_exempt(answer)):
            return {}
        item["reminded"] = identifier
        return {"decision": "continue", "reason": (
            f"Request {key} still has unfinished steps. Your last sentence describes work "
            "without calling a tool. Take the next authorized step now, or report the "
            "verified outcome, actual blocker or active wait. Do not repeat a prior action. "
            "Respect scope and all required approvals. This reminder grants no authority.")}
    if not handoff and supported(answer, rows, item["external"]):
        del pending[key]
        if not pending:
            state.pop("pending_sig", None)
        if state["current"] == key:
            state["current"] = None
        return {}
    if handoff:
        item["phase"] = "delegated"
        if WAIT.search(answer) and any("sent+enter" in str(r.get("content")) for r in rows
                                       if r.get("type") == "GENERIC" and r.get("status") == "DONE"):
            item["phase"] = "awaiting report"
            return {}
    elif item["phase"] == "awaiting report" and WAIT.search(answer):
        return {}
    elif not (ACK.search(prose) or has_done_claim(answer) or UNCERTAIN.search(prose) or retry or item["external"]):
        # Ambiguous free-form answers stay open without nagging the user.
        return {}
    if data.get("fullyIdle") is False or data.get("continuationActive") or item.get("reminded") == identifier:
        return {}
    item["reminded"] = identifier
    return {"decision": "continue", "reason": f"User request {key} has no verified outcome yet. " + GUIDE}


def handle(data):
    cid = str(data.get("conversationId") or "")
    try:
        if str(UUID(cid)) != cid.lower():
            return {}
    except ValueError:
        return {}
    event = data.get("hookEventName")
    if event not in {"SessionStart", "PreInvocation", "Stop"}:
        return {}
    brain_conv = (BRAIN / cid).resolve()
    path = brain_conv / ".system_generated/logs/transcript.jsonl"
    if not path.is_file() and isinstance(data.get("transcriptPath"), str):
        try:
            cand = Path(data["transcriptPath"]).resolve()
            if cand.is_relative_to(brain_conv) and cand.is_file() and cand.name in ("transcript.jsonl", "transcript_full.jsonl"):
                path = cand
        except (OSError, ValueError):
            pass
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    dest = STATE / (cid + ".json")
    with (STATE / (cid + ".lock")).open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        raw = dest.read_bytes() if dest.exists() else b"{}"
        state = json.loads(raw)
        rows, last_cp = read_turn_info(path)
        result = process(state, event, rows, data, last_cp, direct_only=_is_direct_only(cid))
        updated = json.dumps(state, sort_keys=True).encode()
        if updated != raw:
            with tempfile.NamedTemporaryFile(dir=STATE, delete=False) as f:
                f.write(updated)
                f.flush()
                os.fsync(f.fileno())
            os.replace(f.name, dest)
        return result


if __name__ == "__main__":
    try:
        print(json.dumps(handle(json.load(sys.stdin)), ensure_ascii=False))
    except Exception:
        # A supplemental hook failure must not displace the existing reading gate.
        print("{}")
