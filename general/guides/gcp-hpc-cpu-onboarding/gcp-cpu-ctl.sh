#!/usr/bin/env bash
# Safe local control & multi-config CPU/GPU probing wrapper for Google Cloud Compute Engine.
# Canonical source in AI-management; installed to /home/rog/sw/gcp-cpu-ctl.sh (or ~/.local/share/gcp-cpu-ctl/)
# and symlinked at ~/.local/bin/gcp-cpu-ctl.
#
# Guardrails:
#   1. Defaults to ON-DEMAND provisioning (standard Google Cloud promotional
#      credits EXCLUDE Spot/Preemptible VMs per cloud.google.com/skus/exclusions).
#   2. Enforces --boot-disk-auto-delete on creation so deleting a VM never
#      leaves orphaned paid disks behind.
set -euo pipefail

GCLOUD="${GCLOUD_BIN:-/home/rog/sw/google-cloud-sdk/bin/gcloud}"
if [ ! -x "$GCLOUD" ]; then
    GCLOUD="$(command -v gcloud || true)"
fi
PYTHON_BIN="${PYTHON_BIN:-/usr/bin/python3}"
if [ ! -x "$PYTHON_BIN" ]; then
    PYTHON_BIN="$(command -v python3 || true)"
fi

usage() {
    cat <<'EOF'
Usage: gcp-cpu-ctl <subcommand> [options]

Subcommands:
  probe [REGION] [--config NAME]
                                Probe CPU+GPU quotas and live VMs across all authenticated configs in parallel
  status [--config NAME]        Show gcloud configurations, auth accounts, and VMs across all active configs (or one)
  quotas [REGION] [--config NAME]
                                Check regional CPU+GPU quotas, project caps, and C4D/N4D/C3D/H4D family quotas
  up <name> [machine-type] [disk-gb] [--config NAME] [--zone ZONE] [--allow-paid-spot]
                                Provision an Ubuntu 24.04 x86_64 CPU VM (default: c4d-highcpu-32, 100GB, on-demand)
  ssh <name> [--config NAME] [-- CMD...]
                                SSH into VM (or run non-interactive command via --)
  scp <src> <dst> [--config NAME] [--zone ZONE]
                                Copy files via gcloud compute scp (prefix remote path with <name>:)
  down <name> [--config NAME] [--zone ZONE]
                                Delete VM and its auto-delete boot disk immediately (stops all billing)
  --selftest                    Run offline parser and CLI selftests (does not require gcloud auth)

Examples:
  gcp-cpu-ctl probe asia-southeast1
  gcp-cpu-ctl status
  gcp-cpu-ctl quotas asia-southeast1
  gcp-cpu-ctl up mc-worker c4d-highcpu-64 100 --config primary
  gcp-cpu-ctl ssh mc-worker -- "nproc && lscpu | head -n 20"
  gcp-cpu-ctl down mc-worker
EOF
}

parse_vm_family_json() {
    local region="$1"
    "$PYTHON_BIN" -c '
import json, sys
region = sys.argv[1]
mode = sys.argv[2] if len(sys.argv) > 2 else "table"
try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(0)
seen = {}
for item in data.get("dimensionsInfos") or []:
    dims = item.get("dimensions") or {}
    locs = item.get("applicableLocations") or []
    if dims.get("region") != region and not (dims.get("region") is None and region in locs):
        continue
    fam = dims.get("vm_family") or ""
    if not fam:
        continue
    details = item.get("details") or {}
    val = details.get("value")
    if val is None and (details.get("rolloutInfo") or {}).get("ongoingRollout"):
        val = "ongoingRollout"
    val_str = str(val if val is not None else "-")
    if fam not in seen or dims.get("region") == region:
        seen[fam] = val_str
if mode == "compact":
    parts = ["{}={}".format(k, seen.get(k, "-")) for k in ("C4D", "N4D", "C3D", "H4D")]
    print("/".join(parts))
else:
    print("{:<12} {:<18} {}".format("VM_FAMILY", "REGION", "VALUE"))
    for fam in sorted(seen):
        print("{:<12} {:<18} {}".format(fam, region, seen[fam]))
' "$region" "${2:-table}"
}

