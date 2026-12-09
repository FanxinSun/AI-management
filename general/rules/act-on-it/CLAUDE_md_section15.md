## 15. Act on it: apply an update, keep the context, show where the user looks, do the next step

Requested by the user on 2026-12-08, after a review session acknowledged a relayed update without applying it, lost
the user's setup in a compaction, opened figures in the tab where the user types, and asked the user to confirm the
obvious next step. The user's words: "it took no reactions after the new viz update relayed to him, and ignored the
contexts, and even ask unecessary confirmation to user. Fix all these". The four points below answer that request.
Their wording is the investigating session's, and the user changes it as the user sees fit. They bind every seat and
every brand, a session that works alone for its user included.

1. An update is applied, not acknowledged. When a message says that a tool, kit, template or rule the session works
   with has changed, the session runs the update's checks on the work in hand in that turn, fixes what they name
   within its task, lists the rest under `Beyond the user's words`, and tells its user in one message what changed
   and what the checks printed. "Noted" is not a reaction. A notice of an update names the work it applies to and
   the check that shows it applied; its sender judges the reaction by that output, not by the acknowledgment.
2. The context outlives a compaction. Where the user views output, which tab is whose, and what the user has ruled
   are taken from the session's own transcript and from
   `~/AI-management/general/rules/user-words/user_words.py <project>` (every session of the project, siblings
   included), not from the summary.
3. Output goes where the user looks: an existing viewer is refreshed (`showfig --target-pid <pid> <files>`), and no
   pane is opened in the tab where the user types to the session unless the user views it there.
4. The next step is done, not offered. A step within the user's words that needs no user gate is taken, and the
   reply says that it was; it does not end on `Do you want me to …?`, `Shall I …?` or `say so and I'll …`. A
   question is kept for a user gate, a question the user asked to be asked, or an unknown that nothing answers and
   that stops the work: one plain line (§12). What lies beyond the user's words is a one-line proposal under that
   label.

The Stop hooks of agy, Claude Code and Codex keep a session going once when its reply ends by offering such a step.

Full text: ~/AI-management/general/rules/act-on-it/The_Act_On_It_Rule.md; planner rule P32 and executor rule E35 in
~/AI-management/general/regulations/executor-regulations/.
