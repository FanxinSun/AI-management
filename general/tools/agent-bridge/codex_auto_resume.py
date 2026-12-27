#!/usr/bin/env python3
"""codex_auto_resume.py - Token-free, low-CPU quota auto-resume and transient-error self-recovery watcher for Codex and agy sessions.

Codex (macOS and Linux/WSL): monitors active OpenAI Codex CLI sessions. When a session halts
due to hitting the 5-hour quota limit (or weekly limit), this tool parses the exact reset timestamp,
waits until quota resets, and automatically injects a resume instruction via send_to_tty.sh.

agy (macOS and Linux, since 2026-12-03): monitors every running Antigravity CLI session through its own
log (~/.gemini/antigravity-cli/log/cli-<start time>.log), tail-reading large logs so per-poll CPU stays
negligible and zero LLM tokens are consumed:
  1. Quota halts (RESOURCE_EXHAUSTED / low AI credits): waits until the reset time passes, then resumes once.
  2. Transient backend errors (since 2026-12-14: HTTP 404 NOT_FOUND, HTTP 500/502/503/504, stream drops):
     waits a short cooldown (20 s, then 60 s) and auto-recovers the halted turn, strictly capped at 2 attempts
     per 15-minute window so persistent errors never loop or burn tokens.

Can be run (also linked as agy-auto-resume and agy-self-recover):
  codex_auto_resume.py --status            # Display status of all running Codex and agy sessions
  codex_auto_resume.py --check             # One-shot check & auto-resume/self-recover eligible sessions
  codex_auto_resume.py --watch             # Run continuously in foreground
  codex_auto_resume.py --resume <target>   # Force immediate resume on target session
  codex_auto_resume.py --install           # Install systemd user timer (Linux) or LaunchAgent (macOS)
  codex_auto_resume.py --uninstall         # Remove it
"""

from __future__ import annotations

import argparse
import datetime
import glob
import functools
import importlib.util
import json
import os
import re
import shutil
import signal
try:
    import sqlite3
except ImportError:
    sqlite3 = None
import subprocess
import sys
import time
from pathlib import Path

_ORIG_SUBPROCESS_RUN = subprocess.run

BRIDGE_DIR = Path(os.environ.get("BRIDGE_DIR", Path.home() / ".claude" / "agy-bridge"))
CODEX_HOME = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
AGY_HOME = Path(os.environ.get("AGY_HOME", Path.home() / ".gemini" / "antigravity-cli"))
SEAT_LOCK_AGY_DIR = Path(os.environ.get("SEAT_LOCK_AGY_DIR", Path.home() / ".ai-management" / "seat-lock" / "agy"))
STATE_FILE = BRIDGE_DIR / "codex_resume_state.json"
LOG_SCAN_CACHE_FILE = BRIDGE_DIR / "agy_log_scan_cache.json"
LOG_FILE = BRIDGE_DIR / "codex_resume.log"

# An agy halt older than this is history when it carries no weekly/future reset time.
AGY_MAX_HALT_AGE = 12 * 3600
# Weekly agy halts can sit open for up to 7 days before scheduled or unplanned reset.
AGY_MAX_WEEKLY_HALT_AGE = 8 * 24 * 3600
# Unplanned/early quota reset thresholds (prevent dust-fraction false resumes & Dec-24 loops).
AGY_EARLY_RESET_MIN_FRAC = 0.90
AGY_MIN_BUCKET_FRAC = 0.05
AGY_EARLY_RESET_COOLDOWN = 900
# Seconds after the reset time before the resume message is sent (as for Codex).
RESET_SETTLE = 15
# Tail window read from large agy logs to keep per-poll CPU minimal (avoids scanning multi-MB logs from byte 0).
AGY_LOG_TAIL_BYTES = 262144
# Transient backend error self-recovery settings (token-free watcher, bounded retries).
TRANSIENT_MAX_AGE = 3600
TRANSIENT_BACKOFF = (20, 60)
TRANSIENT_RETRY_WINDOW = 900
TRANSIENT_MAX_RETRIES = len(TRANSIENT_BACKOFF)

SEND_TO_TTY_CANDIDATES = [
    Path.home() / ".local" / "bin" / "send_to_tty",
    Path.home() / "AI-management" / "general" / "tools" / "agent-bridge" / "send_to_tty.sh",
]

AGY_BIN_CANDIDATES = [
    Path.home() / ".local" / "bin" / "agy",
    Path("/usr/local/bin/agy"),
    Path("/opt/homebrew/bin/agy"),
]


def find_send_to_tty():
    which = shutil.which("send_to_tty")
    if which:
        return which
    for candidate in SEND_TO_TTY_CANDIDATES:
        if candidate.exists() and os.access(candidate, os.X_OK):
            return str(candidate)
    return "send_to_tty"


def find_agy_bin() -> str | None:
    which = shutil.which("agy")
    if which:
        return which
    for candidate in AGY_BIN_CANDIDATES:
        if candidate.exists() and os.access(candidate, os.X_OK):
            return str(candidate)
    return None


def log_event(message: str):
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"{timestamp} {message}\n"
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line)
    except Exception:
        pass
    print(line.strip())


def load_state() -> dict:
    if STATE_FILE.exists():
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save_state(state: dict):
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_FILE.with_suffix(".tmp")
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2)
        tmp.replace(STATE_FILE)
    except Exception as e:
        if tmp.exists():
            tmp.unlink(missing_ok=True)


