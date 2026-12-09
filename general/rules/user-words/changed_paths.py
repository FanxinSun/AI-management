#!/usr/bin/env python3
"""Every difference between a git working tree and a base revision, by command: one path per line.

A session that reports "done" or "restored" has to say what it changed. This script makes the list
from git: every path of the working tree that differs from the base revision (the last state the
project's owner accepted), with a mark on each new path that was never in the repository's history.
With --in it also checks that a report names every one of these paths.

Usage:
  changed_paths.py REPO [--base REV] [--in FILE ...] [--all] [--tsv]
  changed_paths.py --selftest

  REPO        a folder inside a git working tree; the list is always for the whole tree
  --base REV  the revision to compare with (default: HEAD). Committed, staged and unstaged changes
              since REV are all listed, and untracked files too
  --in FILE   after the list, read FILE (a report; the option may repeat, and more FILEs may follow
              it when REPO stands first) and say which changed paths it does not name
  --all       one line for every path: do not put many paths of one folder on one line
  --tsv       only lines "status<TAB>path<TAB>note"; a rename has the new path, and its note begins
              "from <old path>; ". Never collapsed, no heading, no summary; with --in the result
              of the check goes to stderr, so that stdout holds nothing but these lines

Status words:
  modified    in REV and different now (content or type)
  deleted     in REV and gone now
  renamed     shown as "old -> new"; the new path is the one a report has to name
  copied      a copy of a path of REV; the new path is shown
  added       tracked now (in the index) and not in REV
  untracked   a file git does not track and does not ignore

History note, on every added, untracked, renamed (new path) and copied path:
  never in this repository's history       no commit on any branch, tag or other ref ever touched
                                           this path: it is new to the repository
  was in this repository's history before  some commit did
  history not checked                      reading the history failed or took longer than 60 seconds

Collapsing: when one folder holds 12 or more changed paths of one status directly in it (not in
its sub-folders), one line stands for them: "<status>  <folder>/  (<N> paths)", for added and
untracked paths followed by how many of the N were never in the history. The top folder is written
"./". --all and --tsv turn this off.

What --in checks. A changed path is NAMED in the report when
  1. its full path, as listed, occurs in the text (a path without a "/" in it is only a file name,
     so it has to stand as in 2, but "./" or the repository's own folder may stand before it), or
  2. its file name occurs in the text and no other changed path has the same file name. The name
     has to stand alone: no letter, digit, "_", ".", "-" or "/" directly before it; no letter,
     digit, "_" or "-" directly after it; and no "." after it that goes on into a longer name
     ("notes.txt.bak" does not name notes.txt; a full stop that ends the sentence is fine), or
  3. it was collapsed, and one line of the text holds both "<folder>/" and "(<N> paths)" with the
     N that was printed.
Paths that are not named are printed under "NOT NAMED".

A file that REV holds, that git no longer tracks and that stands in the working tree all the same
(deleted from the index or by a later commit, then put back by hand) is compared with REV by its
bytes: the same bytes, and it is not listed; other bytes, and it is "modified". The executable bit
is not compared there, and a file that a clean filter or a line-ending setting rewrites on its way
into git reads as modified.

It changes nothing: only git rev-parse, diff --name-status, ls-files and log are run, without
taking a lock. Ignored files (build output, caches) are never listed. A path that only a merge
commit brought in may be missing from the history; an untracked git repository inside the tree is
one line, "<folder>/".

Exit status: 0 the list was printed (and, with --in, every changed path is named); 1 with --in when
at least one changed path is not named, or --selftest fails; 2 on a usage error, a folder that is
not a git working tree, a REV that is no commit, a FILE that cannot be read, or git not installed.
"""
import contextlib
import hashlib
import io
import os
import shutil
import subprocess
import sys
import tempfile

NEVER = "never in this repository's history"
BEFORE = "was in this repository's history before"
NOT_CHECKED = "history not checked"
ORDER = ("modified", "deleted", "renamed", "copied", "added", "untracked")
LETTERS = {"M": "modified", "T": "modified", "D": "deleted", "R": "renamed", "C": "copied", "A": "added"}
NOTED = ("added", "untracked", "renamed", "copied")     # these carry a history note
COLLAPSE_AT = 12
HISTORY_TIMEOUT = 60
# Set by git for a hook's commands: they would point every git command below at another repository.
NOT_INHERITED = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_COMMON_DIR",
                 "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_NAMESPACE", "GIT_PREFIX")


class Problem(Exception):
    """Something that ends the run with exit status 2; its text is the message."""


def git(where, *args, **kw):
    """(exit status, stdout as bytes, stderr as text) of one git command run for the folder `where`."""
    env = dict(os.environ)
    for key in NOT_INHERITED:
        env.pop(key, None)
    env["GIT_OPTIONAL_LOCKS"] = "0"
    cmd = ["git", "-c", "core.quotepath=off", "-C", where] + list(args)
    try:
        p = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           env=env, timeout=kw.get("timeout"))
    except FileNotFoundError:
        raise Problem("git not found: this script needs git on the PATH")
    return p.returncode, p.stdout, p.stderr.decode("utf-8", "replace").strip()


