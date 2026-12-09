#!/usr/bin/env python3
import sys
import json
import time
import os
import re
import subprocess
import signal

COLOR_FILE = os.path.expanduser("~/.gemini/antigravity-cli/session_color")

COLOR_MAP = {
    "yellow": "\033[1;38;2;0;0;0;48;2;245;158;11m",       # High-contrast pitch black on Amber/Gold
    "cyan": "\033[1;38;2;0;0;0;48;2;6;182;212m",          # High-contrast pitch black on Cyan
    "blue": "\033[1;38;2;255;255;255;48;2;37;99;235m",    # High-contrast pure white on Royal Blue
    "magenta": "\033[1;38;2;255;255;255;48;2;192;38;211m",# High-contrast pure white on Magenta
    "purple": "\033[1;38;2;255;255;255;48;2;147;51;234m", # High-contrast pure white on Purple
    "green": "\033[1;38;2;0;0;0;48;2;34;197;94m",         # High-contrast pitch black on Green
    "red": "\033[1;38;2;255;255;255;48;2;239;68;68m",     # High-contrast pure white on Red
    "orange": "\033[1;38;2;0;0;0;48;2;249;115;22m",       # High-contrast pitch black on Orange
    "gray": "\033[1;38;2;255;255;255;48;2;100;116;139m",  # High-contrast pure white on Slate Gray
    "white": "\033[1;38;2;0;0;0;48;2;241;245;249m",       # High-contrast pitch black on White
}
RESET = "\033[0m"

SPINNERS = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]

def get_color_code():
    try:
        if os.path.exists(COLOR_FILE):
            with open(COLOR_FILE, "r") as f:
                c = f.read().strip().lower()
                if c in COLOR_MAP:
                    return COLOR_MAP[c]
    except Exception:
        pass
    return COLOR_MAP["yellow"]

def strip_ansi(s):
    return re.sub(r"\033\[[0-9;]*m", "", s)

# --- Seat-lock record (general/tools/seat-lock/seat_lock.py reads it) ---
# The status line's input is the only live source of an agy session's title, state and model: a /model switch
# shows here at once, while the command line and the transcript still name the old model.
SEAT_STATE_DIR = os.path.join(
    os.environ.get("AI_MGMT_SEAT_LOCK_DIR") or os.path.expanduser("~/.ai-management/seat-lock"), "agy")

def agy_ancestor():
    """(pid, start) of the agy process this status line belongs to, or (0, "")."""
    pid = os.getppid()
    for _ in range(6):
        if pid <= 1:
            break
        try:
            if os.path.isdir("/proc/self"):
                with open(f"/proc/{pid}/stat") as f:
                    head, rest = f.read().rsplit(") ", 1)
                comm, fields = head.split("(", 1)[1], rest.split()
                if comm == "agy":
                    return pid, "t" + fields[19]
                pid = int(fields[1])
            else:
                out = subprocess.check_output(
                    ["ps", "-o", "ppid=,comm=", "-p", str(pid)], stderr=subprocess.DEVNULL).decode().split(None, 1)
                if os.path.basename(out[1].strip()) == "agy":
                    start = subprocess.check_output(
                        ["ps", "-o", "lstart=", "-p", str(pid)], stderr=subprocess.DEVNULL).decode()
                    return pid, re.sub(r"\s+", " ", start.strip())
                pid = int(out[0])
        except Exception:
            return 0, ""
    return 0, ""

def record_seat_state(data):
    pid, start = agy_ancestor()
    if not pid:
        return
    model = data.get("model", {})
    if isinstance(model, dict):
        model_id, effort = model.get("id") or model.get("display_name") or "", model.get("effort") or ""
    else:
        model_id, effort = str(model or ""), ""
    rec = {
        "pid": pid, "start": start,
        "title": str(data.get("conversation_title") or "").strip(),
        "state": str(data.get("agent_state") or ""),
        "model": str(model_id), "effort": str(effort),
    }
    path = os.path.join(SEAT_STATE_DIR, f"{pid}.json")
    try:
        with open(path) as f:
            old = json.load(f)
    except Exception:
        old = {}
    if all(old.get(k) == v for k, v in rec.items()) and time.time() - float(old.get("ts") or 0) < 30:
        return      # nothing changed and the record is fresh: no write on this refresh
    rec["ts"] = int(time.time())
    os.makedirs(SEAT_STATE_DIR, exist_ok=True)
    tmp = f"{path}.{os.getpid()}.partial"
    with open(tmp, "w") as f:
        json.dump(rec, f)
    os.replace(tmp, path)

def get_controlling_tty():
    try:
        ppid = os.getppid()
        tty = subprocess.check_output(
            ["ps", "-p", str(ppid), "-o", "tty="],
            stderr=subprocess.DEVNULL
        ).decode().strip()
        if tty and tty != "?" and not tty.startswith("??"):
            dev = f"/dev/{tty}"
            if os.path.exists(dev):
                return dev
    except Exception:
        pass
    for fd in (2, 1, 0):
        try:
            name = os.ttyname(fd)
            if name and os.path.exists(name):
                return name
        except Exception:
            pass
    return None