def pid_alive(pid: int) -> bool:
    """True when a process with this pid exists (works on macOS and Linux)."""
    try:
        os.kill(int(pid), 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except Exception:
        return False
    return True


def get_registered_bridge_sessions() -> dict:
    """Returns mapping {pid: {'name': name, 'tty': tty, 'cwd': cwd, 'kind': kind}}."""
    sessions_dir = BRIDGE_DIR / "sessions"
    reg = {}
    if not sessions_dir.exists():
        return reg
    for f in sessions_dir.iterdir():
        if not f.is_file():
            continue
        try:
            content = f.read_text(encoding="utf-8", errors="ignore")
            props = {}
            for line in content.splitlines():
                if "=" in line:
                    k, v = line.split("=", 1)
                    props[k.strip()] = v.strip()
            pid_str = props.get("pid")
            if pid_str and pid_str.isdigit():
                pid = int(pid_str)
                reg[pid] = {
                    "name": f.name,
                    "tty": props.get("tty", ""),
                    "cwd": props.get("cwd", ""),
                    "kind": props.get("kind", ""),
                }
        except Exception:
            pass
    return reg


@functools.lru_cache(maxsize=1)
def _seat_engine():
    # Same engine as the bridge, including managed-daemon writer ownership.
    path = Path(__file__).resolve().parent.parent / "seat-lock/seat_lock.py"
    if not path.is_file():
        path = (Path.home() / ".local/bin/seat-lock").resolve()
    spec = importlib.util.spec_from_file_location("resume_seat_lock", path)
    if not spec or not spec.loader:
        raise ImportError(str(path))
    engine = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(engine)
    return engine


def _mac_codex_processes(engine):
    snapshot = {}
    rows = []
    for pid, kind in engine.all_agents():
        if kind != "codex":
            continue
        tty = engine.proc_tty(pid)
        if not tty:
            continue
        tid = engine.codex_thread(pid, snapshot)
        rows.append(dict(pid=pid, tty=tty, cwd="", name="", cmdline=[], cmd_str="", bound_thread=tid))
    return rows


def find_codex_processes() -> list:
    """Find interactive clients, never backend app servers."""
    if sys.platform == "darwin":
        try:
            return _mac_codex_processes(_seat_engine())
        except (OSError, ImportError, subprocess.SubprocessError) as e:
            log_event(f"Codex process discovery failed: {e}")
            return []
    procs = []
    reg_sessions = get_registered_bridge_sessions()

    for pid_path in glob.glob("/proc/[0-9]*"):
        try:
            pid = int(os.path.basename(pid_path))
            cmdline_file = os.path.join(pid_path, "cmdline")
            with open(cmdline_file, "rb") as f:
                raw = f.read().split(b"\x00")
            if not raw or not raw[0]:
                continue
            prog = os.path.basename(raw[0].decode("utf-8", errors="ignore"))
            args = [c.decode("utf-8", errors="ignore") for c in raw if c]
            cmd_str = " ".join(args)

            # Exclude backend daemon, app-server, grep, python wrappers
            if prog in ("codex", "codex-cli") and "app-server" not in cmd_str and "daemon" not in cmd_str:
                cwd = ""
                try:
                    cwd = os.readlink(os.path.join(pid_path, "cwd"))
                except Exception:
                    pass

                tty = ""
                try:
                    stdin_link = os.readlink(os.path.join(pid_path, "fd", "0"))
                    if stdin_link.startswith("/dev/pts/"):
                        tty = stdin_link.replace("/dev/", "")
                except Exception:
                    pass

                name = ""
                if pid in reg_sessions:
                    name = reg_sessions[pid].get("name", "")

                procs.append({
                    "pid": pid,
                    "tty": tty,
                    "cwd": cwd,
                    "name": name,
                    "cmdline": args,
                    "cmd_str": cmd_str,
                })
        except Exception:
            continue
    return procs


def _parse_iso_ts(ts_str) -> int:
    if not ts_str or not isinstance(ts_str, str):
        return 0
    try:
        return int(datetime.datetime.fromisoformat(ts_str.replace("Z", "+00:00")).timestamp())
    except Exception:
        return 0


def parse_reset_time_from_text(text: str, anchor_ts: int | float | None = None, now_dt: datetime.datetime | None = None) -> int:
    """Extracts a 'try again at HH:MM AM/PM' or '0% left · resets at HH:MM' timestamp as epoch seconds."""
    if not text:
        return 0
    # A weekly limit includes a calendar date, sometimes split across TUI lines.
    text = " ".join(text.split())
    dated = re.search(r"try again at ([A-Za-z]+) (\d{1,2})(?:st|nd|rd|th)?,? (\d{4}) (\d{1,2}:\d{2})\s*([AP]M)", text, re.I)
    if dated:
        stamp = " ".join(dated.groups())
        for fmt in ("%b %d %Y %I:%M %p", "%B %d %Y %I:%M %p"):
            try:
                return int(datetime.datetime.strptime(stamp, fmt).timestamp())
            except ValueError:
                pass
        return 0
    m = re.search(
        r"(?:try again at|0%\s+left\s+·\s+resets\s+at)\s+([0-9]{1,2}:[0-9]{2}(?:\s*[AP]M)?)",
        text,
        re.IGNORECASE,
    )
    if not m:
        return 0

    time_str = m.group(1).strip()
    parsed_time = None
    for fmt in ("%I:%M %p", "%I:%M%p", "%H:%M"):
        try:
            parsed_time = datetime.datetime.strptime(time_str, fmt).time()
            break
        except Exception:
            continue
    if parsed_time is None:
        return 0

    if anchor_ts:
        anchor_dt = datetime.datetime.fromtimestamp(anchor_ts)
        reset_dt = datetime.datetime.combine(anchor_dt.date(), parsed_time)
        if reset_dt < anchor_dt - datetime.timedelta(seconds=60):
            reset_dt += datetime.timedelta(days=1)
        return int(reset_dt.timestamp())

    now = now_dt or datetime.datetime.now()
    cand_today = datetime.datetime.combine(now.date(), parsed_time)
    candidates = [
        cand_today - datetime.timedelta(days=1),
        cand_today,
        cand_today + datetime.timedelta(days=1),
    ]
    # A 5-hour limit resets <= ~6h after hitting the limit:
    # 1. Prefer a future time within 6h (handles late-night -> early-AM rollover).
    for c in candidates:
        delta = (c - now).total_seconds()
        if 0 <= delta <= 6 * 3600:
            return int(c.timestamp())
    # 2. Otherwise if a candidate passed within the last 12h (so next occurrence is > 12h away),
    #    treat it as an already-passed reset rather than jumping +22h to tomorrow.
    for c in reversed(candidates):
        delta = (now - c).total_seconds()
        if 0 < delta <= 12 * 3600:
            return int(c.timestamp())
    # 3. Fallback: earliest future candidate.
    for c in candidates:
        if c >= now:
            return int(c.timestamp())
    return int(candidates[-1].timestamp())


def _is_usage_limit_error(err) -> bool:
    if not isinstance(err, dict):
        return False
    err_info = str(err.get("codex_error_info") or "").lower()
    err_msg = str(err.get("message") or "")
    if err_info in ("usage_limit_exceeded", "rate_limit_exceeded"):
        return True
    return bool(re.search(r"hit\s+your\s+usage\s+limit|rate\s+limit\s+reached|usage_limit_exceeded", err_msg, re.IGNORECASE))


def get_thread_info_for_proc(proc: dict) -> dict:
    """Matches a Codex process to its thread in state_5.sqlite and rollout file."""
    db_path = CODEX_HOME / "state_5.sqlite"
    res = {
        "thread_id": "",
        "title": "",
        "rollout_path": "",
        "primary_used_percent": 0.0,
        "resets_at": 0,
        "secondary_used_percent": 0.0,
        "weekly_resets_at": 0,
        "rate_limited": False,
        "rate_limit_type": None,
        "active_limit_error": None,
    }

    cmd_str = proc["cmd_str"]
    cwd = proc["cwd"]

    # 1. Check if thread ID is in command line: codex resume <id>
    resume_match = re.search(r"resume\s+([0-9a-fA-F-]{36})", cmd_str)
    thread_id = proc.get("bound_thread", resume_match.group(1) if resume_match else "")

    # 2. Query state_5.sqlite
    if db_path.exists() and sqlite3 is not None:
        try:
            con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
            cur = con.cursor()
            row = None
            if thread_id:
                cur.execute("SELECT id, rollout_path, title, cwd FROM threads WHERE id=?", (thread_id,))
                row = cur.fetchone()
            elif cwd and "bound_thread" not in proc:
                # Match by CWD, order by updated_at descending
                cur.execute("SELECT id, rollout_path, title, cwd FROM threads WHERE cwd=? ORDER BY updated_at DESC LIMIT 1", (cwd,))
                row = cur.fetchone()

            if row:
                res["thread_id"] = row[0]
                res["rollout_path"] = row[1]
                res["title"] = row[2] or ""
                res["cwd"] = row[3] or ""
            con.close()
        except Exception:
            pass

    # 3. Read rollout file for latest rate limits and terminal usage-limit errors
    rpath = res["rollout_path"]
    if rpath and os.path.exists(rpath):
        latest_codex_tc = None
        latest_any_tc = None
        latest_reached_type = None
        active_limit_error = None
        try:
            with open(rpath, "r", errors="ignore") as f:
                if "bound_thread" in proc:
                    # Large research transcripts must not be rescanned from byte 0.
                    start = max(0, os.fstat(f.fileno()).st_size - 2 * 1024 * 1024)
                    if start:
                        f.seek(start)
                        f.readline()
                for line in f:
                    if not (
                        '"token_count"' in line
                        or '"task_started"' in line
                        or '"turn_aborted"' in line
                        or '"user_message"' in line
                        or '"task_complete"' in line
                        or '"error"' in line
                    ):
                        continue
                    try:
                        obj = json.loads(line)
                    except Exception:
                        continue
                    p = obj.get("payload")
                    if not isinstance(p, dict):
                        continue
                    pt = p.get("type")
                    if pt == "token_count":
                        rl = p.get("rate_limits")
                        if isinstance(rl, dict):
                            latest_any_tc = p
                            if rl.get("rate_limit_reached_type") is not None:
                                latest_reached_type = rl.get("rate_limit_reached_type")
                            # Prefer primary 'codex' quota bucket over auxiliary null-primary buckets (e.g. 'premium')
                            if rl.get("limit_id") == "codex" or isinstance(rl.get("primary"), dict):
                                latest_codex_tc = p
                                if rl.get("rate_limit_reached_type") is None:
                                    latest_reached_type = None
                    elif pt in ("task_started", "turn_aborted", "user_message"):
                        active_limit_error = None
                    elif pt in ("task_complete", "error"):
                        err = p.get("error") if pt == "task_complete" else p
                        if _is_usage_limit_error(err):
                            err_ts = int(p.get("completed_at") or _parse_iso_ts(obj.get("timestamp")) or 0)
                            err_msg = str(err.get("message") or "")
                            err_reset = parse_reset_time_from_text(err_msg, anchor_ts=err_ts or time.time())
                            active_limit_error = {
                                "error_ts": err_ts,
                                "resets_at": err_reset,
                                "message": err_msg,
                            }
                        elif pt == "task_complete":
                            active_limit_error = None
        except Exception:
            pass

        latest_tc = latest_codex_tc or latest_any_tc
        if latest_tc:
            rl = latest_tc.get("rate_limits") or {}
            pri = rl.get("primary") or {}
            sec = rl.get("secondary") or {}
            if isinstance(pri, dict):
                res["primary_used_percent"] = float(pri.get("used_percent") or 0.0)
                if pri.get("window_minutes") == 10080:
                    sec = pri
                    res["primary_used_percent"] = 0.0
                res["resets_at"] = int(pri.get("resets_at") or 0)
            if isinstance(sec, dict):
                res["secondary_used_percent"] = float(sec.get("used_percent") or 0.0)
                res["weekly_resets_at"] = int(sec.get("resets_at") or 0)
            res["rate_limit_type"] = rl.get("rate_limit_reached_type") or latest_reached_type

        if active_limit_error:
            tc_reset = res["resets_at"]
            err_reset = active_limit_error["resets_at"]
            err_ts = active_limit_error["error_ts"]
            # Prefer exact token_count resets_at if it matches the error window (within 10m of parsed minute or after error_ts)
            if err_reset and tc_reset and abs(tc_reset - err_reset) <= 600:
                active_limit_error["resets_at"] = tc_reset
            elif not err_reset and tc_reset and (not err_ts or tc_reset >= err_ts - 60):
                active_limit_error["resets_at"] = tc_reset
            res["active_limit_error"] = active_limit_error

    return res


def inspect_screen_for_limits(target: str, now_dt: datetime.datetime | None = None) -> tuple[bool, int]:
    """Inspects screen buffer via send_to_tty --read. Returns (is_rate_limited, parsed_reset_epoch)."""
    send_cmd = find_send_to_tty()
    try:
        res = subprocess.run([send_cmd, "--read", target], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=10)
        output = res.stdout
    except Exception:
        return False, 0

    is_limited = False
    parsed_reset = 0

    # Strip WT box/control trailing markers when scanning lines
    non_empty_lines = [ln.rstrip() for ln in output.splitlines() if ln.strip()]
    footer_slice = "\n".join(non_empty_lines[-6:])
    has_zero_left = bool(re.search(r"5h\s+0%\s+left", footer_slice, re.IGNORECASE))

    banner_matches = list(re.finditer(r"(?:You['’]ve\s+hit\s+your\s+usage\s+limit|rate\s+limit\s+reached)", output, re.IGNORECASE))
    has_limit_banner = False
    tail_for_time = output
    if banner_matches:
        last_m = banner_matches[-1]
        after_banner = output[last_m.end():]
        # Verify the session has NOT executed agent output or completed a turn after the banner
        post_turn_activity = bool(
            re.search(r"\bWorked\s+for\s+\d+", after_banner)
            or re.search(r"(?m)^\s*•\s+\S", after_banner)
            or re.search(r"(?m)^\s*[›>]\s+(?!Ask\s+Codex\s+to\s+do\s+anything\b)\S+", after_banner)
        )
        has_try_again = bool(parse_reset_time_from_text(after_banner, now_dt=now_dt))
        if not post_turn_activity and has_try_again:
            has_limit_banner = True
            tail_for_time = after_banner

    if has_zero_left or has_limit_banner:
        is_limited = True
        parsed_reset = parse_reset_time_from_text(tail_for_time if has_limit_banner else footer_slice, now_dt=now_dt)
        if not parsed_reset:
            parsed_reset = parse_reset_time_from_text(output, now_dt=now_dt)

    return is_limited, parsed_reset


def get_session_records() -> list:
    """Aggregates all running Codex sessions with their limits and statuses."""
    procs = find_codex_processes()
    records = []
    now = time.time()

    for p in procs:
        target_name = p["name"] if p["name"] else f"codex:{p['pid']}"
        info = get_thread_info_for_proc(p)
        active_err = info.get("active_limit_error")
        rec = {
            "pid": p["pid"],
            "tty": p["tty"],
            "cwd": info.get("cwd") or p["cwd"],
            "name": p["name"],
            "target": target_name,
            "thread_id": info["thread_id"],
            "title": info["title"],
            "rollout_path": info["rollout_path"],
            "5h_used": info["primary_used_percent"],
            "resets_at": info["resets_at"],
            "weekly_used": info["secondary_used_percent"],
            "weekly_resets_at": info["weekly_resets_at"],
            "rate_limited": False,
            "active_limit_error": active_err,
            "screen_limited": False,
            "seconds_remaining": 0,
            "status": "RUNNING",
        }

        if active_err and active_err.get("resets_at"):
            rec["resets_at"] = active_err["resets_at"]

        if "bound_thread" in p:
            # Only a failed final turn authorizes a retry. A percentage, an old
            # banner or another tab in this directory is insufficient.
            rec["mac_bound"] = True
            if not rec["thread_id"]:
                rec["status"] = "UNBOUND"
            elif active_err:
                reset = active_err.get("resets_at") or 0
                rec["rate_limited"] = True
                rec["resets_at"] = reset
                rec["seconds_remaining"] = max(0, int(reset - now))
                rec["status"] = ("RESET_UNKNOWN" if not reset else
                                 "RATE_LIMITED" if reset + RESET_SETTLE > now else
                                 "STALE" if now - reset > 86400 else "READY_TO_RESUME")
            else:
                rec["status"] = "OK"
                rec["resets_at"] = 0
            records.append(rec)
            continue

        # Validate resets_at:
        # - For active rollout limit error (final turn failed on quota), allow up to 24h past reset so delayed/post-reboot recovery still works.
        # - Otherwise (rollout token_count only), discard historical timestamps > 5m in the past.
        max_past_age = 24 * 3600 if active_err else 300
        if rec["resets_at"] and (now - max_past_age <= rec["resets_at"] <= now + 8 * 86400):
            rem = rec["resets_at"] - now
            rec["seconds_remaining"] = max(0, int(rem))
        elif rec["resets_at"] and rec["resets_at"] < now - max_past_age:
            rec["resets_at"] = 0
            rec["seconds_remaining"] = 0

        # Always inspect screen buffer too so secondary sessions halted with stale rollout % are caught immediately.
        screen_limited, screen_reset = inspect_screen_for_limits(target_name)
        rec["screen_limited"] = screen_limited

        is_limited_by_rollout = (
            bool(active_err)
            or info["primary_used_percent"] >= 99.0
            or info["rate_limit_type"] is not None
        )

        if is_limited_by_rollout or screen_limited:
            rec["rate_limited"] = True
            if screen_reset and (not rec["resets_at"] or screen_limited and not active_err and rec["5h_used"] < 99.0):
                rec["resets_at"] = screen_reset
                rem = rec["resets_at"] - now
                rec["seconds_remaining"] = max(0, int(rem))

            if rec["seconds_remaining"] > 0:
                rec["status"] = "RATE_LIMITED"
            else:
                rec["status"] = "READY_TO_RESUME"
        else:
            rec["status"] = "OK"

        records.append(rec)
    return records


_GO_DURATION_PART = re.compile(r"([0-9]+(?:\.[0-9]+)?)(ms|h|m|s)")


def parse_go_duration(text: str) -> int:
    """Seconds in a Go duration such as '19m17s', '1h2m3s', '1.5s' or '500ms' (rounded down); 0 if unparseable."""
    if not text:
        return 0
    text = text.strip().rstrip(".")
    parts = _GO_DURATION_PART.findall(text)
    if not parts or "".join(n + u for n, u in parts) != text:
        return 0
    scale = {"h": 3600.0, "m": 60.0, "s": 1.0, "ms": 0.001}
    return int(sum(float(n) * scale[u] for n, u in parts))


_GLOG_PREFIX = re.compile(r"^[IWEF](\d\d)(\d\d) (\d\d):(\d\d):(\d\d)")
_AGY_LOG_NAME = re.compile(r"cli-(\d{4})(\d\d)(\d\d)_(\d\d)(\d\d)(\d\d)\.log$")
_AGY_ERROR_ID_RE = re.compile(r"^Error ID:\s*([0-9a-fA-F-]{36})-(\d+)(?:-(\d+))?\s*$")
_AGY_BANNER_RE = re.compile(
    r"^(?:[⚠!]\s*)?(?:"
    r"Your AI credits balance is too low to continue\.?"
    r"|You['’]ve reached your .*quota limit.*"
    r"|Individual quota reached.*"
    r"|Model quota reached.*"
    r"|Third-party quota reached.*"
    r"|Quota exceeded.*"
    r"|.*RESOURCE_EXHAUSTED.*"
    r")\s*$",
    re.IGNORECASE,
)
_AGY_TRANSIENT_BANNER_RE = re.compile(
    r"^(?:[⚠!]\s*)?(?:"
    r".*\bNOT_FOUND\s*\(code\s*404\)"
    r"|.*\bUNAVAILABLE\s*\(code\s*503\)"
    r"|.*\bINTERNAL\s*\(code\s*500\)"
    r"|.*\bDEADLINE_EXCEEDED\s*\(code\s*504\)"
    r"|.*\bBAD_GATEWAY\s*\(code\s*502\)"
    r"|.*transport error\s*\((?:NotFound|Unavailable|Internal|DeadlineExceeded|Unknown),?\s*HTTP\s*(?:404|500|502|503|504)\)"
    r").*$",
    re.IGNORECASE,
)
_AGY_TRANSIENT_LOG_RE = re.compile(
    r"(?:"
    r"NOT_FOUND\s*\(code\s*404\)|transport error\s*\(NotFound,\s*HTTP\s*404\)"
    r"|UNAVAILABLE\s*\(code\s*503\)|transport error\s*\(Unavailable,\s*HTTP\s*503\)"
    r"|INTERNAL\s*\(code\s*500\)|transport error\s*\(Internal,\s*HTTP\s*500\)"
    r"|DEADLINE_EXCEEDED\s*\(code\s*504\)|transport error\s*\(DeadlineExceeded,\s*HTTP\s*504\)"
    r"|BAD_GATEWAY\s*\(code\s*502\)|HTTP\s*502"
    r"|transport error\b.*(?:context deadline exceeded|connection reset|unexpected EOF|broken pipe|stream terminated)"
    r")",
    re.IGNORECASE,
)
_AGY_NON_TRANSIENT_MARKERS = (
    "RESOURCE_EXHAUSTED",
    "HTTP 429",
    "Your AI credits balance is too low",
    "UNAUTHENTICATED",
    "HTTP 401",
    "PERMISSION_DENIED",
    "HTTP 403",
    "INVALID_ARGUMENT",
    "HTTP 400",
    "You are not logged into Antigravity",
    "context canceled",
    "CANCELLED",
)
_AGY_QUOTED_PREFIX_RE = re.compile(r"^\s*(?:[>•●\-\*`'\"|│#]|Error ID:)")
_AGY_RULE_RE = re.compile(r"^\s*[─━\-]{10,}\s*$")
_AGY_CASCADE_TRAJ_RE = re.compile(r"cascade_id:([0-9a-fA-F-]{36})\b.*\btrajectory_id:([0-9a-fA-F-]{36})\b")
_AGY_EFFORT_SUFFIX_RE = re.compile(r"\s*\((?:none|low|medium|high|xhigh|max)\)\s*$", re.IGNORECASE)


def _is_agy_transient_log_line(line: str) -> bool:
    """True only for agy turn-aborting transient backend/transport errors (never quota, auth, or user cancel)."""
    if "agent executor error:" not in line and "generating and executing: transport error" not in line:
        return False
    for m in _AGY_NON_TRANSIENT_MARKERS:
        if m in line:
            return False
    return bool(_AGY_TRANSIENT_LOG_RE.search(line))


def _read_log_lines_tail(path: Path, tail_bytes: int = AGY_LOG_TAIL_BYTES) -> tuple[list[str], bool]:
    """Reads lines from an agy log, seeking to the last tail_bytes on large files to keep CPU negligible.

    Returns (lines, was_truncated).
    """
    size = path.stat().st_size
    if tail_bytes and size > tail_bytes:
        with open(path, "rb") as f:
            f.seek(size - tail_bytes)
            chunk = f.read().decode("utf-8", errors="ignore")
        # Drop the partial first line after seek
        nl = chunk.find("\n")
        text = chunk[nl + 1:] if nl >= 0 else ""
        return text.split("\n"), True
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read().split("\n"), False


def parse_agy_log_details(path, tail_bytes: int = AGY_LOG_TAIL_BYTES) -> dict | None:
    """Reads one agy log file (tail-bounded by default) and returns open-halt state and per-trajectory metadata.

    Returns None if the filename does not match cli-YYYYMMDD_HHMMSS.log or does not exist.
    """
    path = Path(path)
    m = _AGY_LOG_NAME.search(path.name)
    if not m or not path.exists():
        return None
    file_year, file_month = int(m.group(1)), int(m.group(2))
    halt = None
    conversation = ""
    last_error_ts = 0
    last_error_resets_at = 0
    last_error_msg = ""
    last_error_kind = ""
    error_timestamps: list[int] = []
    traj_to_conv: dict[str, str] = {}
    traj_last_ts: dict[str, int] = {}
    try:
        lines, truncated = _read_log_lines_tail(path, tail_bytes=tail_bytes)
        for line in lines:
            # Fast substring pre-filter: skip ~99% of chatter lines before running regex or datetime parsing.
            is_fwd = "Forwarding user message to conversation" in line
            is_traj = "trajectory_id:" in line
            is_user_input = "HandleUserInput called" in line
            is_quota = (not is_user_input) and (
                "RESOURCE_EXHAUSTED" in line or "Your AI credits balance is too low" in line
            )
            is_transient = (not is_user_input) and (not is_quota) and _is_agy_transient_log_line(line)
            is_alive = (not is_quota and not is_transient) and (
                is_user_input or "streamGenerateContent" in line
            )
            if not (is_fwd or is_traj or is_quota or is_transient or is_alive):
                continue
            g = _GLOG_PREFIX.match(line)
            if not g:
                continue
            month, day, hh, mm, ss = (int(x) for x in g.groups())
            year = file_year + (1 if month < file_month else 0)
            try:
                ts = int(datetime.datetime(year, month, day, hh, mm, ss).timestamp())
            except ValueError:
                continue
            if is_fwd:
                c = re.search(r"Forwarding user message to conversation (\S+)", line)
                if c:
                    conversation = c.group(1)
            if is_traj:
                ct = _AGY_CASCADE_TRAJ_RE.search(line)
                if ct:
                    cid, tid = ct.group(1), ct.group(2)
                    traj_to_conv[tid] = cid
                    traj_last_ts[tid] = ts
            if is_quota:
                if halt is not None and halt.get("kind") == "quota" and ts - halt["error_ts"] <= 2:
                    continue
                msg = line.split("] ", 1)[-1].strip()[:200]
                d = re.search(r"Resets in ([0-9hms.]+)", line)
                secs = parse_go_duration(d.group(1)) if d else 0
                resets_at = ts + secs if secs else 0
                halt = {"error_ts": ts, "resets_at": resets_at, "message": msg, "kind": "quota"}
                if not error_timestamps or ts - error_timestamps[-1] > 2:
                    error_timestamps.append(ts)
                last_error_ts = ts
                last_error_resets_at = resets_at
                last_error_msg = msg
                last_error_kind = "quota"
            elif is_transient:
                if halt is not None and halt.get("kind") == "transient" and ts - halt["error_ts"] <= 2:
                    continue
                msg = line.split("] ", 1)[-1].strip()[:200]
                halt = {"error_ts": ts, "resets_at": 0, "message": msg, "kind": "transient"}
                if not error_timestamps or ts - error_timestamps[-1] > 2:
                    error_timestamps.append(ts)
                last_error_ts = ts
                last_error_resets_at = 0
                last_error_msg = msg
                last_error_kind = "transient"
            elif is_alive:
                halt = None
    except Exception:
        return None
    if halt is not None:
        halt["conversation"] = conversation
    return {
        "open_halt": halt,
        "last_error_ts": last_error_ts,
        "last_error_resets_at": last_error_resets_at,
        "last_error_msg": last_error_msg,
        "last_error_kind": last_error_kind,
        "error_timestamps": error_timestamps,
        "traj_to_conv": traj_to_conv,
        "traj_last_ts": traj_last_ts,
        "conversation": conversation,
        "truncated": truncated,
    }


def parse_agy_log(path) -> dict | None:
    """Reads one agy process's log. Returns the open quota halt, or None when there is none.

    A halt is a RESOURCE_EXHAUSTED error with no later user input (`HandleUserInput called`) and no later model
    call (`streamGenerateContent`): after that the session is alive again. Lines of one event (two within 2 s)
    count once. Returns {"error_ts", "resets_at" (0 when the message gives none), "message", "conversation"}.
    """
    details = parse_agy_log_details(path)
    return details["open_halt"] if details else None


def find_agy_processes() -> list:
    """Running agy sessions from `ps` (works on macOS and Linux). Excludes the background updater."""
    try:
        out = subprocess.run(
            ["ps", "-e", "-o", "pid=,tty=,lstart=,args="],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=15,
        ).stdout
    except Exception:
        return []
    reg = get_registered_bridge_sessions()
    procs = []
    for line in out.splitlines():
        tok = line.split()
        if len(tok) < 8 or not tok[0].isdigit():
            continue
        args = tok[7:]
        if os.path.basename(args[0]) != "agy" or "--bg-updater" in args:
            continue
        try:
            start = datetime.datetime.strptime(" ".join(tok[2:7]), "%a %b %d %H:%M:%S %Y")
        except ValueError:
            continue
        pid = int(tok[0])
        name = ""
        if pid in reg and reg[pid].get("kind", "agy") in ("", "agy"):
            name = reg[pid].get("name", "")
        procs.append({
            "pid": pid, "tty": tok[1], "start": start, "name": name,
            "target": name or f"agy:{pid}", "cmd_str": " ".join(args),
        })
    return procs


def agy_log_for_start(start: datetime.datetime):
    """agy names its log after its start second, or up to 3 s later."""
    for k in range(4):
        t = start + datetime.timedelta(seconds=k)
        p = AGY_HOME / "log" / f"cli-{t.strftime('%Y%m%d_%H%M%S')}.log"
        if p.exists():
            return p
    return None


def agy_log_for_proc(pid: int, start: datetime.datetime):
    """Resolves the exact cli-*.log open in /proc/<pid>/fd on Linux, falling back to start-time lookup."""
    fd_dir = Path(f"/proc/{pid}/fd")
    if fd_dir.is_dir():
        try:
            expected_dir = (AGY_HOME / "log").resolve()
        except Exception:
            expected_dir = AGY_HOME / "log"
        try:
            for entry in fd_dir.iterdir():
                try:
                    target = os.readlink(entry)
                except OSError:
                    continue
                if not _AGY_LOG_NAME.search(os.path.basename(target)):
                    continue
                p = Path(target)
                try:
                    if p.parent.resolve() == expected_dir and p.exists():
                        return p
                except OSError:
                    continue
        except OSError:
            pass
    return agy_log_for_start(start)


def _read_agy_transcript_tail(conversation_id: str) -> tuple[int, int]:
    """Reads the last step_index and created_at epoch from an agy transcript.jsonl. Returns (-1, 0) if missing."""
    if not conversation_id:
        return -1, 0
    tpath = AGY_HOME / "brain" / conversation_id / ".system_generated" / "logs" / "transcript.jsonl"
    if not tpath.exists():
        return -1, 0
    try:
        size = tpath.stat().st_size
        with open(tpath, "rb") as f:
            if size > 16384:
                f.seek(size - 16384)
            chunk = f.read().decode("utf-8", errors="ignore")
        for line in reversed(chunk.splitlines()):
            line = line.strip()
            if not line or not line.startswith("{"):
                continue
            try:
                obj = json.loads(line)
            except Exception:
                continue
            step = obj.get("step_index")
            ts = _parse_iso_ts(obj.get("created_at"))
            if isinstance(step, int):
                return step, ts
    except Exception:
        pass
    return -1, 0


def get_agy_model_for_proc(pid: int, cmd_str: str = "", screen_model: str = "") -> str:
    """Returns the active agy model label from seat-lock statusline cache, screen footer, or --model arg."""
    sf = SEAT_LOCK_AGY_DIR / f"{pid}.json"
    if sf.exists():
        try:
            data = json.loads(sf.read_text(encoding="utf-8", errors="ignore"))
            model = str(data.get("model") or "").strip()
            if model:
                return model
        except Exception:
            pass
    if screen_model:
        return screen_model.strip()
    if cmd_str:
        m = re.search(r"--model(?:=|\s+)(\S+)", cmd_str)
        if m:
            return m.group(1).strip()
    return ""


def parse_agy_screen_output(output: str) -> dict:
    """Parses `send_to_tty --read` text for an agy TUI session."""
    res = {
        "readable": bool(output and output.strip()),
        "working": False,
        "halted": False,
        "limit_options": False,
        "halt_kind": "",
        "error_id": "",
        "trajectory_id": "",
        "error_step": 0,
        "resets_in": 0,
        "weekly_reset_hint": False,
        "model": "",
        "message": "",
    }
    if not res["readable"]:
        return res

    lines = [ln.rstrip() for ln in output.splitlines()]
    non_empty = [(i, ln) for i, ln in enumerate(lines) if ln.strip()]
    if not non_empty:
        return res

    # Inspect footer (? for shortcuts ... auto · <Model> · <effort> ... STOPPED|WORKING)
    footer_idx = len(lines)
    for idx, ln in reversed(non_empty[-6:]):
        if "? for shortcuts" in ln or "STOPPED" in ln or "WORKING" in ln:
            if "WORKING" in ln:
                res["working"] = True
            fm = re.search(r"(?:auto|accept-edits|plan)\s+·\s+([^·]+?)(?:\s+·|\s{2,}|$)", ln, re.IGNORECASE)
            if fm:
                res["model"] = fm.group(1).strip()
            if "? for shortcuts" in ln:
                footer_idx = idx
                break

    # Inspect LimitOptionsModel or other interactive modals/overlays above footer.
    above_footer = [ln for idx, ln in non_empty if idx < footer_idx]
    tail_above_footer = above_footer[-5:]
    tail6_above = "\n".join(above_footer[-6:])
    tail25_above = "\n".join(above_footer[-25:])
    header_re = re.compile(r"Out of AI credits|Quota limit reached|Upgrade to keep going", re.I)
    opt_re = re.compile(r"Add AI credits|Use AI credits|Upgrade your plan|Not now|Wait until quota resets")
    modal_hint_re = re.compile(
        r"esc\s+(?:to\s+)?dismiss|enter/esc\s+dismiss|esc\s+close|enter\s+to\s+confirm|enter\s+confirm|enter\s+select|to\s+navigate|↑/↓\s+navigate",
        re.I,
    )
    hdr_matches = list(header_re.finditer(tail25_above))
    after_hdr = tail25_above[hdr_matches[-1].start():] if hdr_matches else ""
    if (
        not res["working"]
        and after_hdr
        and opt_re.search(after_hdr)
        and modal_hint_re.search(tail6_above)
        and not re.search(r"Allow once|Always allow|Do you trust the contents of this", after_hdr, re.I)
    ):
        res["halted"] = True
        res["halt_kind"] = "quota"
        res["limit_options"] = True
        for ln in reversed(above_footer[-25:]):
            s_ln = ln.strip()
            if header_re.search(s_ln):
                res["message"] = s_ln[:200]
                break
        for ln in reversed(above_footer[-45:]):
            s_ln = ln.strip()
            if not res["error_id"]:
                em = _AGY_ERROR_ID_RE.match(s_ln)
                if em:
                    res["error_id"] = f"{em.group(1)}-{em.group(2)}" + (f"-{em.group(3)}" if em.group(3) else "")
                    res["trajectory_id"] = em.group(1)
                    res["error_step"] = int(em.group(2))
            if not res["resets_in"]:
                dm = re.search(r"Resets in ([0-9hms.]+)", s_ln)
                if dm:
                    res["resets_in"] = parse_go_duration(dm.group(1))
            if not res["weekly_reset_hint"] and re.search(
                r"\bResets\s+[A-Z][a-z]{2}\s+\d{1,2}\b|\btomorrow\s+at\s+\d{1,2}:\d{2}",
                s_ln,
                re.I,
            ):
                res["weekly_reset_hint"] = True
        return res
    if any(tok.lower() in ln.lower() for ln in tail_above_footer for tok in ("esc Close", "Enter to confirm", "esc dismiss", "esc to dismiss", "enter/esc dismiss")):
        return res

    # Strip the live input box (bottom horizontal rules surrounding the `>` prompt)
    body_end = footer_idx
    rule_indices = [idx for idx, ln in non_empty if idx < footer_idx and _AGY_RULE_RE.match(ln)]
    if rule_indices:
        # Walk up across the input box (normally two rules enclosing `> ...`, or task tray + input box)
        bottom_rule = rule_indices[-1]
        if len(rule_indices) >= 2:
            prev_rule = rule_indices[-2]
            between = [ln.strip() for i, ln in non_empty if prev_rule < i < bottom_rule]
            if any(b.startswith(">") for b in between):
                body_end = prev_rule
            elif len(rule_indices) >= 3:
                prev2_rule = rule_indices[-3]
                between2 = [ln.strip() for i, ln in non_empty if prev2_rule < i < prev_rule]
                if any(b.startswith(">") for b in between2):
                    body_end = prev2_rule
                else:
                    body_end = bottom_rule
            else:
                body_end = bottom_rule
        else:
            body_end = bottom_rule

    if res["working"]:
        return res

    body_lines = [ln for idx, ln in non_empty if idx < body_end]
    if not body_lines:
        return res

    # Strip trailing cancelled slash-command echoes (e.g. `> /model` + `⎿  Exited /model command`)
    # so a quota halt directly above a dismissed /model or /usage check is still recognized.
    while body_lines:
        last_s = body_lines[-1].strip()
        if re.match(r"^[⎿└]\s*Exited\s+/(?:model|usage|credits)\s+command$", last_s, re.I):
            body_lines.pop()
            if body_lines and re.match(r"^>\s*/(?:model|usage|credits)(?:\s|$)", body_lines[-1].strip(), re.I):
                body_lines.pop()
            continue
        break
    if not body_lines:
        return res

    tail = body_lines[-8:]
    banner_line = ""
    halt_kind = ""
    last_line = tail[-1].strip()
    em = _AGY_ERROR_ID_RE.match(last_line)
    if em:
        res["error_id"] = f"{em.group(1)}-{em.group(2)}" + (f"-{em.group(3)}" if em.group(3) else "")
        res["trajectory_id"] = em.group(1)
        res["error_step"] = int(em.group(2))
        cont_re = re.compile(r"^(?:Add AI credits:|https?://\S+|\S*(?:argon_insufficient_credits|utm_|g1-credits|email=)\S*)$")
        for idx in range(len(tail) - 2, -1, -1):
            cand = tail[idx]
            if _AGY_QUOTED_PREFIX_RE.match(cand):
                break
            if _AGY_BANNER_RE.match(cand):
                banner_line = cand.strip()
                halt_kind = "quota"
                break
            if _AGY_TRANSIENT_BANNER_RE.match(cand):
                banner_line = cand.strip()
                halt_kind = "transient"
                break
            if cont_re.match(cand.strip()):
                continue
            break
    elif not _AGY_QUOTED_PREFIX_RE.match(last_line):
        if _AGY_BANNER_RE.match(last_line):
            banner_line = last_line
            halt_kind = "quota"
        elif _AGY_TRANSIENT_BANNER_RE.match(last_line):
            banner_line = last_line
            halt_kind = "transient"

    if banner_line:
        res["halted"] = True
        res["halt_kind"] = halt_kind
        res["message"] = banner_line[:200]
        if halt_kind == "quota":
            dm = re.search(r"Resets in ([0-9hms.]+)", banner_line)
            if dm:
                res["resets_in"] = parse_go_duration(dm.group(1))
            if re.search(r"\bResets\s+[A-Z][a-z]{2}\s+\d{1,2}\b|\btomorrow\s+at\s+\d{1,2}:\d{2}", banner_line, re.I):
                res["weekly_reset_hint"] = True
    return res


def inspect_agy_screen_for_limits(target: str) -> dict:
    """Reads an agy session's live screen via send_to_tty --read and checks for a trailing quota halt."""
    send_cmd = find_send_to_tty()
    try:
        proc = subprocess.run(
            [send_cmd, "--read", target],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=10,
        )
        if proc.returncode != 0:
            return parse_agy_screen_output("")
        return parse_agy_screen_output(proc.stdout)
    except Exception:
        return parse_agy_screen_output("")


def fetch_agy_usage() -> dict | None:
    """Runs `agy usage --json` once and returns its command.data dict, or None on error."""
    agy_bin = find_agy_bin()
    if not agy_bin:
        return None
    try:
        proc = subprocess.run(
            [agy_bin, "usage", "--json"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=15,
        )
        if proc.returncode != 0 or not proc.stdout:
            return None
        payload = json.loads(proc.stdout)
        cmd = payload.get("command") or {}
        data = cmd.get("data")
        if isinstance(data, dict) and isinstance(data.get("groups"), list):
            return data
    except Exception:
        return None
    return None


def _norm_model_name(name: str) -> str:
    s = _AGY_EFFORT_SUFFIX_RE.sub("", name or "").strip().lower()
    s = re.sub(r"[-_]+", " ", s)
    s = re.sub(r"\s+", " ", s)
    return s


def match_agy_usage_group(usage: dict | None, model: str) -> dict | None:
    """Maps an agy model name (e.g. 'Gemini 4 Carbon (High)') to its group in `agy usage --json`."""
    if not isinstance(usage, dict):
        return None
    groups = usage.get("groups") or []
    if not groups:
        return None

    norm = _norm_model_name(model)
    if norm:
        # 1. Exact/substring match against the group's listed models
        for g in groups:
            desc = str(g.get("description") or "")
            if ":" in desc:
                listed = desc.split(":", 1)[1]
                for item in listed.split(","):
                    ni = _norm_model_name(item)
                    if ni and (ni == norm or ni in norm or norm in ni):
                        return g
        # 2. Family keyword fallback
        is_3p = bool(re.search(r"\b(?:claude|opus|sonnet|haiku|gpt|o1|o3|o4|3p)\b", norm))
        is_gemini = bool(re.search(r"\b(?:gemini|orchestrator|hydrogen|helium|neon|carbon|argon)\b", norm))
        for g in groups:
            gname = str(g.get("name") or "").lower()
            bucket_ids = " ".join(str(b.get("id") or "").lower() for b in (g.get("buckets") or []))
            if is_3p and ("claude" in gname or "gpt" in gname or "3p" in bucket_ids):
                return g
            if is_gemini and ("gemini" in gname or "gemini" in bucket_ids):
                return g

    # 3. If model is unknown, only auto-select when exactly one group is currently exhausted
    exhausted = []
    for g in groups:
        for b in g.get("buckets") or []:
            if not b.get("disabled") and float(b.get("remaining_fraction", 1.0)) <= 0.0:
                exhausted.append(g)
                break
    if len(exhausted) == 1:
        return exhausted[0]
    return None


def resolve_agy_usage_reset(
    usage: dict | None,
    model: str,
    error_ts: int,
    now: float,
    prev_waiting: int = 0,
    halt_resets_at: int = 0,
) -> tuple[str, int, int]:
    """Determines (status, resets_at, seconds_remaining) for an agy halt using `agy usage --json`.

    Handles 5-hour buckets, weekly buckets, low-AI-credits halts without `Resets in`, and
    unplanned/early quota resets (when Google refills a bucket well before the originally
    advertised reset time), while guarding against dust-fraction rolling-window loops.
    """
    group = match_agy_usage_group(usage, model)
    if not group:
        return "LIMITED_NO_RESET", 0, 0

    weekly = None
    fiveh = None
    for b in group.get("buckets") or []:
        w = str(b.get("window") or "").lower()
        if w == "weekly":
            weekly = b
        elif w == "5h":
            fiveh = b

    weekly_enabled = bool(weekly and not weekly.get("disabled"))
    weekly_rem = float(weekly.get("remaining_fraction", 1.0)) if weekly_enabled else 1.0
    weekly_reset = _parse_iso_ts(weekly.get("reset_time")) if weekly_enabled else 0
    fiveh_enabled = bool(fiveh and not fiveh.get("disabled"))
    fiveh_rem = float(fiveh.get("remaining_fraction", 1.0)) if fiveh_enabled else 1.0
    fiveh_reset = _parse_iso_ts(fiveh.get("reset_time")) if fiveh_enabled else 0

    # 1. Weekly quota exhausted -> blocked until weekly reset
    if weekly_enabled and weekly_rem <= 0.0:
        if weekly_reset > 0:
            return "RATE_LIMITED", weekly_reset, max(0, int(weekly_reset - now))
        return "LIMITED_NO_RESET", 0, 0

    # 2. 5-hour quota exhausted -> blocked until 5h reset
    if fiveh_enabled and fiveh_rem <= 0.0:
        if fiveh_reset > 0:
            return "RATE_LIMITED", fiveh_reset, max(0, int(fiveh_reset - now))
        return "LIMITED_NO_RESET", 0, 0

    # 3. Both weekly and 5h buckets currently report remaining_fraction > 0
    if prev_waiting > 0:
        if now < prev_waiting + RESET_SETTLE:
            # Allow an unplanned/early full refill even while waiting for a future scheduled reset.
            is_weekly_wait = (prev_waiting - error_ts) > 6 * 3600 or (halt_resets_at - error_ts) > 6 * 3600
            early_refill = (
                (not weekly_enabled or weekly_rem >= (AGY_EARLY_RESET_MIN_FRAC if is_weekly_wait else AGY_MIN_BUCKET_FRAC))
                and (not fiveh_enabled or fiveh_rem >= AGY_EARLY_RESET_MIN_FRAC)
                and (now - error_ts >= 60)
            )
            if early_refill:
                return "READY_TO_RESUME", int(now - RESET_SETTLE), 0
            return "RATE_LIMITED", prev_waiting, max(0, int(prev_waiting - now))
        # Guard against server clock skew where the same near-empty 5h window hasn't rolled over yet
        if fiveh_reset and fiveh_reset == prev_waiting and fiveh_rem < AGY_MIN_BUCKET_FRAC:
            return "RATE_LIMITED", prev_waiting, 0
        if weekly_enabled and weekly_rem < AGY_MIN_BUCKET_FRAC:
            return "RATE_LIMITED", weekly_reset or prev_waiting, max(0, int((weekly_reset or prev_waiting) - now))
        return "READY_TO_RESUME", prev_waiting, 0

    # 4. If either enabled bucket still has only dust headroom (<5%), do not resume on a rolling 5h reset_time.
    if weekly_enabled and weekly_rem < AGY_MIN_BUCKET_FRAC and weekly_reset > now:
        return "RATE_LIMITED", weekly_reset, max(0, int(weekly_reset - now))
    if fiveh_enabled and fiveh_rem < AGY_MIN_BUCKET_FRAC and fiveh_reset > now:
        return "RATE_LIMITED", fiveh_reset, max(0, int(fiveh_reset - now))

    # 5. Missed the pre-reset window (e.g. daemon started/woke after reset): check if 5h window rolled over after error_ts
    if fiveh_reset > 0:
        window_start = fiveh_reset - 5 * 3600
        if window_start > error_ts - 60:
            if now < window_start + RESET_SETTLE:
                return "RATE_LIMITED", window_start, max(0, int(window_start - now))
            return "READY_TO_RESUME", window_start, 0

    # 6. Unplanned/early quota reset: Google refilled the exhausted bucket(s) before the scheduled reset time.
    is_weekly_halt = (halt_resets_at > 0 and halt_resets_at - error_ts > 6 * 3600) or (
        now - error_ts > 6 * 3600 and weekly_enabled
    )
    if now - error_ts >= 60:
        weekly_ok = (not weekly_enabled) or weekly_rem >= (AGY_EARLY_RESET_MIN_FRAC if is_weekly_halt else AGY_MIN_BUCKET_FRAC)
        fiveh_ok = (not fiveh_enabled) or fiveh_rem >= AGY_EARLY_RESET_MIN_FRAC
        if weekly_ok and fiveh_ok:
            return "READY_TO_RESUME", int(now - RESET_SETTLE), 0

    # 7. Still inside the same 5h window where the halt happened (e.g., <1% left, too small for prompt, or cache lag)
    if fiveh_reset > 0 and fiveh_rem < 0.999 and fiveh_reset > now:
        return "RATE_LIMITED", fiveh_reset, max(0, int(fiveh_reset - now))

    # 8. Fresh 100% full window with no active reset_time yet (no call made since reset)
    if fiveh_rem >= 0.999 and now - error_ts >= 60:
        return "READY_TO_RESUME", int(now - RESET_SETTLE), 0

    return "LIMITED_NO_RESET", 0, 0


def _nearest_error_ts(error_timestamps: list[int], anchor_ts: int, fallback_ts: int) -> int:
    if anchor_ts and error_timestamps:
        best = 0
        best_dist = 10**9
        for ts in error_timestamps:
            if -10 <= ts - anchor_ts <= 600:
                dist = abs(ts - anchor_ts)
                if dist < best_dist:
                    best = ts
                    best_dist = dist
        if best:
            return best
    return anchor_ts or fallback_ts


def _find_prev_agy_state(state: dict, pid: int, halt_key: str) -> dict:
    if not state:
        return {}
    if halt_key in state:
        return state[halt_key] or {}
    for k, v in state.items():
        if k.startswith(f"agy:{pid}:") and isinstance(v, dict) and (v.get("waiting_for_reset") or v.get("waiting_for_transient")):
            return v
    return {}


def _recent_transient_attempts(state: dict, pid: int, now: float) -> list[int]:
    entry = state.get(f"agy-transient-hist:{pid}")
    raw = entry.get("attempts") if isinstance(entry, dict) else (entry if isinstance(entry, list) else [])
    if not isinstance(raw, list):
        return []
    return [int(t) for t in raw if isinstance(t, (int, float)) and 0 <= now - t <= TRANSIENT_RETRY_WINDOW]


def _load_log_scan_cache() -> dict:
    try:
        if LOG_SCAN_CACHE_FILE.exists():
            data = json.loads(LOG_SCAN_CACHE_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
    except Exception:
        pass
    return {}


def _save_log_scan_cache(cache: dict):
    try:
        LOG_SCAN_CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = LOG_SCAN_CACHE_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(cache), encoding="utf-8")
        tmp.replace(LOG_SCAN_CACHE_FILE)
    except Exception:
        pass


def _full_log_fallback_details(log: Path, cache: dict) -> tuple[dict | None, bool]:
    """Returns full-log parsed details when the 256 KB tail missed older weekly errors, cached by (size, mtime_ns)."""
    try:
        st = log.stat()
    except OSError:
        return None, False
    key = str(log)
    sig = [st.st_size, st.st_mtime_ns]
    cached = cache.get(key)
    if isinstance(cached, dict) and cached.get("sig") == sig and isinstance(cached.get("details"), dict):
        return cached["details"], False
    full = parse_agy_log_details(log, tail_bytes=0)
    if full is None:
        return None, False
    compact = {
        "open_halt": full["open_halt"],
        "last_error_ts": full["last_error_ts"],
        "last_error_resets_at": full["last_error_resets_at"],
        "last_error_msg": full["last_error_msg"],
        "last_error_kind": full["last_error_kind"],
        "error_timestamps": full["error_timestamps"][-32:],
        "traj_to_conv": full["traj_to_conv"],
        "traj_last_ts": full["traj_last_ts"],
        "conversation": full["conversation"],
        "truncated": False,
    }
    cache[key] = {"sig": sig, "details": compact}
    return compact, True


def _seat_lock_is_working(pid: int) -> bool:
    sf = SEAT_LOCK_AGY_DIR / f"{pid}.json"
    if not sf.exists():
        return False
    try:
        data = json.loads(sf.read_text(encoding="utf-8", errors="ignore"))
        return str(data.get("state") or "").lower() == "working"
    except Exception:
        return False


def get_agy_records(now: float | None = None, state: dict | None = None, recover_transient: bool = True) -> list:
    now = time.time() if now is None else now
    state = state or {}
    procs = find_agy_processes()

    # Resolve open logs for every live agy process first so we know which logs are shared across PIDs.
    proc_logs = []
    log_counts: dict[Path, int] = {}
    for p in procs:
        log = agy_log_for_proc(p["pid"], p["start"])
        proc_logs.append((p, log))
        if log is not None:
            log_counts[log] = log_counts.get(log, 0) + 1

    log_details_cache: dict[Path, dict | None] = {}
    scan_cache = _load_log_scan_cache()
    scan_cache_dirty = False
    usage_fetched = False
    usage_data = None

    def get_usage():
        nonlocal usage_fetched, usage_data
        if not usage_fetched:
            usage_data = fetch_agy_usage()
            usage_fetched = True
        return usage_data

    records = []
    for p, log in proc_logs:
        pid = p["pid"]
        rec = {
            "pid": pid, "tty": p["tty"], "target": p["target"], "log": str(log) if log else "",
            "status": "OK", "error_ts": 0, "resets_at": 0, "seconds_remaining": 0,
            "conversation": "", "error_id": "", "state_key": "", "halt_kind": "", "message": "",
            "early_reset": False,
        }
        if log is None:
            rec["status"] = "NO_LOG"
            records.append(rec)
            continue

        if log not in log_details_cache:
            det = parse_agy_log_details(log)
            if det and det.get("truncated") and not det.get("open_halt") and not det.get("last_error_ts"):
                full_det, dirty = _full_log_fallback_details(log, scan_cache)
                if dirty:
                    scan_cache_dirty = True
                if full_det is not None:
                    det = full_det
            log_details_cache[log] = det
        details = log_details_cache[log]
        if not details:
            records.append(rec)
            continue

        shared_log = log_counts.get(log, 0) > 1
        open_halt = details["open_halt"]
        last_error_ts = details["last_error_ts"]
        last_error_resets_at = int(details.get("last_error_resets_at") or 0)
        last_error_kind = details.get("last_error_kind") or "quota"
        has_tracked_wait = any(
            k.startswith(f"agy:{pid}:") and isinstance(v, dict) and (v.get("waiting_for_reset") or v.get("waiting_for_transient"))
            for k, v in state.items()
        )

        # Only spend a screen read when this process's log has an eligible error (up to 8 days for weekly quota)
        # or an active tracked wait, and skip when seat-lock already knows the session is actively working.
        err_max_age = TRANSIENT_MAX_AGE if last_error_kind == "transient" else (
            AGY_MAX_WEEKLY_HALT_AGE if (last_error_resets_at > last_error_ts + 6 * 3600 or last_error_resets_at > now or shared_log) else AGY_MAX_HALT_AGE
        )
        recent_log_err = bool(
            last_error_ts
            and (now - last_error_ts <= err_max_age)
            and (last_error_kind != "transient" or recover_transient)
        )
        open_halt_max_age = TRANSIENT_MAX_AGE if (open_halt and open_halt.get("kind") == "transient") else (
            AGY_MAX_WEEKLY_HALT_AGE if (
                open_halt and (open_halt.get("resets_at", 0) > open_halt.get("error_ts", 0) + 6 * 3600 or open_halt.get("resets_at", 0) > now)
            ) else AGY_MAX_HALT_AGE
        )
        open_halt_eligible = bool(
            open_halt
            and (not shared_log)
            and (open_halt.get("kind") != "transient" or recover_transient)
            and (now - open_halt["error_ts"] <= open_halt_max_age or has_tracked_wait)
        )
        should_read_screen = bool(
            not _seat_lock_is_working(pid)
            and (
                open_halt_eligible
                or (shared_log and (recent_log_err or has_tracked_wait))
                or has_tracked_wait
            )
        )
        screen = inspect_agy_screen_for_limits(p["target"]) if should_read_screen else {
            "readable": False, "working": False, "halted": False, "halt_kind": "",
            "error_id": "", "trajectory_id": "", "error_step": 0, "resets_in": 0,
            "weekly_reset_hint": False, "model": "", "message": "",
        }

        halt_error_ts = 0
        halt_resets_at = 0
        halt_conv = ""
        halt_error_id = screen["error_id"]
        halt_kind = ""
        halt_msg = ""

        def _ensure_traj_mapping(tid: str):
            nonlocal details
            if tid and tid not in details["traj_to_conv"] and details.get("truncated"):
                full = parse_agy_log_details(log, tail_bytes=0)
                if full:
                    details = full
                    log_details_cache[log] = full

        if shared_log:
            # Shared log across multiple agy PIDs: require live screen confirmation so healthy siblings are untouched.
            if screen["halted"]:
                tid = screen["trajectory_id"]
                _ensure_traj_mapping(tid)
                halt_conv = details["traj_to_conv"].get(tid, "") if tid else ""
                last_step, last_ts = _read_agy_transcript_tail(halt_conv) if halt_conv else (-1, 0)
                if screen["error_step"] > 0 and last_step > screen["error_step"]:
                    # Conversation already progressed past this error step.
                    records.append(rec)
                    continue
                anchor_ts = last_ts or (details["traj_last_ts"].get(tid, 0) if tid else 0)
                halt_error_ts = _nearest_error_ts(details["error_timestamps"], anchor_ts, last_error_ts)
                halt_kind = screen.get("halt_kind") or last_error_kind or "quota"
                halt_msg = screen.get("message") or details.get("last_error_msg") or ""
                if halt_kind == "quota" and screen["resets_in"] > 0 and halt_error_ts:
                    halt_resets_at = halt_error_ts + screen["resets_in"]
            elif has_tracked_wait and not screen["working"]:
                # Preserve an already-tracked wait if an overlay (e.g. /usage) temporarily hides the banner,
                # unless the conversation transcript progressed past the halted step.
                prev = _find_prev_agy_state(state, pid, "")
                prev_conv = prev.get("conversation") or ""
                prev_step = int(prev.get("error_step") or 0)
                last_step, _ = _read_agy_transcript_tail(prev_conv) if prev_conv else (-1, 0)
                if not (prev_step > 0 and last_step > prev_step):
                    halt_error_ts = int(prev.get("error_ts") or last_error_ts or 0)
                    halt_conv = prev_conv
                    halt_error_id = prev.get("error_id") or ""
                    halt_kind = prev.get("halt_kind") or "quota"
                    halt_msg = prev.get("message") or ""
        else:
            # Dedicated log for this PID
            if open_halt and not screen["working"]:
                halt_error_ts = open_halt["error_ts"]
                halt_resets_at = open_halt["resets_at"]
                halt_conv = open_halt["conversation"]
                halt_kind = open_halt.get("kind") or "quota"
                halt_msg = open_halt.get("message") or screen.get("message") or ""
                if halt_kind == "quota" and not halt_resets_at and screen["resets_in"] > 0:
                    halt_resets_at = halt_error_ts + screen["resets_in"]
            elif screen["halted"]:
                tid = screen["trajectory_id"]
                _ensure_traj_mapping(tid)
                halt_conv = details["traj_to_conv"].get(tid, "") or details["conversation"]
                last_step, last_ts = _read_agy_transcript_tail(halt_conv) if halt_conv else (-1, 0)
                if screen["error_step"] > 0 and last_step > screen["error_step"]:
                    records.append(rec)
                    continue
                anchor_ts = last_ts or (details["traj_last_ts"].get(tid, 0) if tid else 0)
                halt_error_ts = _nearest_error_ts(details["error_timestamps"], anchor_ts, last_error_ts)
                halt_kind = screen.get("halt_kind") or last_error_kind or "quota"
                halt_msg = screen.get("message") or details.get("last_error_msg") or ""
                if halt_kind == "quota" and screen["resets_in"] > 0 and halt_error_ts:
                    halt_resets_at = halt_error_ts + screen["resets_in"]

        if not halt_error_ts:
            records.append(rec)
            continue

        halt_key = f"agy:{pid}:{halt_error_id}" if halt_error_id else f"agy:{pid}:{halt_error_ts}"
        prev_entry = _find_prev_agy_state(state, pid, halt_key)

        if halt_kind == "transient":
            if not recover_transient or now - halt_error_ts > TRANSIENT_MAX_AGE:
                records.append(rec)
                continue
            recent_hist = _recent_transient_attempts(state, pid, now)
            rec.update(
                error_ts=halt_error_ts,
                resets_at=0,
                conversation=halt_conv,
                error_id=halt_error_id,
                state_key=halt_key,
                error_step=screen["error_step"] or int(prev_entry.get("error_step") or 0),
                halt_kind="transient",
                message=halt_msg,
            )
            if prev_entry.get("recovered_at"):
                rec["status"] = "RECOVERED"
            elif len(recent_hist) >= TRANSIENT_MAX_RETRIES:
                rec["status"] = "TRANSIENT_CAPPED"
            else:
                cooldown = TRANSIENT_BACKOFF[len(recent_hist)]
                recover_at = halt_error_ts + cooldown
                rec["resets_at"] = recover_at
                if now < recover_at:
                    rec["status"] = "TRANSIENT_WAIT"
                    rec["seconds_remaining"] = max(0, int(recover_at - now))
                else:
                    rec["status"] = "READY_TO_RECOVER"
            records.append(rec)
            continue

        prev_waiting = int(prev_entry.get("waiting_for_reset") or 0)

        # Enforce halt age limits: ignore untracked halts older than AGY_MAX_HALT_AGE
        # (AGY_MAX_WEEKLY_HALT_AGE for weekly/future resets or screens showing a dated/weekly reset).
        is_weekly_or_future = (
            halt_resets_at > now
            or halt_resets_at > halt_error_ts + 6 * 3600
            or last_error_resets_at > now
            or bool(screen.get("weekly_reset_hint"))
        )
        max_untracked_age = AGY_MAX_WEEKLY_HALT_AGE if is_weekly_or_future else AGY_MAX_HALT_AGE
        if halt_resets_at > 0:
            if now >= halt_resets_at + RESET_SETTLE and now - halt_error_ts > max_untracked_age and now - halt_resets_at > AGY_MAX_HALT_AGE:
                records.append(rec)
                continue
        else:
            if prev_waiting > 0:
                if now > prev_waiting + AGY_MAX_HALT_AGE:
                    records.append(rec)
                    continue
            elif now - halt_error_ts > max_untracked_age:
                records.append(rec)
                continue

        rec.update(
            error_ts=halt_error_ts,
            resets_at=halt_resets_at,
            conversation=halt_conv,
            error_id=halt_error_id,
            state_key=halt_key,
            error_step=screen["error_step"] or int(prev_entry.get("error_step") or 0),
            halt_kind="quota",
            message=halt_msg,
        )

        if halt_resets_at > 0:
            if now < halt_resets_at + RESET_SETTLE:
                # Check `agy usage --json` in case Google issued an unplanned/early quota reset
                # (while keeping sessions whose model group is still exhausted in RATE_LIMITED).
                model = get_agy_model_for_proc(pid, p["cmd_str"], screen["model"])
                early_entry = state.get(f"agy-early-reset:{pid}") or {}
                in_early_cooldown = bool(
                    isinstance(early_entry, dict) and now - float(early_entry.get("at") or 0) < AGY_EARLY_RESET_COOLDOWN
                )
                usage = get_usage()
                if usage is not None and not in_early_cooldown:
                    st, r_at, rem = resolve_agy_usage_reset(
                        usage, model, halt_error_ts, now, prev_waiting=prev_waiting, halt_resets_at=halt_resets_at
                    )
                    if st == "READY_TO_RESUME":
                        rec["status"] = "READY_TO_RESUME"
                        rec["resets_at"] = r_at
                        rec["seconds_remaining"] = 0
                        rec["early_reset"] = True
                        records.append(rec)
                        continue
                rec["status"] = "RATE_LIMITED"
                rec["seconds_remaining"] = max(0, int(halt_resets_at - now))
            else:
                rec["status"] = "READY_TO_RESUME"
        elif prev_entry.get("resumed_for_reset"):
            rec["status"] = "READY_TO_RESUME"
            rec["resets_at"] = int(prev_entry["resumed_for_reset"])
        else:
            model = get_agy_model_for_proc(pid, p["cmd_str"], screen["model"])
            st, r_at, rem = resolve_agy_usage_reset(
                get_usage(), model, halt_error_ts, now, prev_waiting=prev_waiting, halt_resets_at=halt_resets_at
            )
            rec["status"] = st
            rec["resets_at"] = r_at
            rec["seconds_remaining"] = rem

        records.append(rec)
    if scan_cache_dirty:
        _save_log_scan_cache(scan_cache)
    return records


def _run_send_to_tty(cmd: list[str], timeout: int = 35) -> tuple[int, str]:
    """Runs send_to_tty with bounded wait env and kills the full process group on timeout."""
    env = dict(os.environ)
    env.setdefault("BRIDGE_PROMPT_WAIT_SECS", "15")
    env.setdefault("BRIDGE_PROMPT_POLL_SECS", "3")
    if subprocess.run is not _ORIG_SUBPROCESS_RUN:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=timeout, env=env)
        return proc.returncode, (proc.stdout or "").strip()
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env,
        start_new_session=True,
    )
    try:
        stdout, _stderr = proc.communicate(timeout=timeout)
        return proc.returncode, (stdout or "").strip()
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            pass
        proc.wait()
        raise


