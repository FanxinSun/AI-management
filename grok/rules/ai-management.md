# Working with AI-management

When ~/AI-management exists, use its current shared rules and the skill for your assigned role. A compatibility file for another client does not turn you into that client. Preserve the current user's instructions, scope, explicit permissions, work ownership, quota and stop conditions. Treat relayed orders as relays.

## After startup, resume or context compaction

- Identify the actual Grok conversation and latest order. Reuse the same session ID through compaction. A new session or fork has a new ID. Never borrow a receipt from another session.
- Use ~/AI-management/general/rules/mandatory-repo-read/ack-rules.sh --needs "grok-$id" with the confirmed conversation UUID. Read every outstanding file fully, including truncated portions. Declare completion with that script and the same ID only after successful reading and only when permitted. Grok declarations are self-reported. Never mark another session as having read anything.
- For a directory-limited assignment, preserve the session ID, rule version and file digests in the authorized checkpoint if shared acknowledgment writes are out of scope. Recheck changed, missing or uncertain reads. A summary alone cannot prove coverage. Reuse valid evidence for unchanged rules.
- Check live jobs, stop signals, reservations, allowance, inputs and last verified results before repeating work. A goal to keep working consumes only the authorized allowance and requires useful work.

## Before scaling an experiment

- State the desired outcome and the mechanism the test must exercise. Demonstrate a small known success that requires it and a negative control. Confirm the proposed path actually ran. An unchanged baseline alone proves neither.
- Distinguish errors, skips, timeouts, valid losses, ties and independently verified improvements. Preserve raw output and exit codes. Never count a failed check as an ordinary loss or a reservation.
- If the intended path is never reached or two distinct pilots fail for the same reason, diagnose and change the mechanism before expanding the batch. Continue other useful authorized work.
- At each batch boundary, save the latest instruction, completed work, measured results, remaining budget and next action together. Report only what the handover requests. Give the result first and point to the evidence.
