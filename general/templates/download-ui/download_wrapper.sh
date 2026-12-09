#!/bin/bash
# PROJECT download: the files of one set, from their URLs, resumable, with the template's in-place dashboard.
#
# Template (general/templates/download-ui/): e7's tools/s2_download.sh of the user's project e7-upsilon-omega, with only the project's names
# changed (they are marked PROJECT below; e7's values are in the comments). Copy it with fetch_dst.py into <project>/tools/ and change:
# the sets, the list folder, the default folder, the settings' prefix PROJECT_DL_ (e7: E7_S2_) and the Python. Keep everything else.
#
# What it downloads: the files of one set, listed in runs/download/files-<SET>.tsv (a tab-separated list with the header
# recid key size adler32 url). Every file is checked by size and adler32 before it counts as done; a file that fails is renamed *.bad,
# never deleted. When a record is complete a SHA256SUMS file is written in its folder. A file over 64 MiB is fetched in PROJECT_DL_SPLIT
# byte ranges on as many connections (the server must honour Range), then joined and verified.
#
# Running it again resumes: finished files are skipped and a half-finished file continues where it stopped (HTTP Range).
# Ctrl-C is safe at any moment; the partial files (*.part) are kept. Do not run two copies on one folder (the script
# refuses). A stalled connection is dropped and resumed; a file is given up on only after several attempts in a row that
# added no bytes. On macOS the download runs under `caffeinate -i` (closing the lid still sleeps the Mac). The terminal
# shows a dashboard; the detail is in <DEST>/download.log.
#
# When a run ends (complete, or stopped incomplete; not after Ctrl-C), the sessions in PROJECT_DL_NUDGE get one bridge line,
# so that the work waiting on the data starts without anyone watching the terminal (added 2026-12-09: e11's downloads
# ended and woke nobody):
#   [DOWNLOAD <SET>] DOWNLOAD COMPLETE|DOWNLOAD INCOMPLETE (<reason>); done <n> of <N> files, <b> of <B> bytes;
#   moved <X> in this run; exit <code>; folder <DEST>; now carry out runs/download/handover-download.md
# Each attempt is shown ("nudge: ...") and logged in <DEST>/nudges.tsv. A send that fails never stops the run or changes
# its exit status; if no session took the line, it is printed for you to pass on.
#
# Usage:   tools/download_wrapper.sh [SET] [DEST] [status]
#            SET   set1 (default) or set2: picks runs/download/files-<SET>.tsv
#            DEST  the folder; default: downloads/download-<SET> in this repository (git-ignored); a relative DEST is
#                  taken from the folder you run this in. Another disk: /Volumes/<drive>/<project>/<folder>
#                  On WSL the default is on a Windows drive, never on the WSL disk (the user, 2026-11-30: "for wsl, the
#                  download should go outside wsl, like /mnt/d or even /mnt/e"): <WSL_DL_ROOT>/<repository name>/
#                  downloads/download-<SET>, with WSL_DL_ROOT below (PROJECT_DL_ROOT overrides it). A DEST on the WSL
#                  disk gets a warning, for test runs only.
#            status  what is done, partial, bad or missing in DEST, and the free space (no network)
#          Examples:  tools/download_wrapper.sh                        (set1, into downloads/download-set1)
#                     tools/download_wrapper.sh set2
#                     tools/download_wrapper.sh set2 /Volumes/MyDisk/project/download-set2
#                     tools/download_wrapper.sh set1 status
# Settings, as environment variables (all optional):
#   PROJECT_DL_WORKERS      files fetched at once, default 1
#   PROJECT_DL_SPLIT        a file over 64 MiB is fetched in this many byte ranges on this many connections, default 8.
#                           Do not change it while a set has partial files: the range files (*.part0, *.part1, ...) do not
#                           record the split, so after an increase the old ones are resumed at the wrong offsets; the
#                           checksum then fails and that file is downloaded again. PROJECT_DL_WORKERS can be changed at any time.
#   PROJECT_DL_MAX_ATTEMPTS consecutive attempts without progress before a file is given up, default 10
#   PROJECT_DL_REPORT_SECS  dashboard refresh in seconds, default auto (5 on a terminal, 30 when piped)
#   PROJECT_DL_FILE_LINES   active files listed in the dashboard, default 8 ("all" lists every one)
#   PROJECT_DL_DRY_RUN=1    check the list and the disk; fetch nothing, create nothing
#   PROJECT_DL_CAFFEINATE=0 do not run under caffeinate
#   PROJECT_DL_PYTHON       the Python to use, default /usr/bin/python3 (fetch_dst.py needs only the standard library)
#   PROJECT_DL_ROOT         on WSL, the Windows drive folder the default DEST goes under, default WSL_DL_ROOT (/mnt/d)
#   PROJECT_DL_NUDGE        the sessions told when a run ends (comma-separated names), default "PROJECT executor,PROJECT
#                           Committee"; none: no bridge line (the run then prints "nudge: off")
#   PROJECT_DL_SEND         another bridge script for that line, for tests (default ~/.claude/agy-bridge/send_to_tty.sh)
#
# Exit status (passed through from the Python script; the bridge line never changes it):
#   0 all files done (or a stop that was asked for); 1 stopped: a 4xx answer from the server, the network seems down,
#   or some files were given up (rerun resumes); 2 wrong usage or settings, or DEST holds something that is not this
#   download's own files; 3 not enough free disk space for the next file (its size plus 2 GiB), or another download
#   is using the folder; 130 interrupted with Ctrl-C (rerun resumes).
set -euo pipefail

