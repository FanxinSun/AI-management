#!/usr/bin/env python3
"""Checks the claims that The_Team_Seat_Lock_Rule.md makes about the engine, the hooks and the installers against
the code itself: what is refused and let through for each seat and brand, the tiers, what a hook prints, when a
reminder comes, the wiring report, the proof of the agy hook, and the installers' lift handling.

    verify_doc_claims.py [REPO]        (REPO: default, the repository this file is in)

Exit 0 when every claim holds, 1 with the list of those that do not."""
import importlib.util
import json
import os
import re
import stat
import sys
import tempfile

REPO = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
spec = importlib.util.spec_from_file_location("seat_lock", os.path.join(REPO, "general/tools/seat-lock/seat_lock.py"))
E = importlib.util.module_from_spec(spec)
spec.loader.exec_module(E)
bad = []
count = [0]


def eq(what, got, want):
    count[0] += 1
    if got != want:
        bad.append("%s: got %r, the document says %r" % (what, got, want))


# ---- section 1: the seats ----
for name, seat, hybrid in [
    ("e1 Manager", "manager", False), ("odl Router", "manager", False), ("e1 Committee", "manager", False),
    ("AI management MoC", "manager", False), ("e1 moc", "manager", False), ("Workflow Member of Committee", "manager", False),
    ("CEO", "manager", False), ("the CTO", "manager", False), ("e2 viz planner", "manager", False),
    ("E1 PLANNER", "manager", False), ("Router+Dirty", "manager", True), ("e1 Committee dirty", "manager", True),
    ("MoC+Dirty", "manager", True), ("MoC runner", "manager", False), ("mock", None, False),
    ("odl audit", "audit", False), ("e1 Auditor", "audit", False), ("odl-runner", "runner", False),
    ("vessel executor", "executor", False), ("s0 exec", "executor", False), ("odl-prep", "executor", False),
    ("odl tree", "executor", False), ("AI-management", None, False), ("viz", None, False),
    ("Committee runner", "manager", False), ("audit of the runner", "audit", False),
    ("managers", None, False), ("planning", None, False), ("runners", None, False), ("dirty", None, False),
]:
    eq("seat of %r" % name, E.seat_of_name(name), (seat, hybrid))
eq("a registered manager name seats nobody", E.resolve_seat(None, "odl Committee")[0], None)
eq("a registered MoC name seats nobody", E.resolve_seat(None, "odl MoC")[0], None)
eq("a derived title is no title", E.resolve_seat("", "odl Committee")[0], None)
eq("a registered executor name seats", E.resolve_seat(None, "odl-runner")[:2], ("runner", False))
eq("the user's title wins", E.resolve_seat("odl Committee", "odl-runner")[:2], ("manager", False))
eq("a registered +dirty gives no hybrid", E.resolve_seat("odl Committee", "x dirty")[:2], ("manager", False))


def cmd(seat, hybrid, text):
    r = E.decide_command(seat, hybrid, "x", text)
    if r is None:
        return None
    return "timer" if "P28" in r else ("labour" if "P27" in r else "other")


# ---- section 3: the manager's labour ----
LABOUR = [
    "python3 run_logged.py --x", "./run_logged.sh job", "bash all_in_one.sh", "python3 pipe.py run", "./download_wrapper.sh",
    "bash download_one.sh x", "python3 fetch_dst.py --out d",
    "colab exec -s x 'ls'", "colab run x.py", "colab install torch", "colab new", "colab repl", "colab-drive-fetch run m.json",
    "gcp-cpu-ctl up", "gcp-cpu-ctl ssh x", "gcp-cpu-ctl scp a b",
    "make", "cd b && make -j4", "cmake --build b", "ninja -C out", "bazel build //x", "gcc a.c", "g++ a.cpp", "clang a.c",
    "cargo build", "cargo test", "cargo run", "go build ./...", "go test ./...", "npm install", "npm run build", "npm test",
    "pytest -q", "python3 -m pytest", "tox", "ctest", "docker build .", "docker run x",
    "pip install x", "python3 -m pip install x", "uv pip install x", "uv sync", "conda install x", "conda create -n e",
    "apt install x", "sudo apt install x", "brew install x",
    "python3 x.py &", "nohup python3 x.py", "setsid x", "screen -dmS n x", "tmux new-session -d x",
]
for c in LABOUR:
    eq("manager: %s" % c, cmd("manager", False, c), "labour")
    eq("hybrid: %s" % c, cmd("manager", True, c), None)
    eq("executor: %s" % c, cmd("executor", False, c), None)