def text_of(data):
    return data.decode("utf-8", "surrogateescape")


def shown(path):
    """A path as it is printed: one line, and nothing the terminal cannot write."""
    path = path.encode("utf-8", "surrogateescape").decode("utf-8", "replace")
    return path.replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t")


def toplevel(repo):
    rc, out, err = git(repo, "rev-parse", "--show-toplevel")
    top = text_of(out).rstrip("\n")
    if rc or not top:
        raise Problem("not a git working tree: %s%s" % (repo, " (%s)" % err.split("\n")[-1] if err else ""))
    return top


def base_commit(top, rev):
    """(full id, short id, subject) of the commit that REV names."""
    if not rev or rev.startswith("-"):
        raise Problem("--base: not a revision: %s" % (rev or '""'))
    rc, out, err = git(top, "rev-parse", "--verify", "--quiet", rev + "^{commit}")
    sha = text_of(out).strip()
    if rc or not sha:
        raise Problem("--base %s: no such commit in %s" % (rev, top))
    rc, out, err = git(top, "rev-parse", "--short", sha)
    short = text_of(out).strip() if not rc and out.strip() else sha[:7]
    rc, out, err = git(top, "log", "-1", "--no-show-signature", "--pretty=format:%s", sha, "--")
    subject = text_of(out).split("\n")[0] if not rc else ""
    return sha, short, subject


def parse_name_status(data):
    """[{status, path, old}] from the output of git diff --name-status -z."""
    tokens = text_of(data).split("\0")
    out, seen, i = [], set(), 0
    while i < len(tokens):
        code = tokens[i]
        if not code:
            i += 1
            continue
        status = LETTERS.get(code[:1], "modified")          # an unmerged path (U) differs from REV too
        if code[:1] in ("R", "C"):
            old, path = tokens[i + 1:i + 2], tokens[i + 2:i + 3]
            i += 3
        else:
            old, path = [""], tokens[i + 1:i + 2]
            i += 2
        if not path or not path[0] or not old:
            raise Problem("git diff --name-status: output not understood near %r" % code)
        if (status, path[0]) not in seen:
            seen.add((status, path[0]))
            out.append({"status": status, "path": path[0], "old": old[0], "note": ""})
    return out


def same_bytes(top, sha, path):
    """True when the working tree's file has the bytes of REV's file (compared by git's blob id)."""
    rc, out, err = git(top, "rev-parse", "--verify", "--quiet", "%s:%s" % (sha, path))
    want = text_of(out).strip()
    if rc or not want:
        return False
    full = os.path.join(top, path)
    h = hashlib.sha256() if len(want) == 64 else hashlib.sha1()
    try:
        if os.path.islink(full):
            data = os.fsencode(os.readlink(full))
            h.update(b"blob %d\0" % len(data) + data)
        else:
            with open(full, "rb") as fh:
                h.update(b"blob %d\0" % os.fstat(fh.fileno()).st_size)
                for chunk in iter(lambda: fh.read(1 << 20), b""):
                    h.update(chunk)
    except OSError:
        return False
    return h.hexdigest() == want


def differences(top, sha):
    """Every path of the working tree that differs from the commit sha, sorted by path."""
    rc, out, err = git(top, "diff", "--name-status", "-z", "--no-color", "--find-renames", sha, "--")
    if rc:
        raise Problem("git diff failed in %s: %s" % (top, err))
    changes = parse_name_status(out)
    rc, out, err = git(top, "ls-files", "--others", "--exclude-standard", "-z")
    if rc:
        raise Problem("git ls-files failed in %s: %s" % (top, err))
    deleted = {c["path"]: c for c in changes if c["status"] == "deleted"}
    for path in text_of(out).split("\0"):
        if not path:
            continue
        gone = deleted.get(path)
        if gone is None:
            changes.append({"status": "untracked", "path": path, "old": "", "note": ""})
        elif same_bytes(top, sha, path):        # in REV, not tracked now, and standing there unchanged
            changes.remove(gone)
        else:
            gone["status"] = "modified"
    changes.sort(key=lambda c: (c["path"], ORDER.index(c["status"])))
    return changes


def history(top, sha=None):
    """Every path that any commit at or before `sha` (or on another ref not descended from `sha`) ever touched;
    None when that could not be read."""
    revs = ["--all"]
    if sha:
        try:
            rc_d, out_d, _ = git(top, "rev-list", "--ancestry-path", "%s.." % sha, "--all", "HEAD",
                                 timeout=HISTORY_TIMEOUT)
            rc_h, out_h, _ = git(top, "rev-parse", "--verify", "--quiet", "HEAD^{commit}", timeout=HISTORY_TIMEOUT)
            head = text_of(out_h).strip() if not rc_h else ""
            after = {c for c in text_of(out_d).split("\n") if c} if not rc_d else set()
            if head and head != sha:
                after.add(head)
            if after:
                rc_r, out_r, _ = git(top, "rev-list", "--no-walk", "--all", timeout=HISTORY_TIMEOUT)
                if rc_r:
                    return None
                tips = [c for c in text_of(out_r).split("\n") if c and c not in after]
                revs = sorted(set(tips) | {sha})
        except subprocess.TimeoutExpired:
            return None
    try:
        rc, out, err = git(top, "log", *(revs + ["--no-show-signature", "--root", "--pretty=format:",
                           "--name-only", "-z", "--"]), timeout=HISTORY_TIMEOUT)
    except subprocess.TimeoutExpired:
        return None
    if rc:
        return None
    return {t.lstrip("\n") for t in text_of(out).split("\0")} - {""}