workers=${PROJECT_DL_WORKERS:-1}
split=${PROJECT_DL_SPLIT:-8}
max_attempts=${PROJECT_DL_MAX_ATTEMPTS:-10}
report_secs=${PROJECT_DL_REPORT_SECS:-auto}
file_lines=${PROJECT_DL_FILE_LINES:-8}
dry_run=${PROJECT_DL_DRY_RUN:-0}
caffeinate_on=${PROJECT_DL_CAFFEINATE:-1}
py=${PROJECT_DL_PYTHON:-/usr/bin/python3}                 # PROJECT (e7: $HOME/system-env/e7/bin/python)
nudge=${PROJECT_DL_NUDGE:-PROJECT executor,PROJECT Committee}   # PROJECT: who is told when a run ends (e7's pipeline: "e7 executor,e7 Committee")
send=${PROJECT_DL_SEND:-}
[ "$nudge" != none ] || nudge=

die() { echo "ERROR: $*" >&2; exit 2; }
usage() { echo "usage: $0 [set1|set2] [DEST] [status]   (default: set1 into <repository>/downloads/download-set1; on WSL <WSL_DL_ROOT>/<repository name>/downloads/download-set1)" >&2; exit 2; }
WSL_DL_ROOT=/mnt/d                                        # PROJECT: on WSL, the Windows drive for downloads (e.g. /mnt/d, /mnt/e)
on_wsl=0
grep -qi microsoft /proc/version 2>/dev/null && on_wsl=1  # WSL: data goes on a Windows drive, not on the WSL disk