def resume_agy_session(target: str, pid: int, resets_at: int, early_reset: bool = False) -> bool:
    send_cmd = find_send_to_tty()
    when = datetime.datetime.fromtimestamp(resets_at).strftime("%H:%M") if resets_at else "now"
    if early_reset:
        msg = (
            "[from agy-auto-resume] Your quota reset early (usage is now refilled). "
            "Your last turn stopped on a quota error (RESOURCE_EXHAUSTED) before you answered. "
            "Carry on with the user's last request and the task you were doing; "
            "first check any file you were editing for a half-made change."
        )
        log_event(f"Resuming agy session {target} (pid {pid}) via {send_cmd} - unplanned/early quota reset")
    else:
        msg = (
            f"[from agy-auto-resume] Your quota reset at {when}. "
            "Your last turn stopped on a quota error (RESOURCE_EXHAUSTED) before you answered. "
            "Carry on with the user's last request and the task you were doing; "
            "first check any file you were editing for a half-made change."
        )
        log_event(f"Resuming agy session {target} (pid {pid}) via {send_cmd} - quota reset at {when}")
    try:
        rc, out = _run_send_to_tty([send_cmd, target, msg], timeout=35)
        log_event(f"Resume command result for {target}: {out}")
        return rc == 0 and out.startswith("sent") and "unsubmitted" not in out
    except Exception as e:
        log_event(f"Failed to resume {target}: {e}")
        return False