summarize_project_and_gpu_quotas() {
    local mode="$1"
    "$PYTHON_BIN" -c '
import sys
mode = sys.argv[1]
proj_lines = sys.argv[2].splitlines()
reg_lines = sys.argv[3].splitlines()

def parse_kv_lines(lines):
    out = {}
    for line in lines:
        parts = line.strip().split("\t")
        if len(parts) < 2:
            parts = line.strip().split()
        if len(parts) >= 2:
            out[parts[0]] = parts[1]
    return out

def fmt_num(val):
    if val is None:
        return "-"
    try:
        f = float(val)
        return str(int(f)) if f.is_integer() else f"{f:g}"
    except Exception:
        return str(val)

pmap = parse_kv_lines(proj_lines)
cpus_all = fmt_num(pmap.get("CPUS_ALL_REGIONS"))
gpus_all = fmt_num(pmap.get("GPUS_ALL_REGIONS"))

gpu_items = []
for line in reg_lines:
    parts = line.strip().split("\t")
    if len(parts) < 2:
        parts = line.strip().split()
    if len(parts) < 2:
        continue
    metric, limit = parts[0], parts[1]
    if "GPU" not in metric and "NVIDIA" not in metric and "TPU" not in metric:
        continue
    try:
        if float(limit) > 0:
            gpu_items.append(f"{metric}={fmt_num(limit)}")
    except Exception:
        pass

gpu_str = ",".join(gpu_items) if gpu_items else "0"
if mode == "probe":
    print(f"{cpus_all}\t{gpus_all}\t{gpu_str}")
' "$mode" "${2:-}" "${3:-}"
}

run_selftest() {
    local help_txt fam_compact proj_gpu
    help_txt="$(usage)"
    [[ "$help_txt" == *"probe [REGION]"* ]] || { echo "FAIL: usage missing probe" >&2; return 1; }
    [[ "$help_txt" == *"--config NAME"* ]] || { echo "FAIL: usage missing --config" >&2; return 1; }

    local sample_json='{"dimensionsInfos":[
      {"dimensions":{"vm_family":"C4D","region":"asia-southeast1"},"details":{"value":"24"}},
      {"dimensions":{"vm_family":"N4D","region":null},"applicableLocations":["asia-southeast1"],"details":{"value":"48"}},
      {"dimensions":{"vm_family":"C3D","region":"asia-southeast1"},"details":{"rolloutInfo":{"ongoingRollout":true}}},
      {"dimensions":{"vm_family":"H4D","region":"asia-southeast1"},"details":{}}
    ]}'
    fam_compact="$(printf '%s' "$sample_json" | parse_vm_family_json "asia-southeast1" "compact")"
    [[ "$fam_compact" == "C4D=24/N4D=48/C3D=ongoingRollout/H4D=-" ]] || {
        echo "FAIL: unexpected family summary: $fam_compact" >&2
        return 1
    }

    proj_gpu="$(summarize_project_and_gpu_quotas "probe" $'CPUS_ALL_REGIONS\t64.0\t0.0\nGPUS_ALL_REGIONS\t1.0\t0.0' $'NVIDIA_L4_GPUS\t1.0\t0.0\nNVIDIA_T4_GPUS\t0.0\t0.0')"
    [[ "$proj_gpu" == $'64\t1\tNVIDIA_L4_GPUS=1' ]] || {
        echo "FAIL: unexpected project/gpu summary: $proj_gpu" >&2
        return 1
    }

    local ordered_cfgs expected_cfgs
    ordered_cfgs="$(sort_configs_tsv $'default\ta@example.com\tp1\nzeta\tz@example.com\tp3\nprimary\tb@example.com\tp2' $'a@example.com')"
    expected_cfgs=$'primary\tb@example.com\tp2\tNEEDS_AUTH\ndefault\ta@example.com\tp1\tREADY\nzeta\tz@example.com\tp3\tNEEDS_AUTH'
    [[ "$ordered_cfgs" == "$expected_cfgs" ]] || {
        echo "FAIL: unexpected ordered configs: $ordered_cfgs" >&2
        return 1
    }

    echo "gcp-cpu-ctl selftest: ok"
}

sort_configs_tsv() {
    "$PYTHON_BIN" -c '
import sys
raw_cfgs = sys.argv[1].splitlines()
active_accts = {ln.strip() for ln in sys.argv[2].splitlines() if ln.strip()}
rows = []
for ln in raw_cfgs:
    if not ln.strip():
        continue
    parts = ln.split("\t")
    cname = parts[0] if len(parts) > 0 else ""
    acct = parts[1] if len(parts) > 1 else ""
    proj = parts[2] if len(parts) > 2 else ""
    if not cname:
        continue
    state = "READY" if (acct and acct in active_accts) else "NEEDS_AUTH"
    rank = (0, "") if cname == "primary" else ((1, "") if cname == "default" else (2, cname))
    rows.append((rank, f"{cname}\t{acct}\t{proj}\t{state}"))
for _, row in sorted(rows, key=lambda x: x[0]):
    print(row)
' "${1:-}" "${2:-}"
}

