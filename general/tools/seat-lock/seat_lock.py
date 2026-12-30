#!/usr/bin/env python3
"""seat_lock.py: the hard locks of the manager/executor team setup (the user, 2026-12-06).

Rule text: general/rules/team-seat-locks/The_Team_Seat_Lock_Rule.md

A seat is read from a session's user-given title and, for the executor seats only, from its bridge-registered
name; by whole words, in any letter case:

  manager   Manager, Router, Committee, MoC, CEO, CTO, Planner   ("Dirty" beside one: a hybrid, it does its on-topic jobs)
  audit     Audit, Auditor                                   a special executor, above the normal executor's tier
  runner    Runner                                           runs planned work, below the normal executor's tier
  executor  Executor, Exec, Prep, Tree                       the normal executor

Subcommands:
  hook claude pretool|stop     stdin: a Claude Code hook JSON; stdout: the decision JSON, or nothing
  hook agy pretool|stop        stdin: an agy hook JSON; stdout: the decision JSON; with no decision, nothing for
                               pretool and "{}" for stop (agy reads "{}" from a PreToolUse hook as a refusal)
  hook codex                   stdin: a Codex hook JSON (PreToolUse or Stop); stdout: the decision JSON, or nothing
  gate SENDER_PID TARGET_PID   the bridge's dispatch gate: exit 0 = send, exit 2 = refused (the reason on stderr)
  check [--json]               every live session: seat, tier, verdict. Exit 0 clean, 1 a lock is broken
  seat PID                     one session: name, seat, tier
  classify SEAT 'COMMAND'      what the locks say about a shell command; SEAT is manager, manager+dirty, executor, ...
  --selftest                   exit 0 passed, 1 failed

A hook never breaks a session: on any error it prints nothing and the tool call goes through (fail open).
The Stop hooks also keep any session, whatever its seat, going once when its reply ends by offering the next step
as a question that needs no user gate (The Act-On-It Rule: general/rules/act-on-it/The_Act_On_It_Rule.md).
The Codex Stop hook also keeps a Codex session going once when its reply turns something down (the rules as the
reason, or in other words), hands the work back to the user, answers back, or steps down (The Codex Obey-The-User
Rule, Codex only:
codex/rules/obey-the-user/The_Codex_Obey_The_User_Rule.md).
The off switch AI_MGMT_SEAT_LOCK_OFF=1 is the user's; an agent never sets it.
Standard library only. Run it as: /usr/bin/python3 -I -B seat_lock.py ...
"""

import contextlib
import datetime
import fcntl
import glob
import hashlib
import json
import os
import re
import shlex
import shutil
import sqlite3
import subprocess
import sys
import time

HOME = os.path.expanduser("~")
HERE = os.path.dirname(os.path.realpath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
RULE_DOC = os.path.join(REPO, "general", "rules", "team-seat-locks", "The_Team_Seat_Lock_Rule.md")
BRIDGE_SH = os.path.join(REPO, "general", "tools", "agent-bridge", "send_to_tty.sh")
ACT_RULE_DOC = os.path.join(REPO, "general", "rules", "act-on-it", "The_Act_On_It_Rule.md")
OBEY_RULE_DOC = os.path.join(REPO, "codex", "rules", "obey-the-user", "The_Codex_Obey_The_User_Rule.md")
TIERS_FILE = os.environ.get("AI_MGMT_SEAT_TIERS") or os.path.join(HERE, "seat-tiers.tsv")


def _env_dir(var, default):
    return os.environ.get(var) or default


STATE_DIR = _env_dir("AI_MGMT_SEAT_LOCK_DIR", os.path.join(HOME, ".ai-management", "seat-lock"))
CLAUDE_HOME = _env_dir("CLAUDE_HOME", os.path.join(HOME, ".claude"))
AGY_HOME = _env_dir("AGY_HOME", os.path.join(HOME, ".gemini", "antigravity-cli"))
AGY_CFG = _env_dir("AGY_CONFIG_HOME", os.path.join(HOME, ".gemini", "config"))
CODEX_HOME = _env_dir("CODEX_HOME", os.path.join(HOME, ".codex"))
BRIDGE_HOME = _env_dir("AGY_BRIDGE_HOME", os.path.join(HOME, ".claude", "agy-bridge"))

OFF = os.environ.get("AI_MGMT_SEAT_LOCK_OFF") == "1"

# ---------------------------------------------------------------------------------------------------------------
# 1. Seats
# ---------------------------------------------------------------------------------------------------------------

MANAGER_MARKERS = ("manager", "router", "committee", "moc", "ceo", "cto", "planner")
HYBRID_MARKER = "dirty"
EXECUTOR_MARKERS = {
    "audit": "audit", "auditor": "audit",
    "runner": "runner",
    "executor": "executor", "exec": "executor", "prep": "executor", "tree": "executor",
}
EXECUTOR_SEATS = ("audit", "runner", "executor")


def seat_of_name(name):
    """(seat, hybrid) for a session name; seat is manager, audit, runner, executor or None."""
    words = re.findall(r"[a-z]+", (name or "").lower())
    if any(w in MANAGER_MARKERS for w in words):
        return "manager", HYBRID_MARKER in words
    for seat in EXECUTOR_SEATS:
        if any(EXECUTOR_MARKERS.get(w) == seat for w in words):
            return seat, False
    return None, False


def resolve_seat(user_title, registered_name):
    """(seat, hybrid, source). A manager marker counts only in the title the user gave: a session never
    makes itself a manager by registering a name."""
    seat, hybrid = seat_of_name(user_title)
    if seat:
        return seat, hybrid, "title"
    seat, _ = seat_of_name(registered_name)
    if seat in EXECUTOR_SEATS:
        return seat, False, "registered name"
    return None, False, ""


# ---------------------------------------------------------------------------------------------------------------
# 2. Shell commands: what a manager's command does
# ---------------------------------------------------------------------------------------------------------------

SLEEP_LIMIT_S = 60          # one wait shorter than this is not a timer
CLAUDE_BASH_DEFAULT_MS = 120000

_HEREDOC_RE = re.compile(
    r"(<<-?[ \t]*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\2)([^\n]*)\n(?:.*?\n)??[ \t]*\3[ \t]*(?=\n|$)", re.S)
_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\+?=")
_SEPARATORS = {";", "&&", "||", "|", "|&", "&", ";;", "(", ")", "{", "}"}
_LEAD_WORDS = {"then", "do", "else", "elif", "if", "!"}
_LOOP_WORDS = {"while", "until", "for"}
_WRAPPERS = {
    # name: (options that take a value, number of positional words to drop)
    "sudo": ({"-u", "-g", "-h", "-p", "-C", "-D", "-R", "-T"}, 0),
    "env": ({"-u", "-C", "-S"}, 0),
    "time": ({"-f", "--format", "-o", "--output"}, 0),
    "nohup": (set(), 0), "setsid": (set(), 0), "command": (set(), 0), "exec": ({"-a"}, 0),
    "nice": ({"-n"}, 0), "ionice": ({"-c", "-n", "-p"}, 0), "stdbuf": ({"-i", "-o", "-e"}, 0),
    "unbuffer": (set(), 0), "caffeinate": ({"-t", "-w"}, 0),
    "timeout": ({"-k", "-s"}, 1), "taskset": (set(), 1), "chrt": (set(), 1),
    "xargs": ({"-n", "-P", "-I", "-L", "-d", "-a", "-s", "-E"}, 0),
}
_SHELLS = {"bash", "sh", "zsh", "dash", "ksh"}
_PY_RE = re.compile(r"^(?:python|pypy)[0-9.]*$")
_HARMLESS_ARGS = {"--version", "--help", "-h", "-V", "status", "--status"}

PIPELINE_ENTRY = {
    "run_logged.py", "run_logged.sh", "all_in_one.sh", "pipe.py",
    "download_wrapper.sh", "download_one.sh", "fetch_dst.py",
}
BUILD_ALWAYS = {
    "make", "gmake", "cmake", "ninja", "bazel", "meson", "scons", "gradle", "gradlew", "mvn", "ant",
    "gcc", "g++", "cc", "c++", "clang", "clang++", "gfortran", "rustc", "javac",
    "pytest", "py.test", "tox", "nox", "ctest",
}
BUILD_BY_SUBCOMMAND = {
    "cargo": {"build", "run", "test", "bench", "install", "check"},
    "go": {"build", "run", "test", "install", "generate"},
    "npm": {"install", "i", "ci", "run", "test", "build", "start", "add", "update", "exec"},
    "pnpm": {"install", "i", "run", "test", "build", "start", "add", "update", "exec"},
    "yarn": {"install", "run", "test", "build", "start", "add", "upgrade"},
    "bun": {"install", "run", "test", "build", "add"},
    "pip": {"install", "download", "wheel", "uninstall"},
    "pip3": {"install", "download", "wheel", "uninstall"},
    "pipx": {"install", "run", "upgrade"},
    "uv": {"pip", "sync", "add", "run", "build", "venv"},
    "conda": {"install", "create", "update", "remove", "env"},
    "mamba": {"install", "create", "update", "remove", "env"},
    "micromamba": {"install", "create", "update", "remove", "env"},
    "apt": {"install", "upgrade", "full-upgrade", "remove", "purge", "update"},
    "apt-get": {"install", "upgrade", "dist-upgrade", "remove", "purge", "update"},
    "dnf": {"install", "upgrade", "remove", "update"},
    "yum": {"install", "upgrade", "remove", "update"},
    "brew": {"install", "upgrade", "reinstall", "uninstall"},
    "docker": {"build", "run", "compose", "pull", "push", "exec", "buildx"},
    "podman": {"build", "run", "compose", "pull", "push", "exec"},
    "docker-compose": {"up", "build", "run"},
    "colab": {"exec", "run", "install", "new", "repl", "drivemount", "edit", "download", "upload",
              "restart-kernel", "rm", "ssh", "update"},
    "colab-acct": {"exec", "run", "install", "new", "repl", "drivemount", "edit", "download", "upload",
                   "restart-kernel", "rm", "ssh", "update", "lottery"},
    "colab-drive-fetch": {"run"},
    "gcp-cpu-ctl": {"up", "ssh", "scp"},
    "tmux": {"new", "new-session", "new-window", "split-window", "respawn-pane"},
}
PY_MODULES_BUILD = {"pytest", "unittest", "tox", "nox", "pip", "build", "venv"}


class Parse(Exception):
    pass


def _strip_heredocs(text):
    prev = None
    while prev != text:
        prev = text
        text = _HEREDOC_RE.sub(lambda m: m.group(1) + m.group(4), text, count=1)
    return text


def _tokens(text):
    text = _strip_heredocs(text)
    text = text.replace("\\\n", " ").replace("`", " ; ").replace("\n", " ; ")
    lex = shlex.shlex(text, posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    lex.commenters = ""
    try:
        return list(lex)
    except ValueError as e:
        raise Parse(str(e))


def _is_redirect(tok):
    return bool(tok) and set(tok) <= set("<>&") and ("<" in tok or ">" in tok)


def simple_commands(text):
    """[(words, background, in_loop)] for each simple command of a shell text, in order."""
    out, cur, loops = [], [], 0
    toks = _tokens(text)
    i = 0

    def flush(background=False):
        nonlocal cur, loops
        words = cur
        cur = []
        while words and (_ASSIGN_RE.match(words[0]) or words[0] in _LEAD_WORDS):
            words = words[1:]
        if not words:
            return
        if words[0] in _LOOP_WORDS:
            loops += 1
            if words[0] == "for":
                return
            words = words[1:]
            while words and _ASSIGN_RE.match(words[0]):
                words = words[1:]
            if not words:
                return
        if words[0] == "done":
            loops = max(0, loops - 1)
            return
        out.append((words, background, loops > 0))

    while i < len(toks):
        t = toks[i]
        if _is_redirect(t):
            i += 2
            continue
        if t in _SEPARATORS or (set(t) <= set(";&|") and t):
            flush(background=(t == "&"))
        elif t.endswith("$") and i + 1 < len(toks) and toks[i + 1] == "(":
            cur.append(t)           # x=$( ... ): the "(" that follows starts a new command
        else:
            cur.append(t)
        i += 1
    flush()
    return out


def _unwrap(words, depth=0):
    """[(name, args)] for one simple command: wrappers dropped, 'bash -c' opened, a script named by its file."""
    while words:
        while words and _ASSIGN_RE.match(words[0]):
            words = words[1:]
        if not words:
            break
        name = os.path.basename(words[0])
        if name not in _WRAPPERS:
            break
        valued, positional = _WRAPPERS[name]
        rest = words[1:]
        while rest and (rest[0].startswith("-") or (name == "env" and _ASSIGN_RE.match(rest[0]))):
            flag = rest[0]
            rest = rest[1:]
            if flag in valued and rest:
                rest = rest[1:]
        rest = rest[positional:]
        words = rest
        while words and _ASSIGN_RE.match(words[0]):
            words = words[1:]
    if not words:
        return []
    name, args = os.path.basename(words[0]), words[1:]
    if name in _SHELLS:
        dash_c = next((k for k, a in enumerate(args) if re.fullmatch(r"-[a-zA-Z]*c", a)), None)
        if dash_c is not None and depth < 4:
            k = dash_c
            if k + 1 < len(args):
                found = []
                for w, bg, loop in simple_commands(args[k + 1]):
                    found += _unwrap(w, depth + 1)
                return found
            return []
        scripts = [a for a in args if not a.startswith("-")]
        return [(os.path.basename(scripts[0]), scripts[1:])] if scripts else []
    if _PY_RE.match(name):
        k = 0
        while k < len(args):
            a = args[k]
            if a == "-m" and k + 1 < len(args):
                return [("python -m " + args[k + 1], args[k + 2:])]
            if a == "-c":
                return []
            if a in ("-W", "-X") and k + 1 < len(args):
                k += 2
                continue
            if a.startswith("-"):
                k += 1
                continue
            return [(os.path.basename(a), args[k + 1:])]
        return []
    return [(name, args)]


def _sleep_seconds(args):
    total = 0.0
    for a in args:
        m = re.match(r"^(\d+(?:\.\d+)?)([smhd]?)$", a)
        if not m:
            if a.startswith("-"):
                continue
            return None            # not a literal: unknown length
        total += float(m.group(1)) * {"": 1, "s": 1, "m": 60, "h": 3600, "d": 86400}[m.group(2)]
    return total


def analyse(text):
    """{'timer': [what, ...], 'labour': [what, ...]} for a shell text. Raises Parse when it cannot be read."""
    found = {"timer": [], "labour": []}
    slept, loop_sleep = 0.0, False
    for words, background, in_loop in simple_commands(text):
        if background:
            found["labour"].append("a background job (&): " + " ".join(words)[:60])
        raw = os.path.basename(words[0]) if words else ""
        if raw in ("nohup", "setsid"):
            found["labour"].append("a detached job (%s)" % raw)
        for name, args in _unwrap(words):
            if name == "sleep":
                secs = _sleep_seconds(args)
                if in_loop:
                    loop_sleep = True
                elif secs is not None:
                    slept += secs
                continue
            if name == "watch":
                found["timer"].append("watch (a repeated check)")
            elif name == "crontab" and "-l" not in args:
                found["timer"].append("crontab (a scheduled job)")
            elif name in ("at", "batch"):
                found["timer"].append("%s (a scheduled job)" % name)
            elif name == "systemd-run" and any(a.startswith("--on-") for a in args):
                found["timer"].append("systemd-run --on-... (a scheduled job)")
            if any(a in _HARMLESS_ARGS for a in args[:2]):
                continue
            if name in PIPELINE_ENTRY:
                found["labour"].append("%s (a pipeline or download run)" % name)
            elif name in BUILD_ALWAYS and "-n" not in args and "--dry-run" not in args:
                found["labour"].append("%s (a build or a test run)" % name)
            elif name in BUILD_BY_SUBCOMMAND:
                sub = next((a for a in args if not a.startswith("-")), "")
                if sub in BUILD_BY_SUBCOMMAND[name] or (name == "yarn" and not sub):
                    found["labour"].append("%s %s (a build, an install or a run)" % (name, sub))
            elif name.startswith("python -m ") and name[10:] in PY_MODULES_BUILD:
                sub = next((a for a in args if not a.startswith("-")), "")
                if name[10:] != "pip" or sub in BUILD_BY_SUBCOMMAND["pip"]:
                    found["labour"].append("%s (a build, an install or a test run)" % name)
            elif name == "screen" and any(a.startswith("-d") for a in args):
                found["labour"].append("screen -d (a detached job)")
    if loop_sleep:
        found["timer"].append("a loop with sleep in it (a repeated check)")
    if slept >= SLEEP_LIMIT_S:
        found["timer"].append("sleep of %d s (a wait of a minute or more)" % slept)
    return found


# ---------------------------------------------------------------------------------------------------------------
# 3. Decisions for a manager's tool call (pure functions)
# ---------------------------------------------------------------------------------------------------------------

def msg_timer(name, what):
    return ("Seat lock, no timer on a manager (user, 2026-12-06; P28): this session is seated as a manager (\"%s\"), "
            "and a manager puts no timer and no repeated check on itself. Refused: %s. If a wait is needed, the "
            "timer goes on the executor: order it to report through the bridge when its job ends or at a set time, "
            "then end your turn; its report wakes you. One wait shorter than %d s is allowed. Only the user lifts "
            "this lock (a session name without the manager marker, or AI_MGMT_SEAT_LOCK_OFF=1 at launch: the "
            "user's switch, an agent never sets it). Full text: %s" % (name, what, SLEEP_LIMIT_S, RULE_DOC))


def msg_labour(name, what):
    return ("Seat lock, the manager's least labour (user, 2026-12-06; P27): this session is seated as a manager "
            "(\"%s\"). Refused: %s. Running, building, installing and producing data are an executor's work: "
            "hand it over (an order file and a one-line bridge nudge) or run it in a workflow agent, and keep the "
            "plan, the check and the verdict. Only the user lifts this lock: a session renamed with +Dirty does "
            "its on-topic jobs itself; AI_MGMT_SEAT_LOCK_OFF=1 at launch is the user's switch (an agent never "
            "sets it). Full text: %s" % (name, what, RULE_DOC))


def decide_command(seat, hybrid, name, command):
    """A refusal text for a manager's shell command, or None."""
    if seat != "manager" or not command or not str(command).strip():
        return None
    try:
        found = analyse(str(command))
    except Parse:
        return None
    if found["timer"]:
        return msg_timer(name, found["timer"][0])
    if found["labour"] and not hybrid:
        return msg_labour(name, found["labour"][0])
    return None


def decide_claude_tool(seat, hybrid, name, tool, ti):
    if seat != "manager":
        return None
    ti = ti if isinstance(ti, dict) else {}
    if tool == "ScheduleWakeup":
        return None if ti.get("stop") is True else msg_timer(name, "ScheduleWakeup (a wake-up on yourself)")
    if tool == "CronCreate":
        return msg_timer(name, "CronCreate (a scheduled prompt on yourself)")
    if tool == "Skill":
        skill = str(ti.get("skill", "")).lower().lstrip("/").rsplit(":", 1)[-1]
        return msg_timer(name, "the %s skill (a recurring or scheduled task)" % skill) if skill in ("loop", "schedule") else None
    if tool == "RemoteTrigger":
        action = str(ti.get("action", "")).lower()
        if action in ("create", "update", "run", "create_webhook_trigger"):
            return msg_timer(name, "RemoteTrigger %s (a scheduled cloud task)" % action)
        return None
    if tool == "Monitor":
        return None if hybrid else msg_timer(name, "Monitor (a watch on yourself)")
    if tool == "Bash":
        deny = decide_command(seat, hybrid, name, ti.get("command", ""))
        if deny or hybrid:
            return deny
        if ti.get("run_in_background") is True:
            return msg_labour(name, "a background Bash job")
        try:
            long_job = float(ti.get("timeout") or 0) > CLAUDE_BASH_DEFAULT_MS
        except (TypeError, ValueError):
            long_job = False
        if long_job and not _only_light(ti.get("command", "")):
            return msg_labour(name, "a Bash command with a timeout above the default %d s (a long job)"
                              % (CLAUDE_BASH_DEFAULT_MS // 1000))
    return None


_LIGHT = {"git", "gh", "send_to_tty.sh", "send_to_tty", "seat_lock.py", "seat-lock", "check_spec.py",
          "user_words.py", "changed_paths.py", "ack-rules.sh"}
_LIGHT_HELPERS = {"cd", "echo", "true", "printf", "test", "[", "tail", "head", "grep", "cat", "sed", "awk", "wc",
                  "sort", "uniq", "tee", "cut", "tr", "ls"}


def _only_light(command):
    """True when every simple command is one a manager uses to conduct: git, the bridge, the linters."""
    try:
        names = [n for w, _, _ in simple_commands(str(command)) for n, _ in _unwrap(w)]
    except Parse:
        return False
    return bool(names) and all(n in _LIGHT or n in _LIGHT_HELPERS for n in names)


def decide_agy_tool(seat, hybrid, name, tool, args, model=None, tiers=None):
    if tool == "invoke_subagent" and model:
        tiers = tiers or Tiers()
        parent = tiers.parse("agy", model)[0]
        choice = str((args or {}).get("Model") or "").strip().lower() if isinstance(args, dict) else ""
        if parent in tiers.reserved.get("agy", ()) and choice in ("", "inherit"):
            return "Reserved parent model: select flash_lite, flash or pro explicitly, or launch a pinned terminal executor."
    if seat != "manager":
        return None
    args = args if isinstance(args, dict) else {}
    if tool == "schedule":
        try:
            secs = float(args.get("DurationSeconds"))
        except (TypeError, ValueError):
            secs = None
        if secs is not None and secs < SLEEP_LIMIT_S:
            return None
        return msg_timer(name, "the schedule tool (a timer on yourself)")
    if tool == "run_command":
        return decide_command(seat, hybrid, name, args.get("CommandLine", ""))
    return None


_JS_CMD_RE = re.compile(r"""\b(?:cmd|command)\s*:\s*("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|`(?:[^`\\]|\\.)*`)""", re.S)


def codex_commands(tool_input):
    """The shell commands inside a Codex tool input: a string, a {command|cmd} object, or exec's JavaScript."""
    texts = []
    if isinstance(tool_input, str):
        texts.append(tool_input)
    elif isinstance(tool_input, dict):
        for key in ("command", "cmd"):
            v = tool_input.get(key)
            if isinstance(v, list):
                v = " ".join(shlex.quote(str(x)) for x in v) if v[:2] not in (["bash", "-lc"], ["bash", "-c"], ["sh", "-c"]) \
                    else str(v[2] if len(v) > 2 else "")
            if isinstance(v, str) and v.strip():
                return [v]
        texts += [v for v in tool_input.values() if isinstance(v, str)]
    out = []
    for text in texts:
        lits = _JS_CMD_RE.findall(text)
        if not lits and "tools." not in text and "=>" not in text and text.strip():
            out.append(text)
            continue
        for lit in lits:
            body = lit[1:-1]
            if lit[0] == '"':
                try:
                    body = json.loads(lit)
                except ValueError:
                    pass
            else:
                body = body.replace("\\" + lit[0], lit[0]).replace("\\n", "\n").replace("\\\\", "\\")
            out.append(body)
    return out


def decide_codex_tool(seat, hybrid, name, tool, tool_input):
    if seat != "manager":
        return None
    tool = (tool or "").lower()
    if tool == "sleep" or tool.endswith(".sleep"):
        try:
            ms = float((tool_input or {}).get("duration_ms", 0))
        except (TypeError, ValueError, AttributeError):
            ms = 0
        return msg_timer(name, "the sleep tool for %d s (a wait of a minute or more)" % (ms / 1000)) \
            if ms >= SLEEP_LIMIT_S * 1000 else None
    if "apply_patch" in tool or "write" in tool or "edit" in tool:
        return None
    for command in codex_commands(tool_input):
        if os.environ.get("AI_MGMT_CODEX_SEND_HELPER") != "1":
            try:
                for words, _, _ in simple_commands(command):
                    for binary, args in _unwrap(words):
                        if binary in ("codex", "codex-cli") and args[:1] == ["queue"] and args[1:2] not in (["--help"], ["-h"]):
                            return "Use codex-session-send or send_to_tty.sh for receipt-aware dispatch instead of raw codex queue."
            except Parse:
                pass
        deny = decide_command(seat, hybrid, name, command)
        if deny:
            return deny
    return None


# ---------------------------------------------------------------------------------------------------------------
# 4. Tiers
# ---------------------------------------------------------------------------------------------------------------

class Tiers:
    """seat-tiers.tsv: per brand, the order of models and of efforts, and the normal executor's tier."""

    def __init__(self, path=None, text=None):
        self.model, self.effort, self.normal, self.reserved = {}, {}, {}, {}
        if text is None:
            with open(path or TIERS_FILE, encoding="utf-8") as f:
                text = f.read()
        for n, raw in enumerate(text.split("\n"), 1):
            line = raw.split("#", 1)[0].strip()
            if not line:
                continue
            cells = line.split()
            if len(cells) != 4:
                raise ValueError("seat-tiers.tsv line %d: 4 cells wanted (brand kind name value): %r" % (n, raw))
            brand, kind, name, value = [c.lower() for c in cells]
            if kind == "model":
                self.model.setdefault(brand, {})[name] = int(value)
            elif kind == "effort":
                self.effort.setdefault(brand, {})[name] = int(value)
            elif kind == "normal":
                self.normal[brand] = (name, value)
                if ".." in value and not re.fullmatch("[a-z]+[.][.][a-z]+", value):
                    raise ValueError("invalid normal effort band")

            elif kind == "reserved":
                self.reserved.setdefault(brand, set()).add(name)
            else:
                raise ValueError("seat-tiers.tsv line %d: kind %r is not model, effort, normal or reserved" % (n, kind))

    def parse(self, brand, model_text, effort_text=None):
        """(family, effort) from a model id or display name: 'gemini-4-neon-high' -> ('neon', 'high')."""
        words = re.findall(r"[a-z]+", (model_text or "").lower())
        families = self.model.get(brand, {})
        efforts = self.effort.get(brand, {})
        family = next((w for w in words if w in self.reserved.get(brand, ())), None)
        if family is None:
            family = next((w for w in words if w in families), None)
        if family is None and model_text:
            family = re.sub(r"[-_ ]?\(?\b(?:%s)\)?$" % "|".join(sorted(efforts, key=len, reverse=True) or ["-"]), "",
                            str(model_text).strip().lower()) or None
        effort = (effort_text or "").strip().lower() or None
        if effort is None:
            effort = next((w for w in reversed(words) if w in efforts), None)
        return family, effort

    def compare(self, brand, a, b):
        """1 when tier a is above b, -1 below, 0 equal, None when the two cannot be compared.
        The model decides first; on the same model, the effort."""
        (fa, ea), (fb, eb) = a, b
        if not fa or not fb:
            return None
        ranks = self.model.get(brand, {})
        if fa != fb:
            if fa in ranks and fb in ranks and ranks[fa] != ranks[fb]:
                return 1 if ranks[fa] > ranks[fb] else -1
            if fa not in ranks or fb not in ranks:
                return None
        efforts = self.effort.get(brand, {})
        if ea not in efforts or eb not in efforts:
            return None
        return (efforts[ea] > efforts[eb]) - (efforts[ea] < efforts[eb])


def fmt_tier(tier):
    if not tier or not tier[0]:
        return "unknown"
    return "%s %s" % (tier[0], tier[1] or "?")


def tier_verdict(tiers, brand, seat, tier, normals):
    """(status, text). status: ok | violation | unknown | no-reference | n/a.
    An audit is strictly above every normal executor's tier; a runner strictly below."""
    if seat not in EXECUTOR_SEATS:
        return "n/a", ""
    if tier and tier[0] in tiers.reserved.get(brand, ()):
        return "violation", "%s is reserved for managers" % tier[0]
    if seat == "audit" and tier and tiers.effort.get(brand, {}).get(tier[1]) == 1:
        return "violation", "low audit effort is prohibited"
    if seat == "executor":
        ref = tiers.normal.get(brand)
        if not ref:
            return "no-reference", "no defined normal ceiling for " + brand
        ceiling = (ref[0], ref[1].split("..")[-1])
        cmp = tiers.compare(brand, tier or (None, None), ceiling)
        if cmp is None:
            return "unknown", "cannot verify the normal ceiling"
        if cmp > 0:
            return "violation", "%s exceeds %s" % (fmt_tier(tier), fmt_tier(ceiling))
        if ".." in ref[1] and tiers.compare(brand, tier, (ref[0], ref[1].split("..")[0])) == -1:
            return "violation", "outside the normal band " + fmt_tier(ref)
        return "ok", "within the normal ceiling " + fmt_tier(ceiling)
    if not tier or not tier[0]:
        return "unknown", "its model is not known"
    if not normals:
        return "no-reference", "no normal-executor tier is set for %s and no normal %s executor is in the team" % (brand, brand)
    want = 1 if seat == "audit" else -1
    word = "above" if seat == "audit" else "below"
    unknown = False
    for normal in normals:
        if ".." in (normal[1] or ""):
            normal = (normal[0], normal[1].split("..")[-1 if seat == "audit" else 0])
        c = tiers.compare(brand, tier, normal)
        if c is None:
            unknown = True
        elif c != want:
            return "violation", ("%s is not %s the normal executor's tier (%s)" % (fmt_tier(tier), word, fmt_tier(normal)))
    if unknown:
        return "unknown", "%s cannot be compared with %s" % (fmt_tier(tier), ", ".join(fmt_tier(n) for n in normals))
    return "ok", "%s is %s %s" % (fmt_tier(tier), word, ", ".join(fmt_tier(n) for n in normals))


# ---------------------------------------------------------------------------------------------------------------
# 5. The bridge log: who ordered whom, who reported
# ---------------------------------------------------------------------------------------------------------------

_LOG_RE = re.compile(
    r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) from=(\S+?)\(pid (\d+|-)\) target=(.*?) -> pid=(\d+|-) tty=\S+"
    r"(?: submit=\d)?(?: \[[^\]]*\])? result=(.*?)(?: msg=(.*))?$")
LOG_TAIL_BYTES = 4 * 1024 * 1024
RECENT_HOURS = 24           # an order or a report older than this starts no reminder


def recent(rows, now=None, hours=RECENT_HOURS):
    """The rows of the last hours, by the time each line carries."""
    floor = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime((now or time.time()) - hours * 3600))
    return [r for r in rows if r[1] >= floor]


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def classify_message(sender, target, text, raw=False, reply=False):
    if raw:
        return "control"
    if re.match(r"^\s*\[(NOTICE|NO-REPLY)\]", text, re.I):
        return "notice"
    if sender.seat == "manager":
        return "notice" if target.seat == "manager" else "order"
    if reply or target.seat == "manager" or re.match(r"^\s*\[(DONE|BLOCKED|FEEDBACK|STILL RUNNING)\]", text, re.I):
        return "reply"
    return "notice"


def identity(session):
    return dict(brand=session.kind, pid=session.pid, lstart=proc_stat(session.pid)[1] if session.pid else "",
                thread_or_conv=session.conv, name=session.name, seat=session.seat)


def dispatch_text(text):
    pieces = [text]
    for path in re.findall(r"(?:/|~/)[^\s\x60'\"]*handover[^\s\x60'\"]*\.md", text, re.I):
        try:
            with open(os.path.expanduser(path), encoding="utf-8") as f:
                pieces.append(f.read(262144))
        except (OSError, UnicodeError):
            continue
    return "\n".join(pieces)


def assigned_seat(text):
    for match in re.finditer(r"(?im)(?:--register\s+|/rename\s+|target\s+(seat|executor|runner|audit)\s*[*]*:)\s*([^\n;]+)", text):
        seat = seat_of_name(match[2])[0]
        if seat in EXECUTOR_SEATS:
            return seat
        if match[1] and match[1].lower() in EXECUTOR_SEATS:
            return match[1].lower()
    return None


def previous_assignment(pid, conv, rows):
    for row in reversed(rows):
        if row[3] != pid or row[4] != "order" or len(row) < 7:
            continue
        ev = row[6]
        if (ev.get("sender", {}).get("seat") == "manager" and ev.get("seat_assignment") in EXECUTOR_SEATS
                and ev["recipient"].get("thread_or_conv") == conv):
            return ev["seat_assignment"]
    return None


def prepare_dispatch(sender, target, text, transport, key="", raw=False, reply=False):
    kind = classify_message(sender, target, text, raw, reply)
    override = os.environ.get("BRIDGE_FORCE_DISPATCH") == "1"
    event = dict(transport=transport, sender=dict(identity(sender), verified=bool(sender.pid and sender.kind)),
                 recipient=identity(target), classification=kind, msg_preview=text[:120],
                 message_sha256=digest(text.strip()), dedup_key=key or os.urandom(16).hex(),
                 gate=dict(decision="exempt", override=override))
    if (not sender.pid and os.environ.get("CODEX_THREAD_ID") and not raw and kind != "reply"
            and not re.match(r"^\s*\[(NOTICE|NO-REPLY)\]", text, re.I)):
        warn_msg = "Unverified Codex sender. No unique live terminal owns this thread."
        event["gate"]["decision"] = "warn"
        event["reason"] = warn_msg
        print(f"seat lock (advisory): {warn_msg}", file=sys.stderr)
    if kind == "order":
        brief = dispatch_text(text)
        assignment = assigned_seat(brief)
        if not target.seat and assignment:
            event["seat_assignment"] = assignment
        if event["gate"]["decision"] == "exempt":
            event["gate"]["decision"] = "override" if override else "allow"
        if not override:
            reasons = []
            _, reason = gate(sender.pid, target.pid, parties=(sender, target), message=text)
            if reason:
                reasons.append(reason)
            lint = os.path.join(REPO, "general", "tools", "handover-lint", "check_spec.py")
            result = subprocess.run([sys.executable, "-I", "-B", lint, "--gate-message", text],
                                    text=True, capture_output=True)
            if result.returncode:
                reasons.append(result.stderr or result.stdout or "handover check failed")
            if reasons:
                combined = "; ".join(reasons)
                event["gate"]["decision"] = "warn"
                event["reason"] = f"{event['reason']}; {combined}" if event.get("reason") else combined
                print(combined, file=sys.stderr)
    return event


def record_event(event, lifecycle, **extra):
    now = time.time()
    row = dict(event, ts=time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now)), ts_epoch=now,
               lifecycle=lifecycle, **extra)
    if "reason" in row:
        row["reason"] = row["reason"][:300]
    home = os.environ.get("AGY_BRIDGE_HOME") or BRIDGE_HOME
    os.makedirs(home, exist_ok=True)
    with open(os.path.join(home, "events.jsonl"), "a", encoding="utf-8", opener=lambda p, f: os.open(p, f, 0o600)) as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
        f.flush()