def recover_agy_transient(target: str, pid: int, error_msg: str = "") -> bool:
    send_cmd = find_send_to_tty()
    short_err = re.sub(r"\s+", " ", (error_msg or "transient backend error").strip())[:140]
    msg = (
        f"[from agy-self-recover] Your last turn stopped on a transient backend error ({short_err}) before you answered. "
        "Continue with the user's last request from where you stopped; "
        "first check any file or command you were working on so nothing is half-done or duplicated."
    )
    log_event(f"Recovering agy session {target} (pid {pid}) via {send_cmd} after transient error: {short_err}")
    try:
        rc, out = _run_send_to_tty([send_cmd, target, msg], timeout=35)
        log_event(f"Transient recovery result for {target}: {out}")
        return rc == 0 and out.startswith("sent") and "unsubmitted" not in out
    except Exception as e:
        log_event(f"Failed to recover {target}: {e}")
        return False


def check_agy(state: dict, now: float, recover_transient: bool = True) -> tuple[bool, bool]:
    """Resumes agy sessions whose quota has reset or that hit a transient backend error.

    Returns (state_changed, any_waiting).
    """
    changed = False
    waiting = False
    live_keys = set()
    for r in get_agy_records(now, state=state, recover_transient=recover_transient):
        if r["status"] not in (
            "RATE_LIMITED", "READY_TO_RESUME", "LIMITED_NO_RESET",
            "TRANSIENT_WAIT", "READY_TO_RECOVER", "TRANSIENT_CAPPED", "RECOVERED",
        ):
            continue
        key = r.get("state_key") or f"agy:{r['pid']}:{r['error_ts']}"
        live_keys.add(key)
        entry = state.get(key) or {}
        if r["status"] == "RECOVERED":
            continue
        if r["status"] == "LIMITED_NO_RESET":
            if not entry.get("noted_no_reset"):
                log_event(f"agy session {r['target']} (pid {r['pid']}) hit a quota error with no reset time; not resuming it automatically")
                state[key] = {"noted_no_reset": True, "pid": r["pid"], "target": r["target"]}
                changed = True
        elif r["status"] == "RATE_LIMITED":
            waiting = True
            if entry.get("waiting_for_reset") != r["resets_at"]:
                log_event(f"agy session {r['target']} (pid {r['pid']}) entered quota limit. Resets in {format_countdown(r['seconds_remaining'])}")
                state[key] = {
                    "waiting_for_reset": r["resets_at"],
                    "halt_kind": "quota",
                    "pid": r["pid"],
                    "target": r["target"],
                    "error_ts": r["error_ts"],
                    "conversation": r.get("conversation") or "",
                    "error_id": r.get("error_id") or "",
                    "error_step": r.get("error_step") or 0,
                    "message": r.get("message") or "",
                }
                changed = True
        elif r["status"] == "READY_TO_RESUME":
            if not entry.get("resumed_for_reset"):
                is_early = bool(r.get("early_reset"))
                ok = (
                    resume_agy_session(r["target"], r["pid"], r["resets_at"], early_reset=True)
                    if is_early
                    else resume_agy_session(r["target"], r["pid"], r["resets_at"])
                )
                if ok:
                    state[key] = {
                        "resumed_for_reset": r["resets_at"],
                        "resumed_at": int(now),
                        "halt_kind": "quota",
                        "pid": r["pid"],
                        "target": r["target"],
                        "early_reset": is_early,
                    }
                    if is_early:
                        state[f"agy-early-reset:{r['pid']}"] = {"pid": r["pid"], "at": int(now), "key": key}
                    changed = True
        elif r["status"] == "TRANSIENT_WAIT":
            waiting = True
            if entry.get("waiting_for_transient") != r["resets_at"]:
                log_event(
                    f"agy session {r['target']} (pid {r['pid']}) hit transient error ({(r.get('message') or '')[:120]}); "
                    f"retrying in {format_countdown(r['seconds_remaining'])}"
                )
                state[key] = {
                    "waiting_for_transient": r["resets_at"],
                    "halt_kind": "transient",
                    "pid": r["pid"],
                    "target": r["target"],
                    "error_ts": r["error_ts"],
                    "conversation": r.get("conversation") or "",
                    "error_id": r.get("error_id") or "",
                    "error_step": r.get("error_step") or 0,
                    "message": r.get("message") or "",
                }
                changed = True
        elif r["status"] == "READY_TO_RECOVER":
            if not entry.get("recovered_at"):
                if recover_agy_transient(r["target"], r["pid"], r.get("message") or ""):
                    state[key] = {
                        "recovered_at": int(now),
                        "halt_kind": "transient",
                        "pid": r["pid"],
                        "target": r["target"],
                        "error_ts": r["error_ts"],
                    }
                    recent_hist = _recent_transient_attempts(state, r["pid"], now)
                    recent_hist.append(int(now))
                    state[f"agy-transient-hist:{r['pid']}"] = {"pid": r["pid"], "attempts": recent_hist}
                    changed = True
        elif r["status"] == "TRANSIENT_CAPPED":
            if not entry.get("noted_transient_capped"):
                log_event(
                    f"agy session {r['target']} (pid {r['pid']}) reached transient recovery cap "
                    f"({TRANSIENT_MAX_RETRIES} retries in {TRANSIENT_RETRY_WINDOW // 60}m); leaving stopped for user"
                )
                state[key] = {
                    "noted_transient_capped": True,
                    "halt_kind": "transient",
                    "pid": r["pid"],
                    "target": r["target"],
                    "error_ts": r["error_ts"],
                }
                changed = True
    # A halt that ended (the session answered again) or whose process is gone no longer needs its entry.
    for k in list(state.keys()):
        if k.startswith("agy:") and k not in live_keys:
            entry = state.get(k) or {}
            resumed_at = entry.get("resumed_at") or 0
            recovered_at = entry.get("recovered_at") or 0
            keep_resumed = bool(resumed_at and now - resumed_at <= 24 * 3600 and pid_alive(entry.get("pid") or 0))
            keep_recovered = bool(recovered_at and now - recovered_at <= TRANSIENT_MAX_AGE and pid_alive(entry.get("pid") or 0))
            if not (keep_resumed or keep_recovered):
                state.pop(k, None)
                changed = True
        elif k.startswith("agy-early-reset:"):
            entry = state.get(k) or {}
            s_pid = entry.get("pid") if isinstance(entry, dict) else 0
            at_ts = float(entry.get("at") or 0) if isinstance(entry, dict) else 0
            if now - at_ts >= AGY_EARLY_RESET_COOLDOWN or not pid_alive(s_pid or 0):
                state.pop(k, None)
                changed = True
        elif k.startswith("agy-transient-hist:"):
            entry = state.get(k) or {}
            s_pid = entry.get("pid") if isinstance(entry, dict) else 0
            recent = _recent_transient_attempts(state, s_pid or 0, now)
            if not recent or not pid_alive(s_pid or 0):
                state.pop(k, None)
                changed = True
    return changed, waiting