if [[ "${1:-}" == "--selftest" ]]; then
    run_selftest
    exit 0
fi

cmd="${1:-status}"
shift || true

CFG_NAME="${GCP_CTL_CONFIG:-}"
REST=()
while [ $# -gt 0 ]; do
    case "$1" in
        --selftest)
            run_selftest
            exit 0
            ;;
        --config)
            [ $# -ge 2 ] || { echo "ERROR: --config requires NAME" >&2; exit 2; }
            CFG_NAME="$2"; shift 2 ;;
        --config=*)
            CFG_NAME="${1#*=}"; shift ;;
        *)
            REST+=("$1"); shift ;;
    esac
done
set -- "${REST[@]}"

if [ -z "$GCLOUD" ] || [ ! -x "$GCLOUD" ]; then
    echo "ERROR: gcloud not found at /home/rog/sw/google-cloud-sdk/bin/gcloud or on PATH" >&2
    exit 2
fi

run_gcloud_cfg() {
    local cfg="$1"; shift
    if [ -n "$cfg" ]; then
        CLOUDSDK_ACTIVE_CONFIG_NAME="$cfg" "$GCLOUD" "$@" </dev/null
    else
        "$GCLOUD" "$@" </dev/null
    fi
}

config_auth_state() {
    local acct="${1:-}" active_accounts
    [ -n "$acct" ] || { printf 'NEEDS_AUTH'; return 0; }
    active_accounts="$("$GCLOUD" auth list --format='value(account)' </dev/null 2>/dev/null || true)"
    if printf '%s\n' "$active_accounts" | grep -qxF "$acct"; then
        printf 'READY'
    else
        printf 'NEEDS_AUTH'
    fi
}

list_all_configs() {
    local active_accounts cfg_rows
    active_accounts="$("$GCLOUD" auth list --format='value(account)' </dev/null 2>/dev/null || true)"
    cfg_rows="$("$GCLOUD" config configurations list --format='value(name,properties.core.account,properties.core.project)' </dev/null 2>/dev/null || true)"
    sort_configs_tsv "$cfg_rows" "$active_accounts"
}

run_parallel_for_cfgs() {
    local fn="$1"; shift
    local cfgs=()
    while IFS= read -r line; do
        [ -n "$line" ] && cfgs+=("$line")
    done < <(list_all_configs)

    if [ "${#cfgs[@]}" -eq 0 ]; then
        echo "(No gcloud configurations found — run: gcloud auth login --no-launch-browser)"
        return 0
    fi

    local tmpdir idx=0 pids=()
    tmpdir="$(mktemp -d "${TMPDIR:-/tmp}/gcp-cpu-ctl.XXXXXX")"
    trap 'rm -rf "$tmpdir"' RETURN

    for row in "${cfgs[@]}"; do
        IFS=$'\t' read -r cname acct proj auth_state <<<"$row"
        (
            "$fn" "$cname" "$acct" "$proj" "$auth_state" "$@" >"$tmpdir/$idx.out" 2>&1 || true
        ) &
        pids+=("$!")
        idx=$((idx + 1))
    done

    for pid in "${pids[@]}"; do
        wait "$pid" || true
    done

    local i
    for ((i = 0; i < idx; i++)); do
        if [ -f "$tmpdir/$i.out" ]; then
            cat "$tmpdir/$i.out"
        fi
    done
}

show_status_for_cfg() {
    local cname="$1" acct="$2" proj="$3" auth_state="${4:-READY}"
    echo "--- config=$cname account=${acct:-unset} project=${proj:-unset} auth=$auth_state ---"
    if [ "$auth_state" != "READY" ]; then
        echo "NEEDS_AUTH (run: CLOUDSDK_ACTIVE_CONFIG_NAME=$cname $GCLOUD auth login ${acct:-<account>} --no-launch-browser)"
        return 0
    fi
    timeout -k 3 20s env CLOUDSDK_ACTIVE_CONFIG_NAME="$cname" "$GCLOUD" compute instances list </dev/null \
        || echo "(Compute Engine API not enabled yet or no instances)"
}

