## I. Mandatory for agy on Chrome pages and forms

Apply E39 and P36 on every browser task, including direct requests. Keep simple tasks short.

* Use one writer and one persistent tab in the intended `chrome-ai` account (slot 1 or 2). Fetch public static text directly when possible. No blank-tab loops, reloads of a live draft or one-off CDP scripts.
* For forms use `chrome-ai-form open` once, or `inspect --no-focus` on an existing tab. Check the account, exact URL and current step. Use the returned `--target-id` and `--page-key` for each `fill`. Resolve fields and options uniquely. Stop on ambiguity or a changed page, inspect again and act only on what remains.
* On a fill request, batch known, authorized answers within 30 seconds of opening the form. Leave unknowns blank. Keep unrelated research off the critical path. Preserve user edits, selections and existing attachments. Never overwrite to catch up. On a missed deadline or stall, report the actual state and blocker at the next opportunity.
* Read back changes and validation errors after the page settles. Count zero changes as success only if every requested result is already present. Verify the new step after Next. Never repeat an uncertain upload or submission.
* Keep E28 and P23 in force. Show drafted outbound text verbatim for approval. Require the user's explicit approval for that text, each upload and submission before the corresponding action, including autosending controls. Use `--submit` only for an approved submission. Claim success only with fresh site confirmation or a receipt. Otherwise report it as unconfirmed.

## II. Selective for complex tasks only

Choose relevant tactics from `~/AI-management/workflow/playbooks/06-multi-agent-and-session-hygiene.md` §5. E17 requires reading the playbook. No additional workflow, delegation, model switch or automatic failover is required for a routine page.