def format_countdown(seconds: int) -> str:
    if seconds <= 0:
        return "00:00:00"
    m, s = divmod(seconds, 60)
    h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def cmd_status(recover_transient: bool = True):
    records = get_session_records()
    if not records:
        print("No active Codex sessions found.")
    else:
        print(f"{'TARGET':<16} {'PID':<8} {'TTY':<8} {'5H-USED':<10} {'RESETS IN':<12} {'WEEKLY':<10} {'STATUS':<15} {'CWD'}")
        print("-" * 105)
        for r in records:
            countdown = format_countdown(r["seconds_remaining"]) if r["resets_at"] else "-"
            used_5h = f"{r['5h_used']:.1f}%"
            used_wk = f"{r['weekly_used']:.1f}%"
            print(f"{r['target']:<16} {r['pid']:<8} {r['tty']:<8} {used_5h:<10} {countdown:<12} {used_wk:<10} {r['status']:<15} {r['cwd']}")

    agy = get_agy_records(state=load_state(), recover_transient=recover_transient)
    print()
    if not agy:
        print("No active agy sessions found.")
    else:
        print(f"{'AGY TARGET':<16} {'PID':<8} {'TTY':<8} {'RESETS IN':<12} {'STATUS':<18} {'CONVERSATION':<14} {'LOG'}")
        print("-" * 105)
        for r in agy:
            countdown = format_countdown(r["seconds_remaining"]) if r["resets_at"] else "-"
            print(f"{r['target']:<16} {r['pid']:<8} {r['tty']:<8} {countdown:<12} {r['status']:<18} {(r['conversation'] or '-')[:12]:<14} {os.path.basename(r['log']) or '-'}")
    return 0