show_quotas_for_cfg() {
    local cname="$1" acct="$2" proj="$3" auth_state="${4:-READY}" req_region="${5:-}" region
    region="${req_region:-$(run_gcloud_cfg "$cname" config get-value compute/region 2>/dev/null || echo asia-southeast1)}"
    [ -n "$region" ] || region="asia-southeast1"
    [ -n "$proj" ] || proj="$(run_gcloud_cfg "$cname" config get-value core/project 2>/dev/null || true)"
    [ -n "$acct" ] || acct="$(run_gcloud_cfg "$cname" config get-value core/account 2>/dev/null || true)"
    echo "=== Regional CPU & GPU quotas [config=$cname account=${acct:-unset} project=${proj:-unset} auth=$auth_state region=$region] ==="
    if [ "$auth_state" != "READY" ]; then
        echo "NEEDS_AUTH (run: CLOUDSDK_ACTIVE_CONFIG_NAME=$cname $GCLOUD auth login ${acct:-<account>} --no-launch-browser)"
        return 0
    fi
    if [ -z "$proj" ]; then
        echo "(no project configured in '$cname')"
        return 0
    fi
    timeout -k 3 20s env CLOUDSDK_ACTIVE_CONFIG_NAME="$cname" "$GCLOUD" compute regions describe "$region" \
        --flatten="quotas[]" \
        --format="table(quotas.metric,quotas.limit,quotas.usage)" \
        </dev/null 2>/dev/null | grep -E "METRIC|CPUS|INSTANCES|GPU|NVIDIA|TPU" \
        || echo "(Compute Engine API unavailable or no quota rows for $proj/$region)"
    echo ""
    echo "=== Project-wide CPU/GPU caps & VM-family quotas in $region [$cname] ==="
    timeout -k 3 15s env CLOUDSDK_ACTIVE_CONFIG_NAME="$cname" "$GCLOUD" compute project-info describe \
        --flatten="quotas[]" \
        --format="table(quotas.metric,quotas.limit,quotas.usage)" \
        </dev/null 2>/dev/null | grep -E "METRIC|CPUS_ALL_REGIONS|GPUS_ALL_REGIONS" \
        || echo "(project-info quotas unavailable)"
    local global_cap vm_json
    global_cap="$(timeout -k 3 15s env CLOUDSDK_ACTIVE_CONFIG_NAME="$cname" "$GCLOUD" --quiet beta quotas info describe CPUS-ALL-REGIONS-per-project \
        --service=compute.googleapis.com \
        --project="$proj" \
        --format="value(dimensionsInfos[0].details.value)" </dev/null 2>/dev/null || true)"
    echo "CPUS-ALL-REGIONS-per-project: ${global_cap:-unavailable}"
    vm_json="$(timeout -k 3 20s env CLOUDSDK_ACTIVE_CONFIG_NAME="$cname" "$GCLOUD" --quiet beta quotas info describe CPUS-PER-VM-FAMILY-per-project-region \
        --service=compute.googleapis.com \
        --project="$proj" \
        --format="json" </dev/null 2>/dev/null || true)"
    if [ -n "$vm_json" ]; then
        printf '%s' "$vm_json" | parse_vm_family_json "$region" "table"
    fi
}