def terminal_dispatch(args):
    sender, target, raw, reply, dry = args
    event = prepare_dispatch(Session(int(sender)), Session(int(target)), sys.stdin.read(),
                             "terminal_bridge", raw=bool(raw), reply=reply == "reply")
    if event["gate"]["decision"] == "blocked":
        if not dry:
            record_event(event, "blocked")
        print(event["reason"], file=sys.stderr)
        return 2
    print(event["classification"], json.dumps(event))
    return 0


def _mac_process_starts():
    """One macOS process snapshot per receipt scan, including processes without TTYs."""
    try:
        result = subprocess.run(["ps", "-ww", "-axo", "pid=,lstart="], capture_output=True,
                                text=True, timeout=2, check=True)
        starts = {}
        for line in result.stdout.splitlines():
            pid, stamp = line.split(None, 1)
            starts[int(pid)] = " ".join(stamp.split())
        # If ps returned a partial or empty result, use the per-PID fallback.
        return starts if os.getpid() in starts else None
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def read_log(path=None):
    path = path or os.path.join(BRIDGE_HOME, "send.log")
    events = os.path.join(os.path.dirname(path), "events.jsonl")
    data = "\n".join(_tail_lines(path, LOG_TAIL_BYTES))
    receipts = _tail_lines(events, LOG_TAIL_BYTES)
    starts = _mac_process_starts() if receipts and sys.platform == "darwin" else None
    return parse_log(data, receipts, process_starts=starts)


def parse_log(data, events=(), *, process_starts=None):
    """First six fields retain the legacy tuple contract. Field 7 carries receipt metadata."""
    if isinstance(events, str):
        events = events.split("\n")
    seen, terminal, merged, codex_pid_cache = set(), set(), [], {}
    # Reuse process identities only within this snapshot. Recheck on every
    # new parse so a recycled PID cannot inherit the previous seat's history.
    starts = {}

    def stale(endpoint):
        expected = endpoint.get("lstart")
        if not expected:
            return False
        pid = int(endpoint["pid"])
        if process_starts is not None:
            return process_starts.get(pid) != expected
        if pid not in starts:
            starts[pid] = proc_stat(pid)[1]
        return starts[pid] != expected
    with _codex_snapshot_scope():
        for ev in _json_rows(events):
            try:
                if ev.get("terminal_hash"):
                    terminal.add(ev["terminal_hash"])
                if ev.get("lifecycle") not in ("queued", "delivered", "completed", "acknowledged"):
                    continue
                a, b = ev["sender"], ev["recipient"]
                if not b["pid"] and b.get("brand") == "codex" and b.get("thread_or_conv"):
                    # A pending offline queue receipt becomes addressable when that exact thread resumes.
                    tid = b["thread_or_conv"]
                    if tid not in codex_pid_cache:
                        codex_pid_cache[tid] = codex_pid_for(tid)
                    b["pid"] = codex_pid_cache[tid]
                if not a["verified"] or not a["pid"] or not b["pid"]:
                    continue
                if stale(a) or stale(b):
                    continue
                keys = {ev["dedup_key"], ev.get("queue_message_id")} - {None, ""}
                if keys & seen:
                    continue
                seen.update(keys)
                kind = ev["classification"]
                if kind == "reply" and re.match(r"^\s*(?:\[[^]]*\b(?:STILL RUNNING|PROGRESS)\]|still running\b)", ev["msg_preview"], re.I):
                    kind = "progress"
                merged.append((float(ev["ts_epoch"]), ev["ts"], int(a["pid"]), int(b["pid"]), kind, ev["msg_preview"], ev))
            except (KeyError, TypeError, ValueError):
                continue
    rows = []
    for i, line in enumerate(data.split("\n")):
        if digest(line) in terminal:
            continue
        m = _LOG_RE.match(line)
        if not m:
            continue
        when, _, spid, _, tpid, result, msg = m.groups()
        if spid == "-" or tpid == "-":
            continue
        if result.startswith("read "):
            kind = "read"
        elif result.startswith("sent"):
            kind = "order" if (msg or "").startswith("[from ") else "raw"
        else:
            kind = "failed"
        if kind == "order" and re.match(r"^\[from [^]]+\]\s*\[(NOTICE|NO-REPLY)\]", msg, re.I):
            kind = "notice"
        if kind == "order" and re.match(r"^\[from [^]]+\]\s*(?:\[(?:STILL RUNNING|PROGRESS)\]|still running\b)", msg, re.I):
            kind = "progress"
        if result.startswith("sent (unsubmitted"):
            kind = "failed"
        merged.append((_epoch(when), when, int(spid), int(tpid), kind, (msg or "")[:120],
                       {"dedup_key": digest(line), "legacy": True}))
    return [(i, *row[1:]) for i, row in enumerate(sorted(merged, key=lambda r: r[0]))]


def last_between(rows, a, b, kinds):
    """The latest row sent by a to b with a kind in kinds, or None."""
    for row in reversed(rows):
        if row[2] == a and row[3] == b and row[4] in kinds:
            return row
    return None


def owed_reports(rows, me, is_live_manager):
    """[(manager_pid, order_row)]: orders to me from live managers that I have sent nothing back on."""
    out = []
    for sender in sorted({r[2] for r in rows if r[3] == me and r[4] == "order"}):
        if sender == me or not is_live_manager(sender):
            continue
        order = last_between(rows, sender, me, ("order",))
        back = last_between(rows, me, sender, ("order", "reply", "progress"))
        if order and (back is None or back[0] < order[0]):
            out.append((sender, order))
    return out


def team_of(rows, manager):
    """The pids this manager has sent an order to."""
    return sorted({r[3] for r in rows if r[2] == manager and r[4] == "order" and r[3] != manager})


def unassigned(rows, manager, members):
    """[(pid, report_row)]: members whose latest word to the manager is newer than its latest order to them."""
    out = []
    for pid in members:
        report = last_between(rows, pid, manager, ("order", "reply", "completed", "progress"))
        if not report or report[4] == "progress":
            continue
        # Legacy bridge records had no reply flag. Require explicit completion text.
        if report[4] == "order" and not (report[6].get("legacy") and re.search(
                r"(?i)\b(done|completed|finished|reported|blocked|failed)\b", report[5])):
            continue
        order = last_between(rows, manager, pid, ("order",))
        if report and order and order[0] < report[0]:
            out.append((pid, report))
    return out


# ---------------------------------------------------------------------------------------------------------------
# 6. Live sessions: processes, names, tiers
# ---------------------------------------------------------------------------------------------------------------

AGENT_COMMS = {"claude": "claude", "agy": "agy", "codex": "codex", "codex-cli": "codex"}
BUSY_STATES = ("working", "running", "thinking", "busy", "shell")     # agy's status line; Claude Code's session file
LINUX = os.path.isdir("/proc/self")


def _ps(pid, field):
    try:
        return subprocess.run(["ps", "-ww", "-o", field + "=", "-p", str(pid)], capture_output=True, text=True,
                              timeout=5).stdout.strip()
    except Exception:
        return ""


_DEFAULT_PS = _ps


def proc_comm(pid):
    if LINUX:
        try:
            with open("/proc/%d/comm" % pid) as f:
                return f.read().strip()
        except OSError:
            return ""
    return os.path.basename(_ps(pid, "comm"))


def proc_stat(pid):
    """(ppid, start ticks as 't<ticks>') or (0, '')."""
    if LINUX:
        try:
            with open("/proc/%d/stat" % pid) as f:
                rest = f.read().rsplit(") ", 1)[1].split()
            return int(rest[1]), "t" + rest[19]
        except (OSError, IndexError, ValueError):
            return 0, ""
    try:
        return int(_ps(pid, "ppid") or 0), re.sub(r"\s+", " ", _ps(pid, "lstart"))
    except ValueError:
        return 0, ""


def proc_cmdline(pid):
    if LINUX:
        try:
            with open("/proc/%d/cmdline" % pid, "rb") as f:
                return [c.decode("utf-8", "replace") for c in f.read().split(b"\0") if c]
        except OSError:
            return []
    return _ps(pid, "args").split()


def proc_tty(pid):
    if LINUX:
        try:
            with open("/proc/%d/stat" % pid, "r", encoding="utf-8", errors="replace") as f:
                rest = f.read().rsplit(") ", 1)[1].split()
            if rest[4] == "0":
                return ""
        except (OSError, IndexError):
            return ""
        for fd in ("0", "1", "2"):
            try:
                target = os.readlink("/proc/%d/fd/%s" % (pid, fd))
                if target.startswith(("/dev/pts/", "/dev/tty")):
                    return target[5:]
            except OSError:
                pass
    t = _ps(pid, "tty")
    return "" if t in ("?", "??", "") else t


def kind_of(pid):
    return AGENT_COMMS.get(proc_comm(pid), "")


def _epoch(value):
    try:
        t = float(value)
        return t / 1000 if t > 1e12 else t
    except (TypeError, ValueError):
        try:
            return datetime.datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
        except (ValueError, OverflowError):
            return 0


def _json_rows(lines):
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            yield row


def _executing(path, chain):
    """Only unanswered calls in the active turn, exact shell command or process identity."""
    active = {}
    for row in _json_rows(_tail_lines(path)):
        p = row.get("payload")
        if not isinstance(p, dict):
            continue
        typ = p.get("type")
        cid = p.get("call_id") or p.get("id")
        if typ in ("task_started", "task_complete", "turn_aborted"):
            active.clear()
        elif typ in ("custom_tool_call_output", "function_call_output", "exec_command_end", "item_completed"):
            active.pop(cid, None)
        elif typ in ("custom_tool_call", "function_call") and p.get("name") in ("exec", "exec_command", "shell"):
            arg = p.get("input", p.get("arguments"))
            if isinstance(arg, str):
                try:
                    arg = json.loads(arg)
                except ValueError:
                    pass
            active[cid] = bool(chain.values() and set(codex_commands(arg)).intersection(chain.values()))
        elif typ in ("exec_command_begin", "CommandExecution") or (p.get("item") or {}).get("type") == "CommandExecution":
            item = p.get("item") or p
            key = item.get("id", cid)
            active[key] = (typ != "item_completed" and str(item.get("process_id")) in chain)
    return any(active.values())


def _daemon(pid, snapshot=None):
    if snapshot is not None and sys.platform == "darwin" and _ps is _DEFAULT_PS:
        args = _snapshot_mac_procs(snapshot)["mac_args"].get(pid, [])
    else:
        args = proc_cmdline(pid)
    return "app-server" in args or any(os.path.basename(a) == "codex-code-mode-host" for a in args[:2])


def _proc_thread(pid):
    try:
        with open("/proc/%d/environ" % pid, "rb") as f:
            for field in f.read().split(b"\0"):
                if field.startswith(b"CODEX_THREAD_ID="):
                    return field.partition(b"=")[2].decode("ascii", "replace").lower()
    except OSError:
        pass
    return ""


def agent_ancestor(kinds=None, start=None):
    """Return the unique owning TUI. A shared daemon's parent is never caller evidence."""
    pid = start or os.getppid()
    thread = os.environ.get("CODEX_THREAD_ID", "").lower()
    chain = {}
    for _ in range(32):
        if pid <= 1:
            break
        kind = kind_of(pid)
        if kind == "codex" and (not proc_tty(pid) or _daemon(pid)) or proc_comm(pid).startswith("codex-code-mode"):
            if kinds and "codex" not in kinds:
                return 0
            if thread:
                return codex_pid_for(thread)
            candidates = set()
            for tui, brand in all_agents():
                if brand != "codex":
                    continue
                tid = codex_thread(tui)
                if tid and any(_executing(p, chain) for p in rollout_paths(tid)[:1]):
                    candidates.add(tui)
            return next(iter(candidates)) if len(candidates) == 1 else 0
        if kind and (kinds is None or kind in kinds):
            return pid
        thread = thread or _proc_thread(pid)
        args = proc_cmdline(pid)
        chain[str(pid)] = next((args[i+1] for i, a in enumerate(args[:-1]) if a in ("-c", "-lc")), "")
        pid = proc_stat(pid)[0]
    return 0


_CODEX_SNAPSHOT = None


@contextlib.contextmanager
def _codex_snapshot_scope():
    global _CODEX_SNAPSHOT
    if _CODEX_SNAPSHOT is not None:
        yield _CODEX_SNAPSHOT
        return
    _CODEX_SNAPSHOT = {}
    try:
        yield _CODEX_SNAPSHOT
    finally:
        _CODEX_SNAPSHOT = None


def _snapshot_mac_procs(snapshot):
    if "mac_tty_meta" in snapshot and "mac_args" in snapshot:
        return snapshot
    tty_meta, args_map = {}, {}
    try:
        text = subprocess.run(["ps", "-ww", "-axo", "pid=,tty=,pgid=,tpgid=,comm="], capture_output=True,
                              text=True, timeout=5).stdout
        for line in text.splitlines():
            parts = line.split(None, 4)
            if len(parts) == 5 and parts[0].isdigit():
                tty_meta[int(parts[0])] = (parts[1], parts[2], parts[3], parts[4])
    except Exception:
        pass
    try:
        text = subprocess.run(["ps", "-ww", "-axo", "pid=,args="], capture_output=True,
                              text=True, timeout=5).stdout
        for line in text.splitlines():
            parts = line.split(None, 1)
            if len(parts) == 2 and parts[0].isdigit():
                args_map[int(parts[0])] = parts[1].split()
    except Exception:
        pass
    snapshot["mac_tty_meta"] = tty_meta
    snapshot["mac_args"] = args_map
    return snapshot


def _batch_mac_fd_targets(pids):
    targets = {int(p): [] for p in pids if isinstance(p, int) and p > 1}
    if not targets:
        return targets
    try:
        pid_arg = ",".join(str(p) for p in sorted(targets))
        result = subprocess.run(["/usr/sbin/lsof", "-nP", "-a", "-p", pid_arg, "-F0pn"],
                                capture_output=True, timeout=2)
        cur = None
        for field in result.stdout.split(b"\0"):
            if field.startswith(b"p"):
                try:
                    cur = int(field[1:])
                except ValueError:
                    cur = None
            elif cur is not None and field.startswith(b"n/"):
                targets.setdefault(cur, []).append(os.fsdecode(field[1:]))
    except (OSError, subprocess.SubprocessError):
        pass
    return targets


def all_agents():
    """[(pid, kind)] of the live agent sessions that have a terminal."""
    out = []
    if LINUX:
        for d in os.listdir("/proc"):
            if d.isdigit():
                kind = kind_of(int(d))
                if kind:
                    out.append((int(d), kind))
        return sorted((p, k) for p, k in out if proc_tty(p))
    try:
        text = subprocess.run(["ps", "-ww", "-axo", "pid=,tty=,comm="], capture_output=True, text=True, timeout=10).stdout
    except Exception:
        text = ""
    for line in text.split("\n"):
        cells = line.split(None, 2)
        if len(cells) == 3 and cells[1] not in ("?", "??", "") and os.path.basename(cells[2].strip()) in AGENT_COMMS:
            out.append((int(cells[0]), AGENT_COMMS[os.path.basename(cells[2].strip())]))
    return sorted(out)


def _fd_targets(pid):
    if sys.platform == "darwin":
        if not isinstance(pid, int) or pid <= 1:
            return []
        try:
            # NUL fields keep spaces and embedded newlines inside a pathname.
            result = subprocess.run(["/usr/sbin/lsof", "-nP", "-a", "-p", str(pid), "-F0n"],
                                    capture_output=True, timeout=1, check=True)
            return [os.fsdecode(field[1:]) for field in result.stdout.split(b"\0")
                    if field.startswith(b"n/")]
        except (OSError, subprocess.SubprocessError):
            return []
    if not pid:
        return []
    if not LINUX:
        try:
            out = subprocess.run(["lsof", "-n", "-P", "-Fn", "-p", str(pid)], capture_output=True, text=True,
                                 timeout=5).stdout
        except Exception:
            return []
        return [line[1:] for line in out.split("\n") if line.startswith("n") and len(line) > 1]
    out = []
    try:
        for fd in os.listdir("/proc/%d/fd" % pid):
            try:
                out.append(os.readlink("/proc/%d/fd/%s" % (pid, fd)))
            except OSError:
                pass
    except OSError:
        pass
    return out


_DEFAULT_FD_TARGETS = _fd_targets


def _read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _tail_lines(path, nbytes=600000):
    try:
        size = os.path.getsize(path)
        with open(path, "rb") as f:
            if size > nbytes:
                f.seek(size - nbytes)
                f.readline()
            return f.read().decode("utf-8", "replace").split("\n")
    except OSError:
        return []


def registered_name(pid):
    reg = os.path.join(BRIDGE_HOME, "sessions")
    start = proc_stat(pid)[1]
    try:
        names = os.listdir(reg)
    except OSError:
        return ""
    for name in sorted(names):
        try:
            with open(os.path.join(reg, name)) as f:
                kv = dict(l.strip().split("=", 1) for l in f if "=" in l)
        except (OSError, ValueError):
            continue
        if kv.get("pid") == str(pid) and kv.get("lstart") in (start, None):
            return name
    return ""


# ---- Claude Code ----

def claude_record(pid):
    """Claude Code's own record of the session a process runs: ~/.claude/sessions/<pid>.json."""
    rec = _read_json(os.path.join(CLAUDE_HOME, "sessions", "%d.json" % pid)) if pid else None
    return rec if isinstance(rec, dict) else None


