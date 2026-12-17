#!/usr/bin/env python3
"""Install just the two Codex review skills. Add --policy for their AGENTS.md triggers."""

import argparse
import os
import stat
import tempfile
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
SKILLS = ("auditor-claim-review", "planner-release-criteria")
BEGIN = "<!-- BEGIN AI-management Codex build reviews -->"
END = "<!-- END AI-management Codex build reviews -->"
BLOCK = f"""{BEGIN}
## Build and release reviews for Codex

Before planning a build or release review or setting its approval criteria, read and apply
`skills/planner-release-criteria/SKILL.md` in the Codex home directory.
Before independently reviewing build readiness, issuing or revising an ok2build vote,
or assessing a proposed release blocker or its repair, read and apply `skills/auditor-claim-review/SKILL.md`
there. Apply both when reconciling review findings for a release decision.
{END}""".encode()


def update_policy(original):
    start, end = BEGIN.encode(), END.encode()
    nl = b"\r\n" if b"\r\n" in original else b"\n"
    block = BLOCK.replace(b"\n", nl)
    if start not in original and end not in original:
        separator = b"" if not original else nl if original.endswith(b"\n") else nl * 2
        return original + separator + block + nl
    if original.count(start) != 1 or original.count(end) != 1 or original.index(start) > original.index(end):
        raise ValueError("ambiguous Codex review markers in AGENTS.md")
    return original[:original.index(start)] + block + original[original.index(end) + len(end):]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy", action="store_true", help="also manage the Codex AGENTS.md review block")
    parser.add_argument("--check", action="store_true", help="verify without writing")
    args = parser.parse_args()
    home = Path.home()
    root = Path(os.environ.get("CODEX_HOME") or home / ".codex").expanduser().resolve()
    for name in (".agents", ".claude", ".gemini"):
        shared = (home / name).resolve()
        if shared == root or shared in root.parents:
            parser.error(f"expected a dedicated Codex home, got {root}")

    sources = {root / "skills" / name / "SKILL.md": (SOURCE / name / "SKILL.md").read_bytes()
               for name in SKILLS}
    if args.policy:
        sources[root / "AGENTS.md"] = None
    changes = {}
    for path, content in sources.items():
        if path.resolve() != path or path.is_symlink():
            parser.error(f"refusing a redirected Codex destination {path}")
        before = path.read_bytes() if path.exists() else b""
        if content is None:
            try:
                content = update_policy(before)
            except ValueError as exc:
                parser.error(str(exc))
        if content != before:
            changes[path] = (before, content)
    if not changes:
        print(f"Verified {len(sources)} Codex review files in {root}")
        return 0
    if args.check:
        for path in changes:
            print(f"Missing or out of date: {path}")
        return 1

    backup = None
    for path, (before, content) in changes.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        mode = 0o644
        if path.exists():
            if backup is None:
                backup = Path(tempfile.mkdtemp(prefix="review-backup-", dir=root))
                print(f"Backup: {backup}")
            saved = backup / path.relative_to(root)
            saved.parent.mkdir(parents=True, exist_ok=True)
            saved.write_bytes(before)
            mode = stat.S_IMODE(path.stat().st_mode)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
            tmp.write(content)
        staged = Path(tmp.name)
        try:
            staged.chmod(mode)
            os.replace(staged, path)
        finally:
            staged.unlink(missing_ok=True)
        print(f"Installed {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
