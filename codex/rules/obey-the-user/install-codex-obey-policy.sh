#!/bin/bash
# Puts the section "The user is supreme for Codex: obey" into the Codex machine policy (The Codex Obey-The-User
# Rule; the user, 2026-12-08). Three carriers in ${CODEX_HOME:-~/.codex}, each with a marked block:
#   AGENTS.md                        the policy that Codex loads and that its hook gives every session whole at a
#                                    start, a resume and a compaction: CODEX_POLICY_SECTION.md, before the first
#                                    "## " heading (it outranks what follows)
#   config.toml                      the copy of the policy in the key developer_instructions, which every new
#                                    session gets: the same section at the same place
#   hooks/agent_responsibility.py    the reminder that the hook puts before every prompt of every session:
#                                    CODEX_PROMPT_REMINDER.txt, set in front of its REMINDER
# A re-run replaces each block in place and keeps everything else. The file as it was before a changing run is
# kept beside it with the ending .bak-codex-obey, and the last version without any such block with the ending
# .orig-codex-obey (written once, at the first install, and never overwritten by a later run). config.toml is rewritten only when it parses, holds
# developer_instructions as a one-line string, and parses to the same values afterwards, that key apart. The hook
# script is rewritten only when it has one top-level REMINDER assignment and the new text compiles; it is then
# loaded once, and the old file is put back when that fails.
#
#   install-codex-obey-policy.sh              asks for the word INSTALL at the terminal, then writes
#   install-codex-obey-policy.sh --by-order   writes without the question. For a session whose own user typed the
#                                             order to install this section: the typed order is the user's action
#                                             (the rule, point 2). The session quotes the order and its time in
#                                             its report. Not for a session acting on its own.
#   install-codex-obey-policy.sh --check      exit 0 when all three carriers hold the current text, 1 when not;
#                                             writes nothing
#   install-codex-obey-policy.sh --selftest   tries the writer on temporary files; touches nothing else
#
# Exit codes: 0 done or unchanged; 1 refused, cancelled or (--check) not current; 2 usage; 3 AGENTS.md is written
# but another carrier was left as it is (the message says which and why).
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
SECTION="$SCRIPT_DIR/CODEX_POLICY_SECTION.md"
REMINDER="$SCRIPT_DIR/CODEX_PROMPT_REMINDER.txt"
CODEX_ROOT="${CODEX_HOME:-$HOME/.codex}"
[ -f "$SECTION" ] || { echo "missing $SECTION" >&2; exit 1; }
[ -f "$REMINDER" ] || { echo "missing $REMINDER" >&2; exit 1; }

# The worker needs tomllib (Python 3.11 or later). macOS's /usr/bin/python3 is 3.9, so take the first python3 on
# the PATH or of these names that has it (2026-12-09).
PY=""
for cand in python3 python3.14 python3.13 python3.12 python3.11 /opt/homebrew/bin/python3; do
  command -v "$cand" >/dev/null 2>&1 || continue
  if "$cand" -I -c 'import tomllib' >/dev/null 2>&1; then PY="$(command -v "$cand")"; break; fi
done
[ -n "$PY" ] || { echo "install-codex-obey-policy: needs python3 3.11 or later (tomllib); none found" >&2; exit 1; }

