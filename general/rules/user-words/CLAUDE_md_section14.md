## 14. The user's words: the order holds them, and nothing is added unseen

Requested by the user on 2026-12-07, after a planner and its sessions had kept adding to a one-sentence order
through several corrections. The user's words: "Investigate what happened, think about a solution to prevent
happening again, then update the regulations etc here for agy, or even generally for all ai brands". The five
points below answer that request. Their wording is the investigating session's, and the user changes it as the user
sees fit. They bind every seat and every brand, a session that works alone for its user included.

1. Copied, not remembered. What the user asked, corrected and ruled travels in the user's own words, copied with
   their time and session by `~/AI-management/general/rules/user-words/user_words.py <project>`: at the head of
   every handover, and printed again after a compaction, a checkpoint or a takeover. A sentence about an approval
   or a ruling carries the quotation; where there is none, it says that the user has not ruled. Silence rules
   nothing.
2. Nothing more, and nothing else. An order holds what the words ask. Of two readings the one that changes less is
   taken. The thing the user named is used as it is, that file and that version: `back` and `original` mean the
   last state the user accepted. Whatever an order adds or changes is listed under the label `Beyond the user's
   words`, each item with its reason, in the handover and in the message to the user, or the label says `nothing`.
   An item that changes what the user ships is a proposal and waits for the user's yes. A report lists the same
   under `Beyond the handover`. An edit in the working tree that the executor did not make stops its work.
3. An order asks; it does not answer. No result is stated in advance. How a device behaves, or a program that
   someone else owns, is a fact only with its source and date; otherwise it is labelled a guess.
4. A correction is a class. The session quotes it, names its kind, lists every other instance of that kind in the
   work with a proposal for each, and passes it on in the user's words in the same turn. It stands for the rest of
   the task: an option that was ruled out is not offered again, and a ruling is not widened.
5. `Done` is said against the last state the user accepted. Before `done`, `verified`, `final` or `restored`, every
   difference from that state is listed
   (`~/AI-management/general/rules/user-words/changed_paths.py <repository> --base <revision>`) and marked as asked
   for, with the words, or as beyond them. A check that cannot see an addition is not this check. What is done on a
   device or an outside site is done when the destination shows it.

`check_spec.py` refuses a handover without the user's words or without the label of point 2, and the bridge refuses
a manager's message that names such a handover (exit 2). `BRIDGE_FORCE_DISPATCH=1` is the user's: no agent sets it,
and a refusal is reported, not worked around.

Full text: ~/AI-management/general/rules/user-words/The_Users_Words_Rule.md; planner rules P29 to P31 and executor
rules E33, E34 in ~/AI-management/general/regulations/executor-regulations/.
