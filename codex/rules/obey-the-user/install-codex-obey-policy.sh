#!/bin/bash
# Puts the section "The user is supreme for Codex: obey" (CODEX_POLICY_SECTION.md, beside this script) into the
# Codex machine policy (The Codex Obey-The-User Rule; the user, 2026-12-08), as a marked section in two files of
# ${CODEX_HOME:-~/.codex}:
#   AGENTS.md     the policy that Codex loads and that its hooks (agent_responsibility.py) give every session:
#                 whole at a start, a resume and a compaction, and by its SHA-256 at each prompt
#   config.toml   the copy of the policy in the key developer_instructions, which every new session gets
# In both, the section stands before the first "## " heading (it outranks what follows); a re-run replaces it in
# place and keeps everything else. The files as they were before a changing run are kept beside them with the
# ending .bak-codex-obey. config.toml is rewritten only when it parses, holds developer_instructions as a one-line
# string, and parses to the same values afterwards, that key apart.
#
#   install-codex-obey-policy.sh              asks for the word INSTALL at the terminal, then writes
#   install-codex-obey-policy.sh --by-order   writes without the question. For a session whose own user typed the
#                                             order to install this section: the typed order is the user's action
#                                             (the rule, point 2). The session quotes the order and its time in
#                                             its report. Not for a session acting on its own.
#   install-codex-obey-policy.sh --check      exit 0 when both files hold the current section, 1 when not; writes
#                                             nothing
#   install-codex-obey-policy.sh --selftest   tries the writer on temporary files; touches nothing else
#
# Exit codes: 0 done or unchanged; 1 refused, cancelled or (--check) not current; 2 usage; 3 AGENTS.md is written
# but config.toml was left as it is (the message says why).
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
SECTION="$SCRIPT_DIR/CODEX_POLICY_SECTION.md"
CODEX_ROOT="${CODEX_HOME:-$HOME/.codex}"
[ -f "$SECTION" ] || { echo "missing $SECTION" >&2; exit 1; }

# worker MODE ROOT SECTION_FILE: MODE is check, apply or selftest.
worker() {
  python3 -I - "$@" <<'PY'
import json, os, shutil, sys, tempfile, tomllib

BEGIN = "<!-- BEGIN codex-obey-the-user (AI-management/codex/rules/obey-the-user) -->"
END = "<!-- END codex-obey-the-user -->"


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
    """(new text of config.toml or None, note). None: nothing to write, or not safe to write."""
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
    want = dict(data, developer_instructions=new_di)
    if back != want:
        return None, "config.toml: the new text would change another value"
    return new_raw, "changed"


def write_keep(path, text):
    """Write text into path, keeping its mode; the old file is kept as path.bak-codex-obey."""
    shutil.copy2(path, path + ".bak-codex-obey")
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".obey-")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    shutil.copymode(path, tmp)
    os.replace(tmp, path)


def run(mode, root, section_file):
    section = open(section_file, encoding="utf-8").read()
    agents, config = os.path.join(root, "AGENTS.md"), os.path.join(root, "config.toml")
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
    if mode == "check":
        a_ok, c_ok = new_text == text, new_raw is not None and new_raw == raw
        print("%s: %s" % (agents, "holds the current section" if a_ok else
                          ("holds another version of the section" if BEGIN in text else "has no such section")))
        print("%s: %s" % (config, "developer_instructions holds the current section" if c_ok else
                          ("not current (%s)" % note)))
        return 0 if a_ok and c_ok else 1
    if new_text == text:
        print("unchanged: %s" % agents)
    else:
        write_keep(agents, new_text)
        print("installed into %s (the file before this run: %s.bak-codex-obey)" % (agents, agents))
    if new_raw is None:
        print("left as it is: %s (%s)" % (config, note))
        return 3
    if new_raw == raw:
        print("unchanged: %s" % config)
    else:
        write_keep(config, new_raw)
        print("installed into %s, key developer_instructions (the file before this run: %s.bak-codex-obey)" % (config, config))
    return 0


