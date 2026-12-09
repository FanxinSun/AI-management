#!/usr/bin/env python3
"""The user's own words, by command: every prompt the user typed into an AI session of a project.

The User's Words Rule (The_Users_Words_Rule.md, beside this file) asks a session to work from what
the user typed, word for word: in a handover, after a compaction or a takeover, when it passes a
correction on, and before it writes "done". Memory, a summary and another session's relay are not
the user's words. Every agent keeps a history of the prompts typed into it; this script reads those
histories, each the way its store is keyed, and prints the prompts of one project in time order.

Usage:
  user_words.py PROJECT [PROJECT ...] [--since WHEN] [--until WHEN] [--session TEXT]
                [--all-kinds] [--max-chars N] [--tsv]
  user_words.py --verify FILE [FILE ...] [--project PROJECT ...]
  user_words.py --selftest

  PROJECT      an absolute folder; a session counts when its working folder is that folder or lies
               below it (the folder need not exist any more)
  --since, --until   local time, "YYYY-MM-DD" or "YYYY-MM-DD HH:MM" (--until a bare day: its end)
  --session    only sessions whose title or id contains TEXT (case-insensitive)
  --all-kinds  also print what is left out by default: messages that other sessions typed into the
               tab through the bridge ("[from <sender>] ..."), bare slash commands and shell lines
  --max-chars  cut each prompt after N characters and say how many were cut (default: no cut)
  --tsv        one line per prompt: time, brand, session id, title, kind, text (tabs and newlines
               in the text written as \\t and \\n)
  --verify     read FILE and check that every quotation it gives as the user's words was typed by
               the user (see "What --verify checks"); with --project, only in those projects'
               prompts, otherwise in the prompts of every project on this machine

Kinds:
  user          typed by the user
  command       a slash command that carries text of the user's (three words or more after its
                name, as in "/goal <what to do>"): printed by default
  user+bridge   a "[from <sender>]" message begins inside the prompt: a bridge message landed while
                the user was typing. Printed whole and marked; only the words before the mark are
                the user's
  bridge        begins "[from <sender>]": typed by another session, NOT the user. Left out
  slash         a slash command with no text of the user's (/model, /usage, /rename <title>). Left out
  shell         a shell line run from the prompt (agy). Left out

What --verify checks. A quotation is text in double quotation marks (straight or curly; marks
inside marks belong to the outer quotation), or a block of ">" lines. It counts as given as the
user's words when
  - words that name the user as its source stand before it in the same sentence of its paragraph
    or list item: "the user said/asked/wrote/typed/instructed/answered/ruled/approved/confirmed",
    "the user's words", "user instruction(s)", "user defect order", "user approval/authorization/
    request/correction/ruling/feedback", "User:", "(user, <date>:", "verbatim". Inside a
    parenthesis that opens after those words a quotation counts only at the parenthesis's start
    or after a colon: 'approved ("yes")' gives the user's words, 'instruction (typed in "the
    planner tab"): "..."' gives a tab's name first; or
  - "(the user, <date>)", "(user, <date>)" or "(verbatim)" follows it directly; or
  - it begins an item of a list that stands under a line which names the user as the source and
    ends with a colon ("Plain-text user instructions in <session> (<when>):"); what follows the
    quotation in that item is the author's own comment and is not checked; or
  - it is a block of ">" lines and the line above the block names the user as its source.
Three words or more: the quotation must be found in one prompt the user typed. "[...]", "[…]",
"..." and "…" inside it mean words left out: the parts must be found in that order. Fewer than
three words: it is confirmed only when it is the whole of a prompt ("go", "yes"); otherwise it is
reported as not checked. Spaces and line breaks are compared loosely, typographic quotation marks
as plain ones, and code marks (backticks) as spaces; a line break written out as backslash-n and a
backslash before a quotation mark are read as what they stand for. Nothing else: a corrected typo
is a different text. When several prompts hold the words, the one typed last before FILE was
written is named. A paragraph that holds the comment "user-words: skip" is not checked. Single
quotation marks are not read.

It changes nothing. Exit status: 0 on a normal run (whatever was found) and when every checked
quotation was found; 1 when --verify did not find a quotation, or --selftest fails; 2 on a usage
error. Homes can be overridden with CLAUDE_HOME, CODEX_HOME, AGY_HOME (default
~/.gemini/antigravity-cli) and GEMINI_HOME (default ~/.gemini/tmp).

What it cannot see: a prompt typed on another machine, an agent that is not listed here (find its
store and say so), a store the user has cleared, and what the user said outside a prompt. A
quotation from the standing rules of ~/AI-management (such as a pasted HANDOVER_RULES.md block) is
skipped by --verify when checking another file, and still checked when --verify runs on that rule
file itself.
"""
import datetime
import json
import os
import re
import sys
import tempfile
from pathlib import Path

BRIDGE_AT_START = re.compile(r"\s*\[from [^\]\n]{1,80}\]")
BRIDGE_INSIDE = re.compile(r"\[from [^\]\n]{1,80}\]")
SLASH = re.compile(r"/[A-Za-z][\w:-]*")
RENAME = re.compile(r"/rename\s+(\S.*)")
PASTED = re.compile(r"\[Pasted text #(\d+)[^\]]*\]")

# Words that name the user as the source of what is quoted after them:
#   "the user said", "the user has then asked"           a verb, with at most two small words before it
#   "the user's words", "plain-text user instructions"   a noun, with at most three other words before it
#   "User:", "User (typed in agy:1):"                    a colon, when a quotation follows it directly
#   "(user, 2027-01-15: ..."                             this repository's own way of citing the user
#   "verbatim"
# "Beyond the user's words", "not the user's words", "without the user's approval" name no source.
NOT_BETWEEN = (r"(?:can|may|might|will|would|should|must|could|shall|to|cannot|did|does|do|is|was|were|are|if|when|"
               r"who|that|then|and|or|the|a|an|not|never|for|of|in|on|with|by)")
USER_SOURCE = re.compile(
    r"\buser\s+(?:(?:has|had|then|also|later|already|explicitly|directly|just|first|now)\s+){0,2}"
    r"(?:said|says|asked|asks|wrote|writes|typed|instructed|ordered|ruled|answered|replied|approved|"
    r"authori[sz]ed|confirmed|requested|reported|told|corrected|objected|decided|stated|added|clarified)\b"
    r"|(?<!beyond the )(?<!not the )(?<!without the )(?<!outside the )"
    r"\buser(?:'s|\u2019s)?\s+(?:(?!" + NOT_BETWEEN + r"\b)[^\s\"\u201c\u201d]+\s+){0,3}"
    r"(?:words?|requests?|instructions?|orders?|rulings?|corrections?|objections?|answers?|repl(?:y|ies)|"
    r"approvals?|authori[sz]ations?|messages?|prompts?|directives?|decisions?|confirmations?|statements?|"
    r"feedback|quotations?)\b"
    r"|\buser\s*(?:\([^)\n]{0,80}\))?\s*:(?=\s*[`*_]*[\"\u201c])"
    r"|\((?:the\s+)?user,[^)\"\u201c\n]{0,60}:"
    r"|\bverbatim\b",
    re.IGNORECASE,
)
# The end of a sentence between the words that name the user and a quotation: the quotation is then not theirs.
SENTENCE_END = re.compile(r"[.!?][)\]*_`'\u2019]*\s+(?=[`*_(\[]*[A-Z])")
# Words directly before a quotation that name a session, brand, tab or heading rather than the user's words:
#   'agy "e2 viz planner" (2548)', 'in "the planner tab"', 'under "Beyond the user\'s words"', '(session: "x")'.
# A colon after a brand or place ('in agy: "..."', 'in this session: "..."') still introduces the user's words.
NON_QUOTE_BEFORE = re.compile(
    r"(?:\b(?:Claude\s+Code|claude|agy|Antigravity|Codex|Gemini(?:\s+CLI)?)\s+"
    r"|\b(?:in|from|into|under)\s+"
    r"|\b(?:session|tab|window|terminal|thread)\s+"
    r"|[(,]\s*(?:session|tab|window|terminal|thread)\s*:\s*)[`*_]*$",
    re.IGNORECASE,
)
# The same, written directly after a quotation.
SOURCE_AFTER = re.compile(r"\s*[,.;:]?\s*\((?:(?:the\s+)?user,|verbatim\b)", re.IGNORECASE)
ELISION = re.compile(r"\[\s*(?:\.\.\.|\u2026)\s*\]|\.\.\.|\u2026")
SKIP_MARK = re.compile(r"user-words:\s*skip", re.IGNORECASE)
LIST_ITEM = re.compile(r"\s*(?:[-*+]|\d+[.)])\s")
MARKS = '"\u201c\u201d'
BEFORE_OPEN = " \t([{`*_>"        # what stands before an opening straight mark
AFTER_CLOSE = " \t.,;:!?)]}`*_"   # what stands after a closing straight mark
MIN_WORDS = 3
SHOWN = ("user", "command", "user+bridge")


