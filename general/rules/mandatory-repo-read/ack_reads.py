#!/usr/bin/env python3
"""Which of the listed rule files has a session read whole? The answer is taken from the session's own log.

Usage:
  ack_reads.py SESSION_ID            one line per listed file: "read <path>" or "unread <path>: <why>"
  ack_reads.py --needs SESSION_ID    only the paths that are not read, one per line
  ack_reads.py --selftest

  SESSION_ID   agy-<conversation id>
               codex-<thread id>, or codex-<pid> of a Codex session that is running on this machine. The pid form
               reads /proc, so it works on Linux and WSL only; on macOS give the thread id.

A file counts as read when the text that the session's tools returned, after the file entered applicable scope for
this platform and for the file's current revision in this repository, holds the whole file from first line to last.
Several calls (including byte-chunked partial reads) of that same revision may share one file, but pre-edit lines
never combine with a post-edit fragment, pathless agy rows do not count, and an edit followed by a revert requires
a fresh complete read. Both general/rules/mandatory-repo-read/reading-list.txt and every listed file are checked
against the same HEAD revision.

Where the logs are (the variable in brackets overrides the folder):
  agy    ~/.gemini/antigravity-cli/brain/<conversation id>/.system_generated/logs/transcript_full.jsonl
         [AI_MGMT_AGY_BRAIN]; PLANNER_RESPONSE read_file calls paired with GENERIC tool outputs
  Codex  ${CODEX_HOME:-~/.codex}/sessions/<yyyy>/<mm>/<dd>/rollout-<time>-<thread id>.jsonl
         [AI_MGMT_CODEX_SESSIONS]; response items whose type ends in "_output"

It reads; it changes nothing. Exit status:
  0  every listed file is read
  1  at least one is not
  3  the check cannot be made for this id: a brand whose log is not known here, agy's log folder is not on this
     machine, or no log is found for a Codex id
  2  usage
"""
import calendar
import glob
import hashlib
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get("AI_MGMT_REPO") or os.path.normpath(os.path.join(HERE, "..", "..", ".."))
LIST = "general/rules/mandatory-repo-read/reading-list.txt"
NUMBER = re.compile(r"^\d+\s*[:|]?\s?")      # the line number that a reading tool, nl or grep -n puts first
STAMP = re.compile(r"(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d):(\d\d)(?:\.\d+)?(Z|[+-]\d\d:?\d\d)?$")
SHOW_RE = re.compile(r"^Showing lines (\d+)-(\d+) of (\d+)\r?\n(.*)$", re.S)
PART_RE = re.compile(
    r"^Partial read \(lines (\d+)-(\d+) of (\d+)\)\. Showing bytes (\d+)-(\d+) of (\d+) in this line range[^\n]*\n(.*)$",
    re.S,
)
RAW_DIFF_RE = re.compile(r"^:\d+\s+\d+\s+([0-9a-f]{40})\s+([0-9a-f]{40})\s+\S+\t(.+)$")
MAX_LOG = 400 * 1024 * 1024                  # of a longer log, only the end is read


def git(*args):
    return subprocess.run(["git", "-C", REPO] + list(args), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          universal_newlines=True, encoding="utf-8", errors="replace")