def selftest():
    bad = []

    def eq(name, got, want):
        print("  %s  %s" % ("ok  " if got == want else "FAIL", name))
        if got != want:
            bad.append("%s: got %r, expected %r" % (name, got, want))

    pol = "# Policy\n\nIntro line.\n\n## Roles\n\nfirst\n\n## Later\n\nlast\n"
    with tempfile.TemporaryDirectory() as d:
        root = os.path.join(d, "codex")
        os.makedirs(root)
        s1, s2 = os.path.join(d, "s1.md"), os.path.join(d, "s2.md")
        open(s1, "w").write("## Obey\n\nsection v1 with \"quotes\" and a \\ backslash\n")
        open(s2, "w").write("## Obey\n\nsection v2\nline 2\n")
        agents, config = os.path.join(root, "AGENTS.md"), os.path.join(root, "config.toml")
        open(agents, "w").write(pol)
        os.chmod(agents, 0o600)
        open(config, "w").write("developer_instructions = " + json.dumps(pol) + "\nmodel = \"m\"\n\n[projects.\"/x\"]\ntrust_level = \"trusted\"\n")
        os.chmod(config, 0o600)
        eq("check before: not current", run("check", root, s1), 1)
        eq("apply", run("apply", root, s1), 0)
        a = open(agents).read()
        eq("the section stands before the first heading", a.index(BEGIN) < a.index("## Roles") and a.index("Intro line.") < a.index(BEGIN), True)
        eq("the text around it is kept", a.replace(BEGIN + "\n" + open(s1).read().rstrip() + "\n" + END + "\n\n", ""), pol)
        eq("the old file is kept", open(agents + ".bak-codex-obey").read(), pol)
        eq("modes are kept", (oct(os.stat(agents).st_mode & 0o777), oct(os.stat(config).st_mode & 0o777)), ("0o600", "0o600"))
        c = tomllib.loads(open(config).read())
        eq("config: the key holds the same text as AGENTS.md", c["developer_instructions"], a)
        eq("config: the other values are kept", (c["model"], c["projects"]["/x"]["trust_level"]), ("m", "trusted"))
        eq("check after: current", run("check", root, s1), 0)
        before = (a, open(config).read())
        eq("a second run changes nothing", (run("apply", root, s1), open(agents).read(), open(config).read()), (0,) + before)
        eq("apply a new version", run("apply", root, s2), 0)
        a2 = open(agents).read()
        eq("replaced in place, not doubled", (a2.count(BEGIN), a2.count("section v"), "line 2" in a2, a2.endswith("last\n")), (1, 1, True, True))
        eq("config follows", tomllib.loads(open(config).read())["developer_instructions"], a2)
        open(agents, "w").write(BEGIN + "\nno end\n")
        eq("a begin marker without its end is refused", (run("apply", root, s1), open(agents).read()), (1, BEGIN + "\nno end\n"))
        open(agents, "w").write(pol)
        open(config, "w").write("developer_instructions = \"\"\"\nmulti\nline\n\"\"\"\n")
        eq("a multi-line config value is left as it is", (run("apply", root, s1), open(config).read()),
           (3, "developer_instructions = \"\"\"\nmulti\nline\n\"\"\"\n"))
        open(config, "w").write("model = \n")
        eq("a config that does not parse is left as it is", (run("apply", root, s1), open(config).read()), (3, "model = \n"))
        os.remove(agents)
        eq("a missing policy file is refused", run("apply", root, s1), 1)
        eq("no headings: the section goes to the end", render("plain\n", "S"), "plain\n\n" + BEGIN + "\nS\n" + END + "\n")
    print("install-codex-obey-policy.sh self-test %s" % ("passed" if not bad else "FAILED (%d)" % len(bad)))
    for b in bad:
        print("  - " + b)
    return 1 if bad else 0


if __name__ == "__main__":
    mode = sys.argv[1]
    sys.exit(selftest() if mode == "selftest" else run(mode, sys.argv[2], sys.argv[3]))
PY
}

case "${1:-}" in
  --check)    worker check "$CODEX_ROOT" "$SECTION"; exit $? ;;
  --selftest) worker selftest > >(grep -v -E '^(installed into|unchanged:|left as it is:|refused:|/.*: )' || true); exit $? ;;
  --by-order) worker apply "$CODEX_ROOT" "$SECTION"; exit $? ;;
  "") ;;
  *) echo "usage: $0 [--by-order|--check|--selftest]" >&2; exit 2 ;;
esac

if ! { exec 3</dev/tty; } 2>/dev/null; then
  echo "refused: this needs an interactive terminal; run it in a terminal tab" >&2
  exit 1
fi
echo "This puts the section \"The user is supreme for Codex: obey\" into the Codex policy: $CODEX_ROOT/AGENTS.md"
echo "and the key developer_instructions of $CODEX_ROOT/config.toml."
printf 'Type INSTALL to go ahead: ' > /dev/tty
read -r answer <&3 || answer=""
exec 3<&-
[ "$answer" = "INSTALL" ] || { echo "cancelled" >&2; exit 1; }
worker apply "$CODEX_ROOT" "$SECTION"