# worker MODE ROOT SECTION_FILE REMINDER_FILE: MODE is check, apply or selftest.
worker() {
  "$PY" -I - "$@" <<'PY'
import ast, json, os, shutil, subprocess, sys, tempfile, tomllib

BEGIN = "<!-- BEGIN codex-obey-the-user (AI-management/codex/rules/obey-the-user) -->"
END = "<!-- END codex-obey-the-user -->"
PY_BEGIN = "# BEGIN codex-obey-the-user (AI-management/codex/rules/obey-the-user)"
PY_END = "# END codex-obey-the-user"


def render(text, section):
    """text with the marked section replaced in place, or put before the first "## " heading (at the end when
    the text has none)."""
    block = "%s\n%s\n%s" % (BEGIN, section.rstrip(), END)
    if BEGIN in text:
        head, rest = text.split(BEGIN, 1)
        if END not in rest:
            raise ValueError("the begin marker stands without its end marker")
        return head + block + rest.split(END, 1)[1]
    at = 0 if text.startswith("## ") else text.find("\n## ") + 1
    if at > 0 or text.startswith("## "):
        return text[:at] + block + "\n\n" + text[at:]
    sep = "" if not text.strip() else ("\n" if text.endswith("\n") else "\n\n")
    return text + sep + block + "\n"


def config_new(raw, section):
    """(new text of config.toml or None, note). None: not safe to write."""
    try:
        data = tomllib.loads(raw)
    except tomllib.TOMLDecodeError as e:
        return None, "config.toml does not parse (%s)" % e
    di = data.get("developer_instructions")
    if not isinstance(di, str):
        return None, "config.toml has no developer_instructions string"
    lines = raw.split("\n")
    idx = [i for i, l in enumerate(lines) if l.startswith("developer_instructions")]
    if len(idx) != 1:
        return None, "config.toml: developer_instructions is not on one line of its own"
    try:
        if tomllib.loads(lines[idx[0]]).get("developer_instructions") != di:
            return None, "config.toml: the developer_instructions line does not hold the whole value"
    except tomllib.TOMLDecodeError:
        return None, "config.toml: developer_instructions is not a one-line string"
    try:
        new_di = render(di, section)
    except ValueError as e:
        return None, "config.toml: %s" % e
    if new_di == di:
        return raw, "unchanged"
    if "\x7f" in new_di:
        return None, "config.toml: a DEL character in the text"
    lines[idx[0]] = "developer_instructions = " + json.dumps(new_di, ensure_ascii=False)
    new_raw = "\n".join(lines)
    try:
        back = tomllib.loads(new_raw)
    except tomllib.TOMLDecodeError as e:
        return None, "config.toml: the new text would not parse (%s)" % e
    if back != dict(data, developer_instructions=new_di):
        return None, "config.toml: the new text would change another value"
    return new_raw, "changed"


def hook_new(src, reminder):
    """(new source of agent_responsibility.py or None, note). The marked block sets the reminder in front of
    REMINDER; it stands right after the one top-level REMINDER assignment."""
    block = "%s\nREMINDER = %r + REMINDER\n%s" % (PY_BEGIN, reminder, PY_END)
    if PY_BEGIN in src:
        head, rest = src.split(PY_BEGIN, 1)
        if PY_END not in rest:
            return None, "the hook script has the begin marker without its end marker"
        new = head + block + rest.split(PY_END, 1)[1]
    else:
        try:
            tree = ast.parse(src)
        except SyntaxError as e:
            return None, "the hook script does not parse (%s)" % e
        ends = [n.end_lineno for n in tree.body if isinstance(n, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == "REMINDER" for t in n.targets)]
        if len(ends) != 1:
            return None, "the hook script has no single top-level REMINDER assignment"
        lines = src.split("\n")
        new = "\n".join(lines[:ends[0]] + ["", block] + lines[ends[0]:])
    try:
        compile(new, "agent_responsibility.py", "exec")
    except SyntaxError as e:
        return None, "the new hook script would not compile (%s)" % e
    return new, ("unchanged" if new == src else "changed")


def hook_loads(path, reminder):
    """True when the script at path loads and its REMINDER begins with the reminder."""
    code = ("import sys; sys.path.insert(0, sys.argv[1]); import agent_responsibility as m; "
            "sys.exit(0 if m.REMINDER.startswith(open(sys.argv[2], encoding='utf-8').read()) else 1)")
    with tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf-8", delete=False) as f:
        f.write(reminder)
    try:
        r = subprocess.run([sys.executable, "-I", "-B", "-c", code, os.path.dirname(path), f.name],
                           capture_output=True, text=True, timeout=60)
        return r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False
    finally:
        os.unlink(f.name)


def write_keep(path, text):
    """Write text into path, keeping its mode. The old file is kept as path.bak-codex-obey, and an old file
    without any block of ours also as path.orig-codex-obey."""
    if "codex-obey-the-user" not in open(path, encoding="utf-8").read():
        shutil.copy2(path, path + ".orig-codex-obey")
    shutil.copy2(path, path + ".bak-codex-obey")
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".obey-")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    shutil.copymode(path, tmp)
    os.replace(tmp, path)


