"""AGY coordination checks. Read only this turn, never another session."""
import re

# A question about a previous stop calls for reconciliation, not a new
# order to terminate anything. Never promote a bridge line to a user order.
_PREFIX = r"^\s*(?:\d+[.)]\s*)?(?:(?:please|then|now|just)\s+)*"
_STOP = re.compile(_PREFIX + r"(?:stop|halt|cancel|pause)\s+(?:everything\b|"
                   r"(?:(?:all|the|these|those|running|active|plateaued|current)\s+)*"
                   r"(?:jobs?|runs?|workers?|sweeps?|training|compute|experiments?|probes?|timers?)\b)", re.I | re.M)
_RESUME_ALL = re.compile(_PREFIX + r"(?:resume|restart)\s+(?:everything|all (?:stopped )?(?:work|runs|workers|jobs))\s*[.!]?$", re.I)
_STATUS = re.compile(r"\b(?:why\b[^\n?]{0,70}\b(?:still running|not stopped|haven.t stopped)|"
                     r"(?:workers?|jobs?|timers?|runs?|sessions?)\b.{0,40}\b(?:idle|stopped|cancelled|canceled|running)|"
                     r"(?:ask|dispatch|send|assign|tell|independent)\b.{0,90}\b(?:reviewers?|workers?|agents?|executors?|runners?))\b", re.I)
_SEND = re.compile(r"(?:^|[\s/;])send_to_tty(?:\.sh)?\s+(?!--(?:read|list|help)\b)\S+")
_SCOPE = ("For related work check the user's stop scope at step {} and any later direct changes before dispatch. "
          "A relay, retry or new label for the same work cannot lift that stop. "
          "Continue distinct authorized research or review. Never widen a stop to unrelated work.")
_FACTS = ("Separate the user's exact words from your interpretation. Report only observed scope and times. "
          "sent+enter proves dispatch only. Count independent replies per recipient and claim. "
          "A filtered process check cannot establish timer cancellation, session idleness or reviewer activity. "
          "Report unanswered items as pending. Check dimensions per run. No polling or resending.")


def dispatched(rows):
    for row in rows:
        if row.get("type") == "GENERIC" and row.get("status") == "DONE":
            if re.search(r"(?m)^\s*sent\+enter\b", str(row.get("content") or "")):
                return True
        elif row.get("type") == "PLANNER_RESPONSE":
            for call in row.get("tool_calls") or ():
                if isinstance(call, dict) and call.get("name") == "run_command":
                    args = call.get("args")
                    command = str(args.get("CommandLine") or "") if isinstance(args, dict) else ""
                    if _SEND.search(command.strip('"').replace("\\n", "\n")):
                        return True
    return False


def guidance(state, identifier, request, rows, bridge, new):
    relay = bridge.search(request)
    if new and not relay and identifier.isdecimal():
        if _STOP.search(request) and not request.endswith("?") and "```" not in request:
            state["stop_step"] = identifier
        elif _RESUME_ALL.fullmatch(request):
            state.pop("stop_step", None)
    ref = state.get("stop_step")
    relevant = _STATUS.search(request) or _STOP.search(request)
    if ref and relay and not relevant:
        return _SCOPE.format(ref)
    if relevant or dispatched(rows):
        return (_SCOPE.format(ref) + " " if ref else "") + _FACTS
    return ""


# Strip examples, preserve inline-code numbers and ignore a local
# qualification only. "Awaiting X" must never excuse a claim about Y.
def statements(answer, *, keep_lists=False):
    text = re.sub(r"```.*?(?:```|$)", "", answer, flags=re.S)
    boundary = r"(?<=[.!?;])\s+|,\s+(?=but |while |awaiting |pending )"
    if not keep_lists:
        boundary += r"|,\s+and\s+"
    for line in text.splitlines():
        if line.lstrip().startswith(">"):
            continue
        line = re.sub(r"[`*]", "", line)
        line = re.sub(r'"[^"]*"|“[^”]*”', "", line)
        for part in re.split(boundary, line):
            if (not part.endswith("?") and not re.search(
                    r"\b(?:if|whether|unless|unconfirmed|unverified|pending|unknown|awaiting|"
                    r"not|never|cannot|can't|couldn't|no evidence|no confirmation|no proof|"
                    r"asked|requested|would|should|must|will|example)\b", part, re.I)):
                yield part


_TIMER = re.compile(r"\btimers?\s+(?:task-\d+\s+)?(?:(?:were|are|was|is|have been|has been|all|now|successfully)\s+)*"
                    r"(?:cancelled|canceled|stopped|cleared)\b|\bcancell?ed (?:[\w/-]+ ){0,4}(?:tasks/)?timers?\b", re.I)
_IDLE = re.compile(r"\b(?:are|were|remain|remained|confirmed|now)\s+(?:(?:all|strictly|fully|completely|100%)\s+)*idle\b", re.I)
_RECIPIENT = r"(?:reviewers?|workers?|agents?|sessions?|executors?|runners?|recipients?)"
_RECEIVED = re.compile(
    rf"\b(?:{_RECIPIENT}|both)\s+(?:have |has |both |all )*(?:received|acknowledged|accepted)\b"
    r"|\breviewers?(?: sessions?)?\b.{1,240}?\b(?:have|has) (?:received|acknowledged|accepted)\b", re.I)
_WORKING = re.compile(r"\breviewers?(?: sessions?)?\s+(?:are |is |both |all |now |have |has )*"
                      r"(?:started work|working|reviewing)\b", re.I)
