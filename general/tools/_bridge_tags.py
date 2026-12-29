"""Recognize sender tags from send_to_tty.sh in terminal input."""
import re

# An intact tag can move anywhere in its line. If terminal entry instead
# drops leading characters, only recognize a fragment at the start of a
# line. Require the unmatched closing bracket and a bridge-shaped sender
# (cmd_register, label_of, or the user@tty fallback), never just "rom".
_SENDER = r"(?:[a-z][a-z0-9._-]{0,31}|(?:agy|claude|codex|gemini):[0-9]+|user@(?:not a tty|[\w./-]+))"
BRIDGE_TAG = re.compile(
    r"\[from[ \t]+([^\]\r\n]+)\]"
    rf"|^[ \t]*(?:(?:from|rom|om|m)[ \t]+)?({_SENDER})\](?=[ \t]|$)",
    re.I | re.M,
)