def homes():
    home = Path.home()
    return {
        "claude": Path(os.environ.get("CLAUDE_HOME") or home / ".claude"),
        "codex": Path(os.environ.get("CODEX_HOME") or home / ".codex"),
        "agy": Path(os.environ.get("AGY_HOME") or home / ".gemini" / "antigravity-cli"),
        "gemini": Path(os.environ.get("GEMINI_HOME") or home / ".gemini" / "tmp"),
    }


def parse_ms(ts):
    """Epoch milliseconds from a number (seconds or milliseconds) or an ISO-8601 timestamp string."""
    if isinstance(ts, (int, float)):
        return int(ts * 1000) if ts < 10 ** 11 else int(ts)
    if not isinstance(ts, str) or not ts:
        return None
    s = ts[:-1] + "+00:00" if ts.endswith(("Z", "z")) else ts
    try:
        return int(datetime.datetime.fromisoformat(s).timestamp() * 1000)
    except ValueError:
        return None


def under(path, workspaces):
    """True when path is one of the workspaces or lies below one. No workspace: everything."""
    if workspaces is None:
        return True
    if not isinstance(path, str) or not path:
        return False
    p = path.rstrip("/") or "/"
    return any(p == w or p.startswith(w.rstrip("/") + "/") for w in workspaces)