def git_bytes(*args, stdin_bytes=b""):
    return subprocess.run(["git", "-C", REPO] + list(args), input=stdin_bytes,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def blob_oid(raw_bytes):
    return hashlib.sha1((f"blob {len(raw_bytes)}\0").encode("ascii") + raw_bytes).hexdigest()


def parse_list(list_text):
    out = []
    for line in list_text.split("\n"):
        words = line.split()
        if not words or words[0].startswith("#"):
            continue
        if len(words) == 2:
            if not sys.platform.startswith(words[0]):
                continue
            words = words[1:]
        out.append(words[0])
    return out


def _batch_read_blobs(want_oids):
    blobs = {}
    unique = list(dict.fromkeys(oid for oid in want_oids if oid and oid != "0" * 40))
    if not unique:
        return blobs
    batch_in = ("\n".join(unique) + "\n").encode("ascii")
    br = git_bytes("cat-file", "--batch", stdin_bytes=batch_in)
    if br.returncode == 0:
        buf = br.stdout
        pos, n = 0, len(buf)
        while pos < n:
            nl = buf.find(b"\n", pos)
            if nl < 0:
                break
            hdr = buf[pos:nl].decode("ascii", "replace").split()
            pos = nl + 1
            if len(hdr) >= 3 and hdr[1] == "blob" and hdr[2].isdigit():
                sz = int(hdr[2])
                blobs[hdr[0]] = buf[pos:pos + sz]
                pos += sz + 1
    for oid in unique:
        if oid not in blobs:
            sr = git_bytes("cat-file", "blob", oid)
            if sr.returncode == 0:
                blobs[oid] = sr.stdout
    return blobs


def head_snapshot():
    """Read HEAD commit, reading-list.txt, scope-entry times, listed file blobs, and unbroken-streak intro times."""
    rev_r = git("rev-parse", "--verify", "HEAD")
    if rev_r.returncode != 0:
        raise OSError("cannot resolve HEAD of %s: %s" % (REPO, rev_r.stderr.strip()))
    rev = rev_r.stdout.strip()
    lst_r = git("show", rev + ":" + LIST)
    if lst_r.returncode != 0:
        raise OSError("cannot read %s at %s of %s: %s" % (LIST, rev[:12], REPO, lst_r.stderr.strip()))
    paths = parse_list(lst_r.stdout)

    tree_r = git("ls-tree", "-r", rev)
    if tree_r.returncode != 0:
        raise OSError("cannot read git tree at %s of %s: %s" % (rev[:12], REPO, tree_r.stderr.strip()))
    oids = {}
    for line in tree_r.stdout.split("\n"):
        if "\t" not in line:
            continue
        meta, fpath = line.split("\t", 1)
        parts = meta.split()
        if len(parts) >= 3 and parts[1] == "blob":
            oids[fpath] = parts[2]

    # Walk git log --first-parent --raw --no-abbrev from rev once to collect:
    # 1) each listed file's unbroken-streak intro timestamp, preceding blob OID, and earlier historical OIDs;
    # 2) reading-list.txt's commit transitions so we compute when each path entered applicable platform scope.
    tracked = {f for f in paths if f in oids}
    intro_raw = {}      # path -> (intro_ts, prev_oid)
    earlier = {f: set() for f in tracked}
    list_transitions = []  # [(commit_ts, [parent_list_oids], new_list_oid)]
    if tracked or paths:
        log_r = git("log", "--date-order", "-m", "--format=COMMIT %H|%P|%at|%ct", "--raw", "--no-abbrev", rev)
        commits = []
        cur = None
        for line in log_r.stdout.split("\n"):
            if line.startswith("COMMIT "):
                hdr = line[7:].split("|")
                if len(hdr) == 4 and hdr[2].lstrip("-").isdigit() and hdr[3].lstrip("-").isdigit():
                    sha = hdr[0]
                    n_parents = len(hdr[1].split()) if hdr[1].strip() else 0
                    ts = min(int(hdr[2]), int(hdr[3]))
                    if cur is None or cur["sha"] != sha:
                        cur = {"sha": sha, "n_parents": n_parents, "ts": ts, "seen_blocks": 0, "diffs": {}}
                        commits.append(cur)
                    else:
                        cur["seen_blocks"] += 1
                continue
            if cur is None:
                continue
            m = RAW_DIFF_RE.match(line)
            if not m:
                continue
            old_oid, new_oid, fpath = m.group(1), m.group(2), m.group(3)
            cur["diffs"].setdefault(fpath, {})[cur["seen_blocks"]] = (old_oid, new_oid)

        for c in commits:
            cur_ts = c["ts"]
            n_par = max(1, c["n_parents"])
            for fpath, par_map in c["diffs"].items():
                # If a parent was omitted in -m raw output for fpath, that parent already had identical new_oid!
                sample_new = next(iter(par_map.values()))[1]
                if len(par_map) < n_par:
                    continue  # at least one parent already had sample_new unchanged; real intro is on that parent branch
                old_oids = [par_map[i][0] for i in sorted(par_map)]
                if any(o == sample_new for o in old_oids):
                    continue
                if fpath == LIST:
                    list_transitions.append((cur_ts, old_oids, sample_new))
                if fpath not in tracked:
                    continue
                if fpath not in intro_raw:
                    if sample_new == oids[fpath]:
                        prev = next((o for o in old_oids if o != "0" * 40), None)
                        intro_raw[fpath] = (cur_ts, prev)
                        for o in old_oids:
                            if o != "0" * 40:
                                earlier[fpath].add(o)
                else:
                    if sample_new != "0" * 40:
                        earlier[fpath].add(sample_new)
                    for o in old_oids:
                        if o != "0" * 40:
                            earlier[fpath].add(o)

    want_oids = []
    for f in paths:
        if f in oids:
            want_oids.append(oids[f])
        prev = intro_raw.get(f, (0, None))[1]
        if prev:
            want_oids.append(prev)
    for _, old_loids, new_loid in list_transitions:
        want_oids.extend(old_loids)
        want_oids.append(new_loid)
    blobs = _batch_read_blobs(want_oids)

    # Determine when each currently applicable path entered applicable platform scope in reading-list.txt.
    scope_since = {f: 0 for f in paths}
    pending_scope = set(paths)
    for l_ts, old_loids, new_loid in list_transitions:
        if not pending_scope:
            break
        old_set = set()
        for old_loid in old_loids:
            if old_loid != "0" * 40 and old_loid in blobs:
                old_set.update(parse_list(blobs[old_loid].decode("utf-8", "replace")))
        new_set = set(paths)
        if new_loid != "0" * 40 and new_loid in blobs:
            new_set = set(parse_list(blobs[new_loid].decode("utf-8", "replace")))
        for f in list(pending_scope):
            if f in new_set and f not in old_set:
                scope_since[f] = l_ts
                pending_scope.discard(f)

    intro = {}
    for f in tracked:
        intro_ts, prev = intro_raw.get(f, (0, None))
        is_revert = oids[f] in earlier[f]
        intro[f] = (intro_ts, is_revert, prev, earlier[f], scope_since.get(f, 0))
    return rev, paths, oids, intro, blobs


def listed():
    """The reading list at HEAD, for this platform."""
    r = git("show", "HEAD:" + LIST)
    if r.returncode != 0:
        raise OSError("cannot read %s at HEAD of %s: %s" % (LIST, REPO, r.stderr.strip()))
    return parse_list(r.stdout)


def norm(text):
    return re.sub(r"\s+", " ", text).strip()


def checkable_lines(text):
    """Every checkable non-empty line of a file (zero slack) for Codex rollout tool outputs."""
    lines = [norm(x) for x in text.split("\n")]
    good = [x for x in lines if 10 <= len(x) <= 400 and x.isascii() and not re.search(r"[<>&]", x)]
    if len(good) < 5:
        good = [x for x in lines if len(x) >= 6]
    return good


def when(stamp):
    """Seconds since 1970 of an ISO time (no zone means UTC); None if it is not one."""
    m = STAMP.match(stamp or "")
    if not m:
        return None
    t = calendar.timegm(tuple(int(x) for x in m.groups()[:6]) + (0, 0, 0))
    zone = m.group(7)
    if zone and zone != "Z":
        t -= (1 if zone[0] == "+" else -1) * (int(zone[1:3]) * 3600 + int(zone[-2:]) * 60)
    return t


def rows(path, markers):
    """The JSON rows of a log that contain any of the byte markers."""
    with open(path, "rb") as f:
        size = os.fstat(f.fileno()).st_size
        if size > MAX_LOG:
            f.seek(size - MAX_LOG)
            f.readline()
        for raw in f:
            if not any(m in raw for m in markers):
                continue
            try:
                row = json.loads(raw.decode("utf-8", "replace"))
            except ValueError:
                continue
            if isinstance(row, dict):
                yield row


def strings(value):
    """Every text inside a tool's output, whatever its shape."""
    if isinstance(value, str):
        if value.lstrip()[:1] in ("{", "["):
            try:
                inner = json.loads(value)
            except ValueError:
                inner = None
            if isinstance(inner, (dict, list)):
                for s in strings(inner):
                    yield s
                return
        yield value
    elif isinstance(value, list):
        for v in value:
            for s in strings(v):
                yield s
    elif isinstance(value, dict):
        for v in value.values():
            for s in strings(v):
                yield s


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


def _strip_meta(text):
    while text.startswith("Created At: ") or text.startswith("Completed At: "):
        nl = text.find("\n")
        if nl < 0:
            return ""
        text = text[nl + 1:]
    return text


def _parse_numbered_block(a, b, payload):
    raw_lines = payload.split("\n")
    if len(raw_lines) == (b - a + 1):
        out = {}
        ok = True
        for idx, rl in enumerate(raw_lines):
            k = a + idx
            p1, p2 = "%d: " % k, "%d:" % k
            if rl.startswith(p1):
                out[k] = rl[len(p1):]
            elif rl == p2:
                out[k] = ""
            else:
                ok = False
                break
        if ok:
            return out
    out = {}
    cur_k, cur_val, expect = None, [], a
    for rl in raw_lines:
        p1, p2 = "%d: " % expect, "%d:" % expect
        if expect <= b and (rl.startswith(p1) or rl == p2):
            if cur_k is not None:
                out[cur_k] = "\n".join(cur_val)
            cur_k = expect
            cur_val = [rl[len(p1):] if rl.startswith(p1) else ""]
            expect += 1
        elif cur_k is not None:
            cur_val.append(rl)
        else:
            return None
    if cur_k is not None:
        out[cur_k] = "\n".join(cur_val)
    return out if len(out) == (b - a + 1) else None


def _parse_plain_block(a, b, payload):
    """agy 1.6.1 on some models prints read_file ranges without the 'N: ' prefixes (2026-12-19).

    The range a..b is then the payload's lines in order; one trailing newline is allowed. Returns None when the line
    count differs, so a cut payload never passes for a whole range.
    """
    raw_lines = payload.split("\n")
    n = b - a + 1
    if len(raw_lines) == n + 1 and raw_lines[-1] == "":
        raw_lines = raw_lines[:-1]
    if len(raw_lines) != n:
        return None
    return {a + i: line for i, line in enumerate(raw_lines)}


def _match_block(a, b, tot, payload, want_lines, total_lines):
    """Check one read_file range against the file's current lines, numbered (agy up to 1.6.0, Carbon) or plain
    (agy 1.6.1 on Hydrogen). Returns (lines, verdict): verdict 'match' with the lines, 'conflict' when a parsed form
    disagrees with the file, or 'unparsed' when neither form fits the range."""
    if tot != total_lines or a < 1 or b > total_lines or a > b:
        return None, "conflict"
    parsed_any = False
    for parse in (_parse_numbered_block, _parse_plain_block):
        parsed = parse(a, b, payload)
        if parsed is None:
            continue
        parsed_any = True
        if all(1 <= k <= total_lines and val == want_lines[k - 1] for k, val in parsed.items()):
            return parsed, "match"
    return None, ("conflict" if parsed_any else "unparsed")


def scan_agy(path):
    """Scan an agy transcript_full.jsonl strictly for structured path-bound PLANNER_RESPONSE read_file events.

    Keep each raw line-range or byte-range event with its own timestamp; byte-range assembly happens per file
    inside _evaluate_agy_file() only after filtering by scope_since and splitting across the file's edit boundary.
    """
    pending = []
    events_by_path = {}  # rpath -> [("show", t, a, b, tot, payload_str) | ("part", t, a, b, tot, x, y, z, payload_bytes)]
    for row in rows(path, (b'"PLANNER_RESPONSE"', b'"GENERIC"', b'"USER_INPUT"')):
        typ = row.get("type")
        if typ == "USER_INPUT":
            pending = []
        elif typ == "PLANNER_RESPONSE":
            pending = [tc for tc in (row.get("tool_calls") or []) if isinstance(tc, dict)]
        elif typ == "GENERIC":
            call = pending.pop(0) if pending else None
            if row.get("status") == "ERROR" or not isinstance(row.get("content"), str):
                continue
            t = when(row.get("created_at"))
            if t is None or not call or call.get("name") != "read_file":
                continue
            args = call.get("args") if isinstance(call.get("args"), dict) else {}
            raw_p = _unwrap_arg(args.get("Path") or args.get("path"))
            if not raw_p:
                continue
            full_p = os.path.expanduser(raw_p)
            if not os.path.isabs(full_p):
                full_p = os.path.join(REPO, full_p)
            rpath = os.path.realpath(full_p)
            body = _strip_meta(row["content"])
            m = SHOW_RE.match(body)
            if m:
                events_by_path.setdefault(rpath, []).append(
                    ("show", t, int(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(4))
                )
            else:
                mp = PART_RE.match(body)
                if mp:
                    events_by_path.setdefault(rpath, []).append((
                        "part", t,
                        int(mp.group(1)), int(mp.group(2)), int(mp.group(3)),
                        int(mp.group(4)), int(mp.group(5)), int(mp.group(6)),
                        mp.group(7).encode("utf-8"),
                    ))
    return events_by_path


def _verify_exact_map(lines_map, total_lines, oid):
    if len(lines_map) != total_lines or total_lines <= 0:
        return False
    rec_text = "\n".join(lines_map[k] for k in range(1, total_lines + 1) if k in lines_map)
    if len(lines_map) != total_lines:
        return False
    rb1 = rec_text.encode("utf-8")
    rb2 = (rec_text + "\n").encode("utf-8")
    return blob_oid(rb1) == oid or blob_oid(rb2) == oid


def _run_agy_epoch(events, want_lines, total_lines):
    """Assemble byte ranges and line ranges strictly within one qualified (in-scope, single-revision) epoch."""
    lines_map = {}
    partials = {}   # (a, b, tot, z) -> {(x, y): cb}
    saw_conflict = False
    for ev in events:
        kind = ev[0]
        if kind == "show":
            _, _, a, b, tot, payload = ev
            parsed, verdict = _match_block(a, b, tot, payload, want_lines, total_lines)
            if verdict == "unparsed":
                continue
            if verdict == "match":
                lines_map.update(parsed)
            else:
                lines_map.clear()
                partials.clear()
                saw_conflict = True
        elif kind == "part":
            _, _, a, b, tot, x, y, z, cb = ev
            if tot != total_lines or a < 1 or b > total_lines or a > b or x < 0 or y > z or x >= y or len(cb) != (y - x):
                lines_map.clear()
                partials.clear()
                saw_conflict = True
                continue
            key = (a, b, tot, z)
            bucket = partials.setdefault(key, {})
            # Drop any older slice overlapping [x, y) so newer bytes replace older bytes cleanly.
            for ox, oy in [rng for rng in bucket if not (rng[1] <= x or rng[0] >= y)]:
                del bucket[(ox, oy)]
            bucket[(x, y)] = cb
            pos, buf = 0, bytearray()
            while pos < z:
                cands = [(cy, cx, chunk) for (cx, cy), chunk in bucket.items() if cx <= pos < cy]
                if not cands:
                    break
                cy, cx, chunk = max(cands, key=lambda item: item[0])
                buf.extend(chunk[pos - cx:])
                pos = cy
            if pos == z and len(buf) == z:
                parsed, verdict = _match_block(a, b, tot, buf.decode("utf-8", "replace"), want_lines, total_lines)
                if verdict == "match":
                    lines_map.update(parsed)
                else:
                    lines_map.clear()
                    partials.clear()
                    saw_conflict = True
    return lines_map, saw_conflict


def _evaluate_agy_file(events, want_lines, oid, intro_ts, is_revert, scope_since_f):
    """Evaluate chronological path-bound read_file events without combining pre-scope or pre-edit bytes/lines."""
    total_lines = len(want_lines)
    if not events:
        return False, "not read in this session"

    in_scope = [ev for ev in events if ev[1] >= scope_since_f]
    if not in_scope:
        return False, "read before the file entered applicable scope; read it again, whole"

    pre_events = [ev for ev in in_scope if ev[1] < intro_ts]
    post_events = [ev for ev in in_scope if ev[1] >= intro_ts]

    post_map, saw_post_conflict = _run_agy_epoch(post_events, want_lines, total_lines)
    if _verify_exact_map(post_map, total_lines, oid):
        return True, ""

    if not is_revert and not saw_post_conflict:
        pre_map, _ = _run_agy_epoch(pre_events, want_lines, total_lines)
        if _verify_exact_map(pre_map, total_lines, oid):
            return True, ""

    if post_map:
        return False, "a part only: %d of its %d checked lines are in this session's log since the file last changed" % (
            len(post_map), total_lines)
    return False, "read before the file last changed; read it again, whole"


def outputs_codex(path):
    for row in rows(path, (b'_output"',)):
        p = row.get("payload")
        if row.get("type") == "response_item" and isinstance(p, dict) and str(p.get("type", "")).endswith("_output"):
            t = when(row.get("timestamp"))
            for s in strings(p.get("output")):
                yield t, s


def rollout_of_pid(pid):
    """The session log that a running Codex process, or one of its children, has open (Linux)."""
    if not os.path.isdir("/proc/%d" % pid):
        return None
    children = {}
    for name in os.listdir("/proc"):
        if not name.isdigit():
            continue
        try:
            with open("/proc/%s/stat" % name) as f:
                parent = int(f.read().rsplit(")", 1)[1].split()[1])
        except (OSError, ValueError, IndexError):
            continue
        children.setdefault(parent, []).append(int(name))
    todo, seen = [pid], set()
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen.add(p)
        try:
            fds = os.listdir("/proc/%d/fd" % p)
        except OSError:
            fds = []
        for fd in fds:
            try:
                target = os.readlink("/proc/%d/fd/%s" % (p, fd))
            except OSError:
                continue
            if re.search(r"/rollout-[^/]*\.jsonl$", target) and os.path.isfile(target):
                return target
        todo.extend(children.get(p, []))
    return None


def find_log(sid):
    """(brand, path of the log or None, whether the check can be made, a word on where it was looked for)."""
    if ".." in sid or "/" in sid:
        return None, None, False, "not a session id"
    if sid.startswith("agy-"):
        root = os.environ.get("AI_MGMT_AGY_BRAIN") or os.path.expanduser("~/.gemini/antigravity-cli/brain")
        path = os.path.join(root, sid[4:], ".system_generated", "logs", "transcript_full.jsonl")
        if not os.path.isdir(root):
            return "agy", None, False, "agy's log folder %s is not on this machine" % root
        return "agy", (path if os.path.isfile(path) else None), True, path
    if sid.startswith("codex-"):
        root = os.environ.get("AI_MGMT_CODEX_SESSIONS") or os.path.join(
            os.environ.get("CODEX_HOME") or os.path.expanduser("~/.codex"), "sessions")
        key = sid[6:]
        if key.isdigit():
            path = rollout_of_pid(int(key))
            return "codex", path, bool(path), "no running Codex process %s has a session log open" % key
        if re.match(r"[0-9a-fA-F][0-9a-fA-F-]{7,}$", key):
            hits = sorted(glob.glob(os.path.join(root, "*", "*", "*", "rollout-*%s*.jsonl" % key)))
            return "codex", (hits[-1] if hits else None), bool(hits), os.path.join(root, "*", "*", "*", "rollout-*%s*.jsonl" % key)
        return "codex", None, False, "a Codex id is codex-<thread id> or codex-<pid>"
    return None, None, False, "only the logs of agy and Codex sessions are known here"


def _index_line_times(pairs):
    latest = {}
    for t, text in pairs:
        if t is None:
            continue
        for raw in text.split("\n"):
            line = norm(raw)
            if len(line) < 6:
                continue
            for form in (line, NUMBER.sub("", line, 1)):
                if len(form) >= 6 and latest.get(form, -1) < t:
                    latest[form] = t
    return latest


def check(sid):
    """(exit status, [(path, read?, why)], a word when the check cannot be made)."""
    brand, path, can, where = find_log(sid)
    if not can:
        return 3, [], "the reads of %s cannot be checked: %s" % (sid, where)

    _, paths, oids, intro, blobs = head_snapshot()
    repo_real = os.path.realpath(REPO)

    agy_blocks, latest = {}, {}
    if path:
        if brand == "agy":
            agy_blocks = scan_agy(path)
        else:
            latest = _index_line_times(outputs_codex(path))

    result, bad = [], False
    for f in paths:
        oid = oids.get(f)
        raw_blob = blobs.get(oid) if oid else None
        if not oid or raw_blob is None:
            result.append((f, False, "it is on the list but not in the repository at HEAD"))
            bad = True
            continue

        intro_ts, is_revert, prev_oid, _, scope_since_f = intro.get(f, (0, False, None, set(), 0))
        head_text = raw_blob.decode("utf-8", "replace")
        want_lines = head_text[:-1].split("\n") if head_text.endswith("\n") else head_text.split("\n")

        if not path:
            bad = True
            result.append((f, False, "this session has no log yet (%s)" % where))
            continue

        if brand == "agy":
            rpath = os.path.realpath(os.path.join(repo_real, f))
            ok, why = _evaluate_agy_file(
                agy_blocks.get(rpath, ()), want_lines, oid, intro_ts, is_revert, scope_since_f
            )
            if not ok:
                bad = True
            result.append((f, ok, why))
            continue

        # Codex rollout _output check: zero slack (100% of checkable lines required since max(intro_ts, scope_since_f))
        # plus pure-deletion guard against prev_oid.
        floor_ts = max(intro_ts, scope_since_f)
        want = checkable_lines(head_text)
        since = sum(1 for x in want if latest.get(x, -1) >= floor_ts)
        ever = sum(1 for x in want if x in latest)
        stale_deleted = False
        if prev_oid and prev_oid in blobs and want:
            prev_want = set(checkable_lines(blobs[prev_oid].decode("utf-8", "replace")))
            removed_only = prev_want - set(want)
            if removed_only:
                max_head_t = max((latest.get(x, -1) for x in want), default=-1)
                max_removed_t = max((latest.get(x, -1) for x in removed_only), default=-1)
                if max_removed_t >= max_head_t and max_removed_t >= floor_ts:
                    stale_deleted = True
        if want and since == len(want) and not stale_deleted:
            result.append((f, True, ""))
            continue
        bad = True
        if stale_deleted or (since == 0 and ever * 2 > len(want)):
            why = "read before the file last changed; read it again, whole"
        elif since == 0:
            why = "not read in this session"
        else:
            why = "a part only: %d of its %d checked lines are in this session's log since the file last changed" % (
                since, len(want))
        result.append((f, False, why))
    return (1 if bad else 0), result, ""


# ---------------------------------------------------------------- self-test
def selftest():
    import shutil
    import tempfile
    global REPO
    bad = []
    tmp = tempfile.mkdtemp(prefix="ack-reads-test.")
    keep = (REPO, os.environ.get("AI_MGMT_AGY_BRAIN"), os.environ.get("AI_MGMT_CODEX_SESSIONS"))
    try:
        REPO = os.path.join(tmp, "repo")
        os.makedirs(os.path.join(REPO, os.path.dirname(LIST)))
        os.makedirs(os.path.join(REPO, "rules"))
        text_a = "".join("Rule A line %02d says something long enough to be checked.\n" % k for k in range(1, 41))
        text_b = "".join("Rule B line %02d says another thing long enough to count.\n" % k for k in range(1, 31))
        other_plat = "darwin" if sys.platform.startswith("linux") else "linux"
        this_plat = "linux" if sys.platform.startswith("linux") else ("darwin" if sys.platform.startswith("darwin") else sys.platform)
        with open(os.path.join(REPO, LIST), "w") as f:
            f.write("# the list\nrules/a.md\nrules/b.md\n%s rules/scoped.md\n" % other_plat)
        with open(os.path.join(REPO, "rules", "a.md"), "w") as f:
            f.write(text_a)
        with open(os.path.join(REPO, "rules", "b.md"), "w") as f:
            f.write(text_b)
        text_s = "Scoped rule line 01 for platform transition check.\nScoped rule line 02 for platform transition check.\n"
        with open(os.path.join(REPO, "rules", "scoped.md"), "w") as f:
            f.write(text_s)

        def commit_all(msg, author_date, committer_date=None):
            cdate = committer_date or author_date
            env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
                       GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid",
                       GIT_AUTHOR_DATE=author_date, GIT_COMMITTER_DATE=cdate)
            subprocess.run(["git", "-C", REPO, "add", "-A"], check=True, env=env, stdout=subprocess.DEVNULL)
            subprocess.run(["git", "-C", REPO, "commit", "-q", "-m", msg], check=True, env=env, stdout=subprocess.DEVNULL)

        subprocess.run(["git", "-C", REPO, "init", "-q"], check=True, stdout=subprocess.DEVNULL)
        commit_all("initial", "2026-01-01T00:00:00Z")

        brain = os.path.join(tmp, "brain")
        sessions = os.path.join(tmp, "sessions")
        os.environ["AI_MGMT_AGY_BRAIN"] = brain
        os.environ["AI_MGMT_CODEX_SESSIONS"] = sessions

        def numbered(text, first=1, total=40):
            lines = text.split("\n")[:-1]
            return "Showing lines %d-%d of %d\n" % (first, first + len(lines) - 1, total) + "\n".join(
                "%d: %s" % (first + k, x) for k, x in enumerate(lines))

        def agy_structured(cid, calls):
            d = os.path.join(brain, cid, ".system_generated", "logs")
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, "transcript_full.jsonl"), "w") as f:
                step = 1
                f.write(json.dumps({"step_index": step, "type": "USER_INPUT", "created_at": "2026-02-01T00:00:00Z",
                                    "content": text_a + text_b}) + "\n")
                for stamp, fpath, content, status in calls:
                    step += 1
                    if fpath is not None:
                        f.write(json.dumps({"step_index": step, "type": "PLANNER_RESPONSE", "created_at": stamp,
                                            "tool_calls": [{"name": "read_file", "args": {"Path": json.dumps(fpath)}}]}) + "\n")
                        step += 1
                    f.write(json.dumps({"step_index": step, "type": "GENERIC", "status": status,
                                        "created_at": stamp, "content": content}) + "\n")

        def codex(thread, items):
            d = os.path.join(sessions, "2026", "02", "01")
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, "rollout-2026-02-01T00-00-00-%s.jsonl" % thread), "w") as f:
                for stamp, kind, output in items:
                    f.write(json.dumps({"timestamp": stamp, "type": "response_item",
                                        "payload": {"type": kind, "output": output}}) + "\n")

        def expect(label, sid, status, reads=None, says=None):
            rc, result, word = check(sid)
            got = {f: ok for f, ok, _ in result}
            text = " ".join(why for _, _, why in result) + " " + word
            if rc != status or (reads is not None and got != reads) or (says and says not in text):
                bad.append("%s: exit %d %s %r" % (label, rc, got, text.strip()))

        after = "2026-02-01T10:00:00Z"
        pa = os.path.join(REPO, "rules", "a.md")
        pb = os.path.join(REPO, "rules", "b.md")
        ps = os.path.join(REPO, "rules", "scoped.md")
        half = "".join(text_a.split("\n")[k] + "\n" for k in range(20))
        os.makedirs(brain)

        # 1. Structured whole reads, split multi-call reads, Partial read byte chunks, and pathless rejection
        agy_structured("whole", [(after, pa, numbered(text_a, 1, 40), "DONE"),
                                 (after, pb, numbered(text_b, 1, 30), "DONE")])
        expect("agy: both files whole, path-bound", "agy-whole", 0, {"rules/a.md": True, "rules/b.md": True})

        agy_structured("pathless", [(after, None, text_a + text_b, "DONE")])
        expect("agy: pathless GENERIC output without PLANNER_RESPONSE read_file rejected", "agy-pathless", 1,
               {"rules/a.md": False, "rules/b.md": False}, "not read in this session")

        agy_structured("two-calls", [(after, pa, numbered(half, 1, 40), "DONE"),
                                     ("2026-02-01T18:00:00+08:00", pa, numbered(text_a[len(half):], 21, 40), "DONE"),
                                     (after, pb, numbered(text_b, 1, 30), "DONE")])
        expect("agy: one file in two line-range calls", "agy-two-calls", 0)

        full_a_numbered = "\n".join("%d: %s" % (k + 1, x) for k, x in enumerate(text_a.split("\n")[:-1])).encode("utf-8")
        z = len(full_a_numbered)
        mid = z // 2
        p1 = "Partial read (lines 1-40 of 40). Showing bytes 0-%d of %d in this line range, truncated.\n" % (mid, z) + full_a_numbered[:mid].decode("utf-8")
        p2 = "Partial read (lines 1-40 of 40). Showing bytes %d-%d of %d in this line range.\n" % (mid, z, z) + full_a_numbered[mid:].decode("utf-8")
        agy_structured("byte-chunks", [(after, pa, p1, "DONE"), (after, pa, p2, "DONE"),
                                       (after, pb, numbered(text_b, 1, 30), "DONE")])
        expect("agy: Partial read ByteOffset chunks reassembled exact blob", "agy-byte-chunks", 0)

        # 1b. agy 1.6.1 plain ranges (no 'N: ' prefixes, as on Hydrogen models since 2026-12-19): whole, split,
        #     byte chunks; and the same checks still refuse a half file and changed text
        def plain(text, first=1, total=40):
            lines = text.split("\n")[:-1]
            return "Showing lines %d-%d of %d\n" % (first, first + len(lines) - 1, total) + "\n".join(lines)

        agy_structured("plain-whole", [(after, pa, plain(text_a, 1, 40), "DONE"),
                                       (after, pb, plain(text_b, 1, 30) + "\n", "DONE")])
        expect("agy 1.6.1: both files whole, plain lines", "agy-plain-whole", 0, {"rules/a.md": True, "rules/b.md": True})

        agy_structured("plain-two-calls", [(after, pa, plain(half, 1, 40), "DONE"),
                                           (after, pa, numbered(text_a[len(half):], 21, 40), "DONE"),
                                           (after, pb, plain(text_b, 1, 30), "DONE")])
        expect("agy 1.6.1: one file in a plain and a numbered range", "agy-plain-two-calls", 0)

        full_a_plain = "\n".join(text_a.split("\n")[:-1]).encode("utf-8")
        zp = len(full_a_plain)
        midp = zp // 2
        q1 = "Partial read (lines 1-40 of 40). Showing bytes 0-%d of %d in this line range, truncated.\n" % (midp, zp) + full_a_plain[:midp].decode("utf-8")
        q2 = "Partial read (lines 1-40 of 40). Showing bytes %d-%d of %d in this line range.\n" % (midp, zp, zp) + full_a_plain[midp:].decode("utf-8")
        agy_structured("plain-chunks", [(after, pa, q1, "DONE"), (after, pa, q2, "DONE"),
                                        (after, pb, plain(text_b, 1, 30), "DONE")])
        expect("agy 1.6.1: plain Partial read byte chunks reassembled exact blob", "agy-plain-chunks", 0)

        agy_structured("plain-half", [(after, pa, plain(half, 1, 40), "DONE"),
                                      (after, pb, plain(text_b, 1, 30), "DONE")])
        expect("agy 1.6.1: half of a file in plain lines", "agy-plain-half", 1,
               {"rules/a.md": False, "rules/b.md": True}, "a part only: 20 of its 40")

        agy_structured("plain-cut", [(after, pa, "Showing lines 1-40 of 40\n" + "\n".join(text_a.split("\n")[:39]), "DONE"),
                                     (after, pb, plain(text_b, 1, 30), "DONE")])
        expect("agy 1.6.1: plain range one line short refused", "agy-plain-cut", 1, {"rules/a.md": False, "rules/b.md": True})

        changed = text_a.replace("Rule A line 07 says", "Rule A line 07 SAYS")
        agy_structured("plain-changed", [(after, pa, plain(changed, 1, 40), "DONE"),
                                         (after, pb, plain(text_b, 1, 30), "DONE")])
        expect("agy 1.6.1: plain range with changed text refused", "agy-plain-changed", 1,
               {"rules/a.md": False, "rules/b.md": True})

        # 2. Rejections: half file, wrong path, failed ERROR status, prompt-only, missing log
        agy_structured("part", [(after, pa, numbered(half, 1, 40), "DONE"),
                                (after, pb, numbered(text_b, 1, 30), "DONE")])
        expect("agy: half of a file", "agy-part", 1, {"rules/a.md": False, "rules/b.md": True}, "a part only: 20 of its 40")

        other_pa = os.path.join(tmp, "other-a.md")
        with open(other_pa, "w") as f:
            f.write(text_a)
        agy_structured("wrong-path", [(after, other_pa, numbered(text_a, 1, 40), "DONE"),
                                      (after, pb, numbered(text_b, 1, 30), "DONE")])
        expect("agy: identical bytes read from wrong path rejected", "agy-wrong-path", 1,
               {"rules/a.md": False, "rules/b.md": True}, "not read in this session")

        agy_structured("err-status", [(after, pa, numbered(text_a, 1, 40), "ERROR"),
                                      (after, pb, numbered(text_b, 1, 30), "DONE")])
        expect("agy: failed ERROR read_file step rejected", "agy-err-status", 1,
               {"rules/a.md": False, "rules/b.md": True}, "not read in this session")

        agy_structured("asked-only", [])
        expect("agy: text only in USER_INPUT prompt", "agy-asked-only", 1,
               {"rules/a.md": False, "rules/b.md": False}, "not read in this session")
        expect("agy: another session with no log", "agy-nolog", 1,
               {"rules/a.md": False, "rules/b.md": False}, "no log yet")

        # 3. Codex whole, truncated, JSON-wrapped
        codex("0a1b2c3d-1111", [(after, "custom_tool_call_output",
                                 [{"type": "input_text", "text": "Output:\n"}, {"type": "input_text", "text": text_a + text_b}])])
        expect("codex: both files in one output", "codex-0a1b2c3d-1111", 0)
        codex("0a1b2c3d-2222", [(after, "custom_tool_call_output",
                                 [{"type": "input_text", "text": "Warning: truncated output\n" + half + text_b}])])
        expect("codex: truncated output rejected", "codex-0a1b2c3d-2222", 1,
               {"rules/a.md": False, "rules/b.md": True}, "a part only")
        codex("0a1b2c3d-3333", [(after, "function_call_output",
                                 json.dumps({"output": text_a + text_b, "metadata": {"exit_code": 0}}))])
        expect("codex: JSON-wrapped output", "codex-0a1b2c3d-3333", 0)

        # 4. Platform scope transition: pre-scope read of scoped.md must NOT count once scoped.md enters this_plat scope!
        agy_structured("pre-scope", [(after, pa, numbered(text_a, 1, 40), "DONE"),
                                     (after, pb, numbered(text_b, 1, 30), "DONE"),
                                     (after, ps, numbered(text_s, 1, 2), "DONE")])
        with open(os.path.join(REPO, LIST), "w") as f:
            f.write("# scope change\nrules/a.md\nrules/b.md\n%s rules/scoped.md\n" % this_plat)
        commit_all("scoped.md enters platform scope", "2026-02-05T00:00:00Z")
        expect("agy: pre-scope read of newly in-scope file rejected", "agy-pre-scope", 1,
               {"rules/a.md": True, "rules/b.md": True, "rules/scoped.md": False}, "entered applicable scope")
        agy_structured("post-scope", [(after, pa, numbered(text_a, 1, 40), "DONE"),
                                      (after, pb, numbered(text_b, 1, 30), "DONE"),
                                      ("2026-02-06T00:00:00Z", ps, numbered(text_s, 1, 2), "DONE")])
        expect("agy: post-scope complete read accepted while earlier in-scope reads preserved", "agy-post-scope", 0,
               {"rules/a.md": True, "rules/b.md": True, "rules/scoped.md": True})

        # Drop scoped.md back out to test edit + fragment + deletion + revert cleanly on a.md & b.md
        with open(os.path.join(REPO, LIST), "w") as f:
            f.write("# two files\nrules/a.md\nrules/b.md\n")
        commit_all("two files", "2026-02-07T00:00:00Z")

        # 5. 1-line edit in b.md: pre-edit whole read + post-edit changed-line-only fragment MUST fail!
        text_b_edit1 = text_b.replace("Rule B line 15 says another thing", "Rule B line 15 says CHANGED thing")
        with open(pb, "w") as f:
            f.write(text_b_edit1)
        commit_all("1-line edit in b.md", "2026-02-10T00:00:00Z", "2026-02-11T00:00:00Z")
        expect("agy: unchanged a.md preserved, 1-line edit in b.md rejected", "agy-whole", 1,
               {"rules/a.md": True, "rules/b.md": False}, "before the file last changed")
        expect("codex: unchanged a.md preserved, 1-line edit in b.md rejected", "codex-0a1b2c3d-1111", 1,
               {"rules/a.md": True, "rules/b.md": False})

        line15_only = "Showing lines 15-15 of 30\n15: " + text_b_edit1.split("\n")[14]
        agy_structured("edit-fragment", [(after, pa, numbered(text_a, 1, 40), "DONE"),
                                         (after, pb, numbered(text_b, 1, 30), "DONE"),
                                         ("2026-02-11T12:00:00Z", pb, line15_only, "DONE")])
        expect("agy: pre-edit whole read + post-edit changed-line fragment rejected", "agy-edit-fragment", 1,
               {"rules/a.md": True, "rules/b.md": False}, "a part only: 1 of its 30")

        # Even reading lines 1-14 before edit (matching new lines 1-14) + lines 15-30 after edit must NOT combine across edit
        b_pre_part = "".join(text_b.split("\n")[k] + "\n" for k in range(14))
        b_post_part = "".join(text_b_edit1.split("\n")[k] + "\n" for k in range(14, 30))
        agy_structured("cross-epoch-split", [(after, pa, numbered(text_a, 1, 40), "DONE"),
                                             (after, pb, numbered(b_pre_part, 1, 30), "DONE"),
                                             ("2026-02-11T12:00:00Z", pb, numbered(b_post_part, 15, 30), "DONE")])
        expect("agy: pre-edit prefix + post-edit suffix across edit commit rejected", "agy-cross-epoch-split", 1,
               {"rules/a.md": True, "rules/b.md": False}, "a part only: 16 of its 30")

        agy_structured("full-post-edit", [(after, pa, numbered(text_a, 1, 40), "DONE"),
                                          (after, pb, numbered(text_b, 1, 30), "DONE"),
                                          ("2026-02-11T12:00:00Z", pb, numbered(text_b_edit1, 1, 30), "DONE")])
        expect("agy: full reread after edit accepted", "agy-full-post-edit", 0,
               {"rules/a.md": True, "rules/b.md": True})

        # 6. Pure 1-line deletion edit rejected for BOTH agy and Codex
        text_a_del1 = "".join("Rule A line %02d says something long enough to be checked.\n" % k for k in range(1, 40))
        with open(pa, "w") as f:
            f.write(text_a_del1)
        commit_all("1-line deletion in a.md", "2026-02-12T00:00:00Z")
        expect("agy: 1-line deletion in a.md rejected", "agy-full-post-edit", 1, {"rules/a.md": False, "rules/b.md": True})
        expect("codex: 1-line deletion in a.md rejected", "codex-0a1b2c3d-1111", 1, {"rules/a.md": False, "rules/b.md": False})

        # 7. A -> B -> A edit followed by exact revert: earlier read of A before the revert is rejected!
        with open(pa, "w") as f:
            f.write(text_a)
        with open(pb, "w") as f:
            f.write(text_b)
        commit_all("exact revert back to original A and B", "2026-02-15T00:00:00Z")
        expect("agy: A -> B -> A revert rejects stale pre-revert read of A", "agy-whole", 1,
               {"rules/a.md": False, "rules/b.md": False}, "before the file last changed")
        expect("codex: A -> B -> A revert rejects stale pre-revert read of A", "codex-0a1b2c3d-1111", 1,
               {"rules/a.md": False, "rules/b.md": False}, "before the file last changed")

        # 8. Uncommitted intermediate B read in agy invalidates earlier post-commit read of A
        agy_structured("aba-uncommitted", [
            ("2026-02-16T00:00:00Z", pa, numbered(text_a, 1, 40), "DONE"),
            ("2026-02-16T00:00:00Z", pb, numbered(text_b, 1, 30), "DONE"),
            ("2026-02-17T00:00:00Z", pb, numbered(text_b_edit1, 1, 30), "DONE"),
        ])
        expect("agy: intermediate read of uncommitted B invalidates earlier read of A", "agy-aba-uncommitted", 1,
               {"rules/a.md": True, "rules/b.md": False})

        # 8b. Byte-range cross-scope and equal-length edit negative controls + reverse-order complete byte-range reads
        big_v1 = "".join("Big rule line %03d " % k + ("x" * 75) + "\n" for k in range(1, 521)) + "Tail word BEFORE\n"
        big_v2 = "".join("Big rule line %03d " % k + ("x" * 75) + "\n" for k in range(1, 521)) + "Tail word LATEST\n"
        big_sc = "".join("Big scope line %03d " % k + ("y" * 74) + "\n" for k in range(1, 521)) + "Tail word SCOPED\n"
        p_big = os.path.join(REPO, "rules", "big.md")
        p_bsc = os.path.join(REPO, "rules", "big_scoped.md")
        with open(p_big, "w") as f:
            f.write(big_v1)
        with open(p_bsc, "w") as f:
            f.write(big_sc)
        with open(os.path.join(REPO, LIST), "w") as f:
            f.write("rules/big.md\n%s rules/big_scoped.md\n" % other_plat)
        commit_all("add big.md and out-of-scope big_scoped.md", "2026-03-01T00:00:00Z")

        def byte_split(text, cut=46080):
            lines = text.split("\n")[:-1]
            n = len(lines)
            body = "\n".join("%d: %s" % (i + 1, ln) for i, ln in enumerate(lines)).encode("utf-8")
            assert cut < len(body) < 2 * cut
            c0 = "Partial read (lines 1-%d of %d). Showing bytes 0-%d of %d in this line range, truncated.\n" % (
                n, n, cut, len(body)) + body[:cut].decode("utf-8")
            c1 = "Partial read (lines 1-%d of %d). Showing bytes %d-%d of %d in this line range.\n" % (
                n, n, cut, len(body), len(body)) + body[cut:].decode("utf-8")
            return c0, c1

        bv1_0, bv1_1 = byte_split(big_v1)
        bv2_0, bv2_1 = byte_split(big_v2)
        bsc_0, bsc_1 = byte_split(big_sc)
        t_pre, t_post = "2026-03-02T00:00:00Z", "2026-03-05T00:00:00Z"

        with open(os.path.join(REPO, LIST), "w") as f:
            f.write("rules/big.md\n%s rules/big_scoped.md\n" % this_plat)
        commit_all("big_scoped.md enters applicable scope", "2026-03-03T00:00:00Z")

        agy_structured("br-scope-presplit", [
            (t_pre, p_big, bv1_0, "DONE"), (t_pre, p_big, bv1_1, "DONE"),
            (t_pre, p_bsc, bsc_0, "DONE"), (t_post, p_bsc, bsc_1, "DONE"),
        ])
        expect("agy: pre-scope first byte chunk + post-scope suffix rejected", "agy-br-scope-presplit", 1,
               {"rules/big.md": True, "rules/big_scoped.md": False})

        with open(p_big, "w") as f:
            f.write(big_v2)
        commit_all("equal-length tail edit in big.md", "2026-03-04T00:00:00Z")

        agy_structured("br-edit-presplit", [
            (t_pre, p_big, bv1_0, "DONE"), (t_post, p_big, bv2_1, "DONE"),
            (t_post, p_bsc, bsc_0, "DONE"), (t_post, p_bsc, bsc_1, "DONE"),
        ])
        expect("agy: pre-edit first byte chunk + equal-length post-edit suffix rejected", "agy-br-edit-presplit", 1,
               {"rules/big.md": False, "rules/big_scoped.md": True})

        agy_structured("br-edit-full-old-then-suffix", [
            (t_pre, p_big, bv1_0, "DONE"), (t_pre, p_big, bv1_1, "DONE"), (t_post, p_big, bv2_1, "DONE"),
            (t_post, p_bsc, bsc_0, "DONE"), (t_post, p_bsc, bsc_1, "DONE"),
        ])
        expect("agy: full pre-edit byte read + post-edit suffix only rejected", "agy-br-edit-full-old-then-suffix", 1,
               {"rules/big.md": False, "rules/big_scoped.md": True})

        agy_structured("br-edit-reverse-full", [
            (t_pre, p_big, bv1_0, "DONE"), (t_post, p_big, bv2_1, "DONE"), (t_post, p_big, bv2_0, "DONE"),
            (t_post, p_bsc, bsc_0, "DONE"), (t_post, p_bsc, bsc_1, "DONE"),
        ])
        expect("agy: post-edit reverse-order full byte chunks accepted", "agy-br-edit-reverse-full", 0,
               {"rules/big.md": True, "rules/big_scoped.md": True})

        # 9. Error / boundary exit-3 cases
        expect("codex: a thread with no log", "codex-0a1b2c3d-9999", 3, says="cannot be checked")
        expect("another brand", "gemini-1", 3, says="only the logs of agy and Codex")
        expect("an id with a path in it", "agy-../x", 3, says="not a session id")
        shutil.rmtree(brain)
        expect("agy: its log folder is not on this machine", "agy-whole", 3, says="is not on this machine")
        if when("2026-02-01T18:00:00+08:00") != when("2026-02-01T10:00:00Z") or when("2026-02-01T10:00:00.250Z") != when("2026-02-01T10:00:00"):
            bad.append("times: a zone or a fraction of a second is read wrongly")
    finally:
        REPO = keep[0]
        for name, value in (("AI_MGMT_AGY_BRAIN", keep[1]), ("AI_MGMT_CODEX_SESSIONS", keep[2])):
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
        shutil.rmtree(tmp, ignore_errors=True)
    for line in bad:
        print("SELFTEST FAIL: " + line)
    print("selftest: %s" % ("FAILED" if bad else "ok (path-bound exact-blob agy reads, split & byte-chunked reads, pathless rejection, "
                            "platform scope-entry enforcement, pre/post-edit epoch isolation, 0-slack Codex reads, 1-line edits & "
                            "deletions, A->B->A reverts, prompt-only, and missing-log checks)"))
    return 1 if bad else 0


def main(argv):
    if argv == ["--selftest"]:
        return selftest()
    needs = argv[:1] == ["--needs"]
    ids = argv[1:] if needs else argv
    if len(ids) != 1 or ids[0].startswith("-"):
        print(__doc__, file=sys.stderr)
        return 2
    try:
        status, result, word = check(ids[0])
    except OSError as e:
        print(str(e), file=sys.stderr)
        return 3
    if status == 3:
        print(word, file=sys.stderr)
        return 3
    for f, ok, why in result:
        if needs:
            if not ok:
                print(f)
        else:
            print("read %s" % f if ok else "unread %s: %s" % (f, why))
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