def stop_animator(tty_dev):
    if not tty_dev:
        return
    safe_name = os.path.basename(tty_dev)
    pid_file = f"/tmp/agy_anim_{safe_name}.pid"
    title_file = f"/tmp/agy_anim_{safe_name}.title"
    if os.path.exists(pid_file):
        try:
            with open(pid_file, "r") as f:
                pid = int(f.read().strip())
            os.kill(pid, signal.SIGTERM)
        except Exception:
            pass
        try:
            os.remove(pid_file)
        except Exception:
            pass
    try:
        if os.path.exists(title_file):
            os.remove(title_file)
    except Exception:
        pass

def start_animator(tty_dev, title):
    stop_animator(tty_dev)
    return

def daemon_loop(tty_dev, title, pid_file):
    try:
        with open(pid_file, "w") as f:
            f.write(str(os.getpid()))
    except Exception:
        return

    i = 0
    start_time = time.time()
    try:
        with open(tty_dev, "w") as tty:
            # Animate up to 30 mins (safety timeout)
            while time.time() - start_time < 1800:
                frame = SPINNERS[i % len(SPINNERS)]
                # Put frame at both ends so it is visible even if left-truncated by Terminal tab
                disp = f"{frame} {title} {frame}" if title else f"{frame} agy {frame}"
                tty.write(f"\033]0;{disp}\007\033]1;{disp}\007\033]2;{disp}\007")
                tty.flush()
                time.sleep(0.12)
                i += 1
    except Exception:
        pass
    finally:
        try:
            if os.path.exists(pid_file):
                os.remove(pid_file)
        except Exception:
            pass

def main():
    if len(sys.argv) > 1 and sys.argv[1] == "__daemon__":
        tty_dev = sys.argv[2]
        title = sys.argv[3] if len(sys.argv) > 3 else ""
        pid_file = sys.argv[4] if len(sys.argv) > 4 else f"/tmp/agy_anim_{os.path.basename(tty_dev)}.pid"
        daemon_loop(tty_dev, title, pid_file)
        return

    mode = sys.argv[1] if len(sys.argv) > 1 else "statusline"
    try:
        raw = sys.stdin.read()
        if not raw.strip():
            return
        data = json.loads(raw)
    except Exception:
        return

    try:
        record_seat_state(data)
    except Exception:
        pass

    title = data.get("conversation_title", "").strip()
    state = data.get("agent_state", "idle")
    is_working = state in ("working", "running", "thinking")
    frame = SPINNERS[int(time.time() * 4) % len(SPINNERS)]

    # --- Mode: title (Terminal Tab / Window title) ---
    if mode == "title":
        tty_dev = get_controlling_tty()
        if is_working:
            start_animator(tty_dev, title)
            text = f"{frame} {title} {frame}" if title else f"{frame} agy {frame}"
            print(text)
        else:
            stop_animator(tty_dev)
            text = f"⏹️  {title}" if title else "⏹️  agy"
            print(text)
            if tty_dev:
                try:
                    with open(tty_dev, "w") as tty:
                        tty.write(f"\033]0;{text}\007\033]1;{text}\007\033]2;{text}\007")
                        tty.flush()
                except Exception:
                    pass
        return

    # --- Mode: statusline (Single line with right-aligned badges matching Claude Code) ---
    term_width = data.get("terminal_width") or 80
    
    # Left side: shortcuts hint
    left_str = "\033[90m? for shortcuts\033[0m"

    # Right side elements: model info + [status_pill] [title_pill]
    model_info = data.get("model", {})
    model_name = ""
    effort = ""
    if isinstance(model_info, dict):
        model_name = model_info.get("display_name") or model_info.get("id") or ""
        effort = model_info.get("effort") or ""
    elif isinstance(model_info, str):
        model_name = model_info

    cycle_mode = data.get("cycle_mode") or "auto"
    model_items = [f"\033[33m{cycle_mode}\033[0m"]
    if model_name:
        model_items.append(f"\033[90m·\033[0m {model_name}")
    if effort:
        model_items.append(f"\033[90m·\033[0m {effort}")

    right_sections = [" ".join(model_items)]

    # Status pill (WORKING / STOPPED)
    if is_working:
        status_pill = f"\033[1;38;2;0;0;0;48;2;245;158;11m {frame} WORKING {RESET}"
        right_sections.append(status_pill)
    elif title:
        status_pill = f"\033[1;38;2;0;0;0;48;2;34;197;94m ⏹️ STOPPED {RESET}"
        right_sections.append(status_pill)

    # Session title badge (Claude Code style pill at far right)
    if title:
        badge_color = get_color_code()
        title_pill = f"{badge_color} {title} {RESET}"
        right_sections.append(title_pill)

    right_str = "   ".join([s for s in right_sections if s])

    # Pad between left and right to make a clean single row
    left_len = len(strip_ansi(left_str))
    right_len = len(strip_ansi(right_str))
    spaces_count = max(2, term_width - left_len - right_len)
    
    print(f"{left_str}{' ' * spaces_count}{right_str}")

if __name__ == "__main__":
    main()