set_name=set1                                             # PROJECT: the default set (e7: step2)
dest=
mode=fetch
args=("$@")
if [ ${#args[@]} -gt 0 ] && [ "${args[${#args[@]}-1]}" = status ]; then
    mode=status
    unset 'args[${#args[@]}-1]'
fi
if [ ${#args[@]} -gt 0 ]; then
    case "${args[0]}" in
        set1|set2) set_name=${args[0]}; args=("${args[@]:1}") ;;   # PROJECT: the sets (e7: step2|step3|step4a|step4b)
    esac
fi
case ${#args[@]} in
    0) ;;
    1) dest=${args[0]} ;;
    *) usage ;;
esac

case "$workers" in ''|*[!0-9]*|0) die "PROJECT_DL_WORKERS must be a positive integer" ;; esac
case "$split" in ''|*[!0-9]*|0) die "PROJECT_DL_SPLIT must be a positive integer" ;; esac
case "$max_attempts" in ''|*[!0-9]*|0) die "PROJECT_DL_MAX_ATTEMPTS must be a positive integer" ;; esac
case "$file_lines" in all) ;; ''|*[!0-9]*|0) die "PROJECT_DL_FILE_LINES must be a positive integer or all" ;; esac
case "$report_secs" in auto) ;; ''|*[!0-9.]*|.|*.*.*) die "PROJECT_DL_REPORT_SECS must be auto or a number of seconds" ;; esac
[ -x "$py" ] || die "Python not found or not executable: $py"

repo=$(cd "$(dirname "$0")/.." && pwd)                    # the repository, from this script's own path
case "$dest" in
    '') if [ "$on_wsl" = 1 ]; then
            dl_root=${PROJECT_DL_ROOT:-$WSL_DL_ROOT}
            awk -v m="${dl_root%/}" '{split($2, a, "/")} $2 == "/mnt/" a[3] && ($3 == "9p" || $3 == "drvfs") && index(m "/", $2 "/") == 1 {f=1} END {exit !f}' /proc/mounts \
                || die "on WSL the downloads go on a Windows drive, and $dl_root is not on a mounted one (mounted: $(awk '$2 ~ "^/mnt/[a-z]$" && ($3 == "9p" || $3 == "drvfs") {printf "%s ", $2}' /proc/mounts)); set PROJECT_DL_ROOT or name DEST"
            dest=${dl_root%/}/$(basename "$repo")/downloads/download-$set_name   # PROJECT: the default folder on WSL
        else
            dest=$repo/downloads/download-$set_name       # PROJECT: the default folder (e7: downloads/s2-miniaod-<SET>)
        fi ;;
    /*) ;;
    *) dest="$PWD/$dest" ;;                              # relative to where the user is, not to the repository
esac
if [ "$on_wsl" = 1 ]; then
    case "$dest/" in
        /mnt/[a-z]/*) ;;
        *) echo "WARNING: $dest is on the WSL disk; on WSL downloads go on a Windows drive (/mnt/d, /mnt/e). Use it for test runs only." >&2 ;;
    esac
fi
cd "$repo"
list=runs/download/files-$set_name.tsv                    # PROJECT: the list of a set (e7: runs/S2/files-<SET>.tsv)
[ -s "$list" ] || die "file list missing: $repo/$list"

if [ "$mode" = status ]; then
    exec "$py" -I tools/fetch_dst.py status "$list" "$dest"
fi
case "$dest/" in
    "$repo"/downloads/*|"$repo"/data/*) ;;
    "$repo"/*) echo "NOTE: $dest is inside the repository and is not git-ignored; never 'git add' it." >&2 ;;
esac
extra=()
wrap=()
if [ "$dry_run" = 1 ]; then
    extra+=(--dry-run)
elif [ "$caffeinate_on" != 0 ] && command -v caffeinate >/dev/null 2>&1; then
    wrap=(caffeinate -i)                                  # no idle sleep while it runs; exit status passes through
fi
if [ -n "$send" ]; then
    extra+=(--send "$send")
fi
echo "set $set_name: list $list, folder $dest, $workers file(s) at once, $split range(s) per file"
exec ${wrap[@]+"${wrap[@]}"} "$py" -I tools/fetch_dst.py fetch "$list" "$dest" \
    --workers "$workers" --split "$split" --dashboard --report-seconds "$report_secs" --file-lines "$file_lines" \
    --max-stalls "$max_attempts" --nudge "$nudge" --nudge-name "$set_name" ${extra[@]+"${extra[@]}"}