probe_one_cfg() {
    local cname="$1" acct="$2" proj="$3" auth_state="${4:-READY}" req_region="${5:-}" region
    region="${req_region:-$(run_gcloud_cfg "$cname" config get-value compute/region 2>/dev/null || echo asia-southeast1)}"
    [ -n "$region" ] || region="asia-southeast1"
    [ -n "$proj" ] || proj="$(run_gcloud_cfg "$cname" config get-value core/project 2>/dev/null || true)"
    [ -n "$acct" ] || acct="$(run_gcloud_cfg "$cname" config get-value core/account 2>/dev/null || true)"

    if [ "$auth_state" != "READY" ]; then
        printf '%-10s %-28s %-30s %-5s %-8s %-8s %-30s %s\n' \
            "$cname" "${acct:-unset}" "${proj:-unset}" "-" "-" "-" "-" "NEEDS_AUTH"
        return 0
    fi

    if [ -z "$proj" ]; then
        printf '%-10s %-28s %-28s %-5s %-8s %-8s %-28s %s\n' \
            "$cname" "${acct:-unset}" "unset" "-" "-" "-" "-" "no project configured"
        return 0
    fi

    local ptmp inst_out proj_q reg_q vm_json
    ptmp="$(mktemp -d "${TMPDIR:-/tmp}/gcp-probe-cfg.XXXXXX")"
    trap 'rm -rf "$ptmp"' RETURN

    (timeout -k 3 15s env CLOUDSDK_ACTIVE_CONFIG_NAME="$cname" "$GCLOUD" compute instances list \
        --format="value(name)" </dev/null 2>/dev/null >"$ptmp/inst" || printf '__ERR__\n' >"$ptmp/inst") &
    local p1=$!
    (timeout -k 3 15s env CLOUDSDK_ACTIVE_CONFIG_NAME="$cname" "$GCLOUD" compute project-info describe \
        --flatten="quotas[]" --format="value(quotas.metric,quotas.limit,quotas.usage)" </dev/null 2>/dev/null >"$ptmp/proj" || true) &
    local p2=$!
    (timeout -k 3 15s env CLOUDSDK_ACTIVE_CONFIG_NAME="$cname" "$GCLOUD" compute regions describe "$region" \
        --flatten="quotas[]" --format="value(quotas.metric,quotas.limit,quotas.usage)" </dev/null 2>/dev/null >"$ptmp/reg" || true) &
    local p3=$!
    (timeout -k 3 20s env CLOUDSDK_ACTIVE_CONFIG_NAME="$cname" "$GCLOUD" --quiet beta quotas info describe CPUS-PER-VM-FAMILY-per-project-region \
        --service=compute.googleapis.com --project="$proj" --format="json" </dev/null 2>/dev/null >"$ptmp/vm.json" || true) &
    local p4=$!

    wait "$p1" "$p2" "$p3" "$p4" || true

    local inst_cnt="-"
    if [ -s "$ptmp/inst" ]; then
        if grep -q '^__ERR__$' "$ptmp/inst"; then
            inst_cnt="err"
        else
            inst_cnt="$(wc -l <"$ptmp/inst" | tr -d ' ')"
        fi
    else
        inst_cnt="0"
    fi

    proj_q="$(cat "$ptmp/proj" 2>/dev/null || true)"
    reg_q="$(cat "$ptmp/reg" 2>/dev/null || true)"
    vm_json="$(cat "$ptmp/vm.json" 2>/dev/null || true)"

    local summary cpus_all gpus_all gpu_q fams="-"
    summary="$(summarize_project_and_gpu_quotas "probe" "$proj_q" "$reg_q")"
    IFS=$'\t' read -r cpus_all gpus_all gpu_q <<<"$summary"
    if [ -n "$vm_json" ]; then
        fams="$(printf '%s' "$vm_json" | parse_vm_family_json "$region" "compact")"
        [ -n "$fams" ] || fams="-"
    fi

    printf '%-10s %-28s %-30s %-5s %-8s %-8s %-30s %s\n' \
        "$cname" "${acct:-unset}" "$proj" "$inst_cnt" "${cpus_all:--}" "${gpus_all:--}" "$fams" "gpu=${gpu_q:-0}"
}