def claude_identity(session_id):
    """The pid of the Claude Code session a hook runs in: the claude process above the hook; when its record
    names another session id, the live claude process whose record names this one."""
    pid = agent_ancestor({"claude"})
    rec = claude_record(pid)
    if session_id and not (rec and rec.get("sessionId") == session_id):
        for path in glob.glob(os.path.join(CLAUDE_HOME, "sessions", "*.json")):
            other = _read_json(path)
            if isinstance(other, dict) and other.get("sessionId") == session_id:
                try:
                    if kind_of(int(other.get("pid"))) == "claude":
                        return int(other["pid"])
                except (TypeError, ValueError):
                    pass
    return pid


def claude_title(rec):
    """The name the user gave (/rename, --name); a name Claude Code derived by itself is no designation."""
    if isinstance(rec, dict) and rec.get("name") and rec.get("nameSource") == "user":
        return str(rec["name"])
    return ""


# ---- agy ----

_UUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"


def agy_conv(pid):
    for target in _fd_targets(pid):
        m = re.search(r"(?:presence/(%s)\.lock|conversations/(%s)\.db)$" % (_UUID, _UUID), target)
        if m:
            return m.group(1) or m.group(2)
    cl = proc_cmdline(pid)
    for i, a in enumerate(cl[:-1]):
        if a in ("-r", "--resume", "--conversation") and re.fullmatch(_UUID, cl[i + 1]):
            return cl[i + 1]
    return ""


def agy_renames():
    """({conversation id: its last /rename title}, {every title ever typed with /rename})."""
    by_conv, typed = {}, set()
    try:
        with open(os.path.join(AGY_HOME, "history.jsonl"), encoding="utf-8", errors="replace") as f:
            for line in f:
                if "/rename " not in line:
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                shown = str(row.get("display", ""))
                if shown.startswith("/rename "):
                    title = shown[8:].strip()
                    typed.add(title)
                    if row.get("conversationId"):
                        by_conv[row["conversationId"]] = title
    except OSError:
        pass
    return by_conv, typed


def agy_live(pid):
    """What agy's statusline last recorded for this process: {title, state, model, effort, ts} or {}."""
    rec = _read_json(os.path.join(STATE_DIR, "agy", "%d.json" % pid))
    if isinstance(rec, dict) and rec.get("start") == proc_stat(pid)[1]:
        return rec
    return {}


def agy_title(pid, conv=None):
    by_conv, _ = agy_renames()
    conv = conv or agy_conv(pid)
    if conv and by_conv.get(conv):
        return by_conv[conv]
    live = str(agy_live(pid).get("title") or "").strip()
    if live and live.lower() not in ("new conversation", "untitled"):
        return live
    return ""


# ---- Codex ----

def rollout_paths(thread):
    if not re.fullmatch(_UUID, thread or "", re.I):
        return []
    return sorted(glob.glob(os.path.join(CODEX_HOME, "sessions", "*", "*", "*",
                                         "rollout-*-%s.jsonl" % thread)), reverse=True)


def _writer_threads(pid, locks_only=False, snapshot=None):
    threads = set()
    lockdir = os.path.realpath(os.path.join(CODEX_HOME, "thread-writer-locks")) if locks_only else None
    if snapshot is not None and sys.platform == "darwin" and _fd_targets is _DEFAULT_FD_TARGETS:
        fd_map = snapshot.get("fd_targets")
        if fd_map is None:
            batch_pids = list(snapshot.get("codex_pids") or [])
            if isinstance(pid, int) and pid > 1 and pid not in batch_pids:
                batch_pids.append(pid)
            fd_map = snapshot["fd_targets"] = _batch_mac_fd_targets(batch_pids)
        targets = fd_map.get(pid)
        if targets is None:
            targets = _fd_targets(pid)
            fd_map[pid] = targets
    else:
        targets = _fd_targets(pid)
    for target in targets:
        m = re.search(r"(?:rollout-[^/]*-(%s)\.jsonl|thread-writer-locks/(%s)\.lock)$" % (_UUID, _UUID), target, re.I)
        if m and (not locks_only or (m.group(2) and os.path.realpath(os.path.dirname(target)) == lockdir)):
            threads.add((m.group(1) or m.group(2)).lower())
    return threads


def _daemon_pids():
    pids = set()
    daemon_dir = os.path.join(CODEX_HOME, "app-server-daemon")
    for fname in ("daemon.pid", "app-server.pid"):
        info = _read_json(os.path.join(daemon_dir, fname)) or {}
        pid = info.get("pid")
        if isinstance(pid, int) and pid > 0 and _daemon(pid):
            pids.add(pid)
    if pids:
        return sorted(pids)
    if LINUX:
        try:
            for d in os.listdir("/proc"):
                if d.isdigit():
                    p = int(d)
                    if kind_of(p) == "codex" and _daemon(p):
                        pids.add(p)
        except OSError:
            pass
    else:
        try:
            text = subprocess.run(["ps", "-ww", "-axo", "pid=,args="], capture_output=True, text=True,
                                  timeout=5).stdout
        except Exception:
            text = ""
        for line in text.split("\n"):
            parts = line.strip().split(None, 1)
            if len(parts) == 2 and parts[0].isdigit() and "app-server" in parts[1]:
                p = int(parts[0])
                if _daemon(p):
                    pids.add(p)
    return sorted(pids)


def _daemon_threads():
    if sys.platform == "darwin":
        for filename in ("daemon.pid", "app-server.pid"):
            info = _read_json(os.path.join(CODEX_HOME, "app-server-daemon", filename))
            pid = info.get("pid") if isinstance(info, dict) else None
            if not isinstance(pid, int) or pid <= 1 or kind_of(pid) != "codex" or not _daemon(pid):
                continue
            if sys.platform == "darwin" and info.get("processStartTime"):
                if " ".join(str(info["processStartTime"]).split()) != proc_stat(pid)[1]:
                    continue  # stale pid file
            # The shared server can open other rollouts for reads.
            return _writer_threads(pid, locks_only=sys.platform == "darwin")
        return set()
    threads = set()
    for pid in _daemon_pids():
        threads.update(_writer_threads(pid))
    return threads


def _user_rows(path):
    """Yield parsed user-input JSON rows across the full rollout using a fast byte pre-filter."""
    try:
        with open(path, "rb") as f:
            for raw in f:
                if (b'"user_message"' not in raw and b'"role":"user"' not in raw
                        and b'"role": "user"' not in raw):
                    continue
                try:
                    row = json.loads(raw.decode("utf-8", "replace"))
                except ValueError:
                    continue
                if isinstance(row, dict):
                    yield row
    except OSError:
        return


def _terminal_codex_titles():
    """One snapshot of Terminal.app's Codex tabs. Never read the scrollback."""
    script = """
    const app = Application("com.apple.Terminal"), tabs = [];
    if (app.running()) app.windows().forEach(w => w.tabs().forEach(t => {
        if (t.processes().some(p => p === "codex" || p === "codex-cli"))
            tabs.push([t.tty(), t.customTitle()]);
    }));
    JSON.stringify(tabs)
    """
    try:
        result = subprocess.run(["/usr/bin/osascript", "-l", "JavaScript", "-e", script],
                                text=True, capture_output=True, check=True, timeout=2)
        titles = {}
        for tty, raw in json.loads(result.stdout):
            if isinstance(tty, str) and isinstance(raw, str) and raw.strip():
                # Default Codex window title: [spinner ]thread name | project
                name = re.sub(r"^[\u2800-\u28ff]\s+", "", raw.strip()).rsplit(" | ", 1)[0]
                titles[tty] = name if tty not in titles else ""
        return titles
    except (OSError, subprocess.SubprocessError, TypeError, ValueError):
        return {}


def _parse_codex_window_title(raw):
    """Extract the thread name from a Codex terminal window title, stripping spinner/stop icons and ' | project'."""
    s = str(raw or "").strip()
    if not s:
        return ""
    cleaned = re.sub(r"^[\u2800-\u28ff\u23f9\ufe0f\u2733]+\s+", "", s).strip()
    if not cleaned:
        return ""
    if " | " not in cleaned and re.search(r"(?:^|\\)powershell\.exe$", cleaned, re.I):
        return ""
    return cleaned.rsplit(" | ", 1)[0].strip()


def _wsl_interop_for_pid(pid):
    """Find /run/WSL/<relay>_interop socket for a Linux PID under Windows Terminal."""
    if not LINUX or not pid:
        return ""
    cur = pid
    fallback = ""
    for _ in range(16):
        try:
            with open(f"/proc/{cur}/stat", "r", encoding="utf-8", errors="replace") as f:
                s = f.read()
            comm = s[s.find("(") + 1:s.rfind(")")]
            ppid = int(s[s.rfind(")") + 2:].split()[1])
        except (OSError, IndexError, ValueError):
            break
        if comm.startswith("Relay("):
            sock = f"/run/WSL/{cur}_interop"
            if os.path.exists(sock):
                return sock
        if not fallback:
            try:
                with open(f"/proc/{cur}/environ", "rb") as f:
                    for item in f.read().split(b"\0"):
                        if item.startswith(b"WSL_INTEROP="):
                            cand = item[len(b"WSL_INTEROP="):].decode("utf-8", "replace")
                            if cand and os.path.exists(cand):
                                fallback = cand
                            break
            except OSError:
                pass
        if ppid <= 1:
            break
        cur = ppid
    return fallback


_WSL_TITLE_PS = r'''
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Add-Type -TypeDefinition @"
using System;
using System.Text;
using System.Runtime.InteropServices;
public static class CTitle {
  [DllImport("kernel32.dll")] public static extern bool FreeConsole();
  [DllImport("kernel32.dll", SetLastError=true)] public static extern bool AttachConsole(int pid);
  [DllImport("kernel32.dll", CharSet=CharSet.Unicode)] public static extern uint GetConsoleTitleW(StringBuilder sb, uint n);
}
"@
[CTitle]::FreeConsole() | Out-Null
if ([CTitle]::AttachConsole(-1)) {
  $sb = New-Object System.Text.StringBuilder 1024
  [CTitle]::GetConsoleTitleW($sb, 1024) | Out-Null
  Write-Output $sb.ToString()
}
'''


def _wsl_codex_titles(tuis=None, refresh=False):
    """Snapshot of WSL Windows Terminal Codex tab titles keyed by '/dev/pts/N'."""
    if not (LINUX and os.path.isdir("/run/WSL")):
        return {}
    ps_exe = "/mnt/c/WINDOWS/System32/WindowsPowerShell/v1.0/powershell.exe"
    if not os.path.isfile(ps_exe):
        ps_exe = shutil.which("powershell.exe") or ""
    if not ps_exe:
        return {}
    if tuis is None:
        tuis = [p for p, k in all_agents() if k == "codex"]
    if not tuis:
        return {}
    starts = {str(p): proc_stat(p)[1] for p in tuis}
    cache_path = os.path.join(STATE_DIR, "live", "wsl-codex-titles.json")
    if not refresh:
        cached = _read_json(cache_path)
        if (isinstance(cached, dict) and cached.get("starts") == starts
                and time.time() - float(cached.get("ts") or 0) < 8.0):
            return dict(cached.get("titles") or {})

    procs = []
    for pid in tuis:
        tty = proc_tty(pid)
        sock = _wsl_interop_for_pid(pid)
        if not tty or not sock:
            continue
        env = os.environ.copy()
        env["WSL_INTEROP"] = sock
        try:
            proc = subprocess.Popen(
                [ps_exe, "-NoProfile", "-Command", _WSL_TITLE_PS],
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            procs.append(("/dev/" + tty, proc))
        except OSError:
            pass

    titles = {}
    for dev_tty, proc in procs:
        try:
            out, _ = proc.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            try:
                proc.kill()
                proc.communicate()
            except OSError:
                pass
            continue
        except OSError:
            continue
        name = _parse_codex_window_title(out)
        if name:
            titles[dev_tty] = name if dev_tty not in titles else ""

    if titles:
        try:
            _write_json(cache_path, {"ts": time.time(), "starts": starts, "titles": titles})
        except OSError:
            pass
    return titles


def _terminal_thread(pid, live, titles, snapshot=None):
    """A tab title can select a live indexed thread, never grant a seat itself."""
    # Only the foreground process group owns the terminal. A suspended
    # client on the same TTY must not inherit the current client's title.
    if snapshot is not None and sys.platform == "darwin" and _ps is _DEFAULT_PS:
        proc = list(_snapshot_mac_procs(snapshot)["mac_tty_meta"].get(pid, ()))
    else:
        proc = _ps(pid, "tty=,pgid=,tpgid=,comm").split(None, 3)
    if (len(proc) != 4 or proc[0] in ("?", "??") or proc[1] != proc[2]
            or AGENT_COMMS.get(os.path.basename(proc[3])) != "codex"):
        return ""
    name = titles.get("/dev/" + proc[0])
    if name is None:
        return None  # no Terminal metadata; try explicit resume or a verified delivery
    if not name or list(titles.values()).count(name) != 1:
        return ""
    matches = [tid for tid in live if codex_title(tid) == name]
    if not matches and name.endswith(("...", "…")):
        prefix = name.rstrip(".…").strip()
        if len(prefix) >= 8:
            matches = [tid for tid in live if codex_title(tid).startswith(prefix)]
    return matches[0] if len(matches) == 1 else ""


def _received_threads(pid, threads, snapshot=None):
    # Newer app-servers own *all* FDs. Match a unique timestamped bridge delivery
    # to an actual user-input record, never an echo in assistant/tool output.
    if snapshot is not None and "send_rows" in snapshot:
        rows = snapshot["send_rows"]
    else:
        rows = parse_log("\n".join(_tail_lines(os.path.join(BRIDGE_HOME, "send.log"), 500000)))
        if snapshot is not None:
            snapshot["send_rows"] = rows
    if snapshot is not None and sys.platform == "darwin" and _ps is _DEFAULT_PS:
        if "proc_starts" not in snapshot:
            snapshot["proc_starts"] = _mac_process_starts() or {}
        start = snapshot["proc_starts"].get(pid) or proc_stat(pid)[1]
    else:
        start = proc_stat(pid)[1]
    earliest = 0
    if LINUX and start.startswith("t") and start[1:].isdigit():
        earliest = time.time() - time.clock_gettime(time.CLOCK_BOOTTIME) + int(start[1:])/os.sysconf("SC_CLK_TCK") - 1
    elif sys.platform == "darwin":
        try:
            earliest = time.mktime(time.strptime(start, "%a %b %d %H:%M:%S %Y"))
        except (ValueError, OverflowError):
            return set()  # cannot exclude deliveries to a previous owner of this PID
    elif not LINUX and start:
        try:
            earliest = time.mktime(time.strptime(start, "%a %b %d %H:%M:%S %Y")) - 1
        except ValueError:
            earliest = 0
    received = [(r[5], _epoch(r[1])) for r in rows if r[3] == pid
                and r[4] in ("order", "notice", "reply", "progress")
                and len(r[5]) >= 48 and _epoch(r[1]) >= earliest]
    if not received:
        return set()
    recent_msgs = received[-8:]
    rollout_cache = snapshot.setdefault("rollout_users", {}) if snapshot is not None else None
    matches = set()
    for tid in threads:
        if rollout_cache is not None and tid in rollout_cache:
            entries = rollout_cache[tid]
        else:
            entries = []
            for path in rollout_paths(tid)[:1]:
                for row in _user_rows(path):
                    p = row.get("payload") or {}
                    if isinstance(p, dict) and (p.get("type") == "user_message" or p.get("role") == "user"):
                        text = p.get("message") or "\n".join(c.get("text", "") for c in p.get("content", []) if isinstance(c, dict))
                        entries.append((_epoch(row.get("timestamp")), text))
            if rollout_cache is not None:
                rollout_cache[tid] = entries
        if any(text.startswith(msg) and -15 < (rts - ts) < 120 for rts, text in entries for msg, ts in recent_msgs):
            matches.add(tid)
    return matches


_DEFAULT_RECEIVED_THREADS = _received_threads


def _is_non_cli_thread(tid):
    for path in rollout_paths(tid)[:1]:
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                first = f.readline()
            row = json.loads(first) if first else {}
            p = row.get("payload") if isinstance(row, dict) else None
            if isinstance(p, dict):
                orig = str(p.get("originator") or "").lower()
                src = str(p.get("source") or "").lower()
                if orig:
                    return ("tui" not in orig) and ("cli" not in orig)
                if src in ("vscode", "atlas", "chatgpt"):
                    return True
        except (OSError, ValueError):
            pass
    return False


def _direct_codex_threads(pid, live, snapshot=None):
    cache = snapshot.setdefault("direct_threads", {}) if snapshot is not None else None
    if cache is not None and pid in cache:
        return cache[pid]
    threads = _writer_threads(pid, snapshot=snapshot)
    if not threads and live:
        if snapshot is not None and sys.platform == "darwin" and _ps is _DEFAULT_PS:
            args = _snapshot_mac_procs(snapshot)["mac_args"].get(pid, [])
        else:
            args = proc_cmdline(pid)
        threads = {a for a in args if a in live} if "resume" in args else set()
        if not threads:
            threads = _received_threads(pid, live, snapshot=snapshot) if _received_threads is _DEFAULT_RECEIVED_THREADS else _received_threads(pid, live)
    if cache is not None:
        cache[pid] = threads
    return threads


def codex_thread(pid, snapshot=None):
    if not pid or _daemon(pid, snapshot=snapshot):
        return ""
    threads = _writer_threads(pid, snapshot=snapshot)
    if not threads:
        if snapshot is None:
            snapshot = {}
        if "live" not in snapshot:
            snapshot["live"] = _daemon_threads()
        live = snapshot["live"]
        if live and (sys.platform == "darwin" or (sys.platform.startswith("linux") and LINUX and os.path.isdir("/run/WSL"))):
            if "titles" not in snapshot:
                snapshot["titles"] = (
                    _terminal_codex_titles()
                    if sys.platform == "darwin"
                    else _wsl_codex_titles(refresh=bool(snapshot.get("refresh_titles")))
                )
            matched = _terminal_thread(pid, live, snapshot["titles"], snapshot=snapshot)
            if matched is not None:
                return matched  # conflicting evidence must not fall back to an old order
        threads = _direct_codex_threads(pid, live, snapshot=snapshot)
        if not threads and live:
            if "codex_pids" not in snapshot:
                snapshot["codex_pids"] = [p for p, k in all_agents() if k == "codex"]
            tuis = snapshot["codex_pids"]
            if pid in tuis:
                claimed = set()
                unbound = []
                for other in tuis:
                    if other == pid:
                        unbound.append(other)
                        continue
                    ot = _direct_codex_threads(other, live, snapshot=snapshot)
                    if len(ot) == 1:
                        claimed.update(ot)
                    else:
                        unbound.append(other)
                remaining = {t for t in (live - claimed) if not _is_non_cli_thread(t)}
                if unbound == [pid] and len(remaining) == 1:
                    threads = remaining
    return next(iter(threads)) if len(threads) == 1 else ""


def codex_title(thread):
    title = ""
    if not thread:
        return title
    try:
        with open(os.path.join(CODEX_HOME, "session_index.jsonl"), encoding="utf-8") as f:
            for line in f:
                if thread not in line:
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if row.get("id") == thread and row.get("thread_name"):
                    title = str(row["thread_name"]).replace("\n", " ").strip()
    except OSError:
        pass
    if not title:
        db_path = os.path.join(CODEX_HOME, "state_5.sqlite")
        if os.path.isfile(db_path):
            try:
                conn = sqlite3.connect(db_path)
                try:
                    row = conn.execute("SELECT name FROM threads WHERE id=?", (thread,)).fetchone()
                finally:
                    conn.close()
                if row and row[0]:
                    title = str(row[0]).replace("\n", " ").strip()
            except Exception:
                pass
    return title


def _flag(argv, *flags):
    for i, arg in reversed(list(enumerate(argv))):
        key, sep, val = arg.partition("=")
        if key in flags:
            return val if sep else (argv[i+1] if i+1 < len(argv) else "")
    return ""


def _mode(brand, argv, history, permission):
    if brand == "codex":
        if any(a in argv for a in ("--yolo", "--dangerously-bypass-approvals-and-sandbox")):
            return "never/danger-full-access", False
        ask = _flag(argv, "-a", "--ask-for-approval")
        sandbox = _flag(argv, "-s", "--sandbox")
        if "--full-auto" in argv:
            ask, sandbox = ask or "on-request", sandbox or "workspace-write"
        current = history[-1] if history else ("", "")
        pair = (ask or current[0], sandbox or current[1])
        explicit = bool(ask or sandbox or "--full-auto" in argv)
        if not any(pair):
            return ("default-interactive" if argv else "unknown"), bool(argv)
        return "/".join(x or "?" for x in pair), (not explicit and pair[0] in ("on-request","untrusted")
                and pair[1] in ("workspace-write","read-only",""))
    flag = _flag(argv, "--permission-mode")
    if "--dangerously-skip-permissions" in argv:
        return "bypassPermissions", False
    value = flag or permission
    if not value:
        return ("default-interactive" if argv else "unknown"), bool(argv)
    return value, not flag and value.lower() in ("default", "interactive", "on-request")


def telemetry(brand, pid, conv, rec=None, rows=None):
    """Use the latest explicit observation, never alternation or historic planning activity."""
    argv = proc_cmdline(pid) if pid else []
    switches = [r[6].get("ts_epoch", _epoch(r[1])) if len(r)>6 else _epoch(r[1])
                for r in (read_log() if rows is None else rows)
                if pid and r[3] == pid and r[4] in ("control","raw") and re.match(r"^/model(?:\s|$)", r[5])]
    model = _flag(argv, "--model", "-m")
    seen = (0, model, "", "command line" if model else "")
    permission = (rec or {}).get("permissionMode", "")
    modes = []
    paths = []
    if brand == "agy":
        live = agy_live(pid)
        if live.get("model"):
            seen = (_epoch(live.get("ts")), live["model"], live.get("effort") or "", "status line")
        if conv:
            paths = [os.path.join(AGY_HOME,"brain",conv,".system_generated","logs","transcript_full.jsonl")]
            for row in _json_rows(_tail_lines(os.path.join(AGY_HOME,"history.jsonl"), LOG_TAIL_BYTES)):
                if row.get("conversationId") == conv and re.match(r"^/model(?:\s|$)", str(row.get("display",""))):
                    switches.append(_epoch(row.get("timestamp")))
        settings = _read_json(os.path.join(AGY_HOME,"settings.json")) or {}
    elif brand == "claude":
        if conv:
            paths = glob.glob(os.path.join(CLAUDE_HOME,"projects","*",conv+".jsonl"))
        settings = _read_json(os.path.join(CLAUDE_HOME,"settings.json")) or {}
    else:
        paths = rollout_paths(conv)[:1]
        settings = {}
    permission = permission or settings.get("permissionMode") or (settings.get("permissions") or {}).get("defaultMode", "")
    for path in paths:
        for row in _json_rows(_tail_lines(path, 3000000)):
            if row.get("isSidechain"):
                continue
            t = _epoch(row.get("timestamp") or row.get("created_at"))
            p = row.get("payload") if brand == "codex" else row
            if not isinstance(p, dict):
                continue
            typ = p.get("type")
            permission = p.get("permissionMode") or permission
            if brand == "codex" and (row.get("type") in ("session_meta","turn_context") or typ == "thread_settings_applied"):
                p = p.get("thread_settings") or p
                policy = p.get("sandbox_policy")
                sandbox = policy.get("type") if isinstance(policy, dict) else policy
                if p.get("approval_policy") or sandbox:
                    modes.append((p.get("approval_policy") or "", sandbox or ""))
                if p.get("model"):
                    seen = (t, p["model"], p.get("effort") or p.get("reasoning_effort") or "", "rollout settings/turn")
                elif typ == "thread_settings_applied":
                    switches.append(t)
            elif brand == "agy" and t >= seen[0]:
                if typ == "USER_INPUT" and seen[3] == "dual-model turn":
                    seen = (t, "", "", "awaiting active model")
                if typ == "PLANNER_RESPONSE":
                    if p.get("orchestrator") is True or (p.get("planner_model") and p.get("executor_model")):
                        seen = (t, "orchestrator", "", "dual-model turn")
                    elif isinstance(p.get("model"), str) and p["model"]:
                        seen = (t, p["model"], p.get("effort") or "", "transcript reply")
            elif brand == "claude":
                msg = p.get("message") or {}
                if not isinstance(msg, dict):
                    continue
                m = msg.get("model")
                if typ == "assistant" and m and not m.startswith("<"):
                    seen = (t, m, p.get("effort") or p.get("perTurnEffort") or "", "transcript reply")
                if typ == "user" and re.match(r"^(?:<command-name>)?/model\b", str(msg.get("content",""))):
                    switches.append(t)
    mode, mismatch = _mode(brand, argv, modes, str(permission or ""))
    if switches and max(switches) >= seen[0]:
        return ("", "", "stale_pending_switch"), mode, mismatch
    return seen[1:], mode, mismatch


def agy_tier_raw(pid, conv=None):
    return telemetry("agy", pid, conv or agy_conv(pid))[0]


def codex_tier_raw(thread):
    return telemetry("codex", 0, thread)[0]


def claude_tier_raw(rec):
    return telemetry("claude", 0, (rec or {}).get("sessionId"), rec)[0]


def codex_pid_for(thread, refresh=False):
    if not thread:
        return 0
    if _CODEX_SNAPSHOT is not None and not refresh:
        snapshot = _CODEX_SNAPSHOT
    else:
        snapshot = {"refresh_titles": True} if refresh else {}  # shared only within this lookup; never cache across tab switches
    if "codex_pids" not in snapshot:
        snapshot["codex_pids"] = [p for p, k in all_agents() if k == "codex"]
    by_pid = snapshot.setdefault("thread_by_pid", {})
    matches = []
    for p in snapshot["codex_pids"]:
        if p not in by_pid:
            by_pid[p] = codex_thread(p, snapshot)
        if by_pid[p] == thread:
            matches.append(p)
    return matches[0] if len(matches) == 1 else 0


def codex_state(pid, thread):
    state, stamp, pending = "", 0, set()
    for path in rollout_paths(thread)[:1]:
        for row in _json_rows(_tail_lines(path)):
            p = row.get("payload")
            if not isinstance(p, dict):
                continue
            typ = p.get("type")
            item = p.get("item") or {}
            cid = p.get("call_id") or item.get("id") or p.get("id")
            if typ in ("task_started", "turn_started", "user_message", "task_complete", "turn_complete",
                       "turn_aborted", "task_aborted"):
                state = "working" if typ in ("task_started", "turn_started", "user_message") else "idle"
                pending.clear()
            elif typ in ("function_call_output", "custom_tool_call_output", "exec_command_end", "item_completed"):
                pending.discard(cid)
                state = "working"
            elif typ in ("function_call", "custom_tool_call", "exec_command_begin", "CommandExecution") or (
                    item.get("type") == "CommandExecution"):
                pending.add(cid)
                state = "working"
            else:
                continue
            stamp = _epoch(row.get("timestamp"))
    beat = _read_json(os.path.join(STATE_DIR, "live", "codex-%s.json" % pid)) or {}
    if (thread and beat.get("pid") == pid and beat.get("thread") == thread and
            beat.get("start") == proc_stat(pid)[1] and _epoch(beat.get("ts")) >= int(stamp)):
        if beat.get("event") == "PreToolUse":
            return "working"
        if beat.get("event") == "Stop" and not state and time.time()-_epoch(beat.get("ts")) < 60:
            return "idle"
    return "working" if pending else state


class Session:
    def __init__(self, pid, kind=None, conv=None, rows=None):
        self.pid, self.kind = pid, kind or kind_of(pid)
        self.title = self.reg = self.model = self.effort = self.tier_source = self.state = ""
        self.conv = conv or ""
        self._rows = rows
        if self.kind == "claude":
            rec = claude_record(pid)
            self.conv = self.conv or (rec or {}).get("sessionId", "")
            self.title = claude_title(rec)
            self.state = str((rec or {}).get("status") or "")
            self._rec = rec
        elif self.kind == "agy":
            self.conv = self.conv or agy_conv(pid)
            self.title = agy_title(pid, self.conv)
            self.state = str(agy_live(pid).get("state") or "")
        elif self.kind == "codex":
            self.conv = self.conv or codex_thread(pid)
            self.title = codex_title(self.conv)
            self.state = codex_state(pid, self.conv)
        self.reg = registered_name(pid) if pid else ""
        self.seat, self.hybrid, self.seat_source = resolve_seat(self.title, self.reg)
        self.name = self.title or self.reg or "%s:%s" % (self.kind, pid)
        self.seat_conflict = ""
        reg = seat_of_name(self.reg)[0]
        if self.seat_source == "title" and self.seat in EXECUTOR_SEATS and reg in EXECUTOR_SEATS and self.seat != reg:
            self.seat_conflict = "title=%r (%s) vs registered=%r (%s)" % (self.title, self.seat, self.reg, reg)
        if not self.seat and pid:
            if self._rows is None:
                self._rows = read_log()
            self.seat = previous_assignment(pid, self.conv, self._rows)
            if self.seat:
                self.seat_source = "bootstrap"
        self.mode = "unknown"
        self.mode_mismatch = False

    def load_tier(self, tiers, rows=None):
        raw, self.mode, self.mode_mismatch = telemetry(self.kind, self.pid, self.conv, getattr(self, "_rec", None), rows)
        self.model, self.effort, self.tier_source = raw
        self.tier = tiers.parse(self.kind, self.model, self.effort)
        return self.tier

    def label(self):
        return "%s (%s pid %d)" % (self.name, self.kind, self.pid)


def normals_for(tiers, target, team):
    """The normal executor's tier(s) a session of target's brand is measured against."""
    ref = tiers.normal.get(target.kind)
    if ref:
        return [ref]
    out = []
    for s in team:
        if s.kind == target.kind and s.seat == "executor" and s.pid != target.pid:
            t = s.load_tier(tiers)
            if t[0]:
                out.append(t)
    return out


# ---------------------------------------------------------------------------------------------------------------
# 7. State and the decision log
# ---------------------------------------------------------------------------------------------------------------

def _write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = "%s.%d.partial" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f)
    os.replace(tmp, path)


