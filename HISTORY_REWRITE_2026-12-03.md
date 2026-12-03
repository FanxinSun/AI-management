# History rewrite of 2026-12-03

On 2026-12-03 the history of this repository was rewritten, at the user's word ("remove"), to take a Poe API key
out of it. Commit `059974f` (2026-11-28) had put the key into
`general/guides/poe-cli-wsl/sync_poe_cookies_wsl.sh`, and it stayed in every version of that file until `c3c31f4`
(2026-12-03) removed it. `git filter-repo --replace-text` replaced the key with `***REMOVED-POE-API-KEY***` in every
version of every file. Nothing else changed: the tree of the last commit before the rewrite is byte for byte the same,
and the `viz` submodule link is kept.

The key was public from 2026-11-28 to 2026-12-03, so it must be revoked on Poe as well: removing it from the history
does not make it secret again.

**What it means for you.** Every commit from `059974f` on has a new hash, and `main` was force-pushed. A clone made
before 2026-12-03 has the old history:

```bash
git fetch origin && git reset --hard origin/main   # after saving any local work
```

**Old hash to new hash** (old commits are cited in handovers, plans and notes written before the rewrite):

| Old | New | Subject |
|---|---|---|
| `059974f` | `8d8dd64` | feat(poe-cli): add WSL2 Poe.com connection guide and background cookie sync script |
| `09d58b3` | `16f31f0` | docs: correct /resume picker finding (flat does not scope) |
| `0a49511` | `32d3126` | fix(bridge,agy): Python 3.9 annotations in codex_auto_resume and add macOS arm64 /resume path patch |
| `0b7e867` | `a65cb04` | docs(regulations): add 2026-12-02 same-tab relaunch SOP and agy:306565 incident |
| `0d5a8c8` | `9ddf756` | move agy-resume-paths under agy/tools (brand folder), fix references |
| `158c4eb` | `ff3480b` | fix(regulations,bridge): add B36 restoration fidelity & screen-first diagnosis, document permission tilde fix, and record post-reboot incidents |
| `29dc413` | `b50c5b3` | fix(colab,bridge,regulations): fix content/ upload path & exec exit-0 doc, add B35 parallel-dispatch rule, and fix null-primary rollout parsing in codex-auto-resume |
| `2c5a889` | `0262d56` | docs: record 28-29 Nov session fixes (restore flags, /resume scope and paths, rules-gate re-arm), add agy-resume-paths README and restore guide |
| `2f453eb` | `9c8d4f0` | tool: patch agy /resume group headers to show paths; record in regulations |
| `314f3d9` | `0aa8235` | rules: fix stale pointers left by 2e85631 (history move, gate v3) |
| `32835f0` | `a0a97ba` | docs(poe-cli): document poe-cli availability in README and add install script |
| `340ca44` | `cb438b5` | rules: Planner is a manager marker (the user, 2026-12-03) |
| `38724b3` | `f828aaa` | fix(bridge): detect secondary-session usage_limit_exceeded halts and post-reset screens in codex-auto-resume |
| `3f6300e` | `ed10117` | feat(colab): integrate colab-cli skill across all brands, update guide for Colab Ultra, and add cloud execution governance rule |
| `41a07ec` | `4047db0` | viz: the kit's section in the README (a public submodule; a project's viz is managed by a separate session), its place in the structure and in install-all.sh |
| `42421b4` | `20e82da` | fix(statusline,settings): implement TrueColor high-contrast badge rendering and configure agy resume workspace grouping |
| `56929f1` | `61a8fbc` | docs(regulations): record 28 Nov iMessage automation incident and add macOS Messages guide |
| `572ed27` | `2a326b3` | Add viz as a git submodule: the project visualization kit (public repository FanxinSun/viz) |
| `603ac2c` | `14e0c4f` | docs: agyr retired and deleted at user's order |
| `635e99e` | `7f4e6ae` | fix(colab,regulations): make Colab Ultra + cloud compute governance permanent across hooks, handovers, and skill installers |
| `6531047` | `025026e` | feat(codex): auto-resume watcher on quota reset and bar redundant second approvals |
| `7b0b54f` | `8cf09db` | fix(bridge): harden codex auto-resume against stale timestamps and add send_to_tty --prune |
| `7da7e5b` | `ab03768` | feat(install): wire poe-cli skill installation into install-all.sh |
| `80bf3d3` | `7c32281` | Rules A32/B37 (text under the user's name is shown first) and A33/B38 (data on WSL goes on a Windows drive); download template defaults to /mnt/d on WSL |
| `9540009` | `f0da6c4` | fix(chrome-remote-control): add dedicated zero-prompt Chrome (AI Control) launcher, shortcuts, and guide pointers |
| `a83720d` | `5441ced` | feat(regulations): add Real-Case Sample Upload Regulation and wire across brands |
| `a89d094` | `a7c8bc0` | docs(colab,regulations): add 2026-12-02 parallel start-fast GPU rule (CLI T4 first) |
| `b9752ed` | `3fb586d` | rules(B34,A26): user's GPU order 2026-11-29 (Colab CLI, then Chrome-controlled Colab, then local RTX 5080 last) |
| `bdc8d26` | `f2606d1` | docs(regulations): add 2026-12-02 no-upload rule and agy:2234 mistakes |
| `c3c31f4` | `2e85631` | rules: one ID per rule, user gates first, built handover block, history split, gate counts what Read returned |
| `c63830c` | `4d5bcde` | fix(colab,regulations): document 5M-10M upload chunk ceiling (HTTP 408 vs 503) and record 16:27 L4 incident |
| `c876867` | `5c2cd8f` | docs: record agyr cwd-scoped resume workaround |
| `cec091e` | `5c27ed3` | Merge remote-tracking branch 'origin/main' |
| `cf28c9b` | `67c3798` | viz: point the submodule at d7d7cca (the kit's texts name the project's viz session) |
| `d5249db` | `10ea909` | fix(regulations): mandate execution mode parity on session resumption (Rule 27 / B36) |
| `d6038f7` | `f8c32fe` | docs(colab): record 2026-11-29 allocation findings (CLI 503 after ~30s, browser fallback caveat) |
| `d94255d` | `51872f7` | fix(statusline): disable 120ms title daemon and record Windows Terminal scroll-back fix |
| `de05049` | `f065918` | docs(chrome-remote-control): require dedicated chrome-ai profile with persistent liangpingting6 login |
| `fb97965` | `c21fc15` | docs(regulations): record 2 Dec wt.exe semicolon and scroll-bug misdiagnosis incidents |