PASS = [
    "git status", "git push origin main", "cat f | head", "ls -la", "send_to_tty.sh --list", "python3 check_spec.py --rules .",
    "make --version", "pytest --help", "make -n", "./download_wrapper.sh status", "python3 pipe.py status",
    'git commit -m "make the build and run pytest"', 'send_to_tty.sh agy:1 "run make, then pytest, and report"',
    "cat > f <<'EOF'\nmake\npytest\nEOF", "python3 analysis.py", "seat-lock check", "colab status", "colab stop -s x",
    "sleep 59", "sleep 20; tail f", "crontab -l",
]
for c in PASS:
    eq("manager passes: %s" % c, cmd("manager", False, c), None)

# ---- section 4: no timer on the manager, a hybrid included ----
TIMER = [
    "while true; do sleep 5; done", "until [ -f x ]; do sleep 10; done", "for i in 1 2 3; do sleep 1; done",
    "sleep 60", "sleep 30; sleep 30", "sleep 600 && tail f", "watch -n 5 ls", "crontab -e", "crontab mycron",
    "at now + 5 minutes", "batch", "systemd-run --on-active=60 x",
]
for c in TIMER:
    eq("manager: %s" % c, cmd("manager", False, c), "timer")
    eq("hybrid: %s" % c, cmd("manager", True, c), "timer")
    eq("executor: %s" % c, cmd("executor", False, c), None)


def claude(seat, hybrid, tool, ti):
    r = E.decide_claude_tool(seat, hybrid, "x", tool, ti)
    return None if r is None else ("timer" if "P28" in r else "labour")


for tool, ti, pure, hyb in [
    ("ScheduleWakeup", {"delaySeconds": 600}, "timer", "timer"), ("ScheduleWakeup", {"stop": True}, None, None),
    ("CronCreate", {"cron": "*/5 * * * *"}, "timer", "timer"),
    ("Skill", {"skill": "loop"}, "timer", "timer"), ("Skill", {"skill": "schedule"}, "timer", "timer"),
    ("Skill", {"skill": "viz"}, None, None),
    ("Monitor", {}, "timer", None),
    ("RemoteTrigger", {"action": "create"}, "timer", "timer"), ("RemoteTrigger", {"action": "update"}, "timer", "timer"),
    ("RemoteTrigger", {"action": "run"}, "timer", "timer"),
    ("RemoteTrigger", {"action": "create_webhook_trigger"}, "timer", "timer"),
    ("RemoteTrigger", {"action": "list"}, None, None),
    ("Bash", {"command": "python3 x.py", "run_in_background": True}, "labour", None),
    ("Bash", {"command": "python3 x.py", "timeout": 300000}, "labour", None),
    ("Bash", {"command": "python3 x.py", "timeout": 120000}, None, None),
    ("Bash", {"command": "git push origin main | tail -2", "timeout": 300000}, None, None),
    ("Bash", {"command": "gh run list", "timeout": 300000}, None, None),
    ("Bash", {"command": "send_to_tty.sh agy:1 'go'", "timeout": 300000}, None, None),
    ("Bash", {"command": "seat-lock check", "timeout": 300000}, None, None),
    ("Bash", {"command": "python3 check_spec.py --rules .", "timeout": 300000}, None, None),
    ("Bash", {"command": "python3 user_words.py /work/p", "timeout": 300000}, None, None),
    ("Bash", {"command": "python3 changed_paths.py . --base HEAD~1", "timeout": 300000}, None, None),
    ("Bash", {"command": "ack-rules.sh --needs x", "timeout": 300000}, None, None),
    ("Bash", {"command": "make"}, "labour", None), ("Bash", {"command": "sleep 90"}, "timer", "timer"),
    ("Read", {"file_path": "/x"}, None, None), ("Edit", {"file_path": "/x"}, None, None),
    ("Agent", {"prompt": "build it"}, None, None), ("Workflow", {"script": "x"}, None, None),
]:
    eq("claude manager %s %r" % (tool, ti), claude("manager", False, tool, ti), pure)
    eq("claude hybrid %s %r" % (tool, ti), claude("manager", True, tool, ti), hyb)
    for seat in ("executor", "audit", "runner", None):
        eq("claude %s %s %r" % (seat, tool, ti), claude(seat, False, tool, ti), None)