def run(mode, root, section_file, reminder_file):
    section = open(section_file, encoding="utf-8").read()
    reminder = open(reminder_file, encoding="utf-8").read()
    agents, config = os.path.join(root, "AGENTS.md"), os.path.join(root, "config.toml")
    hook = os.path.join(root, "hooks", "agent_responsibility.py")
    if not os.path.isfile(agents):
        print("refused: %s does not exist" % agents)
        return 1
    text = open(agents, encoding="utf-8").read()
    try:
        new_text = render(text, section)
    except ValueError as e:
        print("refused: %s: %s" % (agents, e))
        return 1
    if os.path.isfile(config):
        raw = open(config, encoding="utf-8").read()
        new_raw, note = config_new(raw, section)
    else:
        raw, new_raw, note = None, None, "config.toml does not exist"
    if os.path.isfile(hook):
        src = open(hook, encoding="utf-8").read()
        new_src, hnote = hook_new(src, reminder)
    else:
        src, new_src, hnote = None, None, "the hook script does not exist"
    if mode == "check":
        a_ok = new_text == text
        c_ok = new_raw is not None and new_raw == raw
        h_ok = new_src is not None and new_src == src
        print("%s: %s" % (agents, "holds the current section" if a_ok else
                          ("holds another version of the section" if BEGIN in text else "has no such section")))
        print("%s: %s" % (config, "developer_instructions holds the current section" if c_ok else
                          ("not current (%s)" % note)))
        print("%s: %s" % (hook, "REMINDER begins with the current reminder" if h_ok else
                          ("not current (%s)" % hnote)))
        return 0 if a_ok and c_ok and h_ok else 1
    left = False
    if new_text == text:
        print("unchanged: %s" % agents)
    else:
        write_keep(agents, new_text)
        print("installed into %s (the file before this run: %s.bak-codex-obey)" % (agents, agents))
    if new_raw is None:
        print("left as it is: %s (%s)" % (config, note))
        left = True
    elif new_raw == raw:
        print("unchanged: %s" % config)
    else:
        write_keep(config, new_raw)
        print("installed into %s, key developer_instructions (the file before this run: %s.bak-codex-obey)" % (config, config))
    if new_src is None:
        print("left as it is: %s (%s)" % (hook, hnote))
        left = True
    elif new_src == src:
        print("unchanged: %s" % hook)
    else:
        write_keep(hook, new_src)
        if hook_loads(hook, reminder):
            print("installed into %s, REMINDER (the file before this run: %s.bak-codex-obey)" % (hook, hook))
        else:
            shutil.copy2(hook + ".bak-codex-obey", hook)
            print("left as it is: %s (the new script did not load with the reminder; the old file is back)" % hook)
            left = True
    return 3 if left else 0