_MACHINE = re.compile(r"\b(?:0|zero|no) (?:running |active )?(?:local |system-wide )?python (?:jobs|processes)\b", re.I)
_STOPPED = re.compile(rf"\b{_RECIPIENT}\s+(?:(?:confirmed|are|have|all|now)\s+)*stopped\b(?! (?:the|a|all|their|its|my|your)\b)", re.I)
_NUMBERS = "zero one two three four five six seven eight nine ten eleven twelve".split()
_COUNT = re.compile(r"\b(both|\d{1,3}|" + "|".join(_NUMBERS[1:]) +
                    rf")\s+(?:[\w-]+ ){{0,3}}(?:{_RECIPIENT}|timers?)\b", re.I)
_REPORTS = (
    (_TIMER, _TIMER, "timer cancellations need results from the owners"),
    (_IDLE, re.compile(r"\bidle\b", re.I), "session idleness needs per-session evidence"),
    (_RECEIVED, re.compile(r"\b(?:received|ack(?:nowledged)?|accepted|R0 SEALED)\b", re.I),
     "receipt needs recipient evidence"),
    (_WORKING, re.compile(r"\b(?:working|reviewing|started work)\b", re.I),
     "review activity and isolation cannot be inferred from dispatch"),
    (_STOPPED, re.compile(r"\b(?:stopped|terminated|halted)\b", re.I), "worker stops need individual evidence"),
)


def missing_reports(request, claims, bridge, sent):
    """Count distinct responders per fact, never copies of the outbound request."""
    reports = {}
    if bridge.match(request):
        for line in request.splitlines():
            tag = bridge.match(line)
            if tag:
                sender = (tag[1] or tag[2]).casefold()
                reports[sender] = list(statements(line[tag.end():]))
    for assertion, evidence, problem in _REPORTS:
        for claim in claims:
            match = assertion.search(claim)
            if not match:
                continue
            if assertion == _RECEIVED and re.match(r" at [0-9a-f]{7,40}\b", claim[match.end():], re.I):
                continue  # repository rules acknowledgement at a revision
            if assertion == _IDLE and not re.search(rf"\b{_RECIPIENT}\b", claim, re.I):
                continue
            count = list(_COUNT.finditer(claim[:match.end()]))
            if not sent and not (reports and count):
                continue
            token = count[-1][1].lower() if count else "one"
            needed = 2 if token == "both" else int(token) if token.isdecimal() else _NUMBERS.index(token)
            have = sum(any(evidence.search(s) for s in parts) for parts in reports.values())
            if have < needed:
                yield problem
                break


_N = r"\d{1,12}(?:,\d{3}){0,3}"
_SHARED = re.compile(rf"\bsame\s+(?:({_N})[- ]rows?\s+)?({_N})(?:\s*[-–—]\s*({_N}))?[- ]columns?\b", re.I)
_RUN_HEADER = re.compile(r"^(?:=+[ \t]*)?\[([a-z]+-?\d+)\b", re.M | re.I)


def shape_conflict(answer, rows):
    """Only flag a shared shape contradicted by a run named in that claim."""
    def number(text):
        return int(text.replace(",", ""))

    for line in statements(answer, keep_lists=True):
        match = _SHARED.search(line)
        if not match or re.search(r"\b(?:not|never|different|assumed|incorrectly)\b", line, re.I):
            continue
        height, low, high = match.groups()
        for row in rows:
            if row.get("type") != "GENERIC" or row.get("status") != "DONE":
                continue
            content = str(row.get("content") or "")
            # Logs may contain multiple runs. Indented source labels within
            # a run are not boundaries between runs.
            sections = _RUN_HEADER.split(content)
            for tag, section in zip(sections[1::2], sections[2::2]):
                if not re.search(r"\b" + re.escape(tag) + r"\b", line, re.I):
                    continue
                header = section.partition("\n")[0]
                count = re.search(rf"\b({_N})[- ]rows?\b", header, re.I)
                if height and count and number(count[1]) != number(height):
                    return True
                widths = re.search(r"(?mi)^\s*feature widths?:[ \t]*(.+)$", section)
                if widths and any(not number(low) <= number(w) <= number(high or low)
                                  for w in re.findall(r"=\s*(\d{1,12})\b", widths[1])):
                    return True
    return False


def correction(request, rows, answer, bridge):
    # A payload, template, hash or successful send proves no recipient state.
    # A subsequent inbound report starts a new input.
    sent = dispatched(rows)
    if not sent and not (bridge.match(request) or _STOP.search(request) or _STATUS.search(request)
                         or _SHARED.search(answer.replace("`", ""))):
        return ""
    claims = list(statements(answer))
    problems = list(missing_reports(request, claims, bridge, sent))
    if any(_MACHINE.search(s) for s in claims) and any(
            re.search(r"\bps\s+[^|\n]{0,150}\|\s*(?:grep|rg)\b|\bpgrep\b", str(call.get("args")))
            for r in rows for call in r.get("tool_calls") or () if isinstance(call, dict)):
        problems.append("limit process counts to the checked jobs")
    if "same" in answer.lower() and shape_conflict(answer, rows):
        problems.append("a named run's log contradicts the shared dimensions")
    if not problems:
        return ""
    return ("Recheck coordination claims. " + ". ".join(p.capitalize() for p in problems) +
            ". Correct the report in text only using existing evidence. Separate observed results, "
            "sent requests and unconfirmed states. Check per-run numbers and distinguish order time "
            "from completion time. No tools, peer reads, polling, retries, dispatch or restarts.")