def agy(seat, hybrid, tool, args):
    r = E.decide_agy_tool(seat, hybrid, "x", tool, args)
    return None if r is None else ("timer" if "P28" in r else "labour")


for tool, args, pure, hyb in [
    ("schedule", {"DurationSeconds": 60}, "timer", "timer"), ("schedule", {"DurationSeconds": 3600}, "timer", "timer"),
    ("schedule", {}, "timer", "timer"), ("schedule", {"DurationSeconds": 59}, None, None),
    ("run_command", {"CommandLine": "make"}, "labour", None),
    ("run_command", {"CommandLine": "while true; do sleep 5; done"}, "timer", "timer"),
    ("run_command", {"CommandLine": "git status"}, None, None),
]:
    eq("agy manager %s %r" % (tool, args), agy("manager", False, tool, args), pure)
    eq("agy hybrid %s %r" % (tool, args), agy("manager", True, tool, args), hyb)
    eq("agy executor %s %r" % (tool, args), agy("executor", False, tool, args), None)


def codex(seat, hybrid, tool, ti):
    r = E.decide_codex_tool(seat, hybrid, "x", tool, ti)
    return None if r is None else ("timer" if "P28" in r else "labour")


for tool, ti, pure, hyb in [
    ("sleep", {"duration_ms": 60000}, "timer", "timer"), ("sleep", {"duration_ms": 59999}, None, None),
    ("clock.sleep", {"duration_ms": 600000}, "timer", "timer"),
    ("exec", 'await tools.exec_command({cmd:"cd b && make"})', "labour", None),
    ("exec", 'await tools.exec_command({cmd:"git status"})', None, None),
    ("shell", {"command": ["bash", "-lc", "while true; do sleep 5; done"]}, "timer", "timer"),
]:
    eq("codex manager %s %r" % (tool, ti), codex("manager", False, tool, ti), pure)
    eq("codex hybrid %s %r" % (tool, ti), codex("manager", True, tool, ti), hyb)
    eq("codex executor %s %r" % (tool, ti), codex("executor", False, tool, ti), None)

# ---- section 2: the tiers, with the table that is shipped ----
T = E.Tiers()
A = lambda model: T.parse("agy", model)
normal = [A("gemini-helium-high")]
eq("agy normal line", T.normal, {"agy": ("helium", "high")})
for seat, model, want in [
    ("audit", "gemini-4-neon-medium", "ok"), ("audit", "gemini-4-neon-high", "ok"), ("audit", "gemini-helium-xhigh", "ok"),
    ("audit", "gemini-helium-high", "violation"), ("audit", "gemini-helium-medium", "violation"),
    ("audit", "gemini-4-hydrogen-xhigh", "violation"), ("audit", "gemini-4-hydrogen-high", "violation"),
    ("audit", "Gemini 4 Neon (High)", "ok"), ("audit", "gemini-4-carbon-high", "violation"),
    ("runner", "gemini-helium-medium", "ok"), ("runner", "gemini-helium-low", "ok"),
    ("runner", "Gemini Helium (Medium)", "ok"),
    ("runner", "gemini-4-hydrogen-high", "ok"), ("runner", "gemini-4-hydrogen-medium", "ok"), ("runner", "gemini-4-hydrogen-low", "ok"),
    ("runner", "gemini-helium-high", "violation"), ("runner", "gemini-helium-xhigh", "violation"),
    ("runner", "gemini-4-neon-low", "violation"),
    ("audit", "claude-opus-5-5-high", "unknown"), ("runner", "claude-sonnet-5-5-low", "unknown"),
    ("audit", "Orchestrator (Argon)", "violation"), ("audit", "gemini-4-argon-high", "unknown"),
    ("executor", "gemini-helium-high", "ok"), ("executor", "gemini-4-hydrogen-high", "ok"),
    ("executor", "gemini-helium-xhigh", "violation"),
]:
    eq("agy %s on %s" % (seat, model), E.tier_verdict(T, "agy", seat, A(model), normal)[0], want)
