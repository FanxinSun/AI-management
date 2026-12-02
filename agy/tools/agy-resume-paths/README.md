# agy `/resume` group headers as paths

**What the user asked (2026-11-29):** in agy's `/resume` picker show the folder path, not the last folder name: not `ROG`
but `/mnt/c/Users/ROG`, not `rog` but `~`, not `Papers` but `~/Papers`.

**Why a patch:** agy names each `/resume` group with `model.baseWorkspaceLabel`, a function compiled into the `agy`
binary (the last non-generic path segment). No setting, flag or filter changes it. The picker's only setting is
`pickerGrouping` (`flat` or `grouped`); the only search filter is `title:<query>`.

**What the script does:** `patch_agy_resume_paths.py` rewrites that one function so it returns the whole path, and a
leading `/home/rog` is shown as `~` (it calls `runtime.concatstring2("~", rest)`). The workspace column of the flat view
uses the same function, so it shows paths too. Verified 2026-11-29 by opening `/resume` in a fresh `agy` in a pty and
reading the screen:

```
▾ /mnt/c/Users/ROG
▸ ~/Competitions/zindi-vessel-noise
▸ ~/AI-management
▸ ~
▸ ~/Papers/e2-sld-handedness
▸ ~/Papers
```

Not done and not possible with a setting: hiding other workspaces (Codex / Claude Code `/resume` lists only sessions of
the current directory; agy lists every workspace).

## Use

```bash
python3 ~/AI-management/agy/tools/agy-resume-paths/patch_agy_resume_paths.py     # patch ~/.local/bin/agy in place
python3 ~/AI-management/agy/tools/agy-resume-paths/patch_agy_resume_paths.py --src <agy> --dst <out>   # to a copy
cp ~/.local/bin/agy.orig ~/.local/bin/agy                                              # revert
```

Open sessions keep the old binary until restarted (the script writes a new file and renames it).

## Safety

- It refuses (exit 1, nothing written) unless the binary holds the build string `go1.28-20261102-RC01` and every original
  byte it replaces matches. After an agy update the addresses are different: the script refuses; the addresses have to
  be re-derived (pclntab entry offsets are relative to `runtime.text` = file offset `0x763c080` in this build).
- The original is kept as `~/.local/bin/agy.orig` (first run only).
- agy's background updater (`agy --bg-updater`) can replace the binary; re-run the script afterwards.
- Known risk: the new code allocates (`concatstring2`) at a place the Go compiler gave no stack map for. The script zeroes
  the stack slots the map could name, so a garbage collection during that call reads zeros. If agy ever crashes in
  `/resume`, revert with the `cp` above and say so here.
- The incident table in the history of the Executor Regulations ([`Executor_Regulations_History.md`](../../../general/regulations/executor-regulations/Executor_Regulations_History.md)), row "28-29 Nov", agy "Env Set Up", **`/resume` scope and labels**, records the whole story.

## Related agy settings (`~/.gemini/antigravity-cli/settings.json`)

- `"pickerGrouping": "grouped"`: current workspace first, the rest collapsed. `flat` does not scope anything (found
  2026-11-29). the key vanished once after agy rewrote the file (a model change). Probably because `flat` is the default and agy writes only non-default values (`MarshalSparse` is in the binary); not tested. Check the key if `/resume` looks flat again.
- `permissions.allow` holds `command(~/.local/bin/send_to_tty)` and the `/home/rog/...` form: the match is on the literal
  text, so each spelling needs its own entry.