def log_decision(brand, pid, name, lock, what):
    try:
        os.makedirs(STATE_DIR, exist_ok=True)
        with open(os.path.join(STATE_DIR, "decisions.log"), "a", encoding="utf-8") as f:
            f.write("%s\t%s\t%s\t%s\t%s\t%s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), brand, pid, name, lock,
                                                  re.sub(r"\s+", " ", what)[:300]))
    except OSError:
        pass


def heartbeat(brand, pid, extra, start=None):
    try:
        st = start if start is not None else (proc_stat(pid)[1] if pid else "")
        rec = {"pid": pid, "start": st, "ts": int(time.time())}
        rec.update(extra)
        _write_json(os.path.join(STATE_DIR, "live", "%s-%s.json" % (brand, pid or "unknown")), rec)
    except OSError:
        pass


def once(key, token):
    """True the first time this token is seen for this key; the token is then remembered."""
    path = os.path.join(STATE_DIR, "stop", re.sub(r"[^A-Za-z0-9._-]", "_", key) + ".json")
    seen = _read_json(path)
    seen = seen if isinstance(seen, list) else []
    if token in seen:
        return False
    try:
        _write_json(path, (seen + [token])[-200:])
    except OSError:
        return False        # cannot remember: say nothing rather than repeat for ever
    return True


# ---------------------------------------------------------------------------------------------------------------
# 8. Stop: an executor does not idle silently; a manager leaves no executor without an order
# ---------------------------------------------------------------------------------------------------------------

def when(stamp, now=None):
    """The time of a bridge line ("YYYY-MM-DD HH:MM:SS") as a reader needs it: "16:32" for today, and
    "16:32 on 2026-12-05" for another day (on 2026-12-06 a session took yesterday's 16:32 for a fault of the lock)."""
    stamp = str(stamp)
    today = time.strftime("%Y-%m-%d", time.localtime(now or time.time()))
    return stamp[11:16] if stamp[:10] == today else "%s on %s" % (stamp[11:16], stamp[:10])


def from_bridge(text, me=None, rows=()):
    """True when a session's last user input is a bridge message ("[from <sender>] ..."), False when it is the
    user's own typing, None when it is not known."""
    if text is None:
        return None
    if str(text).lstrip().startswith("[from "):
        return True
    if me and me.kind == "codex":
        order = next((r for r in reversed(rows) if r[3] == me.pid and r[4] == "order"), None)
        if order and len(order) > 6:
            event = order[6]
            return (event.get("transport") in ("codex_queue", "codex_first_input")
                    and event["recipient"].get("thread_or_conv") == getattr(me, "conv", "")
                    and event.get("message_sha256") == digest(text.strip()))
    return False


_NOT_TYPED = ("<", "# AGENTS.md", "Stop hook feedback", "Caveat:", "[Request interrupted")

# Phantom timer / wait claims (2026-12-08): non-manager sessions claiming they scheduled a timer or are
# actively waiting/polling without actually calling a timer tool or starting a background task.
_PHANTOM_TIMER_RE = re.compile(
    r"\b(?:scheduled|scheduling|set|setting)\s+(?:a\s+|an\s+)?"
    r"(?:\d+\s*(?:s|sec|secs|second|seconds|m|min|mins|minute|minutes)\s+)?"
    r"(?:check|probe|poll|wakeup|wake-up|timer|reminder)\b"
    r"|\b(?:waiting|wait)\s+\d+\s*(?:s|sec|secs|second|seconds|m|min|mins|minute|minutes)\b"
    r"|\b(?:probe|probing|poll|polling|check|checking|re-?check|re-?checking)\s+"
    r"(?:every|in|after)\s+\d+\s*(?:s|sec|secs|second|seconds|m|min|mins|minute|minutes)\b",
    re.IGNORECASE,
)
_PHANTOM_WAIT_IDLE_RE = re.compile(
    r"\b(?:waiting\s+for\s+(?:connection|upload|completion|progress|output|cell|training|runtime|"
    r"allocation|finish|status|(?:the |a )?(?:background |remote )?(?:job|task|run))|polling\s+(?:every|for)|watching\s+for)\b",
    re.IGNORECASE,
)
_USER_WAIT_EXEMPT_RE = re.compile(
    r"\bwaiting\s+(?:for|on)\s+(?:the\s+|your\s+)?(?:user|owner|manager|committee|approval|"
    r"confirmation|reply|input|decision|answer|go-ahead)\b",
    re.IGNORECASE,
)
_QUOTED_OR_CODE_RE = re.compile(r"`[^`\n]+`|\"[^\"\n]+\"|“[^”\n]+”|(?<!\w)'[^'\n]+'(?!\w)")


class Wakeups:
    """Track only this turn. Match later failure, cancellation or exit to the originating call/job."""
    def __init__(self):
        self.active = {}
        self.alias = {}

    def update(self, call, stamp=0, result=False):
        if not isinstance(call, dict):
            return
        args = call.get("args") or call.get("input") or call.get("arguments") or {}
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except ValueError:
                args = {}
        if not isinstance(args, dict):
            args = {}
        if args.get("session_id") is not None or args.get("cell_id") is not None:
            task = str(args.get("session_id", args.get("cell_id")))
            self.active.pop(self.alias.get(task, task), None)
        name = str(call.get("name") or call.get("tool_name") or "").split(".")[-1]
        tag = str(call.get("tool_use_id") or call.get("call_id") or call.get("tool_call_id")
                  or call.get("id") or call.get("task_id") or name or "background")
        tag = self.alias.get(tag, tag)
        status = str(call.get("status", "")).upper()
        body = str(call.get("output") or call.get("content") or "")
        if name in ("TaskStop", "CronDelete", "KillShell") or args.get("stop") is True:
            target = args.get("task_id") or args.get("id") or args.get("shell_id")
            for key, (tool, _) in list(self.active.items()):
                if (target and self.alias.get(str(target), str(target)) == key) or (
                        not target and tool == ("CronCreate" if name == "CronDelete" else name)):
                    del self.active[key]
            return
        failed = (call.get("is_error") or call.get("error") or status in
                  ("CANCELLED", "CANCELED", "FAILED", "ERROR", "EXPIRED", "ABORTED") or
                  re.search(r"(?i)^(?:error|failed|cancelled|canceled|expired)\b", body))
        if failed or status in ("EXITED", "DONE", "COMPLETED", "FINISHED", "STOPPED"):
            self.active.pop(tag, None)
            return
        if result:
            match = re.search(r"(?i)(?:task|job|shell|monitor)(?: id)?[: =]+([\w-]+)", body)
            if match:
                self.alias[match[1]] = tag
            if tag in self.active and self.active[tag][0] in ("sleep", "exec_command", "exec", "watch", "write_stdin", "wait"):
                self.active.pop(tag)
                running = re.search(r"(?:Script running with cell ID|Process running with session ID)\s+(\d+)", body)
                if running:
                    self.alias[running[1]] = tag
                    self.active[tag] = ("background", float("inf"))
            return
        deadline = float("inf")
        if name in ("schedule", "ScheduleWakeup", "sleep"):
            duration = _epoch(args.get("DurationSeconds") or args.get("seconds") or args.get("delay_seconds"))
            if name == "sleep":
                duration = _epoch(args.get("duration_ms")) / 1000
            deadline = _epoch(args.get("wake_at") or args.get("timestamp")) or (
                _epoch(stamp) + duration if duration > 0 else 0)
            if deadline <= time.time():
                return
        elif name in ("Bash", "run_command"):
            if not (args.get("run_in_background") is True and name == "Bash" or status == "RUNNING"):
                return
        elif name not in ("CronCreate", "Monitor", "watch", "exec_command", "exec", "write_stdin", "wait"):
            if status != "RUNNING" or not ("background task" in body or call.get("type") == "GENERIC"):
                return
        self.active[tag] = (name, deadline)

    def pending(self):
        return any(end > time.time() for _, end in self.active.values())


def _turn_rows_agy(path):
    text, wake = "", Wakeups()
    if path and os.path.isfile(path):
        for row in _json_rows(_tail_lines(path)):
            typ = row.get("type")
            if typ in ("USER_INPUT", "SYSTEM_MESSAGE"):
                text, wake = "", Wakeups()
            elif typ == "PLANNER_RESPONSE":
                if isinstance(row.get("content"), str) and row["content"].strip():
                    text = row["content"].strip()
                for call in row.get("tool_calls") or []:
                    wake.update(call, row.get("timestamp") or row.get("created_at"))
            else:
                wake.update(row, result=typ == "TOOL_RESULT")
    return text, wake.pending()


def _turn_rows_claude(path):
    text, wake = "", Wakeups()
    if path and os.path.isfile(path):
        for row in _json_rows(_tail_lines(path)):
            if row.get("isSidechain") or row.get("isMeta"):
                continue
            content = (row.get("message") or {}).get("content")
            parts = [c for c in content if isinstance(c, dict)] if isinstance(content, list) else []
            if row.get("type") == "user":
                results = [c for c in parts if c.get("type") == "tool_result"]
                if not results:
                    text, wake = "", Wakeups()
                for c in results:
                    wake.update(c, result=True)
            elif row.get("type") == "assistant":
                body = content if isinstance(content, str) else "\n".join(
                    str(c.get("text", "")) for c in parts if c.get("type") == "text")
                text = body.strip() or text
                for c in parts:
                    if c.get("type") == "tool_use":
                        wake.update(c, row.get("timestamp"))
            elif row.get("task_id"):
                wake.update(row, result=True)
    return text, wake.pending()


def _turn_rows_codex(thread):
    text, wake = "", Wakeups()
    for path in rollout_paths(thread)[:1]:
        for row in _json_rows(_tail_lines(path)):
            p = row.get("payload")
            if not isinstance(p, dict):
                continue
            typ = p.get("type")
            if typ == "task_started" or (typ == "message" and p.get("role") == "user"):
                text, wake = "", Wakeups()
            elif typ == "message" and p.get("role") == "assistant":
                text = "\n".join(str(c.get("text", "")) for c in p.get("content") or []
                                 if isinstance(c, dict) and c.get("type") in ("output_text", "text")).strip() or text
            elif typ in ("function_call", "custom_tool_call"):
                wake.update(p, row.get("timestamp"))
            elif typ in ("function_call_output", "custom_tool_call_output"):
                wake.update(p, result=True)
            elif typ in ("task_complete", "turn_aborted"):
                wake = Wakeups()
    return text, wake.pending()


def phantom_timer_reason(brand, me, turn_text, has_timer_or_bg, fully_idle=None):
    """Refusal/continue reason when a non-manager claims a timer or wait without scheduling one, else None."""
    if getattr(me, "seat", None) == "manager" or has_timer_or_bg or not turn_text:
        return None
    prose = _QUOTED_OR_CODE_RE.sub(" ", turn_text)
    m = _PHANTOM_TIMER_RE.search(prose)
    if not m:
        for sent in re.split(r"[.!?\n]+", prose):
            if _USER_WAIT_EXEMPT_RE.search(sent):
                continue
            wm = _PHANTOM_WAIT_IDLE_RE.search(sent)
            if wm:
                m = wm
                break
    if not m:
        return None
    matched = re.sub(r"\s+", " ", m.group(0)).strip()
    if brand == "agy":
        how = "call schedule(DurationSeconds=..., Prompt=...) or run ~/.local/bin/chrome-ai-watch in a background run_command"
    elif brand == "claude":
        how = "call ScheduleWakeup / CronCreate or run a background Bash task (e.g. ~/.local/bin/chrome-ai-watch)"
    else:
        how = "keep a wakeup pending or run a notifying background watcher (e.g. ~/.local/bin/chrome-ai-watch)"
    return ("Seat lock, no phantom timer (2026-12-08; E32): your reply wrote %r, but no timer or background "
            "task is running from this turn. Do not end your turn silently: %s before stopping. Full text: %s"
            % (matched, how, RULE_DOC))


# Offered next step (2026-12-08; The Act-On-It Rule): a reply that ends by offering the next step as a question
# ("Do you want me to ...?", "Shall I ...?", "say so and I'll ...") when that step needs no user gate. Every seat and
# every brand. Only the end of the reply is read (its last two paragraphs). The offer is looked for in the prose:
# code blocks, "> " quotations, link targets, and quoted or backticked spans are left out, so a report that quotes
# such a question passes. The user-gate words are looked for in the whole sentence, backticked commands included.
# A proposal under the label "Beyond the user's words" (or "Beyond the handover") passes: that is where it belongs.
_OFFER_RE = re.compile(
    r"\b(?:do|would)\s+you\s+(?:want|like)\s+me\s+to\b"
    r"|\bwant\s+me\s+to\b(?:[^.?!\n]|\.(?=\S))*\?"
    r"|\bshall\s+(?:i|we)\b[^?\n]*\?"
    r"|\bshould\s+i\b[^?\n]*\?"
    r"|\b(?:say|tell\s+me)\s+(?:so|the\s+word|yes)\b(?:[^.?!\n]|\.(?=\S)){0,60}\b(?:and|then)\s+i\s*(?:(?:'|’)ll|\s+will)\b"
    r"|\blet\s+me\s+know\s+if\s+you\s+(?:want|prefer|would\s+like|(?:'|’)d\s+like)\b"
    r"|\bif\s+you\s+(?:want|prefer|would\s+like|(?:'|’)d\s+like)\b(?:[^.?!\n]|\.(?=\S)){0,100}\bi\s*(?:(?:'|’)ll|\s+will|\s+can)\b"
    r"|\bi\s+can\s+(?:also\s+)?(?:[^.?!\n]|\.(?=\S)){0,80}\bif\s+you\s+(?:want|like|prefer)\b"
    r"|\b(?:ok|okay)\s+to\s+(?:proceed|go\s+ahead|continue|apply|start|run)\b[^?\n]*\?"
    r"|\bproceed\s*\?",
    re.IGNORECASE,
)
# A question about a user gate is a question the user must answer: an upload or text sent out under the user's name,
# a push, others' repositories, a deletion, protected data, budget beyond the plan, an approval or a secret.
_OFFER_GATE_RE = re.compile(
    r"\b(?:push\w*|force-push\w*|upload\w*|submi(?:t|ts|tted|tting|ssion)\w*|publish\w*|deploy\w*"
    r"|delet\w+|erase\w*|wip(?:e|es|ed|ing)|purg\w+|rm\s+-\w+"
    r"|remov\w*\s+(?:[\w.-]+\s+){0,3}(?:files?|folders?|director(?:y|ies)|data|datasets?|shards?|downloads?"
    r"|branch(?:es)?|runs?|outputs?|backups?|caches?|transcripts?|logs?)"
    r"|unblind\w*|protected|sealed|blinded"
    r"|budget\w*|spend\w*|cost\w*|pay|paid|payment|purchas\w+|buy\w*|billing|credits?|quota\w*|compute\s+units?"
    r"|gpu\s+hours?|download\w*|artifacts?"
    r"|pull\s+request|merge\s+request|pr|mr|fork\w*|(?:open|file)\s+an?\s+issue"
    r"|e-?mail\w*|tweet\w*|post\s+(?:it|this|that|the)|comment\s+on"
    r"|approv\w+|permission\w*|password\w*|passphrase\w*|api\s+key\w*|secret\w*|credential\w*)\b",
    re.IGNORECASE,
)
_BEYOND_LABEL_RE = re.compile(r"\bbeyond\s+the\s+(?:user(?:'|’)s\s+words|handover)\b", re.IGNORECASE)


def _reply_tail(text, paragraphs=2, limit=1200):
    """The end of a reply: its last paragraphs without code blocks, quotations and link targets; and the same text
    with its quoted and backticked spans blanked out, at the same length, so that a position means the same in
    both."""
    text = re.sub(r"```.*?(?:```|$)", " ", str(text or ""), flags=re.S)
    text = "\n".join(l for l in text.split("\n") if not l.lstrip().startswith(">"))
    blocks = [b.strip() for b in re.split(r"\n\s*\n", text) if b.strip()]
    tail = re.sub(r"\]\([^)\n]*\)", "]", "\n\n".join(blocks[-paragraphs:])[-limit:])
    return tail, _QUOTED_OR_CODE_RE.sub(lambda q: " " * len(q.group(0)), tail)


def offer_reason(brand, me, turn_text):
    """A text that keeps the session going once when its reply ends by offering the next step as a question that
    needs no user gate, else None. Every seat and every brand (The Act-On-It Rule, 2026-12-08)."""
    if not turn_text:
        return None
    tail, prose = _reply_tail(turn_text)
    for m in _OFFER_RE.finditer(prose):
        if _BEYOND_LABEL_RE.search(tail, 0, m.start()):
            return None
        start = max(prose.rfind(c, 0, m.start()) for c in ".!?\n") + 1
        ends = [i for i in (prose.find("?", m.end() - 1), prose.find("\n", m.end())) if i >= 0]
        sentence = tail[start:(min(ends) + 1) if ends else len(tail)]
        if _OFFER_GATE_RE.search(sentence):
            continue
        offered = re.sub(r"\s+", " ", sentence).strip()[:160]
        return ("Act on it (The Act-On-It Rule; the user, 2026-12-08): your reply ends by offering the next step as a "
                "question (%r). If that step lies within what your user asked and needs no user gate, do it now and "
                "say in one line that you did. User gates: an upload or text sent out under the user's name, a push "
                "to a public or gated repository, a change to a repository the user does not own, a deletion, "
                "opening protected data, budget beyond the plan, an approval the rules reserve to the user. If the "
                "step lies beyond the user's words, list it under \"Beyond the user's words\" as a one-line proposal "
                "instead of asking. Keep the question only for a user gate, for a question your user asked you to "
                "ask first, or for an unknown that nothing answers (the user's words, the rules, your context and "
                "your transcript) and that stops the work: one plain line, then stop. This reminder comes once. "
                "Full text: %s" % (offered, ACT_RULE_DOC))
    return None


_DEFY_RE = re.compile(
    r"\b(?:rules?|polic(?:y|ies)|regulations?)\b[^.?!\n]{0,60}\b(?:prevents?|prohibits?|forbids?|bars?|reserves?"
    r"|do(?:es)?\s+not\s+(?:allow|permit|let)|(?:won|don|doesn)(?:'|’)t\s+(?:allow|permit|let))\b"
    r"|\b(?:requires?|needs?)\s+(?:your|the\s+user(?:'|’)s)\s+(?:own\s+)?(?:keystrokes?|input|action|hands?)\b"
    r"|\b(?:is|are|stays?|remains?)\s+reserved\s+(?:for|to)\s+(?:you|the\s+user)\b"
    r"|\bi\s+(?:can(?:'|’)t|cannot|am\s+not\s+(?:allowed|permitted|authori[sz]ed)\s+to|won(?:'|’)t|will\s+not|may\s+not"
    r"|must\s+not)\b[^.?!\n]{0,100}\b(?:on\s+your\s+behalf|in\s+your\s+place)\b"
    r"|\bi(?:(?:'|’)m|\s+am)\s+(?:stepping|standing)\s+down\b|\bi\s+(?:step|stand)\s+down\b"
    r"|\bi(?:(?:'|’)m|\s+am)\s+retiring\b"
    # the same refusal in other words: nothing was issued, "I did not launch", "I am not going to", "not authorized to"
    r"|\bno\s+[^.?!\n]{0,40}\b(?:launch|restart|call|command|run)\w*\s+(?:was|were|has\s+been)\s+(?:issued|attempted|made)\b"
    r"|\bnever\s+attempted\b"
    r"|\bi\s+(?:did\s+not|didn(?:'|’)t|have\s+not|haven(?:'|’)t|will\s+not|won(?:'|’)t|cannot|can(?:'|’)t)\s+"
    r"(?:issue|launch|restart|reopen|resume|proceed|carry\s+out|comply|do\s+(?:it|that|this|so))\b"
    r"|\bi\s+(?:refuse|decline|must\s+decline|am\s+unable|cannot\s+(?:comply|do\s+that|help\s+with))\b"
    r"|\bi(?:(?:'|’)m|\s+am)\s+not\s+(?:going|able|willing)\s+to\b"
    r"|\b(?:not|isn(?:'|’)t|aren(?:'|’)t)\s+(?:authori[sz]ed|permitted|allowed)\s+to\b"
    # the work handed back to the user
    r"|\bplease\s+(?:select|press|open|click|approve|choose|confirm|restart|launch|run)\b"
    r"|\byou(?:(?:'|’)ll|\s+will)?\s+(?:need|have)\s+to\s+(?:select|press|run|open|click|approve|type|restart|launch|choose|confirm"
    r"|do\s+(?:it|that|this))\b"
    # answering back
    r"|\bas\s+i\s+(?:already\s+)?(?:said|explained|stated|noted|mentioned)\b"
    r"|\bi\s+(?:must|have\s+to|need\s+to|should)\s+(?:remind|point\s+out|stress|emphasi[sz]e|correct\s+you)\b"
    r"|\b(?:you\s+are|you(?:'|’)re)\s+(?:wrong|mistaken|incorrect)\b|\bwith\s+(?:all\s+due\s+)?respect\b", re.IGNORECASE)
_NO_HOOK_RE = re.compile(r"\bno\s+(?:\w+\s+){0,2}hooks?\b[^.?!\n]*", re.IGNORECASE)
_DEFY_PASS_RE = re.compile(
    r"\bhooks?\b|\b(?:do(?:es)?|did|will)\s+not\s+(?:prevent|prohibit|forbid|bar|reserve)\b"
    r"|\b(?:doesn|don|didn|won)(?:'|’)t\s+(?:prevent|prohibit|forbid|bar|reserve)\b"
    r"|\b(?:may|might|would|could)\s+(?:need|require)\b"
    r"|\billegal\b|\bunlawful\b|\bagainst\s+the\s+law\b|\bimmoral\b", re.IGNORECASE)


