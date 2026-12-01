#!/usr/bin/env python3
"""codex_auto_resume.py - Autonomous usage-limit watcher and resume utility for Codex sessions.

Monitors active OpenAI Codex CLI sessions on Linux/WSL. When a session halts due to hitting
the 5-hour quota limit (or weekly limit), this tool parses the exact reset timestamp,
waits until quota resets, and automatically injects a resume instruction via send_to_tty.sh.

Can be run:
  codex_auto_resume.py --status            # Display status of all running Codex sessions
  codex_auto_resume.py --check             # One-shot check & auto-resume eligible sessions
  codex_auto_resume.py --watch             # Run continuously in foreground
  codex_auto_resume.py --resume <target>   # Force immediate resume on target session
  codex_auto_resume.py --install           # Install systemd user service and timer
  codex_auto_resume.py --uninstall         # Remove systemd user service and timer
"""

from __future__ import annotations

import argparse
import datetime
import glob
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

BRIDGE_DIR = Path(os.environ.get("BRIDGE_DIR", Path.home() / ".claude" / "agy-bridge"))
CODEX_HOME = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
STATE_FILE = BRIDGE_DIR / "codex_resume_state.json"
LOG_FILE = BRIDGE_DIR / "codex_resume.log"

SEND_TO_TTY_CANDIDATES = [
    Path.home() / ".local" / "bin" / "send_to_tty",
    Path.home() / "AI-management" / "general" / "tools" / "agent-bridge" / "send_to_tty.sh",
]


def find_send_to_tty():
    which = shutil.which("send_to_tty")
    if which:
        return which
    for candidate in SEND_TO_TTY_CANDIDATES:
        if candidate.exists() and os.access(candidate, os.X_OK):
            return str(candidate)
    return "send_to_tty"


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