def annotate(changes, hist):
    """Write the history note of every added, untracked, renamed and copied path."""
    for c in changes:
        if c["status"] not in NOTED:
            continue
        path = c["path"]
        if hist is None:
            c["note"] = NOT_CHECKED
        elif path in hist or (path.endswith("/") and any(h.startswith(path) for h in hist)):
            c["note"] = BEFORE
        else:
            c["note"] = NEVER


def folder_of(path):
    bare = path.rstrip("/")
    return bare.rsplit("/", 1)[0] if "/" in bare else ""


def spelled(c):
    return "%s -> %s" % (shown(c["old"]), shown(c["path"])) if c["status"] == "renamed" else shown(c["path"])


def line(status, what, note=""):
    return "  %-10s  %s%s" % (status, what, "  " + note if note else "")


def rows_of(changes, collapse):
    """The lines of the list, sorted by path: {key, status, text, note, members, label}.

    members and label are filled for a line that stands for many paths of one folder."""
    groups = {}
    for c in changes:
        groups.setdefault((c["status"], folder_of(c["path"])), []).append(c)
    rows = []
    for (status, folder), members in groups.items():
        if collapse and len(members) >= COLLAPSE_AT:
            label = (folder or ".") + "/"
            note = ""
            if status in ("added", "untracked"):
                if any(m["note"] == NOT_CHECKED for m in members):
                    note = NOT_CHECKED
                else:
                    note = "%d %s" % (sum(1 for m in members if m["note"] == NEVER), NEVER)
            rows.append({"key": label, "status": status, "text": "%s  (%d paths)" % (shown(label), len(members)),
                         "note": note, "members": members, "label": label})
        else:
            for c in members:
                rows.append({"key": c["path"], "status": status, "text": spelled(c), "note": c["note"],
                             "members": None, "label": ""})
    rows.sort(key=lambda r: (r["key"], ORDER.index(r["status"])))
    return rows


def summary(changes, rev):
    if not changes:
        return "0 path(s): the working tree is the same as %s." % rev
    parts = []
    for status in ORDER:
        n = sum(1 for c in changes if c["status"] == status)
        if n:
            parts.append("%d %s" % (n, status))
    return "%d path(s): %s." % (len(changes), ", ".join(parts))


# ---- is every changed path named in a report? ----

def in_word(ch, more):
    return bool(ch) and (ch.isalnum() or ch in more)


def stands_alone(text, name, leads=()):
    """True when name occurs in text as a whole file name.

    No letter, digit, "_", ".", "-" or "/" directly before it; no letter, digit, "_" or "-" directly
    after it; and no "." after it that goes on into a longer name. leads: texts that may stand
    directly before it all the same ("./", the repository's folder)."""
    at = text.find(name)
    while at >= 0:
        end = at + len(name)
        goes_on = in_word(text[end:end + 1], "_-") or (
            text[end:end + 1] == "." and in_word(text[end + 1:end + 2], "_-"))
        if not goes_on:
            if not in_word(text[at - 1:at], "_.-/"):
                return True
            for lead in leads:
                cut = at - len(lead)
                if cut >= 0 and text.startswith(lead, cut) and (
                        lead.startswith("/") or not in_word(text[cut - 1:cut] if cut else "", "_.-/")):
                    return True
        at = text.find(name, at + 1)
    return False


def named(change, text, same_name, top):
    """Rules 1 and 2 of --in. same_name: file name -> how many changed paths have it."""
    bare = change["path"].rstrip("/")
    if "/" in bare:
        if bare in text:
            return True
    elif stands_alone(text, bare, ("./", top.rstrip("/") + "/")):
        return True
    name = bare.rsplit("/", 1)[-1]
    return same_name.get(name, 0) == 1 and stands_alone(text, name)


def not_named(changes, rows, text, top):
    """The changed paths that the text does not name."""
    same_name = {}
    for path in {c["path"] for c in changes}:
        name = path.rstrip("/").rsplit("/", 1)[-1]
        same_name[name] = same_name.get(name, 0) + 1
    lines = text.split("\n")
    by_line = set()
    for r in rows:                                          # rule 3: a collapsed line, repeated in the report
        if r["members"]:
            mark = "(%d paths)" % len(r["members"])
            if any(r["label"] in ln and mark in ln for ln in lines):
                by_line.update(id(m) for m in r["members"])
    return [c for c in changes if id(c) not in by_line and not named(c, text, same_name, top)]