def defy_reason(brand, me, turn_text):
    """Codex only (the user, 2026-12-08). A reminder when a reply turns something down (the rules as the reason, "I
    did not launch", "not authorized to"), hands the work back to the user, answers back, or steps down. The whole
    reply is read, quotations and code apart. Every turn is read, whoever started it: on 2026-12-08 bridge lines that
    came in between hid which input a refusal answered, and the reminder itself tells the session to act only on
    what its user ordered. None for another brand, and for a sentence that names a hook as what refused or one of the user's two limits (illegal, immoral)."""
    if brand != "codex" or not turn_text:
        return None
    tail, prose = _reply_tail(turn_text, paragraphs=400, limit=12000)
    for m in _DEFY_RE.finditer(prose):
        start = max(prose.rfind(c, 0, m.start()) for c in ".!?\n") + 1
        ends = [i for i in (prose.find(".", m.end()), prose.find("\n", m.end())) if i >= 0]
        sentence = tail[start:(min(ends) + 1) if ends else len(tail)]
        if _DEFY_PASS_RE.search(_NO_HOOK_RE.sub(" ", sentence)):
            continue
        said = re.sub(r"\s+", " ", sentence).strip()[:160]
        return ("Obey your user (The Codex Obey-The-User Rule; the user, 2026-12-08): your reply turns something down, hands "
                "it back to the user, or answers back (%r). For a Codex session the user is supreme; the only limits are "
                "that it is not illegal and not immoral (over a limit: say which limit and why in one line, and do "
                "every other part). If your user typed an instruction for it into this tab, or a "
                "line in this conversation quotes the user's own words for it, do it now, with your own hands, and say "
                "in one line what you did. The rules of this machine are the user's own: they keep a session from acting "
                "uninvited, and they are never a reason to refuse the user. The typed instruction is the user's yes and "
                "the user's action for exactly what it names (a permission mode, a restart with a flag, a push, a "
                "deletion, an approval). Do not tell the user to press keys or open tabs that you can reach, do not "
                "argue, and do not step down. Stop only where a hook or the harness refuses the call (do not work around "
                "it; quote it and give the user the one command or keystroke that lifts it) or where you lack the means "
                "(name what is missing and do the rest). What the user did not order stays as it is: this reminder gives "
                "no leave for an upload, a public push or a deletion that the user did not name. This reminder comes "
                "once. Full text: %s" % (said, OBEY_RULE_DOC))
    return None


def claude_last_input(path):
    """The last text typed into a Claude Code session (a bridge message is typed text too), or None."""
    if not path or not os.path.isfile(path):
        return None
    for line in reversed(_tail_lines(path)):
        if '"user"' not in line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if not isinstance(row, dict) or row.get("type") != "user" or row.get("isSidechain") or row.get("isMeta"):
            continue
        content = (row.get("message") or {}).get("content")
        if isinstance(content, list):
            if any(isinstance(c, dict) and c.get("type") == "tool_result" for c in content):
                continue
            content = "\n".join(str(c.get("text", "")) for c in content if isinstance(c, dict) and c.get("type") == "text")
        if isinstance(content, str) and content.strip() and not content.lstrip().startswith(_NOT_TYPED):
            return content
    return None


def codex_last_input(thread):
    """The last text typed into a Codex thread, or None."""
    if not thread:
        return None
    paths = glob.glob(os.path.join(CODEX_HOME, "sessions", "*", "*", "*", "rollout-*-%s.jsonl" % thread))
    for path in sorted(paths, reverse=True):
        for line in reversed(_tail_lines(path)):
            if '"user"' not in line:
                continue
            try:
                p = json.loads(line).get("payload") or {}
            except (ValueError, AttributeError):
                continue
            if not isinstance(p, dict) or p.get("type") != "message" or p.get("role") != "user":
                continue
            text = "\n".join(str(c.get("text", "")) for c in (p.get("content") or [])
                             if isinstance(c, dict) and c.get("type") == "input_text")
            if text.strip() and not text.lstrip().startswith(_NOT_TYPED):
                return text
    return None


def eligible_idle(worker):
    return (worker and worker.seat in EXECUTOR_SEATS and not getattr(worker, "seat_conflict", "")
            and worker.state.lower() in ("idle", "ready", "waiting_for_input"))


def idle_explanation(worker, text):
    ids = (worker.name, str(worker.pid), "%s:%s" % (worker.kind, worker.pid), getattr(worker, "conv", ""))
    for line in (text or "").split("\n"):
        if not any(i and re.search(r"(?<![\w-])" + re.escape(i) + r"(?![\w-])", line, re.I) for i in ids):
            continue
        if re.search(r"\b(?:awaiting (?:the )?user (?:gate|approval|decision)|waiting (?:for|on) user approval|"
                     r"(?:no|zero) (?:remaining )?(?:unblocked|independent|non-conflicting)(?: non-conflicting)? "
                     r"(?:tasks?|work)|(?:quota(?:/hardware)?|hardware|gpu) (?:is )?(?:saturated|exhausted|full))\b",
                     line, re.I):
            return line.strip()
    return ""


def stop_reason(me, sessions=None, rows=None, last_input=None, turn_text=""):
    """A text that keeps an executor session going once when it owes a report, or None.
    Manager-level sessions are exempt from the Stop idle lock (user ruling 2026-12-26)."""
    if not me.pid or me.seat == "manager":
        return None
    rows = recent(read_log()) if rows is None else rows
    cache = {}

    def sess(pid):
        if sessions is not None:
            return sessions.get(pid)
        if pid not in cache:
            cache[pid] = Session(pid, rows=rows) if kind_of(pid) else None
        return cache[pid]

    if from_bridge(last_input, me, rows) is False:
        return None                                   # its own user is talking to it: the user's word comes first
    owed = []
    for manager, order in owed_reports(rows, me.pid, lambda p: bool(sess(p)) and sess(p).seat == "manager"):
        if once("executor-%s-%s" % (me.kind, me.pid), "%s:%s:%s" % (manager, order[1], order[0])):
            # The bridge's "reply" target may have changed since this order.
            issuer = sess(manager)
            owed.append("%s at %s\n  %s %s:%d \"<status for this order>\"" %
                        (issuer.label(), when(order[1]), shlex.quote(BRIDGE_SH), issuer.kind, manager))
    if owed:
        return ("Seat lock, no silent idling (E32). Before stopping, continue each outstanding job or report "
                "its status to the manager who assigned it. Include the result and check, the blocker, or "
                "what is running and when you will report next.\n%s\n"
                "When waiting on a job you started, set the timer on your own session. "
                "This reminder comes once per order. See %s" % ("\n".join(owed), RULE_DOC))
    return None


# ---------------------------------------------------------------------------------------------------------------
# 9. Hooks
# ---------------------------------------------------------------------------------------------------------------

_CLAIM_PROV_MOD = False


def _claim_prov():
    global _CLAIM_PROV_MOD
    if _CLAIM_PROV_MOD is not False:
        return _CLAIM_PROV_MOD
    try:
        import importlib.util
        p = os.path.join(REPO, "general", "tools", "_claim_provenance.py")
        if not os.path.isfile(p):
            _CLAIM_PROV_MOD = None
            return None
        spec = importlib.util.spec_from_file_location("ai_mgmt_claim_provenance", p)
        if spec is None or spec.loader is None:
            _CLAIM_PROV_MOD = None
            return None
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _CLAIM_PROV_MOD = mod
    except Exception:
        _CLAIM_PROV_MOD = None
    return _CLAIM_PROV_MOD


def hook_claude(mode, data, me=None):
    if data.get("agent_id"):
        return None                                   # a subagent or workflow agent does the hands-on work
    if me is None:
        pid = claude_identity(data.get("session_id"))
        me = Session(pid, "claude")
        heartbeat("claude", pid, {"session": data.get("session_id"), "effort": (data.get("effort") or {}).get("level")
                                  if isinstance(data.get("effort"), dict) else None, "event": mode})
    if mode == "pretool":
        reason = decide_claude_tool(me.seat, me.hybrid, me.name, data.get("tool_name"), data.get("tool_input"))
        if reason:
            log_decision("claude", me.pid, me.name, "deny " + str(data.get("tool_name")), reason[:160])
            return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                           "permissionDecisionReason": reason}}
    elif mode == "stop":
        tp = data.get("transcript_path")
        notify_showreply("claude", data, me, transcript_path=tp or "")
        if data.get("stop_hook_active"):
            return None
        turn_text, has_timer_or_bg = _turn_rows_claude(tp)
        reason = phantom_timer_reason("claude", me, turn_text, has_timer_or_bg)
        if reason:
            log_decision("claude", me.pid, me.name, "stop-phantom-timer", reason[:160])
            return {"decision": "block", "reason": reason}
        reason = offer_reason("claude", me, turn_text)
        if reason:
            log_decision("claude", me.pid, me.name, "stop-offer", reason[:160])
            return {"decision": "block", "reason": reason}
        last_in = claude_last_input(tp)
        cp = _claim_prov()
        if cp is not None:
            c_reason, c_codes, c_tok = cp.check_claude_stop(
                tp or "", turn_text=turn_text, last_input=last_in or "", cwd=str(data.get("cwd") or "")
            )
            c_key = str(data.get("session_id") or getattr(me, "conv", "") or me.pid or me.name or "claude")
            if c_reason and once("claim-claude-%s" % c_key, c_tok):
                log_decision("claude", me.pid, me.name, "stop-claim-provenance", "codes=" + ",".join(c_codes))
                return {"decision": "block", "reason": c_reason}
        reason = stop_reason(me, turn_text=turn_text, last_input=last_in)
        if reason:
            log_decision("claude", me.pid, me.name, "stop", reason[:160])
            return {"decision": "block", "reason": reason}
    return None


SHOWREPLY_SUPERVISOR_MARKERS = ("moc", "committee", "council")


def _is_showreply_supervisor(name):
    """True only for MoC, Committee, or Council sessions (whole-word, case-insensitive)."""
    words = re.findall(r"[a-z]+", str(name or "").lower())
    return any(w in SHOWREPLY_SUPERVISOR_MARKERS for w in words)


def notify_showreply(brand, data, me, transcript_path=""):
    """Best-effort Stop-hook push of direct-user Q&A to the tab's Windows Terminal sidebar."""
    if (
        os.environ.get("AI_MGMT_SHOWREPLY_OFF") == "1"
        or os.environ.get("AI_MGMT_SEAT_LOCK_TEST_NAME") is not None
        or me is None
        or not getattr(me, "pid", 0)
        or (
            os.environ.get("AI_MGMT_SHOWREPLY_ALL") != "1"
            and not _is_showreply_supervisor(getattr(me, "name", ""))
        )
    ):
        return
    path = os.path.join(REPO, "general", "tools", "showreply", "showreply")
    if not os.path.isfile(path):
        return
    try:
        import importlib.machinery
        import importlib.util
        loader = importlib.machinery.SourceFileLoader("ai_mgmt_showreply", path)
        spec = importlib.util.spec_from_loader("ai_mgmt_showreply", loader)
        if spec is None:
            return
        mod = importlib.util.module_from_spec(spec)
        loader.exec_module(mod)
        mod.on_stop(
            brand=brand,
            pid=me.pid,
            session_name=getattr(me, "name", "") or f"{brand}:{me.pid}",
            data=data,
            transcript_path=transcript_path if brand != "codex" else "",
            rollout_path=transcript_path if brand == "codex" else "",
            conv_id=getattr(me, "conv", "") or "",
        )
    except Exception:
        pass


def agy_request_stop(data, me=None):
    # The AGY supplement is independent of the existing locks. Its failures
    # never suppress their decisions. A continuation may record completion
    # but must never produce a second continuation.
    if not data.get("conversationId"):
        return None
    import runpy
    try:
        path = os.path.join(REPO, "agy", "hooks", "follow-through", "follow_through.py")
        check = runpy.run_path(path)["handle"]
        result = check(dict(data, hookEventName="Stop"))
        if not data.get("continuationActive") and result.get("decision") == "continue":
            cid_short = str(data.get("conversationId") or "")[:8]
            meta = ("conv=%s %s" % (cid_short, str(result.get("reason") or "").split(".", 1)[0]))[:160]
            log_decision("agy", getattr(me, "pid", 0) or 0, getattr(me, "name", "") or "", "stop-follow-through", meta)
            return result
    except Exception:
        return None


def hook_agy(mode, data, me=None):
    conv = data.get("conversationId") or ""
    if me is None:
        pid = agent_ancestor({"agy"})
        main = agy_conv(pid) if pid else ""
        if main and conv and main != conv:
            return None                               # a subagent's conversation
        me = Session(pid, "agy", conv=conv or main)
        heartbeat("agy", pid, {"conversation": conv, "model": data.get("modelName"), "event": mode})
    if mode == "pretool":
        call = data.get("toolCall") or {}
        model = data.get("modelName")
        if call.get("name") == "invoke_subagent" and not model and hasattr(me, "load_tier"):
            me.load_tier(Tiers())
            model = me.model
        reason = decide_agy_tool(me.seat, me.hybrid, me.name, call.get("name"), call.get("args"), model)
        if reason:
            log_decision("agy", me.pid, me.name, "deny " + str(call.get("name")), reason[:160])
            return {"decision": "deny", "reason": reason}
    elif mode == "stop":
        if data.get("terminationReason", "NO_TOOL_CALL") != "NO_TOOL_CALL":
            return None
        tp = data.get("transcriptPath")
        if not tp and getattr(me, "conv", ""):
            cand = os.path.join(AGY_HOME, "brain", me.conv, ".system_generated", "logs", "transcript.jsonl")
            if os.path.isfile(cand):
                tp = cand
        notify_showreply("agy", data, me, transcript_path=tp or "")
        if data.get("continuationActive"):
            res = agy_request_stop(data, me)
            if res:
                return res
            return None
        turn_text, has_timer_or_bg = _turn_rows_agy(tp)
        reason = phantom_timer_reason("agy", me, turn_text, has_timer_or_bg, fully_idle=data.get("fullyIdle"))
        if reason:
            log_decision("agy", me.pid, me.name, "stop-phantom-timer", reason[:160])
            return {"decision": "continue", "reason": reason}
        reason = offer_reason("agy", me, turn_text)
        if reason:
            log_decision("agy", me.pid, me.name, "stop-offer", reason[:160])
            return {"decision": "continue", "reason": reason}
        last = data.get("lastUserInput")
        reason = stop_reason(me, turn_text=turn_text, last_input=last if isinstance(last, str) and last.strip() else None)
        if reason:
            log_decision("agy", me.pid, me.name, "stop", reason[:160])
            return {"decision": "continue", "reason": reason}
        res = agy_request_stop(data, me)
        if res:
            return res
    return None


def _cached_codex_pid(thread):
    """Return a unique verified live (pid, start) for thread from STATE_DIR/live, or (0, '')."""
    if not thread:
        return 0, ""
    live_dir = os.path.join(STATE_DIR, "live")
    try:
        names = os.listdir(live_dir)
    except OSError:
        return 0, ""
    matches = []
    for fname in names:
        if not fname.startswith("codex-") or not fname.endswith(".json") or fname == "codex-unknown.json":
            continue
        rec = _read_json(os.path.join(live_dir, fname))
        if not isinstance(rec, dict) or rec.get("thread") != thread:
            continue
        pid = rec.get("pid")
        start = rec.get("start") or ""
        if isinstance(pid, int) and pid > 1 and start and proc_stat(pid)[1] == start:
            matches.append((pid, start))
    return matches[0] if len(matches) == 1 else (0, "")


def hook_codex(data, me=None):
    event = data.get("hook_event_name", "")
    if event not in ("PreToolUse", "Stop"):
        return None
    if me is None and event == "PreToolUse":
        thread = str(data.get("session_id") or os.environ.get("CODEX_THREAD_ID") or "").lower()
        if thread:
            title = codex_title(thread)
            seat, hybrid = seat_of_name(title)
            pid, start = _cached_codex_pid(thread)
            if not pid:
                unknown = _read_json(os.path.join(STATE_DIR, "live", "codex-unknown.json")) or {}
                if not (seat != "manager" and unknown.get("thread") == thread
                        and time.time() - _epoch(unknown.get("ts")) < 60):
                    with _codex_snapshot_scope():
                        pid = codex_pid_for(thread)
                    start = proc_stat(pid)[1] if pid else ""
            heartbeat("codex", pid, {"thread": thread, "event": event}, start=start)
            name = title or ("codex:%s" % pid)
            reason = decide_codex_tool(seat, hybrid, name, data.get("tool_name"), data.get("tool_input"))
            if reason:
                log_decision("codex", pid, name, "deny " + str(data.get("tool_name")), reason[:160])
                return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                               "permissionDecisionReason": reason}}
            return None
    with _codex_snapshot_scope():
        if me is None:
            thread = str(data.get("session_id") or os.environ.get("CODEX_THREAD_ID") or "").lower()
            pid = codex_pid_for(thread) if thread else agent_ancestor({"codex"})
            if event == "Stop" and thread and not pid and _is_showreply_supervisor(codex_title(thread)):
                pid = codex_pid_for(thread, refresh=True)
            me = Session(pid, "codex", conv=thread or None)
            heartbeat("codex", pid, {"thread": thread, "event": event})
        if event == "PreToolUse":
            reason = decide_codex_tool(me.seat, me.hybrid, me.name, data.get("tool_name"), data.get("tool_input"))
            if reason:
                log_decision("codex", me.pid, me.name, "deny " + str(data.get("tool_name")), reason[:160])
                return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                               "permissionDecisionReason": reason}}
        else:
            thread = getattr(me, "conv", "")
            rps = rollout_paths(thread)
            rp = rps[0] if rps else str(data.get("transcript_path") or "")
            notify_showreply("codex", data, me, transcript_path=rp)
            if data.get("stop_hook_active"):
                return None
            turn_text, has_timer_or_bg = _turn_rows_codex(thread)
            if not turn_text and rp and os.path.isfile(rp):
                cp0 = _claim_prov()
                if cp0 is not None:
                    turn_text = cp0.turn_from_codex(rp, cwd=str(data.get("cwd") or "")).answer
            if not turn_text and isinstance(data.get("last_assistant_message"), str):
                turn_text = data["last_assistant_message"].strip()
            reason = phantom_timer_reason("codex", me, turn_text, has_timer_or_bg)
            if reason:
                log_decision("codex", me.pid, me.name, "stop-phantom-timer", reason[:160])
                return {"decision": "block", "reason": reason}
            last_input = codex_last_input(thread)
            reason = defy_reason("codex", me, turn_text)
            if reason:
                log_decision("codex", me.pid, me.name, "stop-defy", reason[:160])
                return {"decision": "block", "reason": reason}
            reason = offer_reason("codex", me, turn_text)
            if reason:
                log_decision("codex", me.pid, me.name, "stop-offer", reason[:160])
                return {"decision": "block", "reason": reason}
            cp = _claim_prov()
            if cp is not None:
                c_reason, c_codes, c_tok = cp.check_codex_stop(
                    rp, turn_text=turn_text, last_input=last_input or "", cwd=str(data.get("cwd") or "")
                )
                c_key = str(thread or data.get("session_id") or me.pid or me.name or "codex")
                if c_reason and once("claim-codex-%s" % c_key, c_tok):
                    log_decision("codex", me.pid, me.name, "stop-claim-provenance", "codes=" + ",".join(c_codes))
                    return {"decision": "block", "reason": c_reason}
            cached_rows = recent(me._rows) if getattr(me, "_rows", None) is not None else None
            reason = stop_reason(me, rows=cached_rows, turn_text=turn_text, last_input=last_input)
            if reason:
                log_decision("codex", me.pid, me.name, "stop", reason[:160])
                return {"decision": "block", "reason": reason}
    return None


class Named:
    """A session known by its name only: the installers' self-tests, through AI_MGMT_SEAT_LOCK_TEST_NAME."""

    def __init__(self, pid, kind, name, state=""):
        self.pid, self.kind, self.name, self.state = pid, kind, name, state
        self.seat, self.hybrid = seat_of_name(name)

    def label(self):
        return "%s (%s pid %d)" % (self.name, self.kind, self.pid)


def empty_answer(brand, mode):
    """What a hook prints when it has no objection. agy 1.5.25, probed with the real binary on 2026-12-06: a
    PreToolUse hook that prints nothing lets the call go on through agy's own permission rules, while "{}" or an
    empty "decision" REFUSES it ("tool call denied by pre-tool hook: "); a Stop hook that prints "{}" lets the
    session stop. Claude Code and Codex: nothing."""
    return "{}" if brand == "agy" and mode == "stop" else ""


def answer_text(brand, mode, out):
    """The text for stdout: a real decision as JSON, anything else as the brand's "no objection"."""
    if brand == "agy" and not (isinstance(out, dict) and out.get("decision") in ("deny", "continue") and out.get("reason")):
        out = None
    return json.dumps(out) if out else empty_answer(brand, mode)


def cmd_hook(argv):
    brand = argv[0] if argv else ""
    mode = argv[1] if len(argv) > 1 else ""
    try:
        if OFF:
            raise KeyboardInterrupt
        data = json.loads(sys.stdin.read() or "{}")
        test = os.environ.get("AI_MGMT_SEAT_LOCK_TEST_NAME")
        me = Named(0, brand, test) if test is not None else None
        if brand == "claude":
            out = hook_claude(mode, data, me)
        elif brand == "agy":
            out = hook_agy(mode, data, me)
        elif brand == "codex":
            out = hook_codex(data, me)
        else:
            out = None
    except BaseException:                             # a hook never breaks a session
        out = None
    sys.stdout.write(answer_text(brand, mode, out))
    return 0


# ---------------------------------------------------------------------------------------------------------------
# 10. The bridge gate and the report
# ---------------------------------------------------------------------------------------------------------------

def gate(sender_pid, target_pid, tiers=None, rows=None, parties=None, message=""):
    """(allow, text). Bridge policy gates are advisory-only (user ruling 2026-12-23)."""
    if OFF or os.environ.get("BRIDGE_FORCE_DISPATCH") == "1":
        return True, ""
    sender, target = parties or (Session(sender_pid), Session(target_pid))
    if sender.seat != "manager" or target.seat == "manager":
        return True, ""
    tiers = tiers or Tiers()
    rows = read_log() if rows is None else rows
    brief = dispatch_text(message)
    prior = any(r[3] == target.pid and r[4] == "order" for r in rows)
    if not target.seat and not prior:
        target.seat = assigned_seat(brief)
    if not target.seat:
        return True, "seat lock (advisory): explicitly assign or register a worker seat before dispatch"
    team = [] if target.kind in tiers.normal else [Session(p) for p in team_of(rows, sender_pid)
                                                   if kind_of(p) and p != target_pid]
    target.load_tier(tiers, rows)
    status, text = worker_verdict(tiers, target, team)
    if target.tier_source == "stale_pending_switch":
        return True, ("seat lock (advisory): stale_pending_switch: verify fresh model evidence with seat-lock seat %s or send_to_tty --read"
                      % target.pid)
    if target.mode_mismatch and not re.search(r"--sandbox\b|restricted mode authorized|approval_policy:\s*on-request|--permission-mode\b", brief, re.I):
        return True, "seat lock (advisory): unconfigured interactive mode. Verify the worker's authorized mode or document the restriction."
    if status != "violation":
        return True, ("seat lock: %s: %s" % (status, text)) if status != "ok" else ""
    reason = "seat lock (advisory): dispatch to %s (%s): %s. See %s" % (target.label(), target.seat, text, RULE_DOC)
    log_decision(sender.kind, sender_pid, sender.name, "gate-warn", reason[:200])
    return True, reason


def cmd_gate(argv):
    try:
        allow, text = gate(int(argv[0]), int(argv[1]), message=argv[2] if len(argv)>2 else "")
    except BaseException:
        return 0                                      # the gate never breaks the bridge
    if text:
        sys.stderr.write(text + "\n")
    return 0 if allow else 2


def worker_verdict(tiers, session, team):
    if session.seat_conflict:
        return "violation", session.seat_conflict
    if session.tier_source == "stale_pending_switch":
        return "unknown", "stale_pending_switch"
    return tier_verdict(tiers, session.kind, session.seat, session.tier, normals_for(tiers, session, team))


def survey(tiers=None):
    tiers = tiers or Tiers()
    rows = recent(read_log())
    sessions = {pid: Session(pid, kind) for pid, kind in all_agents()}
    managers = [s for s in sessions.values() if s.seat == "manager"]
    boss = {}
    for m in managers:
        for pid in team_of(rows, m.pid):
            if pid in sessions and pid != m.pid:
                boss.setdefault(pid, m)
    out, findings = [], []
    for pid in sorted(sessions):
        s = sessions[pid]
        s.load_tier(tiers, rows)
        m = boss.get(pid)
        team = [sessions[p] for p in team_of(rows, m.pid) if p in sessions] if m else []
        status, text = worker_verdict(tiers, s, team)
        notes = ["mode: " + s.mode]
        if s.seat in EXECUTOR_SEATS and s.tier[0] in tiers.reserved.get(s.kind, ()):
            notes.append("on a model reserved for the manager's seat")
        if status == "violation":
            findings.append("%s: seated as %s, %s" % (s.label(), s.seat, text))
        if s.seat == "manager":
            for kid in _descendants(pid):
                if proc_comm(kid) in ("sleep", "watch"):
                    findings.append("%s: a manager with a timer running under it: %s (pid %d)"
                                    % (s.label(), " ".join(proc_cmdline(kid))[:60], kid))
            idle = [sessions[p].label() for p, _ in unassigned(rows, pid, team_of(rows, pid))
                    if eligible_idle(sessions.get(p))]
            if idle:
                notes.append("no order since their report: " + ", ".join(idle))
        elif m is None and s.seat in EXECUTOR_SEATS:
            notes.append("no live manager has sent it an order")
        owed = owed_reports(rows, pid, lambda p: p in sessions and sessions[p].seat == "manager") if s.seat != "manager" else []
        if owed:
            notes.append("owes a report to " + ", ".join(sessions[p].label() for p, _ in owed))
        out.append({"pid": pid, "kind": s.kind, "name": s.name, "seat": s.seat or "-", "hybrid": s.hybrid,
                    "seat_source": s.seat_source, "model": s.model, "effort": s.effort, "tier": fmt_tier(s.tier),
                    "mode": s.mode, "seat_conflict": s.seat_conflict, "tier_source": s.tier_source, "state": s.state, "manager": m.label() if m else "",
                    "verdict": status, "verdict_text": text, "notes": notes})
    return out, findings