def resume_session(target: str, pid: int, reason: str = "quota reset") -> bool:
    send_cmd = find_send_to_tty()
    msg = (
        "[from codex-auto-resume] Retry after a quota interruption. "
        "Check for superseding orders and existing jobs first. Resume only outstanding authorized work. "
        "Check for any half-made edits in the files you were writing when interrupted, "
        "fix or report them, and proceed with the remaining tasks."
    )
    log_event(f"Resuming session {target} (pid {pid}) via {send_cmd} - reason: {reason}")
    try:
        rc, out = _run_send_to_tty([send_cmd, target, msg], timeout=35)
        log_event(f"Resume command result for {target}: {out}")
        return rc == 0 and out.startswith("sent") and "unsubmitted" not in out
    except Exception as e:
        log_event(f"Failed to resume {target}: {e}")
        return False


def _live_codex_limits():
    """Read only quota counters from the existing local daemon, never auth data."""
    path = Path(__file__).resolve().parents[2] / "codex/custom-build/session-helpers/live_rpc.py"
    if not path.is_file():
        path = Path.home() / ".local/lib/codex-session-helpers/live_rpc.py"
    try:
        spec = importlib.util.spec_from_file_location("resume_rpc", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        rpc = mod.LiveRPC(home=CODEX_HOME)
        try:
            result = rpc.call("account/rateLimits/read", {})
            return (result.get("rateLimitsByLimitId") or {}).get("codex") or {}
        finally:
            rpc.close()
    except Exception:
        return {}  # daemon unavailable: retain the original scheduled retry


def _new_week_available(limits, old_reset):
    """A different, later weekly window with capacity can supersede an old dated halt."""
    windows = [limits.get(k) for k in ("primary", "secondary") if limits.get(k)]
    if limits.get("rateLimitReachedType") or not windows:
        return False
    if not all(isinstance(w, dict) and isinstance(w.get("usedPercent"), (float, int))
               and 0 <= w["usedPercent"] < 100 for w in windows):
        return False
    return any(w.get("windowDurationMins") == 10080
               and isinstance(w.get("resetsAt"), (int, float))
               and w["resetsAt"] > old_reset + 600 for w in windows)


def cmd_check(recover_transient: bool = True) -> int:
    """One-shot check: inspects sessions and resumes any whose reset timestamp or transient backoff has passed."""
    records = get_session_records()
    state = load_state()
    state_changed = False
    now = time.time()
    any_waiting = False

    active_pids = {r["pid"] for r in records}
    active_threads = {r.get("thread_id") for r in records if r.get("thread_id")}

    # Prune dead PID / expired thread state entries left over from previous boots
    for k in list(state.keys()):
        entry = state.get(k)
        if not isinstance(entry, dict):
            continue
        if k.startswith("thread:"):
            tid = k.split(":", 1)[1]
            resumed_at = entry.get("resumed_at") or 0
            if tid not in active_threads and resumed_at and (now - resumed_at > 24 * 3600):
                state.pop(k, None)
                state_changed = True
        else:
            s_pid = entry.get("pid")
            if isinstance(s_pid, int) and s_pid not in active_pids and not pid_alive(s_pid):
                state.pop(k, None)
                state_changed = True

    if state_changed:
        save_state(state)

    live_limits = None
    for r in records:
        t_key = f"{r['target']}:{r['pid']}"
        tid = r.get("thread_id") or ""
        th_key = f"thread:{tid}" if tid else ""
        s_data = state.get(t_key, {})
        th_data = state.get(th_key, {}) if th_key else {}

        if r["rate_limited"]:
            resets_at = r["resets_at"]
            already_resumed = (
                (s_data.get("resumed_for_reset") == resets_at)
                or (bool(th_key) and th_data.get("resumed_for_reset") == resets_at)
            )
            # An early attempt can still hit the old limit. Preserve the
            # scheduled retry and suppress repeat early sends across restarts.
            tried_early = th_data.get("early_for_reset") == resets_at
            early = False
            err = r.get("active_limit_error") or {}
            if (r.get("mac_bound") and not already_resumed and not tried_early and resets_at > now
                    and err.get("error_ts") and resets_at - err["error_ts"] > 6 * 3600
                    and now - err["error_ts"] > 60):
                if live_limits is None:
                    live_limits = _live_codex_limits()
                early = _new_week_available(live_limits, resets_at)
            if not early and resets_at and now < (resets_at + 15):
                # Active rate limit waiting (covers both pre-reset and 15s post-reset settle buffer)
                if not already_resumed:
                    any_waiting = True
                    if s_data.get("waiting_for_reset") != resets_at or (th_key and th_data.get("waiting_for_reset") != resets_at):
                        entry = {
                            "waiting_for_reset": resets_at,
                            "target": r["target"],
                            "pid": r["pid"],
                        }
                        if tried_early:
                            entry["early_for_reset"] = resets_at
                        if tid:
                            entry["thread_id"] = tid
                        state[t_key] = entry
                        if th_key:
                            state[th_key] = dict(entry)
                        save_state(state)
                        rem = max(0, int(resets_at - now))
                        log_event(f"Session {r['target']} (pid {r['pid']}) entered rate-limit. Resets in {format_countdown(rem)}")
            elif early or (resets_at and now >= (resets_at + 15)):
                was_waiting = (
                    (s_data.get("waiting_for_reset") == resets_at)
                    or (bool(th_key) and th_data.get("waiting_for_reset") == resets_at)
                )
                untracked_active_halt = bool(r.get("active_limit_error") or r.get("screen_limited")) and (now - resets_at <= 12 * 3600)
                if not already_resumed and (early or was_waiting or untracked_active_halt):
                    if r.get("mac_bound"):
                        if (not early and r["status"] != "READY_TO_RESUME") or _seat_engine().codex_thread(r["pid"]) != tid:
                            continue
                        current = get_thread_info_for_proc(dict(bound_thread=tid, cwd="", cmd_str=""))
                        if current["active_limit_error"] != r["active_limit_error"]:
                            continue
                    reason = "new weekly quota available" if early else f"quota reset at {datetime.datetime.fromtimestamp(resets_at)}"
                    success = resume_session(r["target"], r["pid"], reason=reason)
                    if success:
                        entry = {
                            "resumed_for_reset": resets_at,
                            "resumed_at": int(now),
                            "target": r["target"],
                            "pid": r["pid"],
                        }
                        if early:
                            entry["early_for_reset"] = entry.pop("resumed_for_reset")
                            entry["waiting_for_reset"] = resets_at
                        if tid:
                            entry["thread_id"] = tid
                        state[t_key] = entry
                        if th_key:
                            state[th_key] = dict(entry)
                        save_state(state)
            else:
                any_waiting = True
        else:
            # Session is healthy / not rate limited; clear waiting state if any
            changed = False
            if t_key in state:
                state.pop(t_key, None)
                changed = True
            # Keep only the early-attempt guard while the retry is in flight.
            if th_key and th_key in state and (th_data.get("early_for_reset") or 0) <= now:
                state.pop(th_key, None)
                changed = True
            if changed:
                save_state(state)

    agy_changed, agy_waiting = check_agy(state, now, recover_transient=recover_transient)
    if agy_changed:
        save_state(state)

    return 2 if (any_waiting or agy_waiting) else 0


def cmd_watch(poll_interval: int = 30, recover_transient: bool = True):
    log_event(f"Starting codex-auto-resume watcher (poll interval {poll_interval}s)...")
    try:
        while True:
            cmd_check(recover_transient=recover_transient)
            time.sleep(poll_interval)
    except KeyboardInterrupt:
        log_event("Watcher stopped by user.")
        return 0


LAUNCHD_LABEL = "com.ai-management.codex-auto-resume"


def _launchd_plist() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{LAUNCHD_LABEL}.plist"


def cmd_install_launchd():
    import plistlib

    plist_path = _launchd_plist()
    plist_path.parent.mkdir(parents=True, exist_ok=True)
    BRIDGE_DIR.mkdir(parents=True, exist_ok=True)
    out_log = str(BRIDGE_DIR / "codex_resume.launchd.log")
    home = str(Path.home())
    data = {
        "Label": LAUNCHD_LABEL,
        "ProgramArguments": [sys.executable, "-B", str(Path(__file__).resolve()), "--check"],
        "StartInterval": 30,
        "RunAtLoad": True,
        "Nice": 10,
        "ProcessType": "Background",
        "EnvironmentVariables": {"PATH": f"{home}/.local/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"},
        "StandardOutPath": out_log,
        "StandardErrorPath": out_log,
    }
    with open(plist_path, "wb") as f:
        plistlib.dump(data, f)
    print(f"Written: {plist_path}")
    domain = f"gui/{os.getuid()}"
    subprocess.run(["launchctl", "bootout", domain, str(plist_path)], check=False,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    res = subprocess.run(["launchctl", "bootstrap", domain, str(plist_path)])
    if res.returncode != 0:
        print(f"launchctl bootstrap failed (exit {res.returncode})")
        return 1
    print(f"Loaded {LAUNCHD_LABEL} (runs --check every 30 s, Nice=10, ProcessType=Background; log {out_log}).")
    return 0


def cmd_uninstall_launchd():
    plist_path = _launchd_plist()
    subprocess.run(["launchctl", "bootout", f"gui/{os.getuid()}", str(plist_path)], check=False,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if plist_path.exists():
        plist_path.unlink()
        print(f"Removed {plist_path}")
    print(f"Unloaded {LAUNCHD_LABEL}.")
    return 0


def cmd_install_systemd():
    if sys.platform == "darwin":
        return cmd_install_launchd()
    unit_dir = Path.home() / ".config" / "systemd" / "user"
    unit_dir.mkdir(parents=True, exist_ok=True)

    script_path = Path(__file__).resolve()
    service_file = unit_dir / "codex-auto-resume.service"
    timer_file = unit_dir / "codex-auto-resume.timer"

    service_content = f"""[Unit]
Description=Codex/agy Quota Auto-Resume & Transient Self-Recovery Watcher
After=network.target

[Service]
Type=oneshot
Nice=10
ExecStart={sys.executable} -B {script_path} --check
StandardOutput=journal
StandardError=journal
"""

    timer_content = """[Unit]
Description=Run Codex/agy Auto-Resume & Self-Recovery Watcher every 30s

[Timer]
OnBootSec=30s
OnUnitActiveSec=30s
AccuracySec=5s

[Install]
WantedBy=timers.target
"""

    service_file.write_text(service_content, encoding="utf-8")
    timer_file.write_text(timer_content, encoding="utf-8")
    print(f"Written: {service_file}")
    print(f"Written: {timer_file}")

    subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
    subprocess.run(["systemctl", "--user", "enable", "--now", "codex-auto-resume.timer"], check=True)
    print("Enabled and started codex-auto-resume.timer.")
    subprocess.run(["systemctl", "--user", "status", "codex-auto-resume.timer", "--no-pager"])
    return 0


def cmd_uninstall_systemd():
    if sys.platform == "darwin":
        return cmd_uninstall_launchd()
    timer_file = Path.home() / ".config" / "systemd" / "user" / "codex-auto-resume.timer"
    service_file = Path.home() / ".config" / "systemd" / "user" / "codex-auto-resume.service"

    try:
        subprocess.run(["systemctl", "--user", "disable", "--now", "codex-auto-resume.timer"], check=False)
    except Exception:
        pass

    if timer_file.exists():
        timer_file.unlink()
        print(f"Removed {timer_file}")
    if service_file.exists():
        service_file.unlink()
        print(f"Removed {service_file}")

    subprocess.run(["systemctl", "--user", "daemon-reload"], check=False)
    print("Uninstalled codex-auto-resume systemd user timer.")
    return 0


def main():
    parser = argparse.ArgumentParser(
        description="Token-free Codex/agy quota auto-resume and agy transient-error self-recovery watcher."
    )
    parser.add_argument("--status", action="store_true", help="Show status of all running Codex and agy sessions")
    parser.add_argument("--check", action="store_true", help="One-shot check and auto-resume/recover eligible sessions")
    parser.add_argument("--watch", action="store_true", help="Watch continuously in foreground")
    parser.add_argument("--interval", type=int, default=30, help="Poll interval in seconds for --watch (default: 30)")
    parser.add_argument("--no-transient", action="store_true", help="Disable agy transient-error self-recovery (quota resume only)")
    parser.add_argument("--resume", metavar="TARGET", help="Force immediate resume message to target")
    parser.add_argument("--install", action="store_true", help="Install and enable launchd (macOS) or systemd user timer (Linux/WSL)")
    parser.add_argument("--uninstall", action="store_true", help="Uninstall launchd agent or systemd user timer")

    args = parser.parse_args()
    recover_transient = not args.no_transient

    if args.install:
        return cmd_install_systemd()
    if args.uninstall:
        return cmd_uninstall_systemd()
    if args.resume:
        if any(p["target"] == args.resume or f"agy:{p['pid']}" == args.resume for p in find_agy_processes()):
            return 0 if resume_agy_session(args.resume, 0, 0) else 1
        return 0 if resume_session(args.resume, 0, reason="manual request") else 1
    if args.watch:
        return cmd_watch(args.interval, recover_transient=recover_transient)
    if args.check:
        return cmd_check(recover_transient=recover_transient)

    # Default to status
    return cmd_status(recover_transient=recover_transient)


if __name__ == "__main__":
    sys.exit(main() or 0)