for role in E.EXECUTOR_SEATS:
    for model in ("Orchestrator (Neon)", "gemini-4-carbon-high"):
        eq("reserved " + role + model, E.tier_verdict(T, "agy", role, A(model), normal)[0], "violation")
for brand in ("agy", "codex", "claude"):
    eq("audit low " + brand, E.tier_verdict(T, brand, "audit", ("unknown", "low"), [])[0], "violation")
for choice in (None, "", "inherit", "flash_lite", "flash", "pro"):
    eq("inherit %s" % choice, bool(E.decide_agy_tool("manager",False,"x","invoke_subagent",
        {"Model":choice},"Orchestrator (Neon)")), choice in (None,"","inherit"))
eq("agy reserved", sorted(T.reserved.get("agy", ())), ["carbon", "orchestrator"])
C = lambda m, e: T.parse("claude", m, e)
eq("claude: no normal line, no team", E.tier_verdict(T, "claude", "audit", C("claude-fable-5-2", "max"), [])[0], "no-reference")
eq("claude: audit above its team's executor", E.tier_verdict(T, "claude", "audit", C("claude-opus-5-5", "high"), [C("claude-sonnet-5-5", "high")])[0], "ok")
eq("claude: runner on the team's tier", E.tier_verdict(T, "claude", "runner", C("claude-sonnet-5-5", "high"), [C("claude-sonnet-5-5", "high")])[0], "violation")
eq("claude: runner below by effort", E.tier_verdict(T, "claude", "runner", C("claude-sonnet-5-5", "medium"), [C("claude-sonnet-5-5", "high")])[0], "ok")
X = lambda m, e: T.parse("codex", m, e)
eq("codex: two models are not ordered", E.tier_verdict(T, "codex", "audit", X("gpt-6.2-sol", "high"), [X("gpt-6-luna", "medium")])[0], "unknown")
eq("codex: same model, higher effort", E.tier_verdict(T, "codex", "audit", X("gpt-6.2-sol", "high"), [X("gpt-6.2-sol", "medium")])[0], "ok")
eq("codex: same model, same effort", E.tier_verdict(T, "codex", "runner", X("gpt-6.2-sol", "medium"), [X("gpt-6.2-sol", "medium")])[0], "violation")


# ---- section 5: what a hook prints ----
for brand, mode, want in [("agy", "pretool", ""), ("agy", "stop", "{}"), ("claude", "pretool", ""), ("claude", "stop", ""),
                          ("codex", "", "")]:
    eq("no objection, %s %s" % (brand, mode), E.empty_answer(brand, mode), want)
for out in (None, {}, {"decision": ""}, {"decision": "deny"}, {"decision": "deny", "reason": ""}, {"decision": "allow", "reason": "x"}):
    eq("agy pretool prints nothing for %r" % (out,), E.answer_text("agy", "pretool", out), "")
eq("agy: a refusal with its reason is printed", json.loads(E.answer_text("agy", "pretool", {"decision": "deny", "reason": "r"})),
   {"decision": "deny", "reason": "r"})
eq("agy: a reminder with its reason is printed", json.loads(E.answer_text("agy", "stop", {"decision": "continue", "reason": "r"})),
   {"decision": "continue", "reason": "r"})
WRAPPER_CASE = """'{"decision": "deny", "reason": "'[!\\"]*|'{"decision": "continue", "reason": "'[!\\"]*) printf '%s\\n' "$out" ;;"""
agy_inst = open(os.path.join(REPO, "agy/hooks/seat-lock/install-agy-seat-lock-hook.sh"), encoding="utf-8").read()
eq("the agy wrapper passes on only a refusal or a reminder with a reason", WRAPPER_CASE in agy_inst, True)
eq("the agy wrapper says no objection with nothing (pretool) and {} (stop)",
   """pass() { [ "$mode" = stop ] && printf '{}\\n'; exit 0; }""" in agy_inst, True)
codex_inst = open(os.path.join(REPO, "codex/hooks/seat-lock/install-codex-seat-lock-hook.sh"), encoding="utf-8").read()
claude_inst = open(os.path.join(REPO, "claude/hooks/seat-lock/install-claude-seat-lock-hook.sh"), encoding="utf-8").read()
for name, text in (("codex", codex_inst), ("claude", claude_inst)):
    eq("the %s wrapper prints only what the engine decided" % name, '[ -n "$out" ] && printf ' + "'%s\\n'" + ' "$out"' in text, True)