def selftest():
    bad = []

    def eq(name, got, want):
        print("  %s  %s" % ("ok  " if got == want else "FAIL", name))
        if got != want:
            bad.append("%s: got %r, expected %r" % (name, got, want))

    pol = "# Policy\n\nIntro line.\n\n## Roles\n\nfirst\n\n## Later\n\nlast\n"
    hook_src = ('import sys\nREMINDER = """old line one\nold line two"""\n\nX = 1\n\n\ndef main():\n    print(REMINDER)\n\n\n'
                'if __name__ == "__main__":\n    main()\n')
    with tempfile.TemporaryDirectory() as d:
        root = os.path.join(d, "codex")
        os.makedirs(os.path.join(root, "hooks"))
        s1, s2 = os.path.join(d, "s1.md"), os.path.join(d, "s2.md")
        r1, r2 = os.path.join(d, "r1.txt"), os.path.join(d, "r2.txt")
        open(s1, "w").write("## Obey\n\nsection v1 with \"quotes\" and a \\ backslash\n")
        open(s2, "w").write("## Obey\n\nsection v2\nline 2\n")
        open(r1, "w").write("REMINDER v1 with \"quotes\", 'single' and a \\ backslash.\nSecond line.\n\n")
        open(r2, "w").write("REMINDER v2.\n\n")
        agents, config = os.path.join(root, "AGENTS.md"), os.path.join(root, "config.toml")
        hook = os.path.join(root, "hooks", "agent_responsibility.py")
        open(agents, "w").write(pol)
        os.chmod(agents, 0o600)
        open(config, "w").write("developer_instructions = " + json.dumps(pol) + "\nmodel = \"m\"\n\n[projects.\"/x\"]\ntrust_level = \"trusted\"\n")
        os.chmod(config, 0o600)
        open(hook, "w").write(hook_src)
        os.chmod(hook, 0o700)

        def hook_prints():
            return subprocess.run([sys.executable, "-I", "-B", hook], capture_output=True, text=True).stdout

        eq("check before: not current", run("check", root, s1, r1), 1)
        eq("apply", run("apply", root, s1, r1), 0)
        a = open(agents).read()
        eq("the section stands before the first heading", a.index(BEGIN) < a.index("## Roles") and a.index("Intro line.") < a.index(BEGIN), True)
        eq("the text around it is kept", a.replace(BEGIN + "\n" + open(s1).read().rstrip() + "\n" + END + "\n\n", ""), pol)
        eq("the old file is kept", (open(agents + ".bak-codex-obey").read(), open(agents + ".orig-codex-obey").read()), (pol, pol))
        eq("modes are kept", [oct(os.stat(p).st_mode & 0o777) for p in (agents, config, hook)], ["0o600", "0o600", "0o700"])
        c = tomllib.loads(open(config).read())
        eq("config: the key holds the same text as AGENTS.md", c["developer_instructions"], a)
        eq("config: the other values are kept", (c["model"], c["projects"]["/x"]["trust_level"]), ("m", "trusted"))
        eq("hook: the script prints the reminder, then its old text", hook_prints(), open(r1).read() + "old line one\nold line two\n")
        eq("hook: the old script is kept", open(hook + ".bak-codex-obey").read(), hook_src)
        eq("hook: the block stands right after REMINDER", open(hook).read().index(PY_BEGIN) < open(hook).read().index("X = 1"), True)
        eq("check after: current", run("check", root, s1, r1), 0)
        before = (a, open(config).read(), open(hook).read())
        eq("a second run changes nothing", (run("apply", root, s1, r1), open(agents).read(), open(config).read(), open(hook).read()), (0,) + before)
        eq("apply a new version", run("apply", root, s2, r2), 0)
        a2 = open(agents).read()
        eq("replaced in place, not doubled", (a2.count(BEGIN), a2.count("section v"), "line 2" in a2, a2.endswith("last\n")), (1, 1, True, True))
        eq("config follows", tomllib.loads(open(config).read())["developer_instructions"], a2)
        eq("after a second change: .bak holds the first install, .orig the file without the section",
           (open(agents + ".bak-codex-obey").read(), open(agents + ".orig-codex-obey").read(), open(hook + ".orig-codex-obey").read()), (a, pol, hook_src))
        eq("hook follows, one block", (hook_prints(), open(hook).read().count(PY_BEGIN)), ("REMINDER v2.\n\nold line one\nold line two\n", 1))
        open(hook, "w").write("X = 1\n")
        eq("a hook script without REMINDER is left as it is", (run("apply", root, s2, r2), open(hook).read()), (3, "X = 1\n"))
        open(hook, "w").write("REMINDER = 'a'\nimport nothing_like_this_module\n")
        eq("a hook script that does not load is put back", (run("apply", root, s2, r2), open(hook).read()),
           (3, "REMINDER = 'a'\nimport nothing_like_this_module\n"))
        open(hook, "w").write(hook_src)
        open(agents, "w").write(BEGIN + "\nno end\n")
        eq("a begin marker without its end is refused", (run("apply", root, s1, r1), open(agents).read()), (1, BEGIN + "\nno end\n"))
        open(agents, "w").write(pol)
        open(config, "w").write("developer_instructions = \"\"\"\nmulti\nline\n\"\"\"\n")
        eq("a multi-line config value is left as it is", (run("apply", root, s1, r1), open(config).read()),
           (3, "developer_instructions = \"\"\"\nmulti\nline\n\"\"\"\n"))
        open(config, "w").write("model = \n")
        eq("a config that does not parse is left as it is", (run("apply", root, s1, r1), open(config).read()), (3, "model = \n"))
        os.remove(agents)
        eq("a missing policy file is refused", run("apply", root, s1, r1), 1)
        eq("no headings: the section goes to the end", render("plain\n", "S"), "plain\n\n" + BEGIN + "\nS\n" + END + "\n")
    print("install-codex-obey-policy.sh self-test %s" % ("passed" if not bad else "FAILED (%d)" % len(bad)))
    for b in bad:
        print("  - " + b)
    return 1 if bad else 0


if __name__ == "__main__":
    mode = sys.argv[1]
    sys.exit(selftest() if mode == "selftest" else run(mode, sys.argv[2], sys.argv[3], sys.argv[4]))
PY
}

case "${1:-}" in
  --check)    worker check "$CODEX_ROOT" "$SECTION" "$REMINDER"; exit $? ;;
  --selftest) rc=0; out="$(worker selftest)" || rc=$?
              printf '%s\n' "$out" | grep -E '^  (ok|FAIL)|self-test|^  - ' || true; exit $rc ;;
  --by-order) worker apply "$CODEX_ROOT" "$SECTION" "$REMINDER"; exit $? ;;
  "") ;;
  *) echo "usage: $0 [--by-order|--check|--selftest]" >&2; exit 2 ;;
esac

if ! { exec 3</dev/tty; } 2>/dev/null; then
  echo "refused: this needs an interactive terminal; run it in a terminal tab" >&2
  exit 1
fi
echo "This puts the section \"The user is supreme for Codex: obey\" into the Codex policy: $CODEX_ROOT/AGENTS.md,"
echo "the key developer_instructions of $CODEX_ROOT/config.toml, and the reminder of"
echo "$CODEX_ROOT/hooks/agent_responsibility.py."
printf 'Type INSTALL to go ahead: ' > /dev/tty
read -r answer <&3 || answer=""
exec 3<&-
[ "$answer" = "INSTALL" ] || { echo "cancelled" >&2; exit 1; }
worker apply "$CODEX_ROOT" "$SECTION" "$REMINDER"