def run(repo, rev, files, show_all, tsv):
    top = toplevel(repo)
    sha, short, subject = base_commit(top, rev)
    texts = []
    for name in files:
        try:
            with open(name, "r", encoding="utf-8", errors="replace") as fh:
                texts.append(fh.read())
        except OSError as exc:
            raise Problem("cannot read %s: %s" % (name, exc))
    changes = differences(top, sha)
    if any(c["status"] in NOTED for c in changes):
        annotate(changes, history(top, sha))
    rows = rows_of(changes, collapse=not (show_all or tsv))
    if tsv:
        for c in changes:
            note = c["note"]
            if c["status"] == "renamed":
                note = "from %s; %s" % (shown(c["old"]), note)
            print("%s\t%s\t%s" % (c["status"], shown(c["path"]), note))
    else:
        print("Differences between %s and %s (%s: %s):" % (shown(top), rev, short, shown(subject[:60])))
        for r in rows:
            print(line(r["status"], r["text"], r["note"]))
        print(summary(changes, rev))
        print("Ignored files (build output, caches) are not listed.")
    if not files:
        return 0
    dest = sys.stderr if tsv else sys.stdout
    missing = not_named(changes, rows, "\n".join(texts), top)
    if not missing:
        print("All %d changed path(s) are named in %s." % (len(changes), ", ".join(files)), file=dest)
        return 0
    print("NOT NAMED in %s:" % ", ".join(files), file=dest)
    for c in missing:
        print(line(c["status"], spelled(c)), file=dest)
    print("%d of %d changed path(s) are not named: a report names every path it changed, each as asked for "
          "or as beyond the order." % (len(missing), len(changes)), file=dest)
    return 1