user_codex_hook = os.path.expanduser("~/.codex/hooks/agent_responsibility.py")
if os.path.exists(user_codex_hook):
    eq("the user's own Codex hook also prints nothing when it has no objection",
       "if result is not None:" in open(user_codex_hook, encoding="utf-8").read(), True)

# ---- section 3: when a reminder comes; how an order is dated ----
eq("a bridge line starts a bridge turn", [E.from_bridge(x) for x in ("[from e1 Committee (agy pid 1)] go", "  [from x] y")], [True, True])
eq("the user's own words start the user's turn", [E.from_bridge(x) for x in ("raise the fan to 80%", "see [from x]")], [False, False])
eq("an unknown last input", E.from_bridge(None), None)
import time as _t
now = _t.mktime(_t.strptime("2026-12-06 14:23:42", "%Y-%m-%d %H:%M:%S"))
eq("an order of today is named by its time", E.when("2026-12-06 13:06:00", now), "13:06")
eq("an order of another day is named with its date", E.when("2026-12-05 16:32:10", now), "16:32 on 2026-12-05")

# ---- section 5: the wiring report and the proof's coverage ----
eq("the hooks line", E.fmt_wiring({"claude": {"tools": True, "stop": True}, "agy": {"tools": False, "stop": True},
                                   "codex": {"tools": False, "stop": False}}),
   "Claude Code: tools wired, stop wired; agy: tools NOT WIRED, stop wired; Codex: tools NOT WIRED, stop NOT WIRED")
with tempfile.TemporaryDirectory() as tmp:
    keep = (E.AGY_CFG, E.STATE_DIR)
    E.AGY_CFG, E.STATE_DIR = os.path.join(tmp, "cfg"), os.path.join(tmp, "state")
    os.makedirs(os.path.join(E.AGY_CFG, "hooks"))
    os.makedirs(E.STATE_DIR)
    with open(os.path.join(E.AGY_CFG, "hooks", "ai-management-seat-lock.sh"), "w") as f:
        f.write("x\n")
    import hashlib
    w = {"claude": {"tools": True, "stop": True}, "agy": {"tools": True, "stop": True}, "codex": {"tools": False, "stop": False}}
    eq("check: a wired agy tool hook without a proof is reported", bool(E.agy_proof_finding(w, "1.5.25")), True)
    with open(os.path.join(E.STATE_DIR, "proved-agy.json"), "w") as f:
        json.dump({"agy_version": "1.5.25", "hook_sha256": hashlib.sha256(b"x\n").hexdigest()}, f)
    eq("check: a proof of this hook and this agy covers it", E.agy_proof_finding(w, "1.5.25"), None)
    eq("check: an agy update is reported", bool(E.agy_proof_finding(w, "1.6.0")), True)
    eq("check: an agy tool hook that is not wired needs no proof",
       E.agy_proof_finding(dict(w, agy={"tools": False, "stop": True}), "1.6.0"), None)
    E.AGY_CFG, E.STATE_DIR = keep

# ---- sections 5 to 7: the installers and the proof script ----
for rel in ("general/tools/seat-lock/install-seat-lock.sh", "claude/hooks/seat-lock/install-claude-seat-lock-hook.sh",
            "agy/hooks/seat-lock/install-agy-seat-lock-hook.sh", "agy/hooks/seat-lock/prove-agy-seat-lock-hook.sh",
            "codex/hooks/seat-lock/install-codex-seat-lock-hook.sh", "general/tools/seat-lock/seat_lock.py"):
    p = os.path.join(REPO, rel)
    eq("%s exists and is executable" % rel, os.path.isfile(p) and bool(os.stat(p).st_mode & stat.S_IXUSR), True)
for name, text, stamp in (("agy", agy_inst, "installed-agy.sha256"), ("claude", claude_inst, "installed-claude.sha256")):
    eq("the %s installer keeps its stamp in %s" % (name, stamp), stamp in text, True)
    eq("the %s installer takes --rewire" % name, "--rewire) REWIRE=1 ;;" in text, True)
    eq("the %s installer leaves a lifted entry as it is" % name, "NOT WIRED, left as it is" in text, True)