case "$cmd" in
    -h|--help|help)
        usage
        ;;
    probe)
        req_region="${1:-}"
        printf '%-10s %-28s %-30s %-5s %-8s %-8s %-30s %s\n' \
            "CONFIG" "ACCOUNT" "PROJECT" "VMS" "CPUS_ALL" "GPUS_ALL" "CPU_FAMILIES(${req_region:-default})" "GPU_QUOTAS"
        printf '%.0s-' {1..132}; echo ""
        if [ -n "$CFG_NAME" ]; then
            acct="$(run_gcloud_cfg "$CFG_NAME" config get-value core/account 2>/dev/null || true)"
            proj="$(run_gcloud_cfg "$CFG_NAME" config get-value core/project 2>/dev/null || true)"
            auth_state="$(config_auth_state "$acct")"
            probe_one_cfg "$CFG_NAME" "$acct" "$proj" "$auth_state" "$req_region"
        else
            run_parallel_for_cfgs probe_one_cfg "$req_region"
        fi
        ;;
    status)
        if [ -n "$CFG_NAME" ]; then
            echo "=== gcloud configuration ($CFG_NAME) ==="
            run_gcloud_cfg "$CFG_NAME" config list
            echo ""
            acct="$(run_gcloud_cfg "$CFG_NAME" config get-value core/account 2>/dev/null || true)"
            proj="$(run_gcloud_cfg "$CFG_NAME" config get-value core/project 2>/dev/null || true)"
            auth_state="$(config_auth_state "$acct")"
            echo "=== Compute Engine instances ($CFG_NAME) ==="
            show_status_for_cfg "$CFG_NAME" "$acct" "$proj" "$auth_state"
        else
            echo "=== gcloud configurations ==="
            "$GCLOUD" config configurations list </dev/null || true
            echo ""
            echo "=== Authenticated accounts ==="
            "$GCLOUD" auth list </dev/null || true
            echo ""
            echo "=== Compute Engine instances (all configurations, parallel) ==="
            run_parallel_for_cfgs show_status_for_cfg
        fi
        ;;
    quotas)
        req_region="${1:-}"
        if [ -n "$CFG_NAME" ]; then
            acct="$(run_gcloud_cfg "$CFG_NAME" config get-value core/account 2>/dev/null || true)"
            proj="$(run_gcloud_cfg "$CFG_NAME" config get-value core/project 2>/dev/null || true)"
            auth_state="$(config_auth_state "$acct")"
            show_quotas_for_cfg "$CFG_NAME" "$acct" "$proj" "$auth_state" "$req_region"
        else
            run_parallel_for_cfgs show_quotas_for_cfg "$req_region"
        fi
        ;;
    up)
        if [ $# -lt 1 ]; then
            echo "ERROR: 'up' requires <instance-name>" >&2
            usage >&2
            exit 2
        fi
        name="$1"; shift
        mtype="c4d-highcpu-32"
        disk_gb="100"
        if [ $# -gt 0 ] && [[ "$1" != --* ]]; then mtype="$1"; shift; fi
        if [ $# -gt 0 ] && [[ "$1" != --* ]]; then disk_gb="$1"; shift; fi
        zone="$(run_gcloud_cfg "$CFG_NAME" config get-value compute/zone 2>/dev/null || echo asia-southeast1-b)"
        spot_flag=()
        while [ $# -gt 0 ]; do
            case "$1" in
                --zone) zone="$2"; shift 2 ;;
                --allow-paid-spot)
                    echo "WARNING: Spot/Preemptible VMs are EXCLUDED from Google Cloud promotional credits and bill your payment method!" >&2
                    spot_flag=(--provisioning-model=SPOT --instance-termination-action=DELETE)
                    shift
                    ;;
                *) echo "ERROR: unknown flag: $1" >&2; exit 2 ;;
            esac
        done
        disk_type="hyperdisk-balanced"
        case "$mtype" in
            c3d-*|h3-*|n2*|e2-*|c2*) disk_type="pd-ssd" ;;
        esac
        echo "Creating instance '$name' ($mtype, ${disk_gb}GB $disk_type, config=${CFG_NAME:-active}, zone=$zone, on-demand unless --allow-paid-spot)..."
        run_gcloud_cfg "$CFG_NAME" compute instances create "$name" \
            --zone="$zone" \
            --machine-type="$mtype" \
            --image-family=ubuntu-2404-lts-amd64 \
            --image-project=ubuntu-os-cloud \
            --boot-disk-size="${disk_gb}GB" \
            --boot-disk-type="$disk_type" \
            --boot-disk-auto-delete \
            "${spot_flag[@]}"
        ;;
    ssh)
        if [ $# -lt 1 ]; then echo "ERROR: 'ssh' requires <instance-name>" >&2; exit 2; fi
        name="$1"; shift
        run_gcloud_cfg "$CFG_NAME" compute ssh "$name" "$@"
        ;;
    scp)
        if [ $# -lt 2 ]; then echo "ERROR: 'scp' requires <src> <dst>" >&2; exit 2; fi
        run_gcloud_cfg "$CFG_NAME" compute scp --recurse "$@"
        ;;
    down)
        if [ $# -lt 1 ]; then echo "ERROR: 'down' requires <instance-name>" >&2; exit 2; fi
        name="$1"; shift
        zone="$(run_gcloud_cfg "$CFG_NAME" config get-value compute/zone 2>/dev/null || echo asia-southeast1-b)"
        while [ $# -gt 0 ]; do
            case "$1" in
                --zone) zone="$2"; shift 2 ;;
                *) echo "ERROR: unknown flag: $1" >&2; exit 2 ;;
            esac
        done
        run_gcloud_cfg "$CFG_NAME" compute instances delete "$name" --zone="$zone" --quiet
        echo "Deleted '$name' (and auto-delete boot disk). Verify with: gcp-cpu-ctl status"
        ;;
    *)
        echo "ERROR: unknown subcommand '$cmd'" >&2
        usage >&2
        exit 2
        ;;
esac