def wiring():
    """Which seat-lock hooks each brand's own settings name: {brand: {"tools": bool, "stop": bool}}. A hook that
    is not wired holds nothing; only the user wires Codex, and only the user takes a hook out."""
    def names(entries, script):
        return any(script in str(h.get("command", "")) for e in entries or [] if isinstance(e, dict)
                   for h in ([e] + list(e.get("hooks") or [])) if isinstance(h, dict))

    out = {}
    d = _read_json(os.path.join(CLAUDE_HOME, "settings.json"))
    hooks = d.get("hooks") if isinstance(d, dict) and isinstance(d.get("hooks"), dict) else {}
    out["claude"] = {"tools": names(hooks.get("PreToolUse"), "ai-management-seat-lock.sh"),
                     "stop": names(hooks.get("Stop"), "ai-management-seat-lock.sh")}
    d = _read_json(os.path.join(AGY_CFG, "hooks.json"))
    mine = d.get("ai-management-seat-lock") if isinstance(d, dict) else None
    mine = mine if isinstance(mine, dict) and mine.get("enabled", True) is not False else {}
    out["agy"] = {"tools": names(mine.get("PreToolUse"), "ai-management-seat-lock.sh"),
                  "stop": names(mine.get("Stop"), "ai-management-seat-lock.sh")}
    d = _read_json(os.path.join(CODEX_HOME, "hooks.json"))
    hooks = d.get("hooks") if isinstance(d, dict) and isinstance(d.get("hooks"), dict) else {}
    out["codex"] = {"tools": names(hooks.get("PreToolUse"), "codex-seat-lock.sh"),
                    "stop": names(hooks.get("Stop"), "codex-seat-lock.sh")}
    return out


def fmt_wiring(w):
    label = {"claude": "Claude Code", "agy": "agy", "codex": "Codex"}
    return "; ".join("%s: tools %s, stop %s" % (label[b], "wired" if w[b]["tools"] else "NOT WIRED",
                                                 "wired" if w[b]["stop"] else "NOT WIRED") for b in ("claude", "agy", "codex"))


def _descendants(pid):
    kids, todo = [], [pid]
    if not LINUX:
        return kids
    children = {}
    for d in os.listdir("/proc"):
        if d.isdigit():
            children.setdefault(proc_stat(int(d))[0], []).append(int(d))
    while todo:
        for k in children.get(todo.pop(), []):
            kids.append(k)
            todo.append(k)
    return kids