def jsonl(path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if isinstance(row, dict):
                    yield row
    except OSError:
        return


def kind_of(text, raw_type=None):
    """One of: user, command, user+bridge, bridge, slash, shell."""
    if raw_type == "shell":
        return "shell"
    if BRIDGE_AT_START.match(text):
        return "bridge"
    m = SLASH.match(text)
    if m and (raw_type == "slash_command" or text[m.end():m.end() + 1] in ("", " ", "\n", "\t")):
        rest = text[m.end():]
        if len(rest.split()) < MIN_WORDS:
            return "slash"
        return "user+bridge" if BRIDGE_INSIDE.search(rest) else "command"
    if BRIDGE_INSIDE.search(text):
        return "user+bridge"
    return "user"


def claude_prompts(h, workspaces):
    """(ms, session id, text, raw type, note) for each prompt in Claude Code's history, and user-given titles."""
    root = h["claude"]
    out, titles, renames = [], {}, {}
    sess_dir = root / "sessions"
    if sess_dir.is_dir():
        for sf in sorted(sess_dir.glob("*.json")):
            try:
                rec = json.loads(sf.read_text(encoding="utf-8", errors="replace"))
            except (OSError, ValueError):
                continue
            if (isinstance(rec, dict) and rec.get("sessionId") and isinstance(rec.get("name"), str)
                    and rec.get("nameSource") == "user" and rec["name"].strip()):
                titles[str(rec["sessionId"])] = rec["name"].strip()
    for r in jsonl(root / "history.jsonl"):
        sid = str(r.get("sessionId") or "")
        raw_disp = r.get("display")
        if sid and isinstance(raw_disp, str):
            m = RENAME.match(raw_disp)
            if m:
                renames[sid] = m.group(1).strip()
        if not under(r.get("project"), workspaces):
            continue
        text = raw_disp
        ts = r.get("timestamp")
        if not isinstance(text, str) or not isinstance(ts, (int, float)):
            continue
        pasted = r.get("pastedContents") if isinstance(r.get("pastedContents"), dict) else {}
        missing = []

        def fill(m, pasted=pasted, missing=missing):
            item = pasted.get(m.group(1))
            if isinstance(item, dict):
                if isinstance(item.get("content"), str):
                    return item["content"]
                if isinstance(item.get("contentHash"), str):
                    try:
                        return (root / "paste-cache" / (item["contentHash"] + ".txt")).read_text(
                            encoding="utf-8", errors="replace")
                    except OSError:
                        pass
            missing.append(m.group(0))
            return m.group(0)

        text = PASTED.sub(fill, text)
        note = ("pasted text not kept in the history: " + ", ".join(missing)) if missing else ""
        out.append((int(ts), sid, text, None, note))
    titles.update(renames)
    return out, titles


def agy_prompts(h, workspaces):
    root = h["agy"]
    out, titles, renames = [], {}, {}
    db = root / "conversation_summaries.db"
    if db.is_file():
        try:
            import contextlib
            import sqlite3
            import urllib.parse
            uri = "file:%s?mode=ro" % urllib.parse.quote(str(db.resolve()), safe="/:")
            with contextlib.closing(sqlite3.connect(uri, uri=True, timeout=1.0)) as con:
                for cid, title in con.execute("SELECT conversation_id, title FROM conversation_summaries"):
                    if isinstance(cid, str) and cid and isinstance(title, str) and title.strip():
                        titles[cid] = title.strip()
        except Exception:
            pass
    for r in jsonl(root / "history.jsonl"):
        cid = str(r.get("conversationId") or "")
        text = r.get("display")
        if cid and isinstance(text, str):
            m = RENAME.match(text)
            if m:
                renames[cid] = m.group(1).strip()
        if not under(r.get("workspace"), workspaces):
            continue
        ts = r.get("timestamp")
        if not isinstance(text, str) or not isinstance(ts, (int, float)):
            continue
        out.append((int(ts), cid, text, r.get("type"), ""))
    titles.update(renames)
    return out, titles


def gemini_prompts(h, workspaces):
    root = h["gemini"]
    base = root / "tmp" if (root / "tmp").is_dir() else root
    out = []
    if not base.is_dir():
        return out, {}
    for d in sorted(base.iterdir()):
        if not d.is_dir():
            continue
        lj = d / "logs.json"
        if not lj.is_file():
            continue
        pr = d / ".project_root"
        try:
            proj = pr.read_text(encoding="utf-8", errors="replace").strip() if pr.is_file() else ""
        except OSError:
            proj = ""
        if not under(proj, workspaces):
            continue
        try:
            rows = json.loads(lj.read_text(encoding="utf-8", errors="replace"))
        except (OSError, ValueError):
            continue
        if not isinstance(rows, list):
            continue
        for r in rows:
            if not isinstance(r, dict) or r.get("type") not in (None, "user"):
                continue
            text = r.get("message")
            ms = parse_ms(r.get("timestamp"))
            if not isinstance(text, str) or ms is None:
                continue
            out.append((ms, str(r.get("sessionId") or ""), text, None, ""))
    return out, {}


def codex_prompts(h, workspaces):
    root = h["codex"]
    threads = None
    if workspaces is not None:
        threads = set()
        sess = root / "sessions"
        if sess.is_dir():
            for f in sorted(sess.rglob("rollout-*.jsonl")):
                try:
                    with open(f, "r", encoding="utf-8", errors="replace") as fh:
                        first = json.loads(fh.readline() or "{}")
                except (OSError, ValueError):
                    continue
                payload = first.get("payload") if isinstance(first, dict) else None
                if isinstance(payload, dict) and under(payload.get("cwd"), workspaces):
                    tid = payload.get("id") or payload.get("session_id")
                    if tid:
                        threads.add(tid)
    out = []
    for r in jsonl(root / "history.jsonl"):
        sid = r.get("session_id")
        text = r.get("text")
        ts = r.get("ts")
        if not isinstance(text, str) or not isinstance(ts, (int, float)):
            continue
        if threads is not None and sid not in threads:
            continue
        out.append((int(ts * 1000) if ts < 10 ** 11 else int(ts), str(sid or ""), text, None, ""))
    titles = {}
    for r in jsonl(root / "session_index.jsonl"):
        if r.get("id") and isinstance(r.get("thread_name"), str):
            titles[str(r["id"])] = r["thread_name"]
    return out, titles


BRANDS = (
    ("Claude Code", "claude", claude_prompts),
    ("agy", "agy", agy_prompts),
    ("Codex", "codex", codex_prompts),
    ("Gemini CLI", "gemini", gemini_prompts),
)


def collect(workspaces):
    """Every prompt of the workspaces (None: of every project), oldest first, and one status row per brand.

    A prompt is a dict: ms, brand, session, title, kind, text, note, mine (the part the user typed)
    and theirs (the part another session typed)."""
    h = homes()
    prompts, status = [], []
    for label, key, fn in BRANDS:
        root = h[key]
        if not root.is_dir():
            status.append((label, str(root), None))
            continue
        rows, titles = fn(h, workspaces)
        titles = dict(titles)
        rows.sort(key=lambda r: r[0])
        for ms, sid, text, raw, note in rows:           # the title a session was given by /rename
            m = RENAME.match(text)
            if m and sid:
                titles[sid] = m.group(1).strip()
        for ms, sid, text, raw, note in rows:
            kind = kind_of(text, raw)
            mine, theirs = text, ""
            if kind == "bridge":
                mine, theirs = "", text
            elif kind == "user+bridge":
                cut = BRIDGE_INSIDE.search(text).start()
                mine, theirs = text[:cut], text[cut:]
            elif kind in ("slash", "shell"):
                mine = ""
            prompts.append({"ms": ms, "brand": label, "session": sid, "title": titles.get(sid, ""),
                            "kind": kind, "text": text, "note": note, "mine": mine, "theirs": theirs})
        status.append((label, str(root), len(rows)))
    prompts.sort(key=lambda p: p["ms"])
    return prompts, status


def when(text, end=False):
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d"):
        try:
            t = datetime.datetime.strptime(text, fmt)
        except ValueError:
            continue
        if fmt == "%Y-%m-%d" and end:
            t += datetime.timedelta(days=1)
        return int(t.timestamp() * 1000)
    raise ValueError("not a time: %r (use YYYY-MM-DD or YYYY-MM-DD HH:MM)" % text)


def stamp(ms):
    return datetime.datetime.fromtimestamp(ms / 1000).strftime("%Y-%m-%d %H:%M:%S")


def zone():
    off = datetime.datetime.now().astimezone().utcoffset() or datetime.timedelta(0)
    mins = int(off.total_seconds() // 60)
    return "UTC%s%02d:%02d" % ("+" if mins >= 0 else "-", abs(mins) // 60, abs(mins) % 60)


def listing(workspaces, since, until, session, all_kinds, max_chars, tsv, out=sys.stdout):
    prompts, status = collect(workspaces)
    picked, left = [], {}
    for p in prompts:
        if since is not None and p["ms"] < since:
            continue
        if until is not None and p["ms"] >= until:
            continue
        if session and session.lower() not in (p["title"] + " " + p["session"]).lower():
            continue
        if not all_kinds and p["kind"] not in SHOWN:
            left[p["kind"]] = left.get(p["kind"], 0) + 1
            continue
        picked.append(p)
    if tsv:
        for p in picked:
            text = p["text"].replace("\\", "\\\\").replace("\t", "\\t").replace("\r", "").replace("\n", "\\n")
            out.write("\t".join((stamp(p["ms"]), p["brand"], p["session"], p["title"], p["kind"], text)) + "\n")
        return 0
    out.write("The user's words (read-only). Projects: %s. Times are local (%s).\n"
              % (", ".join(workspaces), zone()))
    for p in picked:
        who = p["brand"] + (' "%s"' % p["title"] if p["title"] else "")
        who += " (%s)" % (p["session"][:8] if p["session"] else "no id yet")
        mark = "" if p["kind"] == "user" else "  [%s]" % p["kind"]
        out.write("\n%s  %s%s\n" % (stamp(p["ms"]), who, mark))
        text = p["text"]
        cut = 0
        if max_chars and len(text) > max_chars:
            cut = len(text) - max_chars
            text = text[:max_chars]
        for line in text.split("\n"):
            out.write("    " + line.rstrip("\r") + "\n")
        if cut:
            out.write("    [cut here: %d more characters; run without --max-chars for all of it]\n" % cut)
        if p["kind"] == "user+bridge":
            out.write("    [a \"[from <sender>]\" message begins inside this prompt: only the words before it are the user's]\n")
        if p["note"]:
            out.write("    [%s]\n" % p["note"])
    out.write("\n%d prompt(s) printed.\n" % len(picked))
    if left:
        out.write("Left out (use --all-kinds): %s.\n" % ", ".join(
            "%d %s" % (n, {"bridge": "bridge message(s) from other sessions", "slash": "bare slash command(s)",
                           "shell": "shell line(s)"}.get(k, k)) for k, n in sorted(left.items())))
    for label, root, n in status:
        if n is None:
            out.write("%s: store not present on this machine (%s): not looked in.\n" % (label, root))
        else:
            out.write("%s: %d prompt(s) of these projects in its history (%s).\n" % (label, n, root))
    out.write("Any other agent on this machine (a new tool) is not covered here.\n")
    return 0


# ---- quotations given as the user's words ----

def loose(text):
    """Spaces and line breaks loosely, typographic quotation marks as plain ones; nothing else."""
    text = text.replace("\u201c", '"').replace("\u201d", '"').replace("\u2018", "'").replace("\u2019", "'")
    return " ".join(text.split())


def words_of(quote):
    """The words of a quotation: what is left between the places where words were left out."""
    return [w for w in loose(ELISION.sub(" ", quote)).split() if any(c.isalnum() for c in w)]


def top_quotations(s):
    """([(start, text)], unpaired): the outermost quotations of one paragraph.

    A curly mark says which side it is on. A straight mark opens when a space or an opening bracket
    stands before it and a character after it, and closes the other way round; a mark that could be
    either closes an open quotation or else opens one. A mark with a backslash before it belongs to
    the text. When a mark is left without a partner the marks are paired in order instead, so that
    nothing escapes the check."""
    marks = [i for i, ch in enumerate(s) if ch in MARKS and not (i and s[i - 1] == "\\")]   # \" is no mark
    out, stack = [], []
    for i in marks:
        ch = s[i]
        if ch == "\u201c":
            opens = True
        elif ch == "\u201d":
            opens = False
        else:
            prev = s[i - 1] if i else " "
            nxt = s[i + 1] if i + 1 < len(s) else " "
            left = prev in BEFORE_OPEN or prev in MARKS
            right = nxt in AFTER_CLOSE or nxt in MARKS
            opens = True if (left and not right) else False if (right and not left) else not stack
        if opens or not stack:
            stack.append(i)
            continue
        start = stack.pop()
        if not stack:
            out.append((start, s[start + 1:i]))
    if stack:
        out = [(marks[k], s[marks[k] + 1:marks[k + 1]]) for k in range(0, len(marks) - 1, 2)]
    return out, bool(stack)


def unwrap(q):
    """A quotation without the marks that wrap the whole of it: backticks, emphasis, quotation marks."""
    q = q.strip()
    while True:
        if len(q) >= 2 and q[0] == q[-1] and q[0] in "`*_":
            q = q[1:-1].strip()
            continue
        tops, unpaired = top_quotations(q)
        if not unpaired and len(tops) == 1 and tops[0][0] == 0 and len(tops[0][1]) == len(q) - 2:
            q = tops[0][1].strip()
            continue
        return q


def paragraphs(lines):
    """[(first line number, [lines], is a block of ">" lines)] outside fenced code blocks."""
    out, cur, state = [], [], {"start": 0, "quote": False}
    fence = False

    def flush():
        if cur:
            out.append((state["start"], list(cur), state["quote"]))
            del cur[:]

    for n, line in enumerate(lines, 1):
        s = line.lstrip()
        if s.startswith("```") or s.startswith("~~~"):
            flush()
            fence = not fence
            continue
        if fence:
            continue
        if not s:
            flush()
            continue
        is_quote = s.startswith(">")
        if cur and (is_quote != state["quote"] or (not is_quote and (LIST_ITEM.match(line) or s.startswith("#")))):
            flush()
        if not cur:
            state["start"], state["quote"] = n, is_quote
        cur.append(line)
    flush()
    return out


def quotations(text):
    """[(line number, quotation, note, parts)] for each quotation the text gives as the user's words.

    note is "" or says why the quotation could not be read well (a mark without a partner). parts is
    filled for a block of ">" lines that holds one quotation per line: [(line number, quotation)]."""
    found = []
    label = None          # (indent, is a list item) of the last line that names the user and ends with a colon
    paras = paragraphs(text.split("\n"))
    for idx, (start, lines, is_block) in enumerate(paras):
        if any(SKIP_MARK.search(x) for x in lines):
            label = None
            continue
        if is_block:
            prev = paras[idx - 1] if idx else None
            if prev is None or prev[2] or any(SKIP_MARK.search(x) for x in prev[1]):
                continue
            if not any(USER_SOURCE.search(x) for x in prev[1][-2:]):
                continue
            body = [x.lstrip()[1:].strip() for x in lines]
            whole = unwrap(" ".join(b for b in body if b))
            parts, outside = [], " ".join(body)
            for off, b in enumerate(body):
                for _, q in top_quotations(b)[0]:
                    parts.append((start + off, q.strip()))
                    outside = outside.replace(q, " ", 1)
            found.append((start, whole, "", parts if len(words_of(outside)) < MIN_WORDS else []))
            continue
        first = lines[0]
        indent = len(first) - len(first.lstrip(" \t"))
        is_item = bool(LIST_ITEM.match(first))
        under_label = False
        if label is not None:
            if is_item and (indent > label[0] or (indent == label[0] and not label[1])):
                under_label = True
            else:
                label = None
        joined, starts = "", []
        for off, x in enumerate(lines):
            starts.append((len(joined), start + off))
            joined += x.strip() + " "
        tops, unpaired = top_quotations(joined)
        named = named_as_users(joined, tops)
        if under_label and tops and tops[0] not in named:
            # the quotation that begins an item of a list under a line that names the user
            before = LIST_ITEM.sub("", joined[:tops[0][0]], 1).strip(" \t`*_")
            if ((not before or (before.endswith(":") and "(" not in before and len(before.split()) <= 6))
                    and not NON_QUOTE_BEFORE.search(joined[:tops[0][0]])):
                named.insert(0, tops[0])
        for at, q in named:
            line = max(n for p, n in starts if p <= at)
            found.append((line, q.strip(), "a quotation mark in this paragraph has no partner" if unpaired else "", []))
        # a line that names the user and ends with a colon labels the list below it
        if joined.rstrip(" \t`*_").endswith(":") and USER_SOURCE.search(blanked(joined, tops)):
            label = (indent, is_item)
    return found


def blanked(joined, tops):
    """The paragraph with the inside of each of its quotations blanked out (same length)."""
    chars = list(joined)
    for at, q in tops:
        for i in range(at + 1, at + 1 + len(q)):
            chars[i] = " "
    return "".join(chars)


def named_as_users(joined, tops):
    """The quotations of one paragraph that it gives as the user's words: [(start, text)].

    A quotation counts when "(the user, <date>)" follows it directly, or when words that name the user
    stand before it in the same sentence. Inside a parenthesis that opened after those words it counts
    only at the parenthesis's start or after a colon: 'approved ("yes")' and '(agy:1, 16:00: "yes")' give
    the user's words, 'instruction (typed in "the planner tab"): "..."' gives a tab's name first. A quoted
    session title or heading after a brand ('agy "alpha planner"'), place ('in "..."', 'under "Beyond ..."')
    or '(session: "...")' is not the user's words either."""
    plain = blanked(joined, tops)
    sources = list(USER_SOURCE.finditer(plain))
    out = []
    for at, q in tops:
        if SOURCE_AFTER.match(joined[at + len(q) + 2:]):
            out.append((at, q))
            continue
        in_sent = [m for m in sources if m.end() <= at and not SENTENCE_END.search(plain[m.end():at])]
        if not in_sent:
            continue
        between = plain[in_sent[-1].end():at]
        if any(plain[m.end():at].count("(") > plain[m.end():at].count(")") for m in in_sent) and not (
                between.rstrip(" \t`*_").endswith(("(", ":"))
        ):
            continue          # inside a parenthesis, and neither at its start nor after a colon: a name, a place
        if NON_QUOTE_BEFORE.search(plain[in_sent[0].end():at]):
            continue
        out.append((at, q))
    return out


def as_written(text, quotation=False):
    """The second, wider comparison: code marks (backticks) count as spaces on both sides, and in a
    quotation a written-out line break or tab (backslash n, backslash t) counts as a space and a
    backslash before a quotation mark is dropped. A handover often writes a prompt of several lines so."""
    if quotation:
        text = text.replace("\\n", " ").replace("\\t", " ").replace('\\"', '"')
    return loose(text.replace("`", " "))


def find_quotes(quote, prompts, field="mine"):
    """Every prompt whose text holds the quotation's parts in order: as typed first, then as_written()."""
    pieces = [p for p in ELISION.split(quote) if p.strip()]
    for wide in (False, True):
        parts = [as_written(p, True) if wide else loose(p) for p in pieces]
        parts = [p for p in parts if p]
        if not parts:
            return []
        hits = []
        for p in prompts:
            key = "%s_%d" % (field, wide)
            hay = p.get(key)
            if hay is None:
                hay = p[key] = as_written(p[field]) if wide else loose(p[field])
            if not hay:
                continue
            pos = 0
            for part in parts:
                at = hay.find(part, pos)
                if at < 0:
                    break
                pos = at + len(part)
            else:
                hits.append(p)
        if hits:
            return hits
    return []


def whole_prompts(quote, prompts):
    """Every prompt that is this short quotation and nothing else (case and end marks aside)."""
    want = loose(quote).strip(" .!?").casefold()
    return [p for p in prompts if want and loose(p["mine"]).strip(" .!?").casefold() == want]


def pick(hits, before_ms):
    """Of several prompts that hold the words: the last one typed before the document was written
    (before_ms), else the first one typed after it; with no time given, the last one."""
    if not hits:
        return None
    if before_ms is None:
        return hits[-1]
    earlier = [p for p in hits if p["ms"] <= before_ms]
    return earlier[-1] if earlier else hits[0]


def judge(quote, prompts, before_ms=None):
    """(status, prompt or None, how many prompts hold the words). FOUND; WHOLE (a short quotation that is
    the whole of a prompt); NOT_USERS (only a bridge message holds it); NOT_FOUND; SHORT (too short to look
    for, and not the whole of a prompt)."""
    if len(words_of(quote)) < MIN_WORDS:
        hits = whole_prompts(quote, prompts)
        return ("WHOLE", pick(hits, before_ms), len(hits)) if hits else ("SHORT", None, 0)
    hits = find_quotes(quote, prompts)
    if hits:
        return "FOUND", pick(hits, before_ms), len(hits)
    relays = find_quotes(quote, prompts, "theirs")
    return ("NOT_USERS", pick(relays, before_ms), len(relays)) if relays else ("NOT_FOUND", None, 0)


def check_text(text, prompts, before_ms=None):
    """[(line number, quotation, status, prompt or None, note, how many prompts hold it)] for one document.

    before_ms: when the document was written (milliseconds); it chooses among several prompts."""
    rows = []
    for line, quote, note, parts in quotations(text):
        if not quote:
            continue
        status, hit, n = judge(quote, prompts, before_ms)
        if status not in ("FOUND", "WHOLE") and parts:       # the block holds one quotation per line
            for pline, part in parts:
                pstatus, phit, pn = judge(part, prompts, before_ms)
                rows.append((pline, part, pstatus, phit, note, pn))
            continue
        rows.append((line, quote, status, hit, note, n))
    return rows


def who_of(p):
    return p["brand"] + (' "%s"' % p["title"] if p["title"] else "")


def standing_rule_quotes(exclude_path=None):
    """Quotations that the standing rules (reading-list.txt) give as the user's words, excluding `exclude_path`
    itself so verifying a rule file still checks every quotation in that rule file against the prompt histories."""
    try:
        excl = Path(exclude_path).resolve() if exclude_path else None
    except OSError:
        excl = None
    roots = []
    for make in (lambda: Path(__file__).resolve().parents[3], lambda: Path.home() / "AI-management"):
        try:
            r = make()
            if r not in roots:
                roots.append(r)
        except Exception:
            continue
    for root in roots:
        rl = root / "general" / "rules" / "mandatory-repo-read" / "reading-list.txt"
        try:
            listed = rl.read_text(encoding="utf-8").split("\n")
        except OSError:
            continue
        found = []
        for raw in listed:
            rel = raw.strip()
            if not rel or rel.startswith("#"):
                continue
            fp = root / rel.split()[-1]
            try:
                if excl is not None and fp.resolve() == excl:
                    continue
                body = fp.read_text(encoding="utf-8", errors="replace")
                found.extend(as_written(q, True) for _, q, _, _ in quotations(body) if q)
            except Exception:
                continue
        if found:
            return [q for q in found if q]
    return []


def verify(files, workspaces, out=sys.stdout):
    prompts, status = collect(workspaces)
    bad = checked = 0
    for name in files:
        try:
            text = Path(name).read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            out.write("cannot read %s: %s\n" % (name, exc))
            return 2
        try:
            written = int(os.path.getmtime(name) * 1000) + 300_000      # five minutes of slack
        except OSError:
            written = None
        rule_quotes = None
        for line_no, quote, st, hit, note, n in check_text(text, prompts, written):
            show = loose(quote)
            show = show if len(show) <= 90 else show[:90] + "..."
            where = "%s:%d" % (name, line_no)
            if st == "SHORT":
                out.write("NOT CHECKED %s: fewer than %d words and not the whole of a prompt: \"%s\"\n" % (where, MIN_WORDS, show))
                continue
            if st in ("NOT_FOUND", "NOT_USERS"):
                if rule_quotes is None:
                    rule_quotes = standing_rule_quotes(name)
                q_norm = as_written(quote, True)
                if q_norm and any(q_norm in rq for rq in rule_quotes):
                    out.write("RULE QUOTE  %s: from the standing rules (not checked here): \"%s\"\n" % (where, show))
                    continue
            checked += 1
            more = "" if n < 2 else " (%d prompts hold these words; this is the %s)" % (
                n, "last one before the file was written" if hit["ms"] <= (written or 0) else "first one after the file was written")
            if st == "FOUND":
                out.write("FOUND       %s: typed %s in %s%s: \"%s\"\n" % (where, stamp(hit["ms"]), who_of(hit), more, show))
            elif st == "WHOLE":
                out.write("FOUND       %s: the whole prompt typed %s in %s%s: \"%s\"\n" % (where, stamp(hit["ms"]), who_of(hit), more, show))
            elif st == "NOT_USERS":
                bad += 1
                out.write("NOT THE USER'S %s: these words are in a bridge message of %s (another session wrote "
                          "them), not in a prompt the user typed: \"%s\"\n" % (where, stamp(hit["ms"]), show))
            else:
                bad += 1
                out.write("NOT FOUND   %s: \"%s\"%s\n" % (where, show, " (%s)" % note if note else ""))
    where = "every project on this machine" if workspaces is None else ", ".join(workspaces)
    out.write("%d quotation(s) checked against the user's prompts of %s: %d not found.\n" % (checked, where, bad))
    for label, root, n in status:
        out.write("%s: %s.\n" % (label, "store not present, not looked in" if n is None else "%d prompt(s) read" % n))
    if bad:
        out.write("A quotation that is not found was not typed on this machine as quoted: copy the words from this "
                  "script's listing, or take the quotation marks away and say whose wording it is. Words that the "
                  "user typed on another machine: say where they come from, and mark the paragraph "
                  "<!-- user-words: skip -->.\n")
    return 1 if bad else 0


def selftest():
    ws = "/work/alpha"
    bad = []

    def check(name, cond, detail=""):
        if not cond:
            bad.append(name + (": " + str(detail) if detail else ""))

    class Buf(list):
        def write(self, s):
            self.append(s)

    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        c, a, x, g = t / "claude", t / "agy", t / "codex", t / "gemini"
        (c / "paste-cache").mkdir(parents=True)
        (c / "paste-cache" / "abc123.txt").write_text("pasted line one\npasted line two")
        (c / "sessions").mkdir(parents=True)
        (c / "sessions" / "101.json").write_text(
            json.dumps({"pid": 101, "sessionId": "c2", "name": "alpha named", "nameSource": "user"}))
        (c / "sessions" / "102.json").write_text(
            json.dumps({"pid": 102, "sessionId": "c3", "name": "auto-slug", "nameSource": "derived"}))
        base = 1_800_000_000_000
        rows = [
            {"display": "/rename alpha planner", "timestamp": base + 1000, "project": ws, "sessionId": "c1", "pastedContents": {}},
            {"display": "keep the old versions exactly, change nothing else", "timestamp": base + 2000, "project": ws,
             "sessionId": "c1", "pastedContents": {}},
            {"display": "look at this: [Pasted text #1 +2 lines] and [Pasted text #2 +9 lines]", "timestamp": base + 3000,
             "project": ws + "/sub", "sessionId": "c1",
             "pastedContents": {"1": {"id": 1, "type": "text", "contentHash": "abc123"},
                                "2": {"id": 2, "type": "text", "contentHash": "gone"}}},
            {"display": "[from agy:1] [DONE] all checks passed, the user said \"ship it today please\"", "timestamp": base + 4000,
             "project": ws, "sessionId": "c1", "pastedContents": {}},
            {"display": "a prompt of another project", "timestamp": base + 5000, "project": "/work/alphabet",
             "sessionId": "c9", "pastedContents": {}},
            {"display": "Go.", "timestamp": base + 6000, "project": ws, "sessionId": "c1", "pastedContents": {}},
            {"display": "go back to this line: \"key = \"/usr/bin/tool\",\" why? must?", "timestamp": base + 7000,
             "project": ws, "sessionId": "c1", "pastedContents": {}},
            {"display": "/model", "timestamp": base + 7100, "project": ws, "sessionId": "c2", "pastedContents": {}},
            {"display": "/model", "timestamp": base + 7200, "project": ws, "sessionId": "c3", "pastedContents": {}},
        ]
        (c / "history.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows) + "not json\n")
        a.mkdir()
        try:
            import sqlite3 as _sq
            con = _sq.connect(str(a / "conversation_summaries.db"))
            con.execute("CREATE TABLE conversation_summaries (conversation_id TEXT, title TEXT)")
            con.execute("INSERT INTO conversation_summaries VALUES ('a1', 'stale db title'), ('a3', 'alpha summary title')")
            con.commit()
            con.close()
            has_sqlite = True
        except Exception:
            has_sqlite = False
        rows = [
            {"display": "/rename alpha executor", "timestamp": base + 500, "workspace": ws, "type": "slash_command"},
            {"display": "/model", "timestamp": base + 600, "workspace": ws, "conversationId": "a1", "type": "slash_command"},
            {"display": "/rename alpha executor", "timestamp": base + 700, "workspace": ws, "conversationId": "a1",
             "type": "slash_command"},
            {"display": "/goal use the executor to add the\npackages back, nothing more", "timestamp": base + 2500,
             "workspace": ws, "conversationId": "a1", "type": "slash_command"},
            {"display": "for post proces[from agy:2] FYI: I dispatched the executor on a check", "timestamp": base + 2600,
             "workspace": ws, "conversationId": "a1"},
            {"display": "ls -la", "timestamp": base + 2700, "workspace": ws, "conversationId": "a1", "type": "shell"},
            {"display": "why do you delete here?", "timestamp": base + 2800, "workspace": ws, "conversationId": "a1"},
            {"display": "/model", "timestamp": base + 650, "workspace": ws, "conversationId": "a3", "type": "slash_command"},
            {"display": "elsewhere", "timestamp": base + 2900, "workspace": "/work/beta", "conversationId": "a2"},
        ]
        (a / "history.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        (x / "sessions" / "2027" / "01" / "15").mkdir(parents=True)
        (x / "sessions" / "2027" / "01" / "15" / "rollout-a-t1.jsonl").write_text(
            json.dumps({"type": "session_meta", "payload": {"id": "t1", "cwd": ws}}) + "\n")
        (x / "sessions" / "2027" / "01" / "15" / "rollout-b-t2.jsonl").write_text(
            json.dumps({"type": "session_meta", "payload": {"id": "t2", "cwd": "/work/beta"}}) + "\n")
        (x / "session_index.jsonl").write_text(json.dumps({"id": "t1", "thread_name": "alpha audit"}) + "\n")
        (x / "history.jsonl").write_text(
            json.dumps({"session_id": "t1", "ts": base // 1000 + 9, "text": "audit it \u201cfairly\u201d, both brands"}) + "\n"
            + json.dumps({"session_id": "t2", "ts": base // 1000 + 10, "text": "other project"}) + "\n")
        (g / "alpha").mkdir(parents=True)
        (g / "alpha" / ".project_root").write_text(ws + "\n")
        g_iso = datetime.datetime.fromtimestamp((base + 9500) / 1000, tz=datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
        (g / "alpha" / "logs.json").write_text(json.dumps([
            {"sessionId": "g1", "messageId": "0", "type": "user", "message": "check gemini store parity too", "timestamp": g_iso},
            {"sessionId": "g1", "messageId": "1", "type": "user", "message": "/model", "timestamp": g_iso},
        ]))
        (g / "beta").mkdir(parents=True)
        (g / "beta" / ".project_root").write_text("/work/beta\n")
        (g / "beta" / "logs.json").write_text(json.dumps([
            {"sessionId": "g2", "messageId": "0", "type": "user", "message": "gemini other project", "timestamp": g_iso},
        ]))
        doc = [
            "# Handover",                                                                                       # 1
            "",
            "- **The user's words** (2027-01-15): \"keep the old versions exactly, change nothing else\"",   # 3 found
            "- The user said: \"keep the old versions [...] nothing else\" and \"go\"",                       # 4 found; a whole prompt
            "- The user asked: \"keep the newest versions of everything\"",                                     # 5 not found
            "- The user's words, verbatim:",                                                                     # 6
            "",
            "  > `\"/goal use the executor to add the packages back, nothing more\"`",                        # 8 found over a line break
            "",
            "- The user approved: \"ship it today please\"",                                                  # 10 a bridge message's words
            "- Tell the operator \"press the green button now\" when it stops.",                              # 11 no user named
            "- The user wrote \"a note that is not theirs at all\" <!-- user-words: skip -->",                # 12 skipped
            "- The user's request: \"audit it \"fairly\", both",                                            # 13 marks inside marks,
            "  brands\"",                                                                                       # 14 over two lines
            "- The user said \"never use \"exact past\" packages back, nothing more\"",                     # 15 its tail alone would be found
            "- The planner wrote \"this is the planner's own text\" before the user said \"why do you delete here?\"",  # 16
            "- \"keep the newest wheels of all\" (the user, 2027-01-15) was the instruction.",               # 17 not found
            "- The user said \"so be it\" and \"for post proces\" and \"I dispatched the executor on\"",   # 18 see below
            "- **User Authorization (verbatim):**",                                                             # 19
            "  > `\"go\"`",                                                                                    # 20 a whole prompt
            "  > `\"why do you delete here?\"`",                                                               # 21 found
            "  > `\"and delete the old ones too\"`",                                                           # 22 not found
            "- The user's correction:",                                                                          # 23
            "  > go back to this line: \"key = \"/usr/bin/tool\",\" why? must?",                             # 24 found whole, marks inside
            "- The user's ruling:",                                                                              # 25
            "  > the user wants \"newer versions\" of the packages everywhere",                               # 26 a paraphrase: not found
            "- The user said \"keep the newest versions always\" and 5\" pipes",                            # 27 a mark without a partner
            "```",
            "the user said \"inside a code block, never checked\"",
            "```",
        ]
        ho = t / "handover.md"
        ho.write_text("\n".join(doc) + "\n")
        old = {k: os.environ.get(k) for k in ("CLAUDE_HOME", "AGY_HOME", "CODEX_HOME", "GEMINI_HOME")}
        os.environ.update(CLAUDE_HOME=str(c), AGY_HOME=str(a), CODEX_HOME=str(x), GEMINI_HOME=str(g))
        try:
            prompts, status = collect([ws])
            by = {}
            for p in prompts:
                by[p["kind"]] = by.get(p["kind"], 0) + 1
            check("kinds", by == {"user": 7, "command": 1, "user+bridge": 1, "bridge": 1, "slash": 8, "shell": 1}, by)
            check("sibling folder left out", not any(p["text"] in ("a prompt of another project", "elsewhere",
                                                                   "other project", "gemini other project")
                                                     for p in prompts))
            pasted = [p for p in prompts if "look at this" in p["text"]]
            check("pasted text filled in from the cache",
                  bool(pasted) and "pasted line one\npasted line two" in pasted[0]["text"]
                  and "[Pasted text #2 +9 lines]" in pasted[0]["text"] and "#2" in pasted[0]["note"], pasted)
            want_titles = {
                ("Claude Code", "alpha planner"), ("Claude Code", "alpha named"), ("Claude Code", ""),
                ("agy", "alpha executor"), ("agy", "alpha summary title" if has_sqlite else ""),
                ("Codex", "alpha audit"), ("Gemini CLI", ""),
            }
            check("titles (including Claude sessions/*.json user name, agy conversation_summaries.db and /rename override)",
                  {(p["brand"], p["title"]) for p in prompts if p["session"]} == want_titles,
                  {(p["brand"], p["title"]) for p in prompts if p["session"]})
            check("time order", [p["ms"] for p in prompts] == sorted(p["ms"] for p in prompts))
            check("codex seconds read as seconds", any(p["brand"] == "Codex" and p["ms"] == base + 9000 for p in prompts))
            check("gemini ISO-8601 Z timestamp read as ms",
                  any(p["brand"] == "Gemini CLI" and p["ms"] == base + 9500 and "gemini store parity" in p["text"]
                      for p in prompts))
            split = [p for p in prompts if p["kind"] == "user+bridge"][0]
            check("a prompt with a bridge message inside: the two parts", split["mine"] == "for post proces"
                  and split["theirs"].startswith("[from agy:2] FYI"), (split["mine"], split["theirs"]))

            buf = Buf()
            listing([ws], None, None, "", False, 0, False, out=buf)
            text = "".join(buf)
            check("listing: the user's words, whole",
                  "    keep the old versions exactly, change nothing else\n" in text
                  and "    packages back, nothing more\n" in text and "    why do you delete here?\n" in text
                  and "    check gemini store parity too\n" in text, text)
            check("listing: a bridge message and a bare command are left out",
                  "all checks passed" not in text and "/model" not in text and "ls -la" not in text
                  and "1 bridge message(s) from other sessions" in text and "8 bare slash command(s)" in text, text)
            check("listing: a prompt with a bridge message inside it is printed and marked",
                  "for post proces[from agy:2]" in text and "[user+bridge]" in text, text)
            check("listing: one line per brand", "Claude Code: 8 prompt(s)" in text and "agy: 8 prompt(s)" in text
                  and "Codex: 1 prompt(s)" in text and "Gemini CLI: 2 prompt(s)" in text, text)
            buf = Buf()
            listing([ws], base + 2700, base + 2900, "", True, 10, False, out=buf)
            text = "".join(buf)
            check("since/until and --max-chars", "2 prompt(s) printed" in text and "[cut here: 13 more characters" in text, text)
            buf = Buf()
            listing([ws], None, None, "ALPHA AUDIT", False, 0, True, out=buf)
            check("--session and --tsv", len(buf) == 1 and buf[0].count("\t") == 5 and "alpha audit" in buf[0], buf)

            got = {}
            for line_no, quote, st, hit, note, n in check_text(ho.read_text(), prompts):
                got.setdefault(line_no, []).append(st)
            # line 18: "so be it" is three words and in no prompt; "for post proces" is the user's half of a prompt
            # that a bridge message cut; "I dispatched the executor on" is the bridge message's half
            want = {3: ["FOUND"], 4: ["FOUND", "WHOLE"], 5: ["NOT_FOUND"], 8: ["FOUND"], 10: ["NOT_USERS"],
                    13: ["FOUND"], 15: ["NOT_FOUND"], 16: ["FOUND"], 17: ["NOT_FOUND"],
                    18: ["NOT_FOUND", "FOUND", "NOT_USERS"], 20: ["WHOLE"], 21: ["FOUND"], 22: ["NOT_FOUND"],
                    24: ["FOUND"], 26: ["NOT_FOUND"], 27: ["NOT_FOUND"]}
            for line_no in sorted(set(got) | set(want)):
                check("verify: line %d (%s)" % (line_no, doc[line_no - 1][:50]), got.get(line_no) == want.get(line_no),
                      "expected %r, got %r" % (want.get(line_no), got.get(line_no)))
            buf = Buf()
            rc = verify([str(ho)], [ws], out=buf)
            text = "".join(buf)
            check("verify: exit 1 when a quotation is not the user's", rc == 1, text)
            check("verify: counts", "19 quotation(s) checked" in text and ": 9 not found." in text, text)
            check("verify: a bridge message's words are named as such", "NOT THE USER'S %s:10" % ho in text, text)
            check("verify: a mark without a partner is said", "has no partner" in text, text)
            short = t / "short.md"
            short.write_text("The user said \"ok then\" and \"go\".\n")
            buf = Buf()
            rc = verify([str(short)], [ws], out=buf)
            text = "".join(buf)
            check("verify: a short quotation is confirmed only as a whole prompt",
                  rc == 0 and "NOT CHECKED %s:1" % short in text and "the whole prompt typed" in text
                  and "1 quotation(s) checked" in text, text)
            forms = t / "forms.md"
            forms.write_text("\n".join([
                "- **Authority & Context:**",                                                               # 1
                "  - Plain-text user instructions in `alpha planner` (`agy:1`, `2027-01-15`):",             # 2 a label
                "    1. `\"keep the old versions exactly, change nothing else\"`",                          # 3 found
                "    2. `\"go\"` and so option (B): keep `\"the planner's own comment here\"` as it is",    # 4 whole; the comment is not checked
                "    3. `\"delete every old version right now\"`",                                          # 5 not found
                "    4. Run `\"the whole test suite again\"` afterwards",                                   # 6 does not begin the item
                "  - Planner's note: \"this is not the user's at all\"",                                    # 7 the label's list is over
                "- User defect order in `agy:1` (`2027-01-15`): `\"why do you delete here?\"`",             # 8 found
                "- User's instruction (typed in \"alpha planner session two\", 2027-01-15): \"audit it \u201cfairly\u201d, both brands\"",  # 9 one found
                "- The user said \"go\". The planner then wrote \"a sentence of its own making\".",        # 10 whole; next sentence
                "- This stands (user, 2027-01-15: \"why do you delete here?\").",                           # 11 found
                "- User: \"keep the old versions exactly, change nothing else\"",                           # 12 found
                "- The user can order \"a full rebuild of everything\" at any time.",                       # 13 names no source
                "- Tell the user: run it, then send \"the three log files\" to the owner.",                 # 14 a colon, no quotation after it
                "",
                "The user's words (2027-01-15):",                                                           # 16 a label that is no list item
                "- \"why do you delete here?\"",                                                            # 17 found
                "- at 16:00: \"keep the newest versions of it all\"",                                       # 18 not found
                "",
                "Tasks:",                                                                                   # 20
                "1. \"quoted task text of the planner\"",                                                   # 21 no label above
                "- User approved (`\"go\"`) the plan of the day.",                                           # 22 whole
                "- Plain-text user instruction in `alpha planner` (`agy:1`, `2027-01-15T16:00:02`: `\"why do you delete here?\"`), relayed.",  # 23
                "- **Beyond the user's words:** a new setting \"retries = 3 always on\" in the config.",       # 24 the label names no source
                "",
                "## Beyond the user's words",                                                                 # 26
                "",
                "> \"a helper that nobody asked for at all\"",                                                # 28 nor does the heading
                "",
                "This is not the user's words: \"a sentence of the planner's own\".",                         # 30
                "",
                "It gives no quotation as the user's words. `ERROR [X]`: no line begins \"Beyond the label of it\".",  # 32 next sentence
                "",
                "**The user's words** (copied verbatim via `user_words.py`, `agy \"alpha planner session\" (a1)`):",  # 34 session title, not user words
                "- `2027-01-15`: `\"why do you delete here?\"`",                                              # 35 found
                "- Plain-text user instructions in agy \"alpha planner session\" (2027-01-15): \"check gemini store parity too\"",  # 36 found
                "- The user said in Claude Code \"alpha committee two\": \"why do you delete here?\"",        # 37 found
                "- **The user's words** (session: \"alpha planner session\", 2027-01-15): \"why do you delete here?\"",  # 38 found
                "- Plain-text user instructions in this session: \"why do you delete here?\"",                # 39 found ('in this session:' introduces quote)
                "- P29 (the user's words at its head, and under \"Beyond the user's words\" what the order adds).",  # 40 heading after 'under', not user words
            ]) + "\n")
            got = {}
            for line_no, quote, st, hit, note, n in check_text(forms.read_text(), prompts):
                got.setdefault(line_no, []).append(st)
            want = {3: ["FOUND"], 4: ["WHOLE"], 5: ["NOT_FOUND"], 8: ["FOUND"], 9: ["FOUND"], 10: ["WHOLE"],
                    11: ["FOUND"], 12: ["FOUND"], 17: ["FOUND"], 18: ["NOT_FOUND"], 22: ["WHOLE"], 23: ["FOUND"],
                    35: ["FOUND"], 36: ["FOUND"], 37: ["FOUND"], 38: ["FOUND"], 39: ["FOUND"]}
            for line_no in sorted(set(got) | set(want)):
                check("verify: forms, line %d" % line_no, got.get(line_no) == want.get(line_no),
                      "expected %r, got %r" % (want.get(line_no), got.get(line_no)))
            wide = t / "wide.md"
            wide.write_text("- The user's words (verbatim):\n"
                            "  > `\"/goal use the executor to add the`\n"
                            "  > `packages back, nothing more\"`\n"
                            "- The user said: \"go back to this line: \\\"key = \\\"/usr/bin/tool\\\",\\\" why? must?\"\n"
                            "- The user wrote \"/goal use the executor to add the\\npackages back, nothing more\"\n"
                            "- The user wrote \"why do you delete there?\"\n")
            rows = check_text(wide.read_text(), prompts)
            check("verify: code marks, written-out line breaks and escaped marks are read as what they stand for",
                  [r[2] for r in rows] == ["FOUND", "FOUND", "FOUND", "NOT_FOUND"], [(r[0], r[2], r[1][:40]) for r in rows])
            twice = [dict(p) for p in prompts] + [dict(prompts[-1], ms=base + 90_000, text="Go.", mine="Go.", kind="user", title="later")]
            st, hit, n = judge("go", twice, before_ms=base + 50_000)
            check("several prompts hold the words: the last one before the document", (st, hit["ms"], n) == ("WHOLE", base + 6000, 2), (st, n))
            st, hit, n = judge("go", twice, before_ms=base)
            check("several prompts, all after the document: the first one", (st, hit["ms"], n) == ("WHOLE", base + 6000, 2), (st, n))
            st, hit, n = judge("go", twice)
            check("several prompts, no time given: the last one", (st, hit["ms"]) == ("WHOLE", base + 90_000), (st, hit["ms"]))
            good = t / "good.md"
            good.write_text("The user's words: \u201ckeep the old versions exactly, change nothing else\u201d\n\n"
                            "\"audit it \u201cfairly\u201d\" (the user, 2027-01-15)\n")
            buf = Buf()
            check("verify: exit 0 when every quotation is found", verify([str(good)], [ws], out=buf) == 0, "".join(buf))
            check("verify: both were checked", "2 quotation(s) checked" in "".join(buf), "".join(buf))
            other = t / "other.md"
            other.write_text("The user said: \"a prompt of another project\"\n")
            buf = Buf()
            check("verify --project: another project's prompt is not found", verify([str(other)], [ws], out=buf) == 1, "".join(buf))
            buf = Buf()
            check("verify without --project: every project is looked in", verify([str(other)], None, out=buf) == 0, "".join(buf))
            rqs = [q for q in standing_rule_quotes() if len(q.split()) >= 5]
            if rqs:
                pasted_ho = t / "pasted_rules_ho.md"
                pasted_ho.write_text(
                    "The user's words: \"why do you delete here?\"\n\n"
                    "22. **E22.** Build it yourself (the user, 2026-11-27: \"%s\").\n" % rqs[0]
                )
                buf = Buf()
                check("verify: a pasted standing-rule quote in a handover is exempted",
                      verify([str(pasted_ho)], [ws], out=buf) == 0 and "RULE QUOTE" in "".join(buf), "".join(buf))
            none, _ = collect(["/work/zzz"])
            check("a project nobody used reads zero", none == [])
        finally:
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
    for case, want in (("plain words", "user"), ("[from agy:1] done", "bridge"), ("  [from x] y", "bridge"),
                       ("/usage", "slash"), ("/rename alpha planner", "slash"), ("/effort high", "slash"),
                       ("/goal do the one thing asked", "command"), ("/model m-1 say what you see here", "command"),
                       ("/Users/me/file.txt is the log to read", "user"), ("see [from agy:1] above", "user+bridge")):
        check("kind of %r" % case, kind_of(case) == want, kind_of(case))
    check("kind: agy shell line", kind_of("ls", "shell") == "shell")
    check("under(): a sibling folder", not under("/work/alphabet", [ws]) and under("/work/alpha/sub", [ws]))
    for s, want in (('say "a b" and "c"', ["a b", "c"]), ('"a "b" c"', ['a "b" c']),
                    ('\u201ca \u201cb\u201d c\u201d', ['a \u201cb\u201d c']), ('`"x y"` then **"z"**', ["x y", "z"]),
                    ("no marks", [])):
        check("top_quotations(%r)" % s, [q for _, q in top_quotations(s)[0]] == want, top_quotations(s))
    check("top_quotations: a mark without a partner is reported, and the marks are paired in order",
          top_quotations('"a b" and 5" x') == ([(0, "a b")], True), top_quotations('"a b" and 5" x'))
    check("unwrap", unwrap('`"a "b" c"`') == 'a "b" c' and unwrap('"a" and "b"') == '"a" and "b"', unwrap('"a" and "b"'))
    check("words_of: marks alone are not words", words_of(', = "x" [...] y') == ['"x"', "y"], words_of(', = "x" [...] y'))
    try:
        when("12 Dec")
        check("when() refuses a bad time", False)
    except ValueError:
        pass
    check("when(): a bare day as --until is its end", when("2027-01-15", end=True) - when("2027-01-15") == 86_400_000)
    for line in bad:
        print("SELFTEST FAIL: " + line)
    print("selftest: %s" % ("FAILED" if bad else "ok (4 brands, titles, kinds, pasted text, listing, quotations, --verify)"))
    return 1 if bad else 0


def absolute(arg):
    if not arg.startswith("/"):
        raise ValueError("not an absolute project folder: %s" % arg)
    return arg.rstrip("/") or "/"


def main(argv):
    if "--selftest" in argv:
        return selftest()
    workspaces, files, since, until, session = [], [], None, None, ""
    all_kinds = tsv = verify_mode = False
    max_chars = 0
    it = iter(argv)
    try:
        for arg in it:
            if arg in ("-h", "--help"):
                print(__doc__)
                return 0
            if arg == "--since":
                since = when(next(it))
            elif arg == "--until":
                until = when(next(it), end=True)
            elif arg == "--session":
                session = next(it)
            elif arg == "--max-chars":
                max_chars = int(next(it))
                if max_chars < 0:
                    raise ValueError("--max-chars needs a number of 0 or more")
            elif arg == "--all-kinds":
                all_kinds = True
            elif arg == "--tsv":
                tsv = True
            elif arg == "--verify":
                verify_mode = True
            elif arg == "--project":
                workspaces.append(absolute(next(it)))
            elif arg.startswith("--"):
                raise ValueError("unknown option: %s" % arg)
            elif verify_mode:
                files.append(arg)
            else:
                workspaces.append(absolute(arg))
    except StopIteration:
        print("an option is missing its value", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    if verify_mode:
        if not files:
            print("--verify needs FILE(s)", file=sys.stderr)
            return 2
        return verify(files, workspaces or None)
    if not workspaces:
        print(__doc__, file=sys.stderr)
        return 2
    return listing(workspaces, since, until, session, all_kinds, max_chars, tsv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
