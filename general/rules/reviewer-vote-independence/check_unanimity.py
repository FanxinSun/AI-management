#!/usr/bin/env python3
"""Count exact assents in revealed, receipt-pinned returns. Never execute an action."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys


def unique_keys(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON key")
    return obj


def record(pin, path, field, keys):
    data = Path(path).read_bytes()
    if hashlib.sha256(data).hexdigest() != pin:
        raise ValueError(f"{path}: SHA-256 mismatch")
    rows = [line for line in data.decode("utf-8").splitlines()
            if line.startswith(field + ":")]
    if len(rows) != 1:
        raise ValueError(f"{path}: expected exactly one {field} line")
    obj = json.loads(rows[0].split(":", 1)[1], object_pairs_hook=unique_keys)
    if not isinstance(obj, dict) or set(obj) != keys:
        raise ValueError(f"{path}: invalid {field} fields")
    return obj


def slug(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", value)


def ids(values):
    if (not isinstance(values, list) or not all(map(slug, values))
            or len(values) != len(set(values))):
        raise ValueError("expected a list of distinct identifiers")
    return set(values)


def check(args):
    pin, path = args.ballot
    scope = record(pin, path, "Vote-Scope", {"voters", "actions"})
    voters = ids(scope["voters"])
    actions = scope["actions"]
    if len(voters) < 2:
        raise ValueError("expected at least two eligible voters")
    if (not isinstance(actions, dict) or not all(map(slug, actions))
            or any(not isinstance(a, str) or not a.strip() or not a.isprintable()
                   for a in actions.values())
            or len(set(actions.values())) != len(actions)):
        raise ValueError("expected distinct, nonempty single-line actions")
    if args.action not in actions:
        raise ValueError("action outside the frozen ballot")

    seen, support = set(), set()
    for voter, digest, filename in args.vote:
        if voter not in voters or voter in seen:
            raise ValueError(f"{voter}: unknown or duplicate voter")
        seen.add(voter)
        vote = record(digest, filename, "Vote-Assent", {"ballot", "round", "voter", "yes"})
        if (vote["voter"], vote["ballot"], vote["round"]) != (voter, pin, args.round):
            raise ValueError(f"{voter}: voter, ballot or round mismatch")
        yes = ids(vote["yes"])
        if not yes.issubset(actions):
            raise ValueError(f"{voter}: assent outside the frozen ballot")
        if args.action in yes:
            support.add(voter)

    print(f"{args.round} {args.action} {len(support)}/{len(voters)} exact assents"
          f" | {actions[args.action]}")
    print("No exact assent:", ", ".join(sorted(seen - support)) or "-")
    print("Missing:", ", ".join(sorted(voters - seen)) or "-")
    return 0 if support == voters else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--ballot", nargs=2, required=True, metavar=("R0_SHA256", "PATH"))
    parser.add_argument("--round", required=True, choices=("R0", "R1"))
    parser.add_argument("--action", required=True, metavar="ID")
    parser.add_argument("--vote", nargs=3, action="append", default=[],
                        metavar=("VOTER", "RECEIPT_SHA256", "PATH"))
    try:
        return check(parser.parse_args())
    except (OSError, ValueError) as exc:
        print(f"Invalid vote evidence: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