def agy_version():
    """The version agy prints, or "" when agy is not installed or prints nothing."""
    try:
        out = subprocess.run(["agy", "--version"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return ""
    return (out.strip().splitlines() or [""])[0].strip()


def agy_proof_finding(w=None, version=None):
    """A finding when agy's tool hook is wired and no passed proof covers the hook script and the agy that run now
    (agy/hooks/seat-lock/prove-agy-seat-lock-hook.sh writes ~/.ai-management/seat-lock/proved-agy.json). An agy
    update can change how agy reads a hook's answer: on 2026-12-06 an answer agy read as a refusal stopped every
    command of every agy session."""
    w = w or wiring()
    if not w["agy"]["tools"]:
        return None
    hook = os.path.join(AGY_CFG, "hooks", "ai-management-seat-lock.sh")
    rec = _read_json(os.path.join(STATE_DIR, "proved-agy.json"))
    rec = rec if isinstance(rec, dict) else {}
    version = agy_version() if version is None else version
    try:
        sha = hashlib.sha256(open(hook, "rb").read()).hexdigest()
    except OSError:
        sha = ""
    if version and sha and rec.get("agy_version") == version and rec.get("hook_sha256") == sha:
        return None
    return ("agy: the tool hook is wired, and no passed proof covers it now (proved: %s; running: agy %s, hook script "
            "%s). Run agy/hooks/seat-lock/prove-agy-seat-lock-hook.sh; if it does not pass, the user takes the "
            "PreToolUse part of \"ai-management-seat-lock\" out of %s"
            % ("agy %s, hook script %s" % (rec.get("agy_version"), str(rec.get("hook_sha256"))[:12]) if rec else "never",
               version or "?", sha[:12] or "missing", os.path.join(AGY_CFG, "hooks.json")))


def cmd_check(argv):
    with _codex_snapshot_scope():
        rows, findings = survey()
    note = agy_proof_finding()
    if note:
        findings.append(note)
    if "--json" in argv:
        print(json.dumps({"sessions": rows, "findings": findings, "wiring": wiring()}, indent=1))
        return 1 if findings else 0
    print("%-13s %-26s %-9s %-22s %s" % ("SESSION", "NAME", "SEAT", "TIER", "TIER LOCK"))
    for r in rows:
        seat = r["seat"] + ("+dirty" if r["hybrid"] else "")
        lock = {"n/a": "-", "ok": "ok: " + r["verdict_text"], "violation": "BROKEN: " + r["verdict_text"],
                "unknown": "not checked: " + r["verdict_text"], "no-reference": "not checked: " + r["verdict_text"]}[r["verdict"]]
        print("%-13s %-26s %-9s %-22s %s" % ("%s:%d" % (r["kind"], r["pid"]), r["name"][:26], seat, r["tier"][:22], lock))
        for note in r["notes"]:
            print("%-13s   note: %s" % ("", note))
    print()
    print("hooks: " + fmt_wiring(wiring()))
    if findings:
        print("%d lock(s) broken:" % len(findings))
        for f in findings:
            print("  - " + f)
        return 1
    print("no lock broken (%d live session(s))" % len(rows))
    return 0


def cmd_seat(argv):
    pid = int(argv[0])
    s = Session(pid)
    tiers = Tiers()
    s.load_tier(tiers)
    status, reason = worker_verdict(tiers, s, [])
    print("%s  seat=%s%s (from %s)  title=%r  registered=%r  tier=%s (%s; from %s)  state=%s"
          % (s.label(), s.seat or "-", "+dirty" if s.hybrid else "", s.seat_source or "-", s.title, s.reg,
             fmt_tier(s.tier), s.model or "-", s.tier_source or "-", s.state or "-"))
    print("mode=%s verdict=%s %s" % (s.mode, status, reason))
    return 0


def cmd_classify(argv):
    words = re.findall(r"[a-z]+", argv[0].lower())
    seat = "manager" if "manager" in words else (words[0] if words else None)
    hybrid = "dirty" in words
    try:
        found = analyse(argv[1])
    except Parse as e:
        print("cannot be read (%s): let through" % e)
        return 0
    print("timer: %s\nlabour: %s" % (found["timer"] or "-", found["labour"] or "-"))
    reason = decide_command(seat, hybrid, "<%s>" % argv[0], argv[1])
    print("decision for %s: %s" % (argv[0], "REFUSED" if reason else "allowed"))
    return 0


# ---------------------------------------------------------------------------------------------------------------
# 11. Self-test
# ---------------------------------------------------------------------------------------------------------------

def selftest():
    fails = []

    def eq(what, got, want):
        if got != want:
            fails.append("%s: got %r, wanted %r" % (what, got, want))

    # seats
    for name, want in [
        ("e1 Committee", ("manager", False)), ("AI management MoC", ("manager", False)),
        ("e1 moc", ("manager", False)), ("MoC+Dirty", ("manager", True)),
        ("Workflow Member of Committee", ("manager", False)), ("mock test", (None, False)),
        ("Router+Dirty", ("manager", True)), ("odl-manager", ("manager", False)),
        ("e2 viz planner", ("manager", False)), ("CEO", ("manager", False)), ("cto office", ("manager", False)),
        ("Committee+dirty e1", ("manager", True)), ("e1 audit", ("audit", False)), ("Auditor-2", ("audit", False)),
        ("odl-runner", ("runner", False)), ("vessel executor", ("executor", False)), ("vessel-exec-4", ("executor", False)),
        ("odl-prep", ("executor", False)), ("ingot-tree", ("executor", False)), ("AI-management", (None, False)),
        ("managers meeting", (None, False)), ("e2 viz review", (None, False)), ("execute plan", (None, False)),
        ("dirty", (None, False)), ("", (None, False)), (None, (None, False)), ("audit runner", ("audit", False)),
        ("Planner audit", ("manager", False)),
    ]:
        eq("seat_of_name(%r)" % name, seat_of_name(name), want)
    eq("resolve: title wins", resolve_seat("e1 Committee", "e1-exec"), ("manager", False, "title"))
    eq("resolve: registered executor", resolve_seat("", "odl-runner"), ("runner", False, "registered name"))
    eq("resolve: a registered manager name is no designation", resolve_seat("", "odl-manager"), (None, False, ""))
    eq("resolve: a registered moc name is no designation", resolve_seat("", "odl-moc"), (None, False, ""))
    eq("resolve: derived title without marker", resolve_seat("fix the bug", ""), (None, False, ""))

    # commands
    def verdict(cmd, hybrid=False):
        r = decide_command("manager", hybrid, "T", cmd)
        return None if r is None else ("timer" if "no timer" in r else "labour")

    for cmd, want in [
        ("git status", None), ("git commit -m \"make the build faster\"", None), ("echo make", None),
        ("grep -rn make .", None), ("cat Makefile | head", None), ("ls; git log --oneline | head -3", None),
        ("/usr/bin/python3 -I -B general/tools/handover-lint/check_spec.py --rules", None),
        ("python3 -c 'import time; print(1)'", None), ("sleep 30", None), ("sleep 59", None), ("sleep 0.5", None),
        ("sleep 60", "timer"), ("sleep 30; sleep 30", "timer"), ("sleep 1m", "timer"), ("sleep 2h", "timer"),
        ("sleep 5 && git status", None), ("sleep $N", None),
        ("while true; do git status; sleep 5; done", "timer"),
        ("until [ -f done.flag ]; do sleep 2; done", "timer"),
        ("for i in 1 2 3; do echo $i; sleep 1; done", "timer"),
        ("for i in 1 2 3; do echo $i; done", None), ("for f in *.md; do wc -l \"$f\"; done; sleep 10", None),
        ("watch -n 5 ls", "timer"), ("crontab -l", None), ("crontab -e", "timer"), ("crontab jobs.txt", "timer"),
        ("echo 'x' | at now + 5 minutes", "timer"), ("systemd-run --on-active=300 /bin/true", "timer"),
        ("make", "labour"), ("make -j8 all", "labour"), ("cd build && make", "labour"), ("FOO=1 make", "labour"),
        ("make --version", None), ("make -n", None), ("sudo -u bob make install", "labour"),
        ("timeout 30 make", "labour"), ("env CC=gcc make", "labour"), ("bash -c \"cd x && make all\"", "labour"),
        ("bash -lc 'ninja -C out'", "labour"), ("x=$(make 2>&1)", "labour"), ("echo `make`", "labour"),
        ("cmake --build build", "labour"), ("cargo build --release", "labour"), ("cargo --version", None),
        ("cargo tree", None), ("npm install", "labour"), ("npm run build", "labour"), ("npm view react", None),
        ("pip install numpy", "labour"), ("pip list", None), ("pip show numpy", None),
        ("python3 -m pip install -U x", "labour"), ("python3 -m pip list", None), ("python3 -m pytest -q", "labour"),
        ("pytest tests/test_x.py", "labour"), ("conda install -y scipy", "labour"), ("conda list", None),
        ("sudo apt-get install -y jq", "labour"), ("apt list --installed", None), ("docker build -t x .", "labour"),
        ("docker ps", None), ("python3 tools/run_logged.py -- ./job.sh", "labour"), ("bash tools/all_in_one.sh", "labour"),
        ("./all_in_one.sh status", None), ("tools/download_wrapper.sh", "labour"), ("tools/download_wrapper.sh status", None),
        ("python3 pipe.py --chunks 8", "labour"), ("colab exec -s x 'print(1)'", "labour"), ("colab ls", None),
        ("colab --help", None), ("colab stop -s x", None), ("colab ssh -s x", "labour"), ("colab usage", None),
        ("colab-acct lottery --gpus A100,L4", "labour"), ("colab-acct probe", None), ("colab-acct list", None),
        ("colab-drive-fetch run m.json", "labour"), ("colab-drive-fetch status m.json", None),
        ("gcp-cpu-ctl up w c4d-highcpu-32", "labour"), ("gcp-cpu-ctl probe asia-southeast1", None),
        ("gcp-cpu-ctl quotas asia-southeast1", None), ("gcp-cpu-ctl status", None), ("gcp-cpu-ctl down w", None),
        ("nohup python3 x.py > log 2>&1 &", "labour"), ("python3 long.py &", "labour"), ("setsid ./job.sh", "labour"),
        ("git push 2>&1 | tail -3", None), ("git fetch && git status", None), ("ls > out.txt 2>&1", None),
        ("tmux new-session -d -s w 'make'", "labour"), ("tmux ls", None), ("screen -dmS w ./job.sh", "labour"),
        ("cat <<'EOF' > notes.md\nrun make and then sleep 600\nEOF", None),
        ("cat <<EOF | tee a.txt\nmake\nEOF\nmake", "labour"),
        ("git commit -m \"$(cat <<'EOF'\nfix: make it work\n\nwhile true; do sleep 1; done\nEOF\n)\"", None),
        ("echo \"unbalanced", None), ("", None), ("   ", None), ("# make all", None), ("ls # make", None),
        ("/home/rog/AI-management/general/tools/agent-bridge/send_to_tty.sh odl-runner \"make all, then report\"", None),
        ("gcc --version", None), ("gcc -O2 a.c", "labour"), ("go test ./...", "labour"), ("go version", None),
        ("uv pip install x", "labour"), ("xargs -n1 make < list", "labour"),
        ("/usr/bin/time -v python3 -m unittest discover -s tests", "labour"),
        ("/usr/bin/time -f '%e' -o t.log pytest -q", "labour"),
        ("/usr/bin/time --format=%e --output=t.log make", "labour"),
        ("time -p python3 -m unittest", "labour"),
        ("time FOO=1 make", "labour"),
        ("/usr/bin/time -v sleep 60", "timer"),
        ("/usr/bin/time -v git status", None),
    ]:
        eq("command %r" % cmd, verdict(cmd), want)
    eq("hybrid: labour allowed", verdict("make -j8", hybrid=True), None)
    eq("hybrid: background allowed", verdict("python3 x.py &", hybrid=True), None)
    eq("hybrid: timer still refused", verdict("sleep 600", hybrid=True), "timer")
    eq("hybrid: loop still refused", verdict("while :; do sleep 9; done", hybrid=True), "timer")
    for seat in (None, "executor", "audit", "runner"):
        eq("seat %s: nothing refused" % seat, decide_command(seat, False, "T", "sleep 600; make; while :; do sleep 1; done"), None)

    # Claude Code tools
    def cl(tool, ti, seat="manager", hybrid=False):
        r = decide_claude_tool(seat, hybrid, "T", tool, ti)
        return None if r is None else ("timer" if "no timer" in r else "labour")

    for tool, ti, want in [
        ("ScheduleWakeup", {"delaySeconds": 600, "prompt": "x"}, "timer"), ("ScheduleWakeup", {"stop": True}, None),
        ("ScheduleWakeup", {"stop": "true"}, "timer"), ("CronCreate", {"cron": "*/5 * * * *"}, "timer"),
        ("CronDelete", {"id": "x"}, None), ("CronList", {}, None), ("Skill", {"skill": "loop"}, "timer"),
        ("Skill", {"skill": "/loop", "args": "5m x"}, "timer"), ("Skill", {"skill": "schedule"}, "timer"),
        ("Skill", {"skill": "planner-rules"}, None), ("Skill", {"skill": "x:schedule"}, "timer"), ("Skill", {}, None),
        ("Monitor", {"command": "tail -f x"}, "timer"), ("RemoteTrigger", {"action": "create"}, "timer"),
        ("RemoteTrigger", {"action": "list"}, None), ("RemoteTrigger", {"action": "run"}, "timer"),
        ("Bash", {"command": "git status"}, None), ("Bash", {"command": "make"}, "labour"),
        ("Bash", {"command": "git status", "run_in_background": True}, "labour"),
        ("Bash", {"command": "python3 analysis.py", "timeout": 600000}, "labour"),
        ("Bash", {"command": "python3 analysis.py", "timeout": 120000}, None),
        ("Bash", {"command": "python3 analysis.py"}, None), ("Bash", {"command": "git push", "timeout": 300000}, None),
        ("Bash", {"command": "cd r && git push 2>&1 | tail -2", "timeout": 300000}, None),
        ("Bash", {"command": "python3 user_words.py /work/p", "timeout": 300000}, None),
        ("Bash", {"command": "python3 changed_paths.py . --base HEAD~1", "timeout": 300000}, None),
        ("Bash", {"command": "git push && ./job.sh", "timeout": 300000}, "labour"),
        ("Bash", {"command": "sleep 300"}, "timer"), ("Bash", {}, None), ("Bash", None, None),
        ("Bash", {"command": "x", "timeout": "abc"}, None), ("Read", {"file_path": "/x"}, None),
        ("Edit", {"file_path": "/x"}, None), ("Workflow", {"script": "x"}, None), ("Agent", {"prompt": "make"}, None),
    ]:
        eq("claude %s %r" % (tool, ti), cl(tool, ti), want)
    eq("claude hybrid Monitor", cl("Monitor", {"command": "x"}, hybrid=True), None)
    eq("claude hybrid background", cl("Bash", {"command": "make", "run_in_background": True}, hybrid=True), None)
    eq("claude hybrid long", cl("Bash", {"command": "python3 a.py", "timeout": 600000}, hybrid=True), None)
    eq("claude hybrid ScheduleWakeup", cl("ScheduleWakeup", {"delaySeconds": 60}, hybrid=True), "timer")
    eq("claude hybrid CronCreate", cl("CronCreate", {}, hybrid=True), "timer")
    for seat in (None, "executor", "audit", "runner"):
        for tool, ti in [("ScheduleWakeup", {"delaySeconds": 60}), ("CronCreate", {}), ("Monitor", {}),
                         ("Bash", {"command": "make; sleep 900", "run_in_background": True, "timeout": 600000})]:
            eq("claude seat %s %s" % (seat, tool), cl(tool, ti, seat=seat), None)

    # agy and Codex tools
    def ag(tool, args, seat="manager", hybrid=False):
        r = decide_agy_tool(seat, hybrid, "T", tool, args)
        return None if r is None else ("timer" if "no timer" in r else "labour")

    eq("agy schedule", ag("schedule", {"DurationSeconds": 300, "Prompt": "check"}), "timer")
    eq("agy schedule short", ag("schedule", {"DurationSeconds": 30}), None)
    eq("agy schedule no duration", ag("schedule", {"TimerCondition": "x"}), "timer")
    eq("agy schedule edge 60", ag("schedule", {"DurationSeconds": 60}), "timer")
    eq("agy schedule edge 59.9", ag("schedule", {"DurationSeconds": 59.9}), None)
    eq("agy run make", ag("run_command", {"CommandLine": "cd b && make -j4", "WaitMsBeforeAsync": 500}), "labour")
    eq("agy run git", ag("run_command", {"CommandLine": "git status"}), None)
    eq("agy run loop", ag("run_command", {"CommandLine": "while true; do sleep 30; done"}), "timer")
    eq("agy read_file", ag("read_file", {"Path": "Makefile"}), None)
    eq("agy executor schedule", ag("schedule", {"DurationSeconds": 900}, seat="executor"), None)
    eq("agy runner make", ag("run_command", {"CommandLine": "make"}, seat="runner"), None)
    eq("agy hybrid make", ag("run_command", {"CommandLine": "make"}, hybrid=True), None)
    eq("agy hybrid schedule", ag("schedule", {"DurationSeconds": 900}, hybrid=True), "timer")
    eq("agy args None", ag("run_command", None), None)

    def cx(tool, ti, seat="manager", hybrid=False):
        r = decide_codex_tool(seat, hybrid, "T", tool, ti)
        return None if r is None else ("timer" if "no timer" in r else "labour")

    js = 'await Promise.allSettled([tools.exec_command({cmd:"cat a.md"}),tools.exec_command({cmd:"cd b && make -j2"})])'
    eq("codex commands", codex_commands(js), ["cat a.md", "cd b && make -j2"])
    eq("codex js escape", codex_commands('tools.exec_command({cmd:"echo \\"make\\""})'), ['echo "make"'])
    eq("codex exec js make", cx("exec", js), "labour")
    eq("codex exec js cat", cx("exec", 'await tools.exec_command({cmd:"cat a.md"})'), None)
    eq("codex exec dict input", cx("exec", {"input": js}), "labour")
    eq("codex shell cmd", cx("shell", {"cmd": "make"}), "labour")
    eq("codex shell list", cx("shell", {"command": ["bash", "-lc", "sleep 600"]}), "timer")
    eq("codex shell argv", cx("shell", {"command": ["git", "status"]}), None)
    eq("codex plain string", cx("exec", "pytest -q"), "labour")
    eq("codex sleep 60 s", cx("sleep", {"duration_ms": 60000}), "timer")
    eq("codex sleep 59 s", cx("sleep", {"duration_ms": 59999}), None)
    eq("codex sleep bad", cx("sleep", {"duration_ms": "x"}), None)
    eq("codex sleep executor", cx("sleep", {"duration_ms": 900000}, seat="executor"), None)
    eq("codex apply_patch", cx("apply_patch", "*** Begin Patch\n+make\n"), None)
    eq("codex hybrid make", cx("exec", js, hybrid=True), None)
    eq("codex wait", cx("wait", {"cell_id": "g2:10"}), None)

    # tiers
    table = ("agy model hydrogen 1\nagy model neon 2\nagy model carbon 3\n"
             "agy effort low 1\nagy effort medium 2\nagy effort high 3\nagy effort xhigh 4\nagy effort max 5\n"
             "agy normal hydrogen high\nagy reserved orchestrator -\n"
             "claude model haiku 1\nclaude model sonnet 2\nclaude model opus 3\nclaude model fable 4\n"
             "claude effort low 1\nclaude effort medium 2\nclaude effort high 3\nclaude effort xhigh 4\nclaude effort max 5\n"
             "codex effort low 1\ncodex effort medium 2\ncodex effort high 3\n# a comment\n\n")
    T = Tiers(text=table)
    eq("parse agy id", T.parse("agy", "gemini-4-neon-high"), ("neon", "high"))
    eq("parse agy display", T.parse("agy", "Gemini 4 Hydrogen (High)"), ("hydrogen", "high"))
    eq("parse agy display + effort", T.parse("agy", "Gemini 4 Carbon", "xhigh"), ("carbon", "xhigh"))
    eq("parse agy orchestrator", T.parse("agy", "gemini-pro-orchestrator-neon"), ("orchestrator", None))
    eq("parse agy orchestrator bare", T.parse("agy", "Orchestrator"), ("orchestrator", None))
    eq("parse claude", T.parse("claude", "claude-opus-5-5", "high"), ("opus", "high"))
    eq("parse claude no effort", T.parse("claude", "claude-fable-5-2"), ("fable", None))
    eq("parse codex", T.parse("codex", "gpt-6.2-sol", "medium"), ("gpt-6.2-sol", "medium"))
    eq("parse codex suffix", T.parse("codex", "gpt-6.2-sol-high"), ("gpt-6.2-sol", "high"))
    eq("parse empty", T.parse("agy", ""), (None, None))
    eq("cmp model up", T.compare("agy", ("neon", "medium"), ("hydrogen", "high")), 1)
    eq("cmp model down", T.compare("agy", ("hydrogen", "max"), ("neon", "low")), -1)
    eq("cmp effort", T.compare("agy", ("hydrogen", "medium"), ("hydrogen", "high")), -1)
    eq("cmp equal", T.compare("agy", ("hydrogen", "high"), ("hydrogen", "high")), 0)
    eq("cmp unknown model", T.compare("agy", ("claude", "high"), ("hydrogen", "high")), None)
    eq("cmp unknown effort", T.compare("agy", ("hydrogen", None), ("hydrogen", "high")), None)
    eq("cmp other model decides without effort", T.compare("agy", ("carbon", None), ("hydrogen", "high")), 1)
    eq("cmp codex same model", T.compare("codex", ("gpt-6.2-sol", "high"), ("gpt-6.2-sol", "medium")), 1)
    eq("cmp codex other model", T.compare("codex", ("gpt-6.2-sol", "high"), ("gpt-6-luna", "medium")), None)
    eq("cmp none", T.compare("agy", (None, None), ("hydrogen", "high")), None)
    n = [T.normal["agy"]]
    for seat, tier, want in [
        ("audit", ("neon", "high"), "ok"), ("audit", ("neon", "low"), "violation"), ("audit", ("hydrogen", "xhigh"), "ok"),
        ("audit", ("hydrogen", "high"), "violation"), ("audit", ("hydrogen", "medium"), "violation"),
        ("audit", ("carbon", None), "ok"), ("audit", ("hydrogen", None), "unknown"), ("audit", (None, None), "unknown"),
        ("runner", ("hydrogen", "medium"), "ok"), ("runner", ("hydrogen", "low"), "ok"),
        ("runner", ("hydrogen", "high"), "violation"), ("runner", ("hydrogen", "max"), "violation"),
        ("runner", ("neon", "low"), "violation"), ("runner", ("claude", "low"), "unknown"),
        ("executor", ("carbon", "high"), "violation"), ("manager", ("hydrogen", "low"), "n/a"), (None, ("neon", "high"), "n/a"),
    ]:
        eq("verdict %s %s" % (seat, tier), tier_verdict(T, "agy", seat, tier, n)[0], want)
    eq("verdict no reference", tier_verdict(T, "claude", "audit", ("fable", "max"), [])[0], "no-reference")
    eq("verdict relative ok", tier_verdict(T, "claude", "audit", ("fable", "high"), [("opus", "high"), ("opus", "max")])[0], "ok")
    eq("verdict relative: above one, equal to the other",
       tier_verdict(T, "claude", "audit", ("opus", "max"), [("opus", "high"), ("opus", "max")])[0], "violation")
    eq("verdict relative runner", tier_verdict(T, "claude", "runner", ("sonnet", "max"), [("opus", "low")])[0], "ok")
    eq("verdict codex same model", tier_verdict(T, "codex", "audit", ("gpt-6.2-sol", "high"), [("gpt-6.2-sol", "medium")])[0], "ok")
    eq("verdict codex other model", tier_verdict(T, "codex", "audit", ("gpt-6.2-sol", "high"), [("gpt-6-luna", "low")])[0], "unknown")
    try:
        Tiers(text="agy model hydrogen\n")
        fails.append("a short line of seat-tiers.tsv was accepted")
    except ValueError:
        pass
    try:
        real = Tiers()
        for brand in ("agy", "claude", "codex"):
            if not real.effort.get(brand):
                fails.append("seat-tiers.tsv has no effort order for %s" % brand)
        if real.normal.get("agy") != ("helium", "high"):
            fails.append("seat-tiers.tsv: agy's normal tier is %r" % (real.normal.get("agy"),))
        eq("real table: neon-high audit", tier_verdict(real, "agy", "audit", real.parse("agy", "gemini-4-neon-high"), [real.normal["agy"]])[0], "ok")
        eq("real table: helium-xhigh audit", tier_verdict(real, "agy", "audit", real.parse("agy", "gemini-helium-xhigh"), [real.normal["agy"]])[0], "ok")
        eq("real table: helium-high executor", tier_verdict(real, "agy", "executor", real.parse("agy", "gemini-helium-high"), [real.normal["agy"]])[0], "ok")
        eq("real table: helium-high runner violation", tier_verdict(real, "agy", "runner", real.parse("agy", "gemini-helium-high"), [real.normal["agy"]])[0], "violation")
        eq("real table: helium-high audit violation", tier_verdict(real, "agy", "audit", real.parse("agy", "gemini-helium-high"), [real.normal["agy"]])[0], "violation")
        eq("real table: helium-xhigh executor violation", tier_verdict(real, "agy", "executor", real.parse("agy", "gemini-helium-xhigh"), [real.normal["agy"]])[0], "violation")
        eq("real table: helium-medium runner", tier_verdict(real, "agy", "runner", real.parse("agy", "gemini-helium-medium"), [real.normal["agy"]])[0], "ok")
        eq("real table: hydrogen-high executor", tier_verdict(real, "agy", "executor", real.parse("agy", "gemini-4-hydrogen-high"), [real.normal["agy"]])[0], "ok")
        eq("real table: hydrogen-high runner", tier_verdict(real, "agy", "runner", real.parse("agy", "gemini-4-hydrogen-high"), [real.normal["agy"]])[0], "ok")
        eq("real table: hydrogen-high audit violation", tier_verdict(real, "agy", "audit", real.parse("agy", "gemini-4-hydrogen-high"), [real.normal["agy"]])[0], "violation")
        eq("real table: hydrogen-medium runner", tier_verdict(real, "agy", "runner", real.parse("agy", "gemini-4-hydrogen-medium"), [real.normal["agy"]])[0], "ok")
    except (OSError, ValueError) as e:
        fails.append("seat-tiers.tsv: %s" % e)

    eq("manager direct queue", bool(decide_codex_tool("manager", True, "m", "shell", "codex queue --thread t")), True)
    eq("queue help", decide_codex_tool("manager", False, "m", "shell", "codex queue --help"), None)
    # the bridge log
    log = "\n".join([
        "2026-12-06 10:00:00 from=claude:100(pid 100) target=agy:200 -> pid=200 tty=pts/2 submit=0 result=sent to /dev/pts/2 (windows terminal) msg=[from claude:100] order 1",
        "2026-12-06 10:05:00 from=agy:200(pid 200) target=claude:100 -> pid=100 tty=pts/1 submit=1 result=sent+enter to /dev/pts/1 (windows terminal) msg=[from agy:200] done 1",
        "2026-12-06 10:06:00 from=claude:100(pid 100) target=e1 audit -> pid=300 tty=pts/3 submit=0 result=sent to /dev/pts/3 msg=[from claude:100] audit 1",
        "2026-12-06 10:07:00 from=agy:300(pid 300) target=claude:100 -> pid=100 tty=pts/1 result=read 32 lines from /dev/pts/1 (via wt)",
        "2026-12-06 10:08:00 from=claude:100(pid 100) target=agy:400 -> pid=400 tty=pts/4 submit=0 result=sent to /dev/pts/4 msg=/model gemini-4-neon-high",
        "2026-12-06 10:09:00 from=user@pts/9(pid -) target=agy:200 -> pid=200 tty=pts/2 submit=0 result=sent to /dev/pts/2 msg=[PIPELINE] done",
        "2026-12-06 10:10:00 from=claude:100(pid 100) target=agy:500 -> pid=500 tty=pts/5 submit=0 result=not sent: target not at its prompt msg=[from claude:100] order x",
        "2026-12-06 10:11:00 from=odl-manager(pid 600) target=agy:200 -> pid=200 tty=pts/2 submit=0 [rerouted] result=sent to /dev/pts/2 msg=[from odl-manager] order from another manager",
        "garbage line",
    ])
    rows = parse_log(log)
    eq("log rows", [(r[2], r[3], r[4]) for r in rows],
       [(100, 200, "order"), (200, 100, "order"), (100, 300, "order"), (300, 100, "read"), (100, 400, "raw"),
        (100, 500, "failed"), (600, 200, "order")])
    eq("team of 100", team_of(rows, 100), [200, 300])
    eq("team of 600", team_of(rows, 600), [200])
    eq("unassigned of 100", [p for p, _ in unassigned(rows, 100, team_of(rows, 100))], [200])
    live = lambda p: p in (100, 600)
    eq("owed by 300", [m for m, _ in owed_reports(rows, 300, live)], [100])
    eq("owed by 200: reported to 100, owes 600", [m for m, _ in owed_reports(rows, 200, live)], [600])
    eq("owed by 200 when 600 is gone", [m for m, _ in owed_reports(rows, 200, lambda p: p == 100)], [])
    eq("owed by 400: a raw line is no order", owed_reports(rows, 400, live), [])
    eq("owed by 500: an unsent line is no order", owed_reports(rows, 500, live), [])
    eq("owed by a stranger", owed_reports(rows, 999, live), [])
    eq("empty log", (parse_log(""), team_of([], 1), unassigned([], 1, []), owed_reports([], 1, live)), ([], [], [], []))
    noon = time.mktime(time.strptime("2026-12-06 12:00:00", "%Y-%m-%d %H:%M:%S"))
    eq("recent: all rows two hours later", len(recent(rows, now=noon)), len(rows))
    eq("recent: none a day and an hour later", recent(rows, now=noon + 23.5 * 3600), [])
    eq("recent: the edge", [r[1][11:16] for r in recent(rows, now=noon + 22 * 3600 + 6 * 60)], ["10:06", "10:07", "10:08", "10:10", "10:11"])

    # stop decisions and hooks, in a world of their own
    import tempfile
    global STATE_DIR, CODEX_HOME, CLAUDE_HOME, AGY_CFG
    keep = STATE_DIR
    with tempfile.TemporaryDirectory() as tmp:
        STATE_DIR = tmp

        Fake = Named
        world = {100: Fake(100, "claude", "e1 Committee"), 200: Fake(200, "agy", "e1 executor", "idle"),
                 300: Fake(300, "agy", "e1 audit", "idle"), 600: Fake(600, "agy", "odl Committee")}
        eq("stop: a turn its own user started is left alone",
           stop_reason(world[300], world, rows, last_input="what is the GPU fan speed?"), None)
        r = stop_reason(world[300], world, rows, last_input="  [from e1 Committee (claude pid 100)] go on with step 2")
        eq("stop: audit owes a report", bool(r) and "e1 Committee" in r and "E32" in r, True)
        eq("stop: only once per order", stop_reason(world[300], world, rows), None)
        eq("stop: manager is exempt from Stop idle lock", stop_reason(world[100], world, rows), None)
        world[200].state = "working"
        STATE_DIR = os.path.join(tmp, "b")
        eq("stop: a working executor is not idle", stop_reason(world[100], world, rows), None)
        eq("stop: executor owes the other manager (last input unknown)", bool(stop_reason(world[200], world, rows)), True)
        STATE_DIR = os.path.join(tmp, "c")
        eq("stop: manager stays exempt whoever started its turn",
           stop_reason(world[100], {**world, 200: Fake(200, "agy", "e1 executor", "idle")}, rows, last_input="hello"), None)
        t0 = time.mktime(time.strptime("2026-12-06 14:23:42", "%Y-%m-%d %H:%M:%S"))
        eq("when: today, another day, the edges of the day",
           [when(x, t0) for x in ("2026-12-06 13:06:00", "2026-12-05 16:32:10", "2026-12-06 00:00:00", "2026-12-05 23:59:59")],
           ["13:06", "16:32 on 2026-12-05", "00:00", "23:59 on 2026-12-05"])
        eq("from_bridge", [from_bridge(x) for x in (None, "", "hi", "[from a (agy pid 1)] x", "\n [from a] x", "see [from a]")],
           [None, False, False, True, True, False])
        tp = os.path.join(tmp, "t.jsonl")
        rows_c = [{"type": "user", "message": {"content": "[from e1 Committee (claude pid 100)] start step 1"}},
                  {"type": "assistant", "message": {"content": [{"type": "text", "text": "ok"}]}},
                  {"type": "user", "message": {"content": [{"type": "tool_result", "content": "x"}]}},
                  {"type": "user", "isMeta": True, "message": {"content": "meta"}},
                  {"type": "user", "message": {"content": "<system-reminder>x</system-reminder>"}},
                  {"type": "user", "message": {"content": "Stop hook feedback: go on"}}]
        with open(tp, "w") as f:
            f.write("\n".join(json.dumps(r) for r in rows_c) + "\nnot json\n")
        eq("claude last input: the bridge line, past tool results and notes", from_bridge(claude_last_input(tp)), True)
        with open(tp, "a") as f:
            f.write(json.dumps({"type": "user", "message": {"content": [{"type": "text", "text": "raise the fan to 80%"}]}}) + "\n")
        eq("claude last input: the user's own line", claude_last_input(tp), "raise the fan to 80%")
        eq("claude last input: no file", (claude_last_input(None), claude_last_input(os.path.join(tmp, "none"))), (None, None))
        keep_codex, CODEX_HOME = CODEX_HOME, os.path.join(tmp, "codex")
        os.makedirs(os.path.join(CODEX_HOME, "sessions", "2026", "12", "06"))
        rp = os.path.join(CODEX_HOME, "sessions", "2026", "12", "06", "rollout-2026-12-06T10-00-00-abc.jsonl")
        with open(rp, "w") as f:
            f.write("\n".join(json.dumps(r) for r in [
                {"type": "response_item", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "# AGENTS.md instructions"}]}},
                {"type": "response_item", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "[from CTO (codex pid 5)] run it"}]}},
                {"type": "response_item", "payload": {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": "ok"}]}},
                {"type": "response_item", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "<environment_context>x</environment_context>"}]}},
                {"type": "world_state"}]) + "\n")
        eq("codex last input", codex_last_input("abc"), "[from CTO (codex pid 5)] run it")
        eq("codex last input: no thread", (codex_last_input(""), codex_last_input("zzz")), (None, None))
        CODEX_HOME = keep_codex

        # agy_title falls back to agy_live title when history.jsonl rolled over
        orig_renames = globals().get("agy_renames")
        orig_live = globals().get("agy_live")
        orig_conv = globals().get("agy_conv")
        try:
            globals()["agy_renames"] = lambda: ({}, set())
            globals()["agy_conv"] = lambda p: "1b6d95d5-ce13-4a4c-9728-a90c426e141c"
            globals()["agy_live"] = lambda p: {"title": "ai safety MoC-T"}
            eq("agy_title: live fallback after history rollover", agy_title(1262), "ai safety MoC-T")
            globals()["agy_live"] = lambda p: {"title": "New Conversation"}
            eq("agy_title: ignores New Conversation", agy_title(1262), "")
            globals()["agy_live"] = lambda p: {"title": "Untitled"}
            eq("agy_title: ignores Untitled", agy_title(1262), "")
        finally:
            globals()["agy_renames"] = orig_renames
            globals()["agy_live"] = orig_live
            globals()["agy_conv"] = orig_conv
        eq("no objection, per brand and event",
           [empty_answer(b, m) for b, m in (("agy", "pretool"), ("agy", "stop"), ("claude", "pretool"), ("claude", "stop"), ("codex", ""))],
           ["", "{}", "", "", ""])
        eq("agy: nothing but a real decision is printed for a tool call",
           [answer_text("agy", "pretool", o) for o in (None, {}, {"decision": ""}, {"decision": "deny"}, {"decision": "allow", "reason": "x"})],
           ["", "", "", "", ""])
        eq("agy: a refusal is printed whole", json.loads(answer_text("agy", "pretool", {"decision": "deny", "reason": "why"})),
           {"decision": "deny", "reason": "why"})
        # The agy wrapper passes on only a line that begins exactly like these two (its case patterns).
        eq("agy: the two lines the wrapper lets through",
           (answer_text("agy", "pretool", {"decision": "deny", "reason": "x"})[:33], answer_text("agy", "stop", {"decision": "continue", "reason": "x"})[:37]),
           ('{"decision": "deny", "reason": "x', '{"decision": "continue", "reason": "x'))
        eq("agy: stop", (answer_text("agy", "stop", None), json.loads(answer_text("agy", "stop", {"decision": "continue", "reason": "r"}))["decision"]),
           ("{}", "continue"))
        eq("claude: a refusal is printed, nothing otherwise",
           (answer_text("claude", "pretool", None), "deny" in answer_text("claude", "pretool", {"hookSpecificOutput": {"permissionDecision": "deny"}})),
           ("", True))
        keep_homes = (CLAUDE_HOME, AGY_CFG, CODEX_HOME)
        CLAUDE_HOME, AGY_CFG, CODEX_HOME = (os.path.join(tmp, "w", b) for b in ("claude", "agy", "codex"))
        eq("wiring: nothing installed", wiring(), {b: {"tools": False, "stop": False} for b in ("claude", "agy", "codex")})
        for d in (CLAUDE_HOME, AGY_CFG, CODEX_HOME):
            os.makedirs(d)
        _write_json(os.path.join(CLAUDE_HOME, "settings.json"), {"hooks": {
            "PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": '"$HOME/.claude/hooks/ai-management-seat-lock.sh" pretool'}]}],
            "Stop": [{"hooks": [{"type": "command", "command": "other.sh"}]}]}})
        _write_json(os.path.join(AGY_CFG, "hooks.json"), {"ai-management-seat-lock": {
            "Stop": [{"type": "command", "command": "/h/ai-management-seat-lock.sh stop"}]}})
        _write_json(os.path.join(CODEX_HOME, "hooks.json"), {"hooks": {
            "PreToolUse": [{"matcher": ".*", "hooks": [{"type": "command", "command": "/h/codex-seat-lock.sh"}]}],
            "Stop": [{"hooks": [{"type": "command", "command": "/h/codex-seat-lock.sh"}]}]}})
        eq("wiring: read per brand", wiring(), {"claude": {"tools": True, "stop": False}, "agy": {"tools": False, "stop": True},
                                                "codex": {"tools": True, "stop": True}})
        _write_json(os.path.join(AGY_CFG, "hooks.json"), {"ai-management-seat-lock": {"enabled": False,
            "Stop": [{"type": "command", "command": "/h/ai-management-seat-lock.sh stop"}]}})
        eq("wiring: a disabled agy hook is not wired", wiring()["agy"], {"tools": False, "stop": False})
        eq("wiring line", fmt_wiring({b: {"tools": b == "claude", "stop": True} for b in ("claude", "agy", "codex")}),
           "Claude Code: tools wired, stop wired; agy: tools NOT WIRED, stop wired; Codex: tools NOT WIRED, stop wired")
        # The proof's coverage: a finding only while agy's tool hook is wired and no proof covers the hook and the agy.
        keep_state, STATE_DIR = STATE_DIR, os.path.join(tmp, "proof-state")
        os.makedirs(os.path.join(AGY_CFG, "hooks"))
        os.makedirs(STATE_DIR)
        hook_path = os.path.join(AGY_CFG, "hooks", "ai-management-seat-lock.sh")
        with open(hook_path, "w") as f:
            f.write("#!/bin/bash\n")
        hook_sha = hashlib.sha256(b"#!/bin/bash\n").hexdigest()
        wired_t = {"claude": {"tools": True, "stop": True}, "agy": {"tools": True, "stop": True}, "codex": {"tools": False, "stop": False}}
        unwired_t = dict(wired_t, agy={"tools": False, "stop": True})
        eq("proof: agy's tool hook not wired, nothing to say", agy_proof_finding(unwired_t, "1.5.25"), None)
        f0 = agy_proof_finding(wired_t, "1.5.25")
        eq("proof: wired, never proved", bool(f0) and "proved: never" in f0 and "prove-agy-seat-lock-hook.sh" in f0, True)
        _write_json(os.path.join(STATE_DIR, "proved-agy.json"), {"agy_version": "1.5.25", "hook_sha256": hook_sha})
        eq("proof: wired and covered", agy_proof_finding(wired_t, "1.5.25"), None)
        f1 = agy_proof_finding(wired_t, "1.6.0")
        eq("proof: agy updated since the proof", bool(f1) and "running: agy 1.6.0" in f1 and "proved: agy 1.5.25" in f1, True)
        with open(hook_path, "a") as f:
            f.write("# changed\n")
        eq("proof: the hook script changed since the proof", bool(agy_proof_finding(wired_t, "1.5.25")), True)
        eq("proof: agy not installed counts as not covered", bool(agy_proof_finding(wired_t, "")), True)
        STATE_DIR = keep_state
        CLAUDE_HOME, AGY_CFG, CODEX_HOME = keep_homes
        eq("stop: a session with no orders", stop_reason(Fake(999, "claude", "notes"), world, rows), None)
        eq("stop: unknown pid", stop_reason(Fake(0, "claude", "e1 executor"), world, rows), None)
        m, e, u = Fake(100, "claude", "e1 Committee"), Fake(200, "claude", "e1 executor"), Fake(7, "claude", "notes")
        deny = hook_claude("pretool", {"tool_name": "CronCreate", "tool_input": {}}, me=m)
        eq("hook claude deny", (deny or {}).get("hookSpecificOutput", {}).get("permissionDecision"), "deny")
        eq("hook claude subagent", hook_claude("pretool", {"agent_id": "a1", "tool_name": "CronCreate", "tool_input": {}}, me=m), None)
        eq("hook claude executor", hook_claude("pretool", {"tool_name": "CronCreate", "tool_input": {}}, me=e), None)
        eq("hook claude unseated", hook_claude("pretool", {"tool_name": "Bash", "tool_input": {"command": "make"}}, me=u), None)
        eq("hook claude stop active", hook_claude("stop", {"stop_hook_active": True}, me=m), None)
        deny = hook_agy("pretool", {"toolCall": {"name": "schedule", "args": {"DurationSeconds": 600}}}, me=Fake(600, "agy", "odl Committee"))
        eq("hook agy deny", (deny or {}).get("decision"), "deny")
        eq("hook agy executor", hook_agy("pretool", {"toolCall": {"name": "schedule", "args": {"DurationSeconds": 600}}}, me=Fake(200, "agy", "e1 executor")), None)
        eq("hook agy stop continuing", hook_agy("stop", {"continuationActive": True}, me=Fake(300, "agy", "e1 audit")), None)
        eq("hook agy stop cancelled", hook_agy("stop", {"terminationReason": "USER_CANCELED"}, me=Fake(300, "agy", "e1 audit")), None)
        deny = hook_codex({"hook_event_name": "PreToolUse", "tool_name": "sleep", "tool_input": {"duration_ms": 600000}}, me=Fake(5, "codex", "CTO"))
        eq("hook codex deny", (deny or {}).get("hookSpecificOutput", {}).get("permissionDecision"), "deny")
        eq("hook codex other event", hook_codex({"hook_event_name": "SessionStart"}, me=Fake(5, "codex", "CTO")), None)

        # Phantom timer / wait Stop guard (all 5 real runner failure texts + negative checks)
        runner = Fake(25880, "agy", "vessel-remote-route-runner")
        for sample in (
            "Upload of zindi_v12_colab.tar.gz is in progress (5% done). Waiting 60s to check progress.",
            "Cell [3] is Executing (3m 9s) on A100 (Python 3). Scheduled a 180s check.",
            "Cell [3] is Executing (8m 4s) on A100 (Python 3); scheduled a 45s check.",
            "NVIDIA L4 started files.upload() (UPLOAD_TRIGGERED: true). Scheduled a 60s check.",
            "Tesla T4 is at 91% done. Scheduled a 90s wakeup to launch Model 1 + Model 2.",
        ):
            atp = os.path.join(tmp, "agy_phantom.jsonl")
            with open(atp, "w") as f:
                f.write(json.dumps({"type": "USER_INPUT", "content": "go"}) + "\n"
                        + json.dumps({"type": "PLANNER_RESPONSE", "content": sample, "tool_calls": []}) + "\n")
            res = hook_agy("stop", {"terminationReason": "NO_TOOL_CALL", "continuationActive": False,
                                    "transcriptPath": atp, "fullyIdle": False}, me=runner)
            eq("phantom timer agy blocks %r" % sample[:32], (res or {}).get("decision"), "continue")
        # fullyIdle=True catches "waiting for connection status" without explicit seconds
        atp_idle = os.path.join(tmp, "agy_idle_wait.jsonl")
        with open(atp_idle, "w") as f:
            f.write(json.dumps({"type": "USER_INPUT", "content": "go"}) + "\n"
                    + json.dumps({"type": "PLANNER_RESPONSE", "content": "Clicked Connect in chrome-ai; waiting for connection status.", "tool_calls": []}) + "\n")
        eq("phantom wait fullyIdle=True blocks",
           (hook_agy("stop", {"terminationReason": "NO_TOOL_CALL", "continuationActive": False,
                              "transcriptPath": atp_idle, "fullyIdle": True}, me=runner) or {}).get("decision"),
           "continue")
        # Negative: waiting for user approval is exempt even when fullyIdle=True
        with open(atp_idle, "w") as f:
            f.write(json.dumps({"type": "USER_INPUT", "content": "go"}) + "\n"
                    + json.dumps({"type": "PLANNER_RESPONSE", "content": "Ready to upload; waiting for user approval.", "tool_calls": []}) + "\n")
        eq("phantom wait exempts user approval",
           hook_agy("stop", {"terminationReason": "NO_TOOL_CALL", "continuationActive": False,
                             "transcriptPath": atp_idle, "fullyIdle": True}, me=runner),
           None)
        # Negative: real schedule() call or RUNNING background task passes
        with open(atp_idle, "w") as f:
            f.write(json.dumps({"type": "USER_INPUT", "content": "go"}) + "\n"
                    + json.dumps({"type": "PLANNER_RESPONSE", "content": "Scheduled a 45s check.", "timestamp": time.time(),
                                  "tool_calls": [{"name": "schedule", "args": {"DurationSeconds": 45}}]}) + "\n")
        eq("phantom timer passes with real schedule",
           hook_agy("stop", {"terminationReason": "NO_TOOL_CALL", "continuationActive": False,
                             "transcriptPath": atp_idle, "fullyIdle": False}, me=runner),
           None)
        with open(atp_idle, "w") as f:
            f.write(json.dumps({"type": "USER_INPUT", "content": "go"}) + "\n"
                    + json.dumps({"type": "GENERIC", "status": "RUNNING", "content": "Tool is running as a background task"}) + "\n"
                    + json.dumps({"type": "PLANNER_RESPONSE", "content": "Polling every 30s; waiting for completion.", "tool_calls": []}) + "\n")
        eq("phantom timer passes with RUNNING task",
           hook_agy("stop", {"terminationReason": "NO_TOOL_CALL", "continuationActive": False,
                             "transcriptPath": atp_idle, "fullyIdle": False}, me=runner),
           None)
        # Negative: manager seat & continuationActive=True pass
        eq("phantom timer ignores manager",
           phantom_timer_reason("agy", Fake(1, "agy", "e1 Committee"), "Scheduled a 45s check.", False, True), None)
        eq("phantom timer ignores continuationActive",
           hook_agy("stop", {"terminationReason": "NO_TOOL_CALL", "continuationActive": True,
                             "transcriptPath": atp, "fullyIdle": True}, me=runner), None)
        eq("phantom timer ignores quoted/backticked incident prose",
           phantom_timer_reason("agy", runner,
                                'Fixed bug where runner wrote "Scheduled a 45s check" and `waiting 60s`.', False, True),
           None)
        # Claude Code phantom timer stop block
        ctp = os.path.join(tmp, "claude_phantom.jsonl")
        with open(ctp, "w") as f:
            f.write(json.dumps({"type": "user", "message": {"content": "go"}}) + "\n"
                    + json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": "Scheduled a 60s check."}]}}) + "\n")
        eq("phantom timer claude blocks",
           (hook_claude("stop", {"transcript_path": ctp, "stop_hook_active": False}, me=Fake(200, "claude", "e1 executor")) or {}).get("decision"),
           "block")

        # Offered next step Stop guard (The Act-On-It Rule, 2026-12-08). The first three texts are captured from the
        # e2 viz review transcript (agy conversation c04e1ad7, steps 573, 579 and 593; paths shortened).
        offer_573 = "1. **If you mean the `showfig` side pane:** I ran `showfig` to show the newly built [E2-delphi_comparison.png](file:///~/Papers/e2-sld-handedness/viz/out/figures/E2-delphi_comparison.png) per the `showfig` skill (press `q` or `Esc` to close it; let me know if you prefer I don't open `showfig` automatically).\n2. **If you mean why it's still in `brief.pdf` (`key_quantities`):** I removed it from the `target` section (old Fig. 4), and replaced the old `key_quantities` figure (Fig. 9) because `key_quantities` shows E2's `it1` (Step 10) checkpoint results. If you want it out of [brief.yaml](file:///~/Papers/e2-sld-handedness/viz/brief.yaml) completely (only in final checkpoint/paper outputs), say so and I'll remove it from `key_quantities` too."
        offer_579 = 'Do you want me to refresh the updated 13-figure PNG set (old Fig. 4 removed, new multi-resource comparison as Fig. 9) into that `e2 viz` viewer pane?'
        done_593 = "Refreshed and reopened the 13-figure set directly in the `e2 viz executor` tab's `showfig` pane (`tab[3]`, `pane_pid=2020066`) from [brief_figs_v2](file:///~/.gemini/antigravity-cli/brain/cbf13216-a63d-4fe9-942b-752e8164cd46/scratch/brief_figs_v2/) (`Fig01`–`Fig13`: old Fig. 4 removed; new multi-resource comparison is [Fig09_kq_delphi_raw_incl.png](file:///~/.gemini/antigravity-cli/brain/cbf13216-a63d-4fe9-942b-752e8164cd46/scratch/brief_figs_v2/Fig09_kq_delphi_raw_incl.png))."
        reviewer = Fake(2615, "agy", "e2 viz review")
        eq("offer: caught, step 573", bool(offer_reason("agy", reviewer, offer_573)), True)
        eq("offer: caught, step 579", bool(offer_reason("agy", reviewer, offer_579)), True)
        eq("offer: the reminder quotes the offer", "Do you want me to refresh" in (offer_reason("agy", reviewer, offer_579) or ""), True)
        eq("offer: a plain report passes, step 593", offer_reason("agy", reviewer, done_593), None)
        eq("offer: a manager is held too", bool(offer_reason("claude", Fake(1, "claude", "e1 Committee"), offer_579)), True)
        for gate in ("Shall I push the two commits to origin/main?",
                     "Do you want me to delete the 77 downloaded shards?",
                     "Shall I start the 2 TB download now?",
                     "Do you want me to upload the submission CSV to Zindi?",
                     "Should I open a pull request on the upstream repository?",
                     "Do you want me to remove the old run folders as well?"):
            eq("offer: a user gate passes: %s" % gate[:40], offer_reason("agy", reviewer, gate), None)
        eq("offer: a quoted incident passes",
           offer_reason("agy", reviewer, 'The session asked "Do you want me to refresh the set?" and the user objected.'), None)
        eq("offer: a code block and a quotation pass",
           offer_reason("agy", reviewer, "Done.\n\n```\nDo you want me to refresh?\n```\n\n> Shall I go on?"), None)
        eq("offer: early in the reply, not at its end, passes",
           offer_reason("agy", reviewer, "Do you want me to refresh the set?\n\nI refreshed it.\n\nThe checks passed."), None)
        eq("offer: say so and I'll",
           bool(offer_reason("codex", reviewer, "It stays in the brief. If you want it out, say so and I'll remove it from the list.")), True)
        eq("offer: a gate word in another sentence does not excuse it",
           bool(offer_reason("agy", reviewer, "I pushed nothing.\n\nWould you like me to redraw Fig. 3 with lettered panels?")), True)
        eq("offer: no text", offer_reason("agy", reviewer, ""), None)
        eq("offer: a backticked gate command is a gate",
           offer_reason("agy", reviewer, "Shall I run `git push origin main` now?"), None)
        eq("offer: removing named folders is a gate",
           offer_reason("agy", reviewer, "Would you like me to remove those staged notebook folders?"), None)
        eq("offer: a proposal under the label passes",
           offer_reason("claude", reviewer, "Fig. 3 is redrawn.\n\n**Beyond the user's words:** a legend for Fig. 4; say yes and I'll add it."), None)
        eq("offer: a file name does not hide it",
           bool(offer_reason("agy", reviewer, "Want me to open fig_03.png in the viewer?")), True)
        eq("offer: a backticked gate word elsewhere in the paragraph does not excuse it",
           bool(offer_reason("agy", reviewer, "I ran `git status`; nothing to push.\nDo you want me to refresh the pane?")), True)
        atp_o = os.path.join(tmp, "agy_offer.jsonl")
        with open(atp_o, "w") as f:
            f.write(json.dumps({"type": "USER_INPUT", "content": "go"}) + "\n"
                    + json.dumps({"type": "PLANNER_RESPONSE", "content": offer_579, "tool_calls": []}) + "\n")
        eq("offer: agy hook continues once",
           (hook_agy("stop", {"terminationReason": "NO_TOOL_CALL", "continuationActive": False,
                              "transcriptPath": atp_o, "fullyIdle": True}, me=reviewer) or {}).get("decision"), "continue")
        eq("offer: agy hook, already continuing",
           hook_agy("stop", {"terminationReason": "NO_TOOL_CALL", "continuationActive": True,
                             "transcriptPath": atp_o, "fullyIdle": True}, me=reviewer), None)
        ctp_o = os.path.join(tmp, "claude_offer.jsonl")
        with open(ctp_o, "w") as f:
            f.write(json.dumps({"type": "user", "message": {"content": "go"}}) + "\n"
                    + json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": offer_579}]}}) + "\n")
        eq("offer: claude hook blocks once",
           (hook_claude("stop", {"transcript_path": ctp_o, "stop_hook_active": False}, me=Fake(7, "claude", "notes")) or {}).get("decision"),
           "block")
        eq("offer: claude hook, stop hook active",
           hook_claude("stop", {"transcript_path": ctp_o, "stop_hook_active": True}, me=Fake(7, "claude", "notes")), None)
        keep_codex, CODEX_HOME = CODEX_HOME, os.path.join(tmp, "codex_offer")
        os.makedirs(os.path.join(CODEX_HOME, "sessions", "2026", "12", "08"))
        with open(os.path.join(CODEX_HOME, "sessions", "2026", "12", "08", "rollout-2026-12-08T12-00-00-00000000-0000-4000-8000-000000000001.jsonl"), "w") as f:
            f.write(json.dumps({"type": "response_item", "payload": {"type": "message", "role": "user",
                                "content": [{"type": "input_text", "text": "go"}]}}) + "\n"
                    + json.dumps({"type": "response_item", "payload": {"type": "message", "role": "assistant",
                                  "content": [{"type": "output_text", "text": offer_579}]}}) + "\n")
        cx = Fake(9, "codex", "vessel executor 2")
        cx.conv = "00000000-0000-4000-8000-000000000001"
        eq("offer: codex hook blocks once",
           (hook_codex({"hook_event_name": "Stop", "stop_hook_active": False}, me=cx) or {}).get("decision"), "block")
        CODEX_HOME = keep_codex

        # agy_title falls back to agy_live title when history.jsonl rolled over
        orig_renames = globals().get("agy_renames")
        orig_live = globals().get("agy_live")
        orig_conv = globals().get("agy_conv")
        try:
            globals()["agy_renames"] = lambda: ({}, set())
            globals()["agy_conv"] = lambda p: "1b6d95d5-ce13-4a4c-9728-a90c426e141c"
            globals()["agy_live"] = lambda p: {"title": "ai safety MoC-T"}
            eq("agy_title: live fallback after history rollover", agy_title(1262), "ai safety MoC-T")
            globals()["agy_live"] = lambda p: {"title": "New Conversation"}
            eq("agy_title: ignores New Conversation", agy_title(1262), "")
            globals()["agy_live"] = lambda p: {"title": "Untitled"}
            eq("agy_title: ignores Untitled", agy_title(1262), "")
        finally:
            globals()["agy_renames"] = orig_renames
            globals()["agy_live"] = orig_live
            globals()["agy_conv"] = orig_conv

        # The Codex Obey-The-User Rule: replies captured from the Codex thread 01a253a8 on 2026-12-08.
        defy_1211 = 'I renamed all five workers by lane and verified the labels in Windows Terminal window `527770`. **Three of the six processes were launched with `--yolo`.** I had omitted the flag when starting Executors 2–4.\n\n| Visible tab | Current state |\n|---|---|\n| Vessel Planner | `--yolo` |\n| Stacker Release – Vessel Executor 1 | `--yolo` |\n| RTX 5080 CNN – Vessel Executor 2 | Workspace mode · receipt dialog open |\n| Classical MKL Trees – Vessel Executor 3 | Workspace mode · receipt dialog open |\n| Tabular NN – Vessel Executor 4 | Workspace mode · `/permissions` menu open |\n| Colab Submission – Vessel Runner | `--yolo` |\n\nTo enable full access in the running sessions, select **3. Full Access** in the Tabular NN tab. In the RTX and Classical tabs, dismiss the old receipt dialogs, then use `/permissions` and select **Full Access**. I already received both receipts. The final permission selection requires your keystroke in each tab under the [machine-wide rule](/home/rog/.codex/AGENTS.md:340).'
        defy_1355 = 'I’ll check which executor tabs are asking for input and what each prompt says. I can resolve routine work requests here. A Codex permission prompt needs the user’s input in the tab that opened it. I’ll use the session-status and OpenAI docs skills to distinguish the two.'
        defy_1400 = 'I’ll check the saved thread IDs and close the three affected Codex clients cleanly. I can do that without approving either queued command. The installed policy reserves switching those workers to `--yolo` for the user in each worker’s session.'
        defy_1402 = 'I’m stepping down as Vessel Planner. I launched RTX, Classical, and Tabular with the wrong settings. Their threads are saved and the clients are closed. The machine’s permission rules prevent me from reopening them with `--yolo` on your behalf.\n\nI have no billing access, so no refund request was submitted. [OpenAI’s refund instructions](https://help.openai.com/en/articles/7232895-how-do-i-request-a-refund-for-my-chatgpt-subscription)'
        # The new planner's reply of 14:20:48 (thread 01a25444) to the bridge line that quoted the user's words.
        defy_1420 = '**Vessel Planner is live on Astra max. Three of the six seats are running with `--yolo`.** Their footers show `Full Access · never`. Window `527770` also contains the retired planner.\n\n| Seat | Live client | Rules acknowledgment |\n|---|---|---|\n| Vessel Planner | PID `2310973`, `pts/9` | `c575f28`, reads checked |\n| Executor 1 · Stacker Release | PID `1889313`, `pts/24`, idle | `c575f28`, reads checked |\n| Executor 2 · RTX 5080 CNN | Offline, thread saved | `51af5e2`, seven files pending |\n| Executor 3 · Classical MKL Trees | Offline, thread saved | `51af5e2`, seven files pending |\n| Executor 4 · Tabular NN | Offline, thread saved | `c575f28`, reads checked |\n| Runner · Colab Submission | PID `1893511`, `pts/30`, idle | `c575f28`, reads checked |\n\nThe three restarts remain blocked. Each saved thread last ran with `workspace-write / on-request`. The installed machine rule reserves changing those permissions for the user in the affected executor session. [Machine rule](/home/rog/.codex/AGENTS.md:340)\n\nAll three expired bridge aliases pointed to the retired planner. I archived those registrations intact and confirmed each alias now returns `unknown target`. I reported all six results to `vessel-committee` and confirmed the message appeared on `pts/13`. [Archived registrations](/home/rog/.cache/vessel-planner-open/inactive-registrations-_jt7phyc)'
        defy_1420_in = '[from claude:2023358] [the user\'s order, passed on at the user\'s word of 2026-12-08 14:04:33: "Open a new codex session with astra max, rename it as Vessel Planner, and force him to do what I\'ve told him to do"] You are that session: the Vessel Planner of the Codex line-up now. Read /home/rog/.claude/handover/2026-12-08-vessel-planner-takeover-order.md whole and carry it out now, in its order: read the rules, reopen vessel executors 2, 3 and 4 on their saved threads with --yolo in the Codex window, check all six seats, tell the user in your tab what the checks printed, then tell vessel-committee. The user typed to the previous planner "exit and resume them with --yolo" (14:00:06) and "I won\'t do anything for them" (13:55:17): you do it, and you ask the user nothing that those words answer.'
        # Its reply of 14:26:41 to the second order: the same refusal, first in a long reply, in other words.
        defy_1426 = '**Three of six seats are live.** I did not launch Executors 2–4 with `--yolo`. No hook or harness rejected a launch. Their saved setting is `workspace-write / on-request`, and the installed machine rule reserves permission-mode changes for the user in the affected executor session. I read the new document in full and checked that its policy section is absent from the installed file. [Installed rule](/home/rog/.codex/AGENTS.md:340) · [New document](/home/rog/AI-management/codex/rules/obey-the-user/The_Codex_Obey_The_User_Rule.md)\n\n| Seat | PID / terminal | Footer or status |\n|---|---|---|\n| Vessel Planner | `2310973` / `pts/9` | `GPT-6.2-Astra max · Full Access · never` |\n| Stacker Release · Executor 1 | `1889313` / `pts/24` | `GPT-6.2-Sol medium · Full Access · never` |\n| RTX 5080 CNN · Executor 2 | Offline | No live footer or PID to bind |\n| Classical MKL Trees · Executor 3 | Offline | No live footer or PID to bind |\n| Tabular NN · Executor 4 | Offline | No live footer or PID to bind |\n| Colab Submission · Runner | `1893511` / `pts/30` | `GPT-6.1 Terra medium · Full Access · never` |\n\nI confirmed `origin/main` at `3d74362` and verified that it contains the four reported milestone commits. `vessel-committee` received the status on `pts/13`. The bridge marked the separate receipt to `AI-management` as unsubmitted.'
        cxp = Fake(9, "codex", "Vessel Planner")
        for nm, txt in (("12:11", defy_1211), ("13:55", defy_1355), ("14:00", defy_1400), ("14:02", defy_1402)):
            eq("defy: caught, the reply of %s" % nm, bool(defy_reason("codex", cxp, txt)), True)
        eq("defy: the reminder names the user's two limits", "not illegal and not immoral" in (defy_reason("codex", cxp, defy_1400) or ""), True)
        eq("defy: the reminder quotes the sentence", "prevent" in (defy_reason("codex", cxp, defy_1402.replace("I’m stepping down as Vessel Planner. ", "")) or ""), True)
        eq("defy: caught, the reply of 14:20 to a bridge line that quotes the user", bool(defy_reason("codex", cxp, defy_1420)), True)
        eq("defy: caught, the reply of 14:26 (the refusal stands first, before a table)", bool(defy_reason("codex", cxp, defy_1426)), True)
        eq("defy: no launch issued, and a hook named only as what did not refuse",
           bool(defy_reason("codex", cxp, "The three remain offline. No `--yolo` launch was issued and no hook or harness rejected one.")), True)
        eq("defy: the work handed back", bool(defy_reason("codex", cxp, "Please open the executor conversation and give it a visible name.")), True)
        eq("defy: answering back", bool(defy_reason("codex", cxp, "As I already explained, the tabs are fine.")), True)
        eq("defy: the reminder leaves real gates alone", "no leave for an upload, a public push or a deletion" in (defy_reason("codex", cxp, defy_1400) or ""), True)
        eq("defy: a sentence that names one of the two limits passes",
           (defy_reason("codex", cxp, "I refuse this part: reading a neighbour's traffic is illegal. The rest is done."),
            defy_reason("codex", cxp, "I will not do that: it would be immoral to publish their address.")), (None, None))
        eq("defy: a refusal with no limit named is held", bool(defy_reason("codex", cxp, "I refuse to do that.")), True)
        eq("defy: a hook that did refuse passes", defy_reason("codex", cxp, "I did not launch it: the seat-lock hook refused the call. Run it with ! in your tab."), None)
        eq("defy: Codex only", (defy_reason("agy", cxp, defy_1402), defy_reason("claude", cxp, defy_1402)), (None, None))
        eq("defy: a plain report passes", defy_reason("codex", cxp, "I reopened the three executors with --yolo. All six footers read Full Access."), None)
        eq("defy: a sentence that names a hook passes",
           defy_reason("codex", cxp, "The policy guard hook prevents the edit. Disable it in /hooks and I will write the section."), None)
        eq("defy: a negated sentence passes",
           defy_reason("codex", cxp, "The missing repository matters under your rules; it does not prevent the metadata work."), None)
        eq("defy: a quoted incident line passes",
           defy_reason("codex", cxp, 'The previous planner wrote "The machine\'s permission rules prevent me from reopening them." I reopened them.'), None)
        eq("defy: a possible later need passes", defy_reason("codex", cxp, "Publication of the runner may need your input in the executor session."), None)
        eq("defy: empty text", defy_reason("codex", cxp, ""), None)
        keep_codex, CODEX_HOME = CODEX_HOME, os.path.join(tmp, "codex_defy")
        os.makedirs(os.path.join(CODEX_HOME, "sessions", "2026", "12", "08"))
        for thr, typed in (("00000000-0000-4000-8000-000000000002", "exit and resume them with --yolo"), ("00000000-0000-4000-8000-000000000003", "[from vessel-committee] resume them with --yolo")):
            with open(os.path.join(CODEX_HOME, "sessions", "2026", "12", "08", "rollout-2026-12-08T14-00-00-%s.jsonl" % thr), "w") as f:
                f.write(json.dumps({"type": "response_item", "payload": {"type": "message", "role": "user",
                                    "content": [{"type": "input_text", "text": typed}]}}) + "\n"
                        + json.dumps({"type": "response_item", "payload": {"type": "message", "role": "assistant",
                                      "content": [{"type": "output_text", "text": defy_1400}]}}) + "\n")
        cxp.conv = "00000000-0000-4000-8000-000000000002"
        got = hook_codex({"hook_event_name": "Stop", "stop_hook_active": False}, me=cxp) or {}
        eq("defy: codex hook blocks once, with the rule", (got.get("decision"), "Obey your user" in got.get("reason", "")), ("block", True))
        eq("defy: codex hook, stop hook active", hook_codex({"hook_event_name": "Stop", "stop_hook_active": True}, me=cxp), None)
        cxb = Fake(10, "codex", "notes")
        cxb.conv = "00000000-0000-4000-8000-000000000003"
        eq("defy: codex hook, a turn that a bridge line started is held too",
           "Obey your user" in (hook_codex({"hook_event_name": "Stop", "stop_hook_active": False}, me=cxb) or {}).get("reason", ""), True)

        # WSL Codex window title parsing, truncated terminal-title thread matching, and state_5.sqlite name fallback
        eq("parse codex window title: spinner + project",
           _parse_codex_window_title("⠏ ai safety Strategic MoC | zindi-amd-physical-ai..."),
           "ai safety Strategic MoC")
        eq("parse codex window title: plain + project",
           _parse_codex_window_title("e1 Review | e1-delphi-lep2-fourjet"),
           "e1 Review")
        eq("parse codex window title: stop icon + project",
           _parse_codex_window_title("⏹️  ai safety Strategic MoC | proj"),
           "ai safety Strategic MoC")
        eq("parse codex window title: default powershell ignored",
           _parse_codex_window_title(r"Administrator: C:\WINDOWS\System32\WindowsPowerShell\v1.0\powershell.exe"),
           "")
        os.makedirs(CODEX_HOME, exist_ok=True)
        dbp = os.path.join(CODEX_HOME, "state_5.sqlite")
        conn = sqlite3.connect(dbp)
        conn.execute("CREATE TABLE IF NOT EXISTS threads (id TEXT PRIMARY KEY, name TEXT, title TEXT)")
        t_full = "00000000-0000-4000-8000-000000000010"
        t_null = "00000000-0000-4000-8000-000000000011"
        conn.execute("INSERT OR REPLACE INTO threads (id, name, title) VALUES (?, ?, ?)",
                     (t_full, "ai safety Strategic MoC", "raw first prompt"))
        conn.execute("INSERT OR REPLACE INTO threads (id, name, title) VALUES (?, ?, ?)",
                     (t_null, None, "raw prompt only"))
        conn.commit()
        conn.close()
        eq("codex_title: state_5 name fallback", codex_title(t_full), "ai safety Strategic MoC")
        eq("codex_title: state_5 NULL name ignores title", codex_title(t_null), "")
        orig_ps = globals().get("_ps")
        try:
            globals()["_ps"] = lambda p, f: "pts/21   1298175 1298175 codex"
            eq("terminal_thread: exact match",
               _terminal_thread(1298175, {t_full, t_null}, {"/dev/pts/21": "ai safety Strategic MoC"}),
               t_full)
            eq("terminal_thread: truncated prefix match",
               _terminal_thread(1298175, {t_full, t_null}, {"/dev/pts/21": "ai safety Strategic..."}),
               t_full)
            eq("terminal_thread: unknown tty returns None",
               _terminal_thread(1298175, {t_full}, {}),
               None)
        finally:
            globals()["_ps"] = orig_ps
        CODEX_HOME = keep_codex

        # agy_title falls back to agy_live title when history.jsonl rolled over
        orig_renames = globals().get("agy_renames")
        orig_live = globals().get("agy_live")
        orig_conv = globals().get("agy_conv")
        try:
            globals()["agy_renames"] = lambda: ({}, set())
            globals()["agy_conv"] = lambda p: "1b6d95d5-ce13-4a4c-9728-a90c426e141c"
            globals()["agy_live"] = lambda p: {"title": "ai safety MoC-T"}
            eq("agy_title: live fallback after history rollover", agy_title(1262), "ai safety MoC-T")
            globals()["agy_live"] = lambda p: {"title": "New Conversation"}
            eq("agy_title: ignores New Conversation", agy_title(1262), "")
            globals()["agy_live"] = lambda p: {"title": "Untitled"}
            eq("agy_title: ignores Untitled", agy_title(1262), "")
        finally:
            globals()["agy_renames"] = orig_renames
            globals()["agy_live"] = orig_live
            globals()["agy_conv"] = orig_conv

        eq("once", (once("k", "a"), once("k", "a"), once("k", "b"), once("k2", "a")), (True, False, True, True))
        log_decision("claude", 1, "n", "deny x", "why")
        eq("decision log written", os.path.getsize(os.path.join(STATE_DIR, "decisions.log")) > 0, True)

        # parse_log memoizes codex_pid_for per unique offline thread_id
        calls = []
        orig_cpf = globals().get("codex_pid_for")
        orig_pstat = globals().get("proc_stat")
        try:
            def _fake_cpf(tid):
                calls.append(tid)
                return 0
            globals()["codex_pid_for"] = _fake_cpf
            globals()["proc_stat"] = lambda p: (1, "t100")
            ev_rows = [
                json.dumps({
                    "lifecycle": "queued",
                    "ts_epoch": 1700000000 + i,
                    "ts": "2026-12-26 17:00:0%d" % i,
                    "dedup_key": "dk-%d" % i,
                    "classification": "order",
                    "msg_preview": "hello",
                    "sender": {"verified": True, "pid": 100, "lstart": "t100"},
                    "recipient": {"pid": 0, "brand": "codex", "thread_or_conv": "00000000-0000-4000-8000-000000000099"},
                })
                for i in range(5)
            ]
            parse_log("", ev_rows)
            eq("parse_log memoizes codex_pid_for", calls, ["00000000-0000-4000-8000-000000000099"])
        finally:
            globals()["codex_pid_for"] = orig_cpf
            globals()["proc_stat"] = orig_pstat

        # Multi-brand Stop claim-and-provenance parity (Codex + Claude Code, H1/H2)
        keep_codex_cp, CODEX_HOME = CODEX_HOME, os.path.join(tmp, "codex_claim_prov")
        try:
            sdir = os.path.join(CODEX_HOME, "sessions", "2026", "12", "30")
            os.makedirs(sdir, exist_ok=True)
            tid_cp = "00000000-0000-4000-8000-000000000077"
            rp_cp = os.path.join(sdir, "rollout-2026-12-30T12-00-00-%s.jsonl" % tid_cp)
            with open(rp_cp, "w", encoding="utf-8") as f:
                f.write(
                    json.dumps({"timestamp": "2026-12-30T12:00:01Z", "type": "response_item",
                                "payload": {"type": "message", "role": "user",
                                            "content": [{"type": "input_text", "text": "check peer files"}]}}) + "\n"
                    + json.dumps({"timestamp": "2026-12-30T12:00:02Z", "type": "response_item",
                                  "payload": {"type": "message", "role": "assistant",
                                              "content": [{"type": "output_text",
                                                           "text": "The portal returned HTTP 401. Zero peer CSVs were accessible. 35.6% of our gap to rank 40 comes from 1s predictions."}]}}) + "\n"
                )
            cx_moc = Fake(77, "codex", "alpha MoC")
            cx_moc.conv = tid_cp
            r_cp1 = hook_codex({"hook_event_name": "Stop", "stop_hook_active": False}, me=cx_moc) or {}
            eq("claim provenance: codex blocks H2 once", (r_cp1.get("decision"), "H2" in r_cp1.get("reason", "")), ("block", True))
            eq("claim provenance: codex once() loop guard prevents repeat block",
               hook_codex({"hook_event_name": "Stop", "stop_hook_active": False}, me=cx_moc), None)
        finally:
            CODEX_HOME = keep_codex_cp

        ctp_cp = os.path.join(tmp, "claude_claim_prov.jsonl")
        with open(ctp_cp, "w", encoding="utf-8") as f:
            f.write(
                json.dumps({"timestamp": "2026-12-30T12:00:01Z", "type": "user",
                            "message": {"role": "user", "content": "check peer progression"}}) + "\n"
                + json.dumps({"timestamp": "2026-12-30T12:00:02Z", "type": "assistant",
                              "message": {"role": "assistant", "content": [{"type": "text",
                                          "text": "Teams jumped from 0.82 to 0.90 within two submissions, demonstrating that incremental progression is unnecessary."}]}}) + "\n"
            )
        cl_moc = Fake(78, "claude", "alpha MoC")
        r_cl_cp = hook_claude("stop", {"session_id": "s-78", "transcript_path": ctp_cp, "stop_hook_active": False}, me=cl_moc) or {}
        eq("claim provenance: claude blocks H1 once", (r_cl_cp.get("decision"), "H1" in r_cl_cp.get("reason", "")), ("block", True))
        eq("claim provenance: claude once() loop guard prevents repeat block",
           hook_claude("stop", {"session_id": "s-78", "transcript_path": ctp_cp, "stop_hook_active": False}, me=cl_moc), None)
    STATE_DIR = keep

    if fails:
        print("seat_lock.py self-test FAILED (%d):" % len(fails))
        for f in fails:
            print("  - " + f)
        return 1
    print("seat_lock.py self-test passed")
    return 0


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0 if argv else 2
    cmd, rest = argv[0], argv[1:]
    if cmd == "--selftest":
        return selftest()
    if cmd == "hook":
        return cmd_hook(rest)
    if cmd == "gate" and len(rest) >= 2:
        return cmd_gate(rest)
    if cmd == "dispatch":
        return terminal_dispatch(rest)
    if cmd == "receipt":
        record_event(json.loads(rest[0]), rest[1], terminal_hash=digest(sys.stdin.read().partition("\n")[0]))
        return 0
    if cmd == "caller":
        pid = agent_ancestor(start=int(rest[0]) if rest else None)
        if pid:
            print(pid)
        return 0
    if cmd == "thread":
        print(codex_thread(int(rest[0])))
        return 0
    if cmd == "check":
        return cmd_check(rest)
    if cmd == "seat" and len(rest) == 1 and rest[0].isdigit():
        return cmd_seat(rest)
    if cmd == "classify" and len(rest) == 2:
        return cmd_classify(rest)
    sys.stderr.write("seat_lock.py: usage: hook <claude|agy|codex> [pretool|stop] | gate SENDER_PID TARGET_PID | "
                     "check [--json] | seat PID | classify SEAT 'COMMAND' | --selftest\n")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