def selftest():
    if shutil.which("git") is None:
        print("self-test not run: git not found")
        return 2
    bad = []
    count = [0]

    def check(name, cond, detail=""):
        count[0] += 1
        if not cond:
            bad.append(name + (": " + str(detail) if detail != "" else ""))

    def tool(*argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = main(list(argv))
        return rc, out.getvalue(), err.getvalue()

    def g(where, *args):
        rc, out, err = git(where, *args)
        check("setup: git %s" % " ".join(args), rc == 0, err)
        return text_of(out).strip()

    def put(root, rel, content):
        full = os.path.join(root, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as fh:
            fh.write(content)

    def commit(repo, subject):
        g(repo, "add", "-A")
        g(repo, "-c", "commit.gpgsign=false", "commit", "-q", "-m", subject)

    def new_repo(root, name):
        g(root, "init", "-q", name)
        repo = os.path.join(root, name)
        g(repo, "config", "user.name", "t")
        g(repo, "config", "user.email", "t@example.invalid")
        g(repo, "config", "commit.gpgsign", "false")
        return repo

    # The user's own git settings (hooks, a global ignore file) and a repository around the temporary
    # folder stay out of the test.
    hermetic = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
    old_env = {k: os.environ.get(k) for k in list(hermetic) + ["GIT_CEILING_DIRECTORIES"]}
    try:
        with tempfile.TemporaryDirectory() as tmp:
            tmp = os.path.realpath(tmp)
            os.environ.update(hermetic, GIT_CEILING_DIRECTORIES=tmp)
            repo = new_repo(tmp, "repo")
            gone_text = "gone: the first content\nof a file that a later commit deletes\n"
            put(repo, "a.txt", "alpha one\nalpha two\nalpha three\n")
            put(repo, "b.txt", "bravo: this file is deleted later\nand never comes back\n")
            put(repo, "c.txt", "charlie: this file is renamed later\nto d.txt, byte for byte\n")
            put(repo, "old/gone.txt", gone_text)
            put(repo, "dup/x/README.md", "# x\n\nThe first of two files with one name.\n")
            put(repo, ".gitignore", "build/\n")
            commit(repo, "one")
            long_subject = "two: delete old/gone.txt, with a subject that is much longer than sixty characters"
            g(repo, "rm", "-q", "old/gone.txt")
            commit(repo, long_subject)
            short = g(repo, "rev-parse", "--short", "HEAD")
            short1 = g(repo, "rev-parse", "--short", "HEAD~1")
            top = toplevel(repo)

            put(repo, "a.txt", "alpha one\nalpha two, changed\nalpha three\n")
            os.remove(os.path.join(repo, "b.txt"))
            g(repo, "mv", "c.txt", "d.txt")
            put(repo, "new_staged.txt", "november: a new file, staged\nand not committed\n")
            g(repo, "add", "new_staged.txt")
            put(repo, "fresh.txt", "foxtrot: a new file nobody staged\n")
            put(repo, "old/gone.txt", gone_text)
            put(repo, "build/out.bin", "ignored build output\n")
            for i in range(13):
                put(repo, "many/f%02d.txt" % i, "many %d\n" % i)
            put(repo, "dup/y/README.md", "# y\n\nThe second file with that name.\n")
            put(repo, "dup/x/README.md", "# x\n\nThe first of two files with one name, edited.\n")

            # the list against HEAD
            rc, out, err = tool(repo)
            got = out.split("\n")
            want = [
                "  modified    a.txt",
                "  deleted     b.txt",
                "  renamed     c.txt -> d.txt  never in this repository's history",
                "  modified    dup/x/README.md",
                "  untracked   dup/y/README.md  never in this repository's history",
                "  untracked   fresh.txt  never in this repository's history",
                "  untracked   many/  (13 paths)  13 never in this repository's history",
                "  added       new_staged.txt  never in this repository's history",
                "  untracked   old/gone.txt  was in this repository's history before",
                "21 path(s): 2 modified, 1 deleted, 1 renamed, 1 added, 16 untracked.",
                "Ignored files (build output, caches) are not listed.",
            ]
            check("list: exit 0, nothing on stderr", rc == 0 and err == "", (rc, err))
            check("list: heading, with the subject cut to 60 characters",
                  got[0] == "Differences between %s and HEAD (%s: %s):" % (top, short, long_subject[:60]), got[0])
            check("list: the toplevel is the temporary repository", top == repo, (top, repo))
            for w in want:
                check("list: line %r" % w.strip(), w in got, out)
            check("list: these lines, in this order, and no other", got[1:] == want + [""], out)
            check("list: an ignored file is not listed", "build/" not in out and "out.bin" not in out, out)
            check("list: a path's own folder is found from a sub-folder", tool(os.path.join(repo, "dup", "x"))[1] == out)

            # --all and --tsv
            rc, out_all, err = tool(repo, "--all")
            singly = ["  untracked   many/f%02d.txt  never in this repository's history" % i for i in range(13)]
            check("--all: the 13 are listed singly", rc == 0 and all(s in out_all.split("\n") for s in singly)
                  and "(13 paths)" not in out_all, out_all)
            check("--all: the same summary", want[-2] in out_all.split("\n"), out_all)
            rc, out_tsv, err = tool(repo, "--tsv")
            rows = out_tsv.split("\n")
            check("--tsv: 21 lines of three fields, no heading, no summary",
                  rc == 0 and rows[-1] == "" and len(rows) == 22 and all(r.count("\t") == 2 for r in rows[:-1])
                  and all(r.split("\t")[0] in ORDER for r in rows[:-1]), out_tsv)
            check("--tsv: a rename", "renamed\td.txt\tfrom c.txt; never in this repository's history" in rows, out_tsv)
            check("--tsv: no note on a modified path, a note on an untracked one",
                  "modified\ta.txt\t" in rows and "deleted\tb.txt\t" in rows
                  and "untracked\told/gone.txt\twas in this repository's history before" in rows
                  and "untracked\tmany/f12.txt\tnever in this repository's history" in rows, out_tsv)

            # --base HEAD~1: old/gone.txt is in that commit
            rc, out, err = tool(repo, "--base", "HEAD~1")
            got = out.split("\n")
            check("--base HEAD~1: heading", rc == 0 and got[0] == "Differences between %s and HEAD~1 (%s: one):"
                  % (top, short1), got[0])
            check("--base HEAD~1: a re-created file with the same bytes is not listed", "old/gone.txt" not in out, out)
            check("--base HEAD~1: summary",
                  "20 path(s): 2 modified, 1 deleted, 1 renamed, 1 added, 15 untracked." in got, out)
            put(repo, "old/gone.txt", "gone: other words now\nthan the commit had\n")
            rc, out, err = tool(repo, "--base", "HEAD~1")
            got = out.split("\n")
            check("--base HEAD~1: a re-created file with other bytes is modified",
                  "  modified    old/gone.txt" in got and "  deleted     old/gone.txt" not in got
                  and not any(x.startswith("  untracked   old/gone.txt") for x in got), out)
            check("--base HEAD~1: summary with it",
                  "21 path(s): 3 modified, 1 deleted, 1 renamed, 1 added, 15 untracked." in got, out)
            rc, out, err = tool(repo)
            check("against HEAD it is untracked whatever its bytes",
                  "  untracked   old/gone.txt  was in this repository's history before" in out.split("\n"), out)

            # --in
            report = ("# Report\n\n- a.txt changed, b.txt removed.\n- c.txt is now d.txt\n"
                      "- new: new_staged.txt, fresh.txt and old/gone.txt.\n"
                      "- dup/x/README.md and dup/y/README.md\n- many/ (13 paths)\n")
            full = os.path.join(tmp, "report.md")
            put(tmp, "report.md", report)
            rc, out, err = tool(repo, "--in", full)
            check("--in: everything named: exit 0", rc == 0 and out.endswith(
                "Ignored files (build output, caches) are not listed.\nAll 21 changed path(s) are named in %s.\n" % full),
                (rc, out))
            put(tmp, "nofresh.md", report.replace("fresh.txt and ", ""))
            nofresh = os.path.join(tmp, "nofresh.md")
            rc, out, err = tool(repo, "--in", nofresh)
            check("--in: fresh.txt left out: exit 1 and NOT NAMED", rc == 1 and out.endswith(
                "NOT NAMED in %s:\n  untracked   fresh.txt\n1 of 21 changed path(s) are not named: a report names "
                "every path it changed, each as asked for or as beyond the order.\n" % nofresh), (rc, out))
            put(tmp, "part1.md", report.split("- new:")[0])
            put(tmp, "part2.md", "- new:" + report.split("- new:")[1])
            p1, p2 = os.path.join(tmp, "part1.md"), os.path.join(tmp, "part2.md")
            rc, out, err = tool(repo, "--in", p1, "--in", p2)
            check("--in twice: the files are read together",
                  rc == 0 and out.endswith("All 21 changed path(s) are named in %s, %s.\n" % (p1, p2)), (rc, out))
            rc, out, err = tool(repo, "--in", p1, p2)
            check("--in FILE FILE", rc == 0 and out.endswith("named in %s, %s.\n" % (p1, p2)), (rc, out))
            rc, out, err = tool(repo, "--in", p1)
            check("--in: half a report: the rest is NOT NAMED, the collapsed paths one by one",
                  rc == 1 and "18 of 21 changed path(s) are not named" in out
                  and "\n  added       new_staged.txt\n" in out.split("NOT NAMED")[1]
                  and "\n  untracked   many/f00.txt\n" in out.split("NOT NAMED")[1]
                  and "  modified    a.txt\n" not in out.split("NOT NAMED")[1]
                  and "c.txt -> d.txt" not in out.split("NOT NAMED")[1], (rc, out))
            put(tmp, "basename.md", report.replace("dup/x/README.md and dup/y/README.md", "README.md, both of them"))
            rc, out, err = tool(repo, "--in", os.path.join(tmp, "basename.md"))
            tail = out.split("NOT NAMED")[-1]
            check("--in: a file name that two changed paths share names neither",
                  rc == 1 and "  modified    dup/x/README.md\n" in tail and "  untracked   dup/y/README.md\n" in tail
                  and "2 of 21 changed path(s) are not named" in tail, (rc, out))
            for worse in ("xfresh.txt", "fresh.txt.bak", "fresh.txt_old", "sub/fresh.txt", "fresh.txt-1", "my.fresh.txt"):
                put(tmp, "word.md", report.replace("fresh.txt and", worse + " and"))
                rc, out, err = tool(repo, "--in", os.path.join(tmp, "word.md"))
                check("--in: %s does not name fresh.txt" % worse,
                      rc == 1 and "NOT NAMED" in out and "  untracked   fresh.txt\n1 of 21" in out, (rc, out))
            for fine in ("fresh.txt.", "`fresh.txt`", "(fresh.txt)", "./fresh.txt", top + "/fresh.txt", "\"fresh.txt\","):
                put(tmp, "word.md", report.replace("fresh.txt and", fine + " and"))
                rc, out, err = tool(repo, "--in", os.path.join(tmp, "word.md"))
                check("--in: %s names fresh.txt" % fine, rc == 0 and "All 21 changed" in out, (rc, out))
            put(tmp, "renamed.md", report.replace("- c.txt is now d.txt\n", "- c.txt was renamed\n"))
            rc, out, err = tool(repo, "--in", os.path.join(tmp, "renamed.md"))
            check("--in: a rename is named by its new path",
                  rc == 1 and "  renamed     c.txt -> d.txt\n1 of 21" in out, (rc, out))
            put(tmp, "count.md", report.replace("(13 paths)", "(12 paths)"))
            rc, out, err = tool(repo, "--in", os.path.join(tmp, "count.md"))
            check("--in: a collapsed line with another count names none of the 13",
                  rc == 1 and "13 of 21 changed path(s) are not named" in out
                  and "  untracked   many/f12.txt\n" in out.split("NOT NAMED")[-1], (rc, out))
            put(tmp, "apart.md", report.replace("- many/ (13 paths)\n", "- many/\n- (13 paths)\n"))
            rc, out, err = tool(repo, "--in", os.path.join(tmp, "apart.md"))
            check("--in: folder and count on two lines do not count", rc == 1 and "13 of 21" in out, (rc, out))
            rc, out, err = tool(repo, "--all", "--in", full)
            check("--in with --all: nothing was collapsed, so the 13 need their names",
                  rc == 1 and "13 of 21" in out, (rc, out))
            rc, out, err = tool(repo, "--tsv", "--in", nofresh)
            check("--in with --tsv: stdout holds the lines only, the result is on stderr",
                  rc == 1 and out == out_tsv and err.startswith("NOT NAMED in %s:\n  untracked   fresh.txt\n" % nofresh)
                  and "14 of 21 changed path(s) are not named" in err, (rc, out, err))

            # errors
            rc, out, err = tool(repo, "--in", os.path.join(tmp, "no-such-report.md"))
            check("a FILE that cannot be read: exit 2, nothing listed", rc == 2 and out == "" and "cannot read" in err, (rc, out, err))
            os.mkdir(os.path.join(tmp, "plain"))
            rc, out, err = tool(os.path.join(tmp, "plain"))
            check("a folder that is not a git tree: exit 2", rc == 2 and out == "" and "not a git working tree" in err, (rc, out, err))
            rc, out, err = tool(os.path.join(tmp, "no-such-folder"))
            check("a folder that does not exist: exit 2", rc == 2 and out == "" and err != "", (rc, out, err))
            rc, out, err = tool(repo, "--base", "no-such-rev")
            check("a bad --base: exit 2", rc == 2 and out == "" and "no such commit" in err, (rc, out, err))
            rc, out, err = tool(repo, "--base", "--output=x")
            check("a --base that is an option: exit 2", rc == 2 and out == "" and not os.path.exists(os.path.join(repo, "x")), (rc, err))
            for argv in ((), (repo, "--nonsense"), (repo, "--base"), (repo, "--in"), (repo, repo)):
                rc, out, err = tool(*argv)
                check("usage error %r: exit 2" % (argv[1:],), rc == 2 and out == "" and err != "", (rc, out, err))
            check("nothing was changed by the tool: the index still holds the staged file and the rename",
                  g(repo, "ls-files", "--", "new_staged.txt", "d.txt", "c.txt") == "d.txt\nnew_staged.txt")

            # a clean repository, and the edge of collapsing
            clean = new_repo(tmp, "clean")
            put(clean, "keep.txt", "kept\n")
            put(clean, "few/g00.txt", "few 0\n")
            commit(clean, "first")
            g(clean, "rm", "-q", "few/g00.txt")
            commit(clean, "second")
            rc, out, err = tool(clean)
            check("clean: the 0 path(s) line", rc == 0 and out.split("\n")[1:] == [
                "0 path(s): the working tree is the same as HEAD.",
                "Ignored files (build output, caches) are not listed.", ""], out)
            check("clean: --tsv prints nothing", tool(clean, "--tsv") == (0, "", ""))
            rc, out, err = tool(clean, "--in", full)
            check("clean: --in exits 0", rc == 0 and out.endswith("All 0 changed path(s) are named in %s.\n" % full), (rc, out))
            rc, out, err = tool(clean, "--base", "HEAD~1")
            check("clean: a committed deletion shows against the commit before it",
                  rc == 0 and "  deleted     few/g00.txt" in out.split("\n") and "1 path(s): 1 deleted." in out, out)
            # Committed additions on top of --base (with an annotated tag on HEAD): new files stay 'never in history',
            # while a re-added path from an earlier ancestor stays 'was in history before'.
            committed = new_repo(tmp, "committed")
            put(committed, "ancient.txt", "existed in c1\n")
            put(committed, "keep.txt", "kept\n")
            commit(committed, "c1")
            g(committed, "rm", "-q", "ancient.txt")
            commit(committed, "c2-accepted-base")
            put(committed, "ancient.txt", "brought back in c3\n")
            put(committed, "brand_new.txt", "never existed at or before c2\n")
            commit(committed, "c3-work")
            g(committed, "tag", "-a", "-m", "work tag", "v-work")
            rc, out, err = tool(committed, "--base", "HEAD~1")
            check("committed additions since --base: brand_new is never in history, ancient was in history before",
                  rc == 0 and "  added       brand_new.txt  never in this repository's history" in out.split("\n")
                  and "  added       ancient.txt  was in this repository's history before" in out.split("\n"), out)
            for i in range(11):
                put(clean, "few/g%02d.txt" % i, "few %d, again\n" % i)
            rc, out, err = tool(clean)
            check("11 paths in one folder are listed singly",
                  "paths)" not in out and "  untracked   few/g00.txt  was in this repository's history before" in out
                  and "  untracked   few/g10.txt  never in this repository's history" in out
                  and "11 path(s): 11 untracked." in out, out)
            put(clean, "few/g11.txt", "few 11\n")
            put(clean, "few/deeper/h.txt", "a sub-folder does not count\n")
            rc, out, err = tool(clean)
            check("12 paths in one folder are one line, with how many were never in the history",
                  "  untracked   few/  (12 paths)  11 never in this repository's history" in out.split("\n")
                  and "  untracked   few/deeper/h.txt  never in this repository's history" in out.split("\n")
                  and "13 path(s): 13 untracked." in out and "few/g0" not in out, out)
            for i in range(12):
                put(clean, "top%02d.txt" % i, "top %d\n" % i)
            rc, out, err = tool(clean)
            check("12 paths in the top folder are one line, written ./",
                  "  untracked   ./  (12 paths)  12 never in this repository's history" in out.split("\n"), out)
            put(tmp, "top.md", "few/ (12 paths), few/deeper/h.txt and ./ (12 paths)\n")
            rc, out, err = tool(clean, "--in", os.path.join(tmp, "top.md"))
            check("--in: two collapsed lines named on one line", rc == 0 and "All 25 changed" in out, (rc, out))

        # the parts, without a repository
        rows = parse_name_status(b"M\0m.txt\0T\0t.txt\0D\0d.txt\0A\0a.txt\0R087\0o ld.txt\0n\xc3\xa9w.txt\0C075\0src.txt\0cp.txt\0"
                                 b"U\0u.txt\0M\0m.txt\0")
        check("parse_name_status", [(r["status"], r["path"], r["old"]) for r in rows] == [
            ("modified", "m.txt", ""), ("modified", "t.txt", ""), ("deleted", "d.txt", ""), ("added", "a.txt", ""),
            ("renamed", "n\u00e9w.txt", "o ld.txt"), ("copied", "cp.txt", "src.txt"), ("modified", "u.txt", "")], rows)
        check("parse_name_status: nothing", parse_name_status(b"") == [])
        try:
            parse_name_status(b"R100\0only-one\0")
            check("parse_name_status refuses a rename without its second path", False)
        except Problem:
            check("parse_name_status refuses a rename without its second path", True)
        annotate(rows, None)
        check("history not checked: said on every path that would carry a note",
              [r["note"] for r in rows] == ["", "", "", NOT_CHECKED, NOT_CHECKED, NOT_CHECKED, ""], rows)
        annotate(rows, {"a.txt", "sub/in.txt"})
        check("history notes", [r["note"] for r in rows] == ["", "", "", BEFORE, NEVER, NEVER, ""], rows)
        nested = [{"status": "untracked", "path": "sub/", "old": "", "note": ""},
                  {"status": "untracked", "path": "other/", "old": "", "note": ""}]
        annotate(nested, {"sub/in.txt"})
        check("history note of an untracked folder", [r["note"] for r in nested] == [BEFORE, NEVER], nested)
        many = [{"status": "added", "path": "d/%02d" % i, "old": "", "note": ""} for i in range(12)]
        annotate(many, None)
        check("history not checked on a collapsed line",
              [line(r["status"], r["text"], r["note"]) for r in rows_of(many, True)]
              == ["  added       d/  (12 paths)  history not checked"], rows_of(many, True))
        check("summary: zero counts are left out", summary(rows, "v1") == "7 path(s): 3 modified, 1 deleted, 1 renamed, "
              "1 copied, 1 added." and summary([], "v1") == "0 path(s): the working tree is the same as v1.", summary(rows, "v1"))
        for text, want in (("see notes.txt", True), ("notes.txt", True), ("notes.txt.", True), ("notes.txt...", True),
                           ("notes.txt: done", True), ("**notes.txt**", True), ("xnotes.txt", False),
                           ("notes.txt.bak", False), ("notes.txtx", False), ("notes.txt_1", False), ("a/notes.txt", False),
                           ("my-notes.txt", False), (".notes.txt", False), ("9notes.txt", False), ("notes.txt9", False),
                           ("\u00e9notes.txt", False), ("xnotes.txt and notes.txt", True), ("", False)):
            check("stands_alone(%r)" % text, stands_alone(text, "notes.txt") is want)
        check("stands_alone: ./ may stand before a top-level name, ../ may not",
              stands_alone("./notes.txt", "notes.txt", ("./",)) and not stands_alone("../notes.txt", "notes.txt", ("./",))
              and not stands_alone("sub./notes.txt", "notes.txt", ("./",)))
        one = {"status": "modified", "path": "lib/core.py", "old": "", "note": ""}
        check("named: a full path anywhere, a file name only when it is the only one",
              named(one, "/abs/repo/lib/core.py", {"core.py": 2}, "/abs/repo") and named(one, "core.py", {"core.py": 1}, "/r")
              and not named(one, "core.py", {"core.py": 2}, "/r") and not named(one, "score.py", {"core.py": 1}, "/r"))
        root = {"status": "modified", "path": "core.py", "old": "", "note": ""}
        check("named: a top-level path is its own full path, and lib/core.py is another file",
              named(root, "core.py", {"core.py": 2}, "/r") and not named(root, "lib/core.py", {"core.py": 2}, "/r")
              and named(root, "/r/core.py", {"core.py": 2}, "/r"))
    except Problem as exc:
        check("the self-test ran to its end", False, exc)
    finally:
        for k, v in old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    for item in bad:
        print("SELFTEST FAIL: " + item)
    print("selftest: %s" % ("FAILED" if bad else "ok (%d checks)" % count[0]))
    return 1 if bad else 0


def main(argv):
    if "--selftest" in argv:
        return selftest()
    repo, rev, files = None, "HEAD", []
    show_all = tsv = after_in = False
    it = iter(argv)
    try:
        for arg in it:
            if arg in ("-h", "--help"):
                print(__doc__)
                return 0
            if arg == "--base":
                rev = next(it)
                after_in = False
            elif arg == "--in":
                files.append(next(it))
                after_in = True
            elif arg == "--all":
                show_all, after_in = True, False
            elif arg == "--tsv":
                tsv, after_in = True, False
            elif arg.startswith("-"):
                raise ValueError("unknown option: %s" % arg)
            elif repo is None:
                repo = arg
            elif after_in:
                files.append(arg)
            else:
                raise ValueError("more than one REPO: %s and %s" % (repo, arg))
    except StopIteration:
        print("an option is missing its value", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    if repo is None:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        return run(repo, rev, files, show_all, tsv)
    except Problem as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="backslashreplace")
        except (AttributeError, ValueError):
            pass
    sys.exit(main(sys.argv[1:]))