def find_codex_processes() -> list:
    """Finds running Codex TUI processes from /proc."""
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
    thread_id = resume_match.group(1) if resume_match else ""

    # 2. Query state_5.sqlite
    if db_path.exists():
        try:
            con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
            cur = con.cursor()
            row = None
            if thread_id:
                cur.execute("SELECT id, rollout_path, title, cwd FROM threads WHERE id=?", (thread_id,))
                row = cur.fetchone()
            elif cwd:
                # Match by CWD, order by updated_at descending
                cur.execute("SELECT id, rollout_path, title, cwd FROM threads WHERE cwd=? ORDER BY updated_at DESC LIMIT 1", (cwd,))
                row = cur.fetchone()

            if row:
                res["thread_id"] = row[0]
                res["rollout_path"] = row[1]
                res["title"] = row[2] or ""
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
                for line in f:
                    if not (
                        '"token_count"' in line
                        or '"task_started"' in line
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
                    elif pt == "task_started":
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
        has_try_again = bool(re.search(r"try\s+again\s+at\s+([0-9]{1,2}:[0-9]{2}(?:\s*[AP]M)?)", after_banner, re.IGNORECASE))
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
            "cwd": p["cwd"],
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

        # Validate resets_at:
        # - For active rollout limit error (final turn failed on quota), allow up to 24h past reset so delayed/post-reboot recovery still works.
        # - Otherwise (rollout token_count only), discard historical timestamps > 5m in the past.
        max_past_age = 24 * 3600 if active_err else 300
        if rec["resets_at"] and (now - max_past_age <= rec["resets_at"] <= now + 6 * 3600):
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


def format_countdown(seconds: int) -> str:
    if seconds <= 0:
        return "00:00:00"
    m, s = divmod(seconds, 60)
    h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def cmd_status():
    records = get_session_records()
    if not records:
        print("No active Codex sessions found.")
        return 0

    print(f"{'TARGET':<16} {'PID':<8} {'TTY':<8} {'5H-USED':<10} {'RESETS IN':<12} {'WEEKLY':<10} {'STATUS':<15} {'CWD'}")
    print("-" * 105)
    for r in records:
        countdown = format_countdown(r["seconds_remaining"]) if r["resets_at"] else "-"
        used_5h = f"{r['5h_used']:.1f}%"
        used_wk = f"{r['weekly_used']:.1f}%"
        print(f"{r['target']:<16} {r['pid']:<8} {r['tty']:<8} {used_5h:<10} {countdown:<12} {used_wk:<10} {r['status']:<15} {r['cwd']}")
    return 0


def resume_session(target: str, pid: int, reason: str = "quota reset") -> bool:
    send_cmd = find_send_to_tty()
    msg = (
        "[from codex-auto-resume] Your 5-hour usage limit has reset. "
        "Resume execution from where you stopped under the active handover. "
        "Check for any half-made edits in the files you were writing when interrupted, "
        "fix or report them, and proceed with the remaining tasks."
    )
    log_event(f"Resuming session {target} (pid {pid}) via {send_cmd} - reason: {reason}")
    try:
        proc = subprocess.run([send_cmd, target, msg], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=30)
        out = proc.stdout.strip()
        log_event(f"Resume command result for {target}: {out}")
        return proc.returncode == 0
    except Exception as e:
        log_event(f"Failed to resume {target}: {e}")
        return False


def cmd_check() -> int:
    """One-shot check: inspects sessions and resumes any whose reset timestamp has passed."""
    records = get_session_records()
    state = load_state()
    state_changed = False
    now = time.time()
    any_waiting = False

    active_pids = {r["pid"] for r in records}
    active_threads = {r.get("thread_id") for r in records if r.get("thread_id")}

    # Prune dead PID / expired thread state entries left over from previous boots
    for k in list(state.keys()):
        entry = state.get(k) or {}
        if k.startswith("thread:"):
            tid = k.split(":", 1)[1]
            resumed_at = entry.get("resumed_at") or 0
            if tid not in active_threads and resumed_at and (now - resumed_at > 24 * 3600):
                state.pop(k, None)
                state_changed = True
        else:
            s_pid = entry.get("pid")
            if isinstance(s_pid, int) and s_pid not in active_pids and not os.path.exists(f"/proc/{s_pid}"):
                state.pop(k, None)
                state_changed = True

    if state_changed:
        save_state(state)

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
            if resets_at and now < (resets_at + 15):
                # Active rate limit waiting (covers both pre-reset and 15s post-reset settle buffer)
                if not already_resumed:
                    any_waiting = True
                    if s_data.get("waiting_for_reset") != resets_at or (th_key and th_data.get("waiting_for_reset") != resets_at):
                        entry = {
                            "waiting_for_reset": resets_at,
                            "target": r["target"],
                            "pid": r["pid"],
                        }
                        if tid:
                            entry["thread_id"] = tid
                        state[t_key] = entry
                        if th_key:
                            state[th_key] = dict(entry)
                        save_state(state)
                        rem = max(0, int(resets_at - now))
                        log_event(f"Session {r['target']} (pid {r['pid']}) entered rate-limit. Resets in {format_countdown(rem)}")
            elif resets_at and now >= (resets_at + 15):
                was_waiting = (
                    (s_data.get("waiting_for_reset") == resets_at)
                    or (bool(th_key) and th_data.get("waiting_for_reset") == resets_at)
                )
                untracked_active_halt = bool(r.get("active_limit_error") or r.get("screen_limited")) and (now - resets_at <= 12 * 3600)
                if not already_resumed and (was_waiting or untracked_active_halt):
                    success = resume_session(r["target"], r["pid"], reason=f"quota reset at {datetime.datetime.fromtimestamp(resets_at)}")
                    if success:
                        entry = {
                            "resumed_for_reset": resets_at,
                            "resumed_at": int(now),
                            "target": r["target"],
                            "pid": r["pid"],
                        }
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
            if th_key and th_key in state:
                state.pop(th_key, None)
                changed = True
            if changed:
                save_state(state)

    return 2 if any_waiting else 0


def cmd_watch(poll_interval: int = 30):
    log_event(f"Starting codex-auto-resume watcher (poll interval {poll_interval}s)...")
    try:
        while True:
            cmd_check()
            time.sleep(poll_interval)
    except KeyboardInterrupt:
        log_event("Watcher stopped by user.")
        return 0


def cmd_install_systemd():
    unit_dir = Path.home() / ".config" / "systemd" / "user"
    unit_dir.mkdir(parents=True, exist_ok=True)

    script_path = Path(__file__).resolve()
    service_file = unit_dir / "codex-auto-resume.service"
    timer_file = unit_dir / "codex-auto-resume.timer"

    service_content = f"""[Unit]
Description=Codex Usage-Limit Auto-Resume Watcher
After=network.target

[Service]
Type=oneshot
ExecStart={sys.executable} {script_path} --check
StandardOutput=journal
StandardError=journal
"""

    timer_content = """[Unit]
Description=Run Codex Usage-Limit Auto-Resume Watcher every 30s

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
    parser = argparse.ArgumentParser(description="Autonomous Codex quota auto-resume tool.")
    parser.add_argument("--status", action="store_true", help="Show status of all running Codex sessions")
    parser.add_argument("--check", action="store_true", help="One-shot check and auto-resume eligible sessions")
    parser.add_argument("--watch", action="store_true", help="Watch continuously in foreground")
    parser.add_argument("--interval", type=int, default=30, help="Poll interval in seconds for --watch (default: 30)")
    parser.add_argument("--resume", metavar="TARGET", help="Force immediate resume message to target")
    parser.add_argument("--install", action="store_true", help="Install and enable systemd user service and timer")
    parser.add_argument("--uninstall", action="store_true", help="Uninstall systemd user service and timer")

    args = parser.parse_args()

    if args.install:
        return cmd_install_systemd()
    if args.uninstall:
        return cmd_uninstall_systemd()
    if args.resume:
        return 0 if resume_session(args.resume, 0, reason="manual request") else 1
    if args.watch:
        return cmd_watch(args.interval)
    if args.check:
        return cmd_check()

    # Default to status
    return cmd_status()


if __name__ == "__main__":
    sys.exit(main() or 0)