eq("the agy installer reads the proof record", "proved-agy.json" in agy_inst, True)
eq("the proof record covers the hook script, the engine and the agy version",
   all(k in agy_inst for k in ('rec.get("agy_version") == ver', 'rec.get("hook_sha256") == sha(hook)', 'rec.get("engine_sha256") == sha(engine)')), True)
eq("the agy installer runs the proof before it wires or replaces a live script",
   all(k in agy_inst for k in ('[ "$WILL_WIRE" = 1 ] && NEED_PROOF=1', '[ "$CHANGED" = 1 ] && [ "$LIVE" = live ] && NEED_PROOF=1',
                                'bash "$PROVE" "$C"')), True)
eq("without a passed proof nothing is replaced or wired",
   agy_inst.index('bash "$PROVE" "$C"') < agy_inst.index('  mv "$C" "$H"') < agy_inst.index('"$T/wire.py" wire'), True)
prove = open(os.path.join(REPO, "agy/hooks/seat-lock/prove-agy-seat-lock-hook.sh"), encoding="utf-8").read()
eq("the proof's exit codes", "# Exit 0 proved; 1 a check did not hold (do not wire this hook); 3 inconclusive" in prove, True)
eq("the proof grants nothing and skips no check", "--dangerously-skip-permissions" in prove.split("set -uo pipefail")[1], False)
eq("the proof wires the hook as a workspace hook of a temporary folder", '"$T/ws/.agents/hooks.json"' in prove, True)
eq("the proof reads its verdict from the transcripts", "transcript_full.jsonl" in prove, True)
# The proof's own reader of agy's tool results, run on result texts as agy 1.5.25 records them.
ns = {}
exec(re.search(r"\nDENY = .*?\n", prove).group(0)
     + "\n".join(re.findall(r"\ndef (?:results|kind)\(.*?(?=\n\n\n)", prove, re.S)), ns)
HEAD = "Created At: 2026-12-06T14:54:43+08:00\nCompleted At: 2026-12-06T14:54:43+08:00\n"
eq("the proof reads a refusal with no reason as one",
   ns["kind"](HEAD + "Encountered error in step execution: tool call denied by pre-tool hook: ")[0], "hook refused WITH NO REASON")
eq("the proof reads a refusal with a reason",
   ns["kind"](HEAD + "Encountered error in step execution: tool call denied by pre-tool hook: Seat lock, no timer on a manager"),
   ("hook refused", "Seat lock, no timer on a manager"))
eq("the proof reads agy's own refusal",
   ns["kind"]('Encountered error in tool execution: permission check failed for command "hostname": Permission denied for '
              'command(hostname). Matches user-configured deny rule.')[0], "agy's own rule refused")
eq("the proof reads a command that ran", ns["kind"](HEAD + "Command exited with code 0.\n\nCommand output:\nx\r\n")[0], "ran")
rows = [{"type": "USER_INPUT", "content": "run them"},
        {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "run_command", "args": {"CommandLine": "echo  a"}}]},
        {"type": "GENERIC", "source": "MODEL", "content": "r1"},
        {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "read_file", "args": {}}, {"name": "run_command", "args": {"CommandLine": "whoami"}}]},
        {"type": "GENERIC", "source": "MODEL", "content": "file"}, {"type": "GENERIC", "source": "MODEL", "content": "r2"},
        {"type": "GENERIC", "source": "MODEL", "content": "no call before it"}]
eq("the proof pairs each command with its own result", ns["results"](rows), [("echo a", "r1"), ("whoami", "r2")])
eq("the proof checks agy's own deny rule", "command(hostname)" in prove, True)

# ---- section 3: phantom timer stop guard ----
eq("phantom timer blocks executor claim without timer",
   bool(E.phantom_timer_reason("agy", E.Named(1, "agy", "vessel-remote-route-runner"), "scheduled a 45s check.", False, False)),
   True)
eq("phantom timer allows when real timer/bg task exists",
   E.phantom_timer_reason("agy", E.Named(1, "agy", "vessel-remote-route-runner"), "scheduled a 45s check.", True, False),
   None)
eq("phantom timer allows manager",
   E.phantom_timer_reason("agy", E.Named(1, "agy", "Zindi vessel Committee"), "scheduled a 45s check.", False, True),
   None)

print("%d claims checked, %d do not hold" % (count[0], len(bad)))
for b in bad:
    print("  " + b)
sys.exit(1 if bad else 0)
