"""Brand-neutral Stop-time claim, causal-provenance, and local code citation checks.

Shared across Codex, Claude Code, and agy Stop hooks (E21). Standard library only,
zero network calls, zero timers, and zero mutation of any project or ballot file.
"""
import ast
import hashlib
import io
import json
import os
import re
import runpy
import stat
import tokenize
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

BRIDGE_TAG = runpy.run_path(str(Path(__file__).with_name("_bridge_tags.py")))["BRIDGE_TAG"]

TAIL_BYTES = 2 * 1024 * 1024
MAX_TAIL_BYTES = 4 * 1024 * 1024
MAX_LOCAL_FILE_BYTES = 2 * 1024 * 1024
MAX_FILES_CHECKED = 16
MAX_TREE_FILES = 48

_NOT_TYPED = ("<", "# AGENTS.md", "Stop hook feedback", "Caveat:", "[Request interrupted")

# Coordination patterns (parity with 6732d43 coordination.py across all brands).
_PREFIX = r"^\s*(?:\d+[.)]\s*)?(?:(?:please|then|now|just)\s+)*"
_STOP = re.compile(
    _PREFIX
    + r"(?:stop|halt|cancel|pause)\s+(?:everything\b|"
    + r"(?:(?:all|the|these|those|running|active|plateaued|current)\s+)*"
    + r"(?:jobs?|runs?|workers?|sweeps?|training|compute|experiments?|probes?|timers?)\b)",
    re.I | re.M,
)
_RESUME_ALL = re.compile(
    _PREFIX + r"(?:resume|restart)\s+(?:everything|all (?:stopped )?(?:work|runs|workers|jobs))\s*[.!]?$",
    re.I,
)
_STATUS = re.compile(
    r"\b(?:why\b[^\n?]{0,70}\b(?:still running|not stopped|haven.t stopped)|"
    r"(?:workers?|jobs?|timers?|runs?|sessions?)\b.{0,40}\b(?:idle|stopped|cancelled|canceled|running)|"
    r"(?:ask|dispatch|send|assign|tell|independent)\b.{0,90}\b(?:reviewers?|workers?|agents?|executors?|runners?))\b",
    re.I,
)
_SEND = re.compile(
    r"(?:^|[\s/;&|])(?:send_to_tty(?:\.sh)?|codex-session-send)\s+(?!--(?:read|list|help)\b|-h\b)\S+"
)
_SCOPE = (
    "For related work check the user's stop scope at step {} and any later direct changes before dispatch. "
    "A relay, retry or new label for the same work cannot lift that stop. "
    "Continue distinct authorized research or review. Never widen a stop to unrelated work."
)
_FACTS = (
    "Separate the user's exact words from your interpretation. Report only observed scope and times. "
    "sent+enter proves dispatch only. Count independent replies per recipient and claim. "
    "A filtered process check cannot establish timer cancellation, session idleness or reviewer activity. "
    "Report unanswered items as pending. Check dimensions per run. No polling or resending."
)

_TIMER = re.compile(
    r"\btimers?\s+(?:task-\d+\s+)?(?:(?:were|are|was|is|have been|has been|all|now|successfully)\s+)*"
    r"(?:cancelled|canceled|stopped|cleared)\b|\bcancell?ed (?:[\w/-]+ ){0,4}(?:tasks/)?timers?\b",
    re.I,
)
_IDLE = re.compile(
    r"\b(?:are|were|remain|remained|confirmed|now)\s+(?:(?:all|strictly|fully|completely|100%)\s+)*idle\b",
    re.I,
)
_RECIPIENT = r"(?:reviewers?|workers?|agents?|sessions?|executors?|runners?|recipients?)"
_RECEIVED = re.compile(
    rf"\b(?:{_RECIPIENT}|both)\s+(?:have |has |both |all )*(?:received|acknowledged|accepted)\b"
    r"|\breviewers?(?: sessions?)?\b.{1,240}?\b(?:have|has) (?:received|acknowledged|accepted)\b",
    re.I,
)
_WORKING = re.compile(
    r"\breviewers?(?: sessions?)?\s+(?:are |is |both |all |now |have |has )*"
    r"(?:started work|working|reviewing)\b",
    re.I,
)
_MACHINE = re.compile(
    r"\b(?:0|zero|no) (?:running |active )?(?:local |system-wide )?python (?:jobs|processes)\b",
    re.I,
)
_STOPPED = re.compile(
    rf"\b{_RECIPIENT}\s+(?:(?:confirmed|are|have|all|now)\s+)*stopped\b(?! (?:the|a|all|their|its|my|your)\b)",
    re.I,
)
_NUMBERS = "zero one two three four five six seven eight nine ten eleven twelve".split()
_COUNT = re.compile(
    r"\b(both|\d{1,3}|" + "|".join(_NUMBERS[1:]) + rf")\s+(?:[\w-]+ ){{0,3}}(?:{_RECIPIENT}|timers?)\b",
    re.I,
)
_REPORTS = (
    (_TIMER, _TIMER, "timer cancellations need results from the owners"),
    (_IDLE, re.compile(r"\bidle\b", re.I), "session idleness needs per-session evidence"),
    (_RECEIVED, re.compile(r"\b(?:received|ack(?:nowledged)?|accepted|R0 SEALED)\b", re.I),
     "receipt needs recipient evidence"),
    (_WORKING, re.compile(r"\b(?:working|reviewing|started work)\b", re.I),
     "review activity and isolation cannot be inferred from dispatch"),
    (_STOPPED, re.compile(r"\b(?:stopped|terminated|halted)\b", re.I), "worker stops need individual evidence"),
)

_N = r"\d{1,12}(?:,\d{3}){0,3}"
_SHARED = re.compile(rf"\bsame\s+(?:({_N})[- ]rows?\s+)?({_N})(?:\s*[-–—]\s*({_N}))?[- ]columns?\b", re.I)
_RUN_HEADER = re.compile(r"^(?:=+[ \t]*)?\[([a-z]+-?\d+)\b", re.M | re.I)
_FILTERED_PROC = re.compile(r"\bps\s+[^|\n]{0,150}\|\s*(?:grep|rg)\b|\bpgrep\b")

# H1: Censored public observation counts -> causal leap about unobserved private/offline iteration.
_CENSORED_CTX_RE = re.compile(
    r"\b(?:submissions?|uploads?|entries|snapshots?|leaderboards?|competitors?|peers?|teams?|participants?|"
    r"rank(?:ed|s|ings?)?|public\s+(?:counts?|events?|releases?|history|histories))\b",
    re.I,
)
_CAUSAL_PROOF_RE = re.compile(
    r"\b(?:demonstrat(?:es|ed|ing)|prov(?:es|ed|ing)|establish(?:es|ed|ing)|confirm(?:s|ed|ing)|"
    r"show(?:s|ed|ing)\s+conclusively)\b(?:\s+that\b)?([^.!?\n]{1,180})",
    re.I,
)
_CAUSAL_LEAP_TARGET_RE = re.compile(
    r"\b(?:(?:incremental|stepwise|gradual|local|offline|intermediate|iterative)(?:\s+[\w-]+){0,3}\s+"
    r"(?:is|are|was|were)\s+(?:unnecessary|not\s+needed|not\s+necessary|needless|impossible|redundant|superfluous)"
    r"|(?:unnecessary|not\s+needed|not\s+necessary|impossible)\s+to\s+(?:progress|iterate|upgrade|refine|step)"
    r"|no\s+(?:incremental|stepwise|local|offline|intermediate)\s+[\w-]+\s+(?:is|are|was|were)\s+"
    r"(?:needed|necessary|required|used)"
    r"|single[- ]jump\b"
    r"|without\s+(?:any\s+)?(?:local|offline|incremental|stepwise|intermediate)\s+"
    r"(?:trials?|experiments?|iterations?|progression|steps?|upgrades?))\b",
    re.I,
)
_CAUSAL_NEG_GUARD_RE = re.compile(
    r"\b(?:not|never|cannot|can't|couldn't|does\s+not|do\s+not|did\s+not|doesn't|don't|didn't|"
    r"neither|nor|whether|if|unless|unobserved|insufficient\s+to|fail(?:s|ed)?\s+to)\b",
    re.I,
)

# H2: Access-denial / zero-accessible-files assertion alongside unattributed positive empirical metrics.
_ACCESS_DENIAL_RE = re.compile(
    r"\b(?:HTTP[/\d.]*\s*(?:status\s*)?(?:401|403|404)\b|"
    r"(?:401\s+Unauthorized|403\s+Forbidden|404\s+Not\s+Found)\b|"
    r"(?:0|zero|no)\s+(?:[\w/-]+\s+){0,4}(?:csvs?|files?|blobs?|artifacts?|payloads?|downloads?|"
    r"submission\s+csvs?|uploaded\s+csvs?|peer\s+csvs?)\s+(?:were|are|was|is)?\s*"
    r"(?:accessible|available|downloadable|readable|returned)\b)",
    re.I,
)
_DENIAL_HYPOTHETICAL_RE = re.compile(
    r"^\s*(?:if|when|whenever|on\s+a|in\s+case\s+of|should)\b",
    re.I,
)
_POSITIVE_PCT_RE = re.compile(r"\b(?:[1-9]\d*(?:\.\d+)?|0\.\d*[1-9]\d*)\s*%")
_EMPIRICAL_METRIC_CTX_RE = re.compile(
    r"\b(?:gap|errors?|rmse|mse|mae|auc|loss|scores?|variance|share|accounts?\s+for|comes?\s+from|"
    r"contribut\w+|explain\w+|outperform\w+|rank\s*#?\d+|top[- ]\d+|horizons?|columns?|targets?|"
    r"cohorts?|subsets?|peers?|competitors?|participants?|predictions?)\b",
    re.I,
)
_POSITIVE_RATIO_CTX_RE = re.compile(
    r"\b[1-9]\d*\s+(?:of|/)\s+[1-9]\d*\s+(?:higher[- ]ranked|top|peers?|competitors?|participants?|"
    r"submissions?|episodes?|rows?|cases?|models?|teams?)\b",
    re.I,
)
_DISTINCT_SOURCE_HTTP200_RE = re.compile(
    r"\b(?:HTTP[/\d.]*\s*(?:status\s*)?200|200\s+OK|status\s*=\s*200)\b",
    re.I,
)
_DISTINCT_SOURCE_FILE_RE = re.compile(
    r"(?<![\w.-])[A-Za-z0-9_./-]+\.(?:json|jsonl|csv|tsv|parquet|npz|npy|sqlite|db|txt|log|pkl|feather|arrow)\b",
    re.I,
)
_DISTINCT_SOURCE_ENDPOINT_RE = re.compile(
    r"(?<![A-Za-z0-9_])/(?:api|v\d+|participations|leaderboard|leaderboards|summary|summaries|stats|"
    r"metrics|entries|scores|rankings|public|competitions|evaluations)[/\w.-]*",
    re.I,
)
_DISTINCT_SOURCE_PROSE_RE = re.compile(
    r"\b(?:from|in|via|using|returned\s+by|supplied\s+by|cached\s+in)\s+(?:the\s+|our\s+)?"
    r"(?:public|cached|local|saved|official|per-column|leaderboard|participation|summary|validation|oof)\s+"
    r"(?:[\w/-]+\s+){0,4}(?:endpoint|api|json|table|cache|snapshot|dataset|split|ledger|log|file|payload|response)s?\b",
    re.I,
)

# H4a: Local path:line and identifier/quote/constant checks.
_PROTECTED_PATH_RE = re.compile(
    r"(?:^|/)(?:\.ssh|\.aws|\.gnupg|\.env(?:\.|$)|credentials?|secrets?|oauth|tokens?|passwd|shadow|"
    r"HOLD_AUDIT_ONLY|private_baseline|\.git)(?:/|$)",
    re.I,
)
_BINARY_EXTS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf", ".npz", ".npy", ".pt", ".pth", ".onnx",
    ".safetensors", ".zip", ".tar", ".gz", ".bz2", ".xz", ".7z", ".sqlite", ".db", ".so",
    ".dylib", ".dll", ".exe", ".bin", ".parquet", ".feather", ".arrow", ".pkl", ".whl",
}
_TEXT_EXT_PATTERN = (
    r"(?:py|md|sh|bash|js|mjs|cjs|ts|tsx|jsx|json|yaml|yml|toml|cfg|ini|txt|c|cc|cpp|h|hpp|rs|go|sql|tsv|csv|tex)"
)
_PATH_LINE_RE = re.compile(
    rf"(?<![\w/.-])((?:~|/|\.\.?/|[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+\.{_TEXT_EXT_PATTERN}):(\d{{1,6}})(?:[-–](\d{{1,6}}))?(?!\d)"
)
_MD_LINK_LINE_RE = re.compile(
    rf"\]\(file://(/[^)\s#]+\.{_TEXT_EXT_PATTERN})#L(\d{{1,6}})(?:-L?(\d{{1,6}}))?\)"
)
_ABS_PATH_IN_TEXT_RE = re.compile(r"(?:file://)?(/(?:mnt/[a-z]/|home/|tmp/|var/|opt/|usr/|etc/|work/)[A-Za-z0-9_./-]+)")
_DOUBLE_QUOTE_SPAN_RE = re.compile(r'"([^"\n]{15,400})"|“([^”\n]{15,400})”')
_BACKTICK_SPAN_RE = re.compile(r"`([^`\n]{2,160})`")
_NEGATION_LINE_RE = re.compile(
    r"\b(?:not|never|no|none|zero|0\s+matches|absent|missing|instead\s+of|rather\s+than|versus|vs\.?|"
    r"wrong(?:ly)?|incorrect(?:ly)?|false(?:ly)?|refut\w+|contradict\w+|differ\w*)\b",
    re.I,
)
_PROPOSED_IDENT_RE = re.compile(
    r"\b(?:propos\w+|add\w*|introduc\w+|new|custom|planned|candidate|hypothetical|define\s+our|stage\s+a)\b",
    re.I,
)
_CODE_IDENT_TOKEN_RE = re.compile(r"^(?:[a-z][a-z0-9]*(?:_[a-z0-9]+)+|[a-z][a-z0-9]*[A-Z][A-Za-z0-9]*)$")
_COMMON_NON_SOURCE_IDENTS = {
    "sha256", "sha256sums", "val_loss", "train_loss", "test_loss", "oof_rmse", "oof_enc",
    "val_rmse", "mean_rmse", "roc_auc", "pr_auc", "log_loss", "step_index", "turn_id",
    "call_id", "tool_calls", "run_command", "read_file", "write_file", "edit_file",
    "send_to_tty", "ack_rules", "check_spec", "seat_lock", "user_words", "changed_paths",
    "peer_method", "text_diff",
}
_DECIMAL_FLOAT_RE = re.compile(r"(?<![A-Za-z0-9_/.])([+-]?\d+\.\d+)(?![A-Za-z0-9_/.])")

# H4b: Unlabeled proxy-backbone synthetic latency claims.
_PROXY_BACKBONES = (
    "mobilenet_v3_small", "mobilenet_v3_large", "mobilenet_v2", "mobilenetv3small", "mobilenetv3large",
    "mobilenetv3", "mobilenetv2", "mobilenet",
    "resnet18", "resnet34", "resnet50", "resnet101", "resnet152", "resnet",
    "efficientnet_b0", "efficientnet_b1", "efficientnet",
    "shufflenet_v2_x0_5", "shufflenet_v2_x1_0", "shufflenet",
    "squeezenet1_0", "squeezenet1_1", "squeezenet",
    "convnext_tiny", "convnext_small", "convnext",
    "mnasnet0_5", "mnasnet1_0", "mnasnet",
    "vgg11", "vgg16", "vgg19", "densenet121",
)
_TIMING_LINE_RE = re.compile(
    r"(?:\b\d+(?:\.\d+)?\s*(?:ms|s|sec|us|µs)\s*/\s*(?:ep|episode|frame|img|image|sample|batch|step|iter|call|pkt|packet)\b"
    r"|\bp(?:50|90|95|99)\s*(?:=|<=|<|:)?\s*\d+(?:\.\d+)?\s*(?:ms|s)\b"
    r"|\b\d+(?:\.\d+)?\s*(?:ms|s)\s+(?:per\s+(?:episode|frame|sample|image|batch)|forward|latency|inference)\b)",
    re.I,
)
_PROXY_QUALIFIER_RE = re.compile(
    r"\b(?:proxy|surrogate|substitute|stand-in|unmeasured|not\s+measured|untested|estimat(?:e|ed|ing)|synthetic\s+proxy)\b",
    re.I,
)
_MODEL_FAMILY_CAND_RE = re.compile(
    r"\b(?:[A-Z][A-Za-z0-9]*(?:Pose|Former|ViT|DETR|YOLO|SAM|CLIP|UNet|Mask|Depth|Flow|Track|Seg|SimCC|"
    r"HiVT|Net|Point|Voxel|Graph|Mamba| Dino|Swin|Conv|Next|NeXt)[A-Za-z0-9_-]*"
    r"|[A-Z]{2,}[A-Z0-9]*[a-z][A-Za-z0-9_-]*)\b"
)
_NON_MODEL_TOKENS = {
    "amd", "ryzen", "epyc", "threadripper", "intel", "xeon", "core", "apple", "nvidia",
    "geforce", "rtx", "gtx", "tesla", "quadro", "cuda", "cudnn", "rocm", "mps", "cpu", "cpus",
    "gpu", "gpus", "tpu", "npu", "ram", "vram", "dram", "ddr", "nvme", "ssd", "wsl",
    "linux", "ubuntu", "windows", "macos", "darwin",
    "python", "pytorch", "torch", "torchvision", "torchscript", "timm", "transformers",
    "onnx", "onnxruntime", "tensorrt", "openvino", "numpy", "scipy", "pandas", "numba",
    "float", "float16", "float32", "float64", "bfloat16", "fp16", "fp32", "bf16", "int8", "uint8",
    "test", "train", "val", "valid", "validation", "eval", "holdout", "episode", "episodes",
    "frame", "frames", "keyframe", "keyframes", "option", "step", "stage", "phase", "round",
    "table", "figure", "item", "group", "check", "pass", "hold", "fail", "true", "false", "none",
    "apache", "mit", "bsd", "gpl", "agpl", "spdx", "http", "https", "json", "jsonl", "csv", "tsv",
    "gib", "mib", "kib", "gb", "mb", "kb",
}

_JS_CMD_FIELD_RE = re.compile(
    r"""\b(?:cmd|command)\s*:\s*("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|`(?:[^`\\]|\\.)*`)""",
    re.S,
)
_JS_SH_CALL_RE = re.compile(
    r"""(?:eval\(\s*load\(\s*['"]sh['"]\s*\)\s*\)|(?<!\w)sh)\s*\(\s*("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|`(?:[^`\\]|\\.)*`)""",
    re.S,
)


@dataclass
class TurnData:
    brand: str
    request: str = ""
    answer: str = ""
    commands: List[str] = field(default_factory=list)
    outputs: List[str] = field(default_factory=list)
    staged_texts: List[Tuple[str, str]] = field(default_factory=list)
    touched_paths: List[str] = field(default_factory=list)
    workspace_roots: List[str] = field(default_factory=list)
    turn_token: str = ""


def _unwrap_json_str(val) -> str:
    s = str(val or "").strip()
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        try:
            dec = json.loads(s)
            if isinstance(dec, str):
                return dec
        except ValueError:
            pass
        return s[1:-1]
    return s


def _user_text(text) -> str:
    s = str(text or "").strip()
    if s.startswith("<USER_REQUEST>"):
        s = s[len("<USER_REQUEST>"):].split("</USER_REQUEST>", 1)[0].strip()
    return s


def _unquote_js_literal(lit: str) -> str:
    if len(lit) < 2:
        return lit
    q = lit[0]
    body = lit[1:-1]
    if q == '"':
        try:
            return json.loads(lit)
        except ValueError:
            pass
    return body.replace("\\" + q, q).replace("\\n", "\n").replace("\\t", "\t").replace("\\\\", "\\")


def extract_codex_commands(tool_input) -> List[str]:
    """Extract shell/Python command texts from Codex function_call or codex-code-mode exec inputs."""
    if isinstance(tool_input, str):
        stripped = tool_input.strip()
        if stripped.startswith("{"):
            try:
                tool_input = json.loads(stripped)
            except ValueError:
                pass
    texts: List[str] = []
    if isinstance(tool_input, str):
        texts.append(tool_input)
    elif isinstance(tool_input, dict):
        for key in ("command", "cmd"):
            v = tool_input.get(key)
            if isinstance(v, list):
                if v[:2] in (["bash", "-lc"], ["bash", "-c"], ["sh", "-c"]) and len(v) > 2:
                    return [str(v[2])]
                return [" ".join(str(x) for x in v)]
            if isinstance(v, str) and v.strip():
                return [v]
        for v in tool_input.values():
            if isinstance(v, str) and v.strip():
                texts.append(v)
    out: List[str] = []
    for text in texts:
        lits = _JS_CMD_FIELD_RE.findall(text) + _JS_SH_CALL_RE.findall(text)
        if lits:
            for lit in lits:
                out.append(_unquote_js_literal(lit))
        elif text.strip():
            out.append(text)
    return out


def _extract_codex_patch_staged(patch_text: str) -> Tuple[List[Tuple[str, str]], List[str]]:
    staged: List[Tuple[str, str]] = []
    paths: List[str] = []
    cur_path = ""
    cur_lines: List[str] = []

    def flush():
        nonlocal cur_path, cur_lines
        if cur_path and cur_lines:
            staged.append((cur_path, "\n".join(cur_lines)))
        cur_path = ""
        cur_lines = []

    for line in str(patch_text or "").split("\n"):
        if line.startswith(("*** Add File: ", "*** Update File: ")):
            flush()
            cur_path = line.split(": ", 1)[1].strip()
            if cur_path:
                paths.append(cur_path)
        elif line.startswith("*** "):
            flush()
        elif cur_path and line.startswith("+") and not line.startswith("+++"):
            cur_lines.append(line[1:])
    flush()
    return staged, paths


def _collect_roots(cwd: str, touched_paths: Sequence[str], commands: Sequence[str], answer: str) -> List[str]:
    roots: List[str] = []
    seen: Set[str] = set()

    def add_dir(d: str) -> None:
        if not d:
            return
        try:
            rp = os.path.realpath(os.path.expanduser(d))
        except OSError:
            return
        if rp not in seen and os.path.isdir(rp):
            seen.add(rp)
            roots.append(rp)

    if cwd:
        add_dir(cwd)
    try:
        add_dir(os.getcwd())
    except OSError:
        pass

    candidates: List[str] = list(touched_paths)
    for cmd in commands:
        for m in _ABS_PATH_IN_TEXT_RE.finditer(cmd):
            candidates.append(m.group(1))
    for m in _ABS_PATH_IN_TEXT_RE.finditer(answer or ""):
        candidates.append(m.group(1))

    for raw in candidates:
        p = os.path.expanduser(str(raw or "").strip().strip("'\"`.,;:()[]"))
        if not p.startswith("/"):
            continue
        if os.path.isdir(p):
            add_dir(p)
            add_dir(os.path.dirname(p))
        elif os.path.exists(p):
            parent = os.path.dirname(p)
            add_dir(parent)
            add_dir(os.path.dirname(parent))
            add_dir(os.path.dirname(os.path.dirname(parent)))
        else:
            parent = os.path.dirname(p)
            if os.path.isdir(parent):
                add_dir(parent)
    return roots


def _tail_json_rows(path: str, max_bytes: int = TAIL_BYTES) -> List[dict]:
    if not path or not os.path.isfile(path):
        return []
    try:
        with open(path, "rb") as f:
            size = f.seek(0, 2)
            start = max(0, size - max_bytes)
            f.seek(start)
            if start > 0:
                f.readline()
            raw_lines = f.read().decode("utf-8", "replace").split("\n")
    except OSError:
        return []
    out: List[dict] = []
    for line in raw_lines:
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            out.append(row)
    return out


def turn_from_agy(request: str, rows: Sequence[dict], answer: str = "", cwd: str = "") -> TurnData:
    req = _user_text(request)
    if not req and rows and rows[0].get("type") == "USER_INPUT":
        req = _user_text(rows[0].get("content"))
    ans = str(answer or "").strip()
    if not ans:
        for r in reversed(rows):
            if r.get("type") == "PLANNER_RESPONSE" and not r.get("tool_calls"):
                c = str(r.get("content") or "").strip()
                if c:
                    ans = c
                    break
    commands: List[str] = []
    outputs: List[str] = []
    staged: List[Tuple[str, str]] = []
    touched: List[str] = []
    step_idx = rows[0].get("step_index") if rows and rows[0].get("type") == "USER_INPUT" else ""
    for r in rows:
        typ = r.get("type")
        if typ == "PLANNER_RESPONSE":
            for call in r.get("tool_calls") or ():
                if not isinstance(call, dict):
                    continue
                cname = call.get("name") or ""
                args = call.get("args") if isinstance(call.get("args"), dict) else {}
                if cname == "run_command":
                    cmd = _unwrap_json_str(args.get("CommandLine") or "").replace("\\n", "\n")
                    if cmd:
                        commands.append(cmd)
                elif cname in ("read_file", "write_file", "edit_file"):
                    fp = _unwrap_json_str(args.get("Path") or args.get("path") or "")
                    if fp:
                        touched.append(fp)
                    if cname == "write_file":
                        body = args.get("Content")
                        if isinstance(body, str) and body.strip():
                            staged.append((fp, body))
                    elif cname == "edit_file":
                        rep = args.get("Replacement")
                        if isinstance(rep, str) and rep.strip():
                            staged.append((fp, rep))
                        for ed in args.get("Edits") or ():
                            if isinstance(ed, dict) and isinstance(ed.get("Replacement"), str):
                                staged.append((fp, ed["Replacement"]))
        elif typ == "GENERIC" and r.get("status") == "DONE":
            outputs.append(str(r.get("content") or ""))
    token = f"{step_idx}:{hashlib.sha256(req.encode('utf-8')).hexdigest()[:16]}"
    roots = _collect_roots(cwd, touched, commands, ans)
    return TurnData("agy", req, ans, commands, outputs, staged, touched, roots, token)


def turn_from_codex(rollout_path: str, turn_text: str = "", last_input: str = "", cwd: str = "") -> TurnData:
    rows = _tail_json_rows(rollout_path, TAIL_BYTES)
    if rows and not any(
        (r.get("payload") or {}).get("type") in ("task_started", "user_message")
        or ((r.get("payload") or {}).get("type") == "message" and (r.get("payload") or {}).get("role") == "user")
        for r in rows if isinstance(r.get("payload"), dict)
    ):
        rows = _tail_json_rows(rollout_path, MAX_TAIL_BYTES)

    req = ""
    ans = ""
    commands: List[str] = []
    outputs: List[str] = []
    staged: List[Tuple[str, str]] = []
    touched: List[str] = []
    turn_seq = 0
    turn_ts = ""

    for r in rows:
        if r.get("type") == "session_meta":
            meta_p = r.get("payload")
            if isinstance(meta_p, dict) and not cwd and isinstance(meta_p.get("cwd"), str):
                cwd = meta_p["cwd"]
        p = r.get("payload")
        if not isinstance(p, dict):
            continue
        pt = p.get("type")
        if pt == "task_started":
            turn_seq += 1
            turn_ts = str(r.get("timestamp") or "")
            ans = ""
            commands, outputs, staged, touched = [], [], [], []
        elif pt == "message" and p.get("role") == "user":
            txt = "\n".join(
                str(c.get("text", "")) for c in (p.get("content") or ())
                if isinstance(c, dict) and c.get("type") in ("input_text", "text")
            ).strip()
            if txt and not txt.lstrip().startswith(_NOT_TYPED):
                turn_seq += 1
                turn_ts = str(r.get("timestamp") or "")
                req = txt
                ans = ""
                commands, outputs, staged, touched = [], [], [], []
        elif pt == "user_message":
            txt = str(p.get("message") or "").strip()
            if txt and not txt.lstrip().startswith(_NOT_TYPED):
                req = txt
        elif pt == "message" and p.get("role") == "assistant":
            txt = "\n".join(
                str(c.get("text", "")) for c in (p.get("content") or ())
                if isinstance(c, dict) and c.get("type") in ("output_text", "text")
            ).strip()
            if txt:
                ans = txt
        elif pt in ("function_call", "custom_tool_call"):
            name = str(p.get("name") or "").lower()
            raw_in = p.get("input") if "input" in p else p.get("arguments")
            if "apply_patch" in name:
                st, tp = _extract_codex_patch_staged(str(raw_in or ""))
                staged.extend(st)
                touched.extend(tp)
            elif name in ("exec", "exec_command", "shell", "shell_command", "bash") or "exec" in name or "shell" in name:
                commands.extend(extract_codex_commands(raw_in))
        elif pt in ("function_call_output", "custom_tool_call_output"):
            out = p.get("output")
            if isinstance(out, list):
                txt = "".join(str(c.get("text", "")) for c in out if isinstance(c, dict))
                if txt:
                    outputs.append(txt)
            elif isinstance(out, str) and out:
                if out.lstrip().startswith("["):
                    try:
                        parsed = json.loads(out)
                        if isinstance(parsed, list):
                             outputs.append("".join(str(c.get("text", "")) for c in parsed if isinstance(c, dict)))
                             continue
                    except ValueError:
                        pass
                outputs.append(out)

    req = req or str(last_input or "").strip()
    ans = ans or str(turn_text or "").strip()
    token = f"{turn_seq}:{turn_ts}:{hashlib.sha256(req.encode('utf-8')).hexdigest()[:16]}"
    roots = _collect_roots(cwd, touched, commands, ans)
    return TurnData("codex", req, ans, commands, outputs, staged, touched, roots, token)


def turn_from_claude(transcript_path: str, turn_text: str = "", last_input: str = "", cwd: str = "") -> TurnData:
    rows = _tail_json_rows(transcript_path, TAIL_BYTES)
    req = ""
    ans = ""
    commands: List[str] = []
    outputs: List[str] = []
    staged: List[Tuple[str, str]] = []
    touched: List[str] = []
    turn_seq = 0
    turn_ts = ""

    for r in rows:
        if r.get("isSidechain") or r.get("isMeta"):
            continue
        if not cwd and isinstance(r.get("cwd"), str):
            cwd = r["cwd"]
        typ = r.get("type")
        msg = r.get("message") if isinstance(r.get("message"), dict) else {}
        content = msg.get("content")
        if typ == "user":
            if isinstance(content, list):
                t_results = [c for c in content if isinstance(c, dict) and c.get("type") == "tool_result"]
                if t_results:
                    for tr in t_results:
                        if tr.get("is_error"):
                            continue
                        tc = tr.get("content")
                        if isinstance(tc, str) and tc:
                            outputs.append(tc)
                        elif isinstance(tc, list):
                            txt = "\n".join(str(x.get("text", "")) for x in tc if isinstance(x, dict))
                            if txt:
                                outputs.append(txt)
                    continue
                txt = "\n".join(str(c.get("text", "")) for c in content if isinstance(c, dict) and c.get("type") == "text")
            elif isinstance(content, str):
                txt = content
            else:
                txt = ""
            txt = txt.strip()
            if txt and not txt.lstrip().startswith(_NOT_TYPED):
                turn_seq += 1
                turn_ts = str(r.get("timestamp") or "")
                req = txt
                ans = ""
                commands, outputs, staged, touched = [], [], [], []
        elif typ == "assistant":
            if isinstance(content, str) and content.strip():
                ans = content.strip()
            elif isinstance(content, list):
                texts = [str(c.get("text", "")) for c in content if isinstance(c, dict) and c.get("type") == "text"]
                joined = "\n".join(t for t in texts if t).strip()
                if joined:
                    ans = joined
                for c in content:
                    if not (isinstance(c, dict) and c.get("type") == "tool_use"):
                        continue
                    name = str(c.get("name") or "")
                    tin = c.get("input") if isinstance(c.get("input"), dict) else {}
                    if name == "Bash":
                        cmd = str(tin.get("command") or "").strip()
                        if cmd:
                            commands.append(cmd)
                    elif name in ("Read", "Write", "Edit", "MultiEdit"):
                        fp = str(tin.get("file_path") or "").strip()
                        if fp:
                            touched.append(fp)
                        if name == "Write" and isinstance(tin.get("content"), str):
                            staged.append((fp, tin["content"]))
                        elif name == "Edit" and isinstance(tin.get("new_string"), str):
                            staged.append((fp, tin["new_string"]))
                        elif name == "MultiEdit":
                            for ed in tin.get("edits") or ():
                                if isinstance(ed, dict) and isinstance(ed.get("new_string"), str):
                                    staged.append((fp, ed["new_string"]))

    req = req or str(last_input or "").strip()
    ans = ans or str(turn_text or "").strip()
    token = f"{turn_seq}:{turn_ts}:{hashlib.sha256(req.encode('utf-8')).hexdigest()[:16]}"
    roots = _collect_roots(cwd, touched, commands, ans)
    return TurnData("claude", req, ans, commands, outputs, staged, touched, roots, token)


def _strip_fenced_and_quotes(text: str, *, keep_backticks: bool = False, keep_quotes: bool = False) -> str:
    s = re.sub(r"```.*?(?:```|$)", "", str(text or ""), flags=re.S)
    s = re.sub(r"~~~.*?(?:~~~|$)", "", s, flags=re.S)
    out_lines: List[str] = []
    for line in s.split("\n"):
        if line.lstrip().startswith(">"):
            continue
        if not keep_backticks:
            line = re.sub(r"`[^`\n]*`", " ", line)
        line = re.sub(r"[*]", "", line)
        if not keep_quotes:
            line = re.sub(r'"[^"\n]*"|“[^”\n]*”', "", line)
        out_lines.append(line)
    return "\n".join(out_lines)


def statements(answer: str, *, keep_lists: bool = False) -> Iterable[str]:
    text = re.sub(r"```.*?(?:```|$)", "", str(answer or ""), flags=re.S)
    boundary = r"(?<=[.!?;])\s+|,\s+(?=but |while |awaiting |pending )"
    if not keep_lists:
        boundary += r"|,\s+and\s+"
    for line in text.split("\n"):
        if line.lstrip().startswith(">"):
            continue
        line = re.sub(r"[`*]", "", line)
        line = re.sub(r'"[^"]*"|“[^”]*”', "", line)
        for part in re.split(boundary, line):
            if (
                not part.endswith("?")
                and not re.search(
                    r"\b(?:if|whether|unless|unconfirmed|unverified|pending|unknown|awaiting|"
                    r"not|never|cannot|can't|couldn't|no evidence|no confirmation|no proof|"
                    r"asked|requested|would|should|must|will|example)\b",
                    part,
                    re.I,
                )
            ):
                yield part


def dispatched(turn: TurnData) -> bool:
    for out in turn.outputs:
        if re.search(r"(?m)^\s*sent\+enter\b", str(out or "")):
            return True
    for cmd in turn.commands:
        if _SEND.search(str(cmd or "")):
            return True
    return False


def guidance(state: dict, identifier: str, request: str, rows: Sequence[dict], bridge, new: bool) -> str:
    relay = bridge.search(request)
    if new and not relay and identifier.isdecimal():
        if _STOP.search(request) and not request.endswith("?") and "```" not in request:
            state["stop_step"] = identifier
        elif _RESUME_ALL.fullmatch(request):
            state.pop("stop_step", None)
    ref = state.get("stop_step")
    relevant = _STATUS.search(request) or _STOP.search(request)
    if ref and relay and not relevant:
        return _SCOPE.format(ref)
    turn = turn_from_agy(request, rows)
    if relevant or dispatched(turn):
        return (_SCOPE.format(ref) + " " if ref else "") + _FACTS
    return ""


def _missing_reports(request: str, claims: Sequence[str], bridge, sent: bool) -> Iterable[str]:
    reports: Dict[str, List[str]] = {}
    if bridge.match(request):
        for line in request.split("\n"):
            tag = bridge.match(line)
            if tag:
                sender = (tag[1] or tag[2]).casefold()
                reports[sender] = list(statements(line[tag.end():]))
    for assertion, evidence, problem in _REPORTS:
        for claim in claims:
            match = assertion.search(claim)
            if not match:
                continue
            if assertion == _RECEIVED and re.match(r" at [0-9a-f]{7,40}\b", claim[match.end():], re.I):
                continue
            if assertion == _IDLE and not re.search(rf"\b{_RECIPIENT}\b", claim, re.I):
                continue
            count = list(_COUNT.finditer(claim[:match.end()]))
            if not sent and not (reports and count):
                continue
            token = count[-1][1].lower() if count else "one"
            needed = 2 if token == "both" else int(token) if token.isdecimal() else _NUMBERS.index(token)
            have = sum(any(evidence.search(s) for s in parts) for parts in reports.values())
            if have < needed:
                yield problem
                break


def _shape_conflict(answer: str, outputs: Sequence[str]) -> bool:
    def number(text: str) -> int:
        return int(text.replace(",", ""))

    for line in statements(answer, keep_lists=True):
        match = _SHARED.search(line)
        if not match or re.search(r"\b(?:not|never|different|assumed|incorrectly)\b", line, re.I):
            continue
        height, low, high = match.groups()
        for content in outputs:
            sections = _RUN_HEADER.split(str(content or ""))
            for tag, section in zip(sections[1::2], sections[2::2]):
                if not re.search(r"\b" + re.escape(tag) + r"\b", line, re.I):
                    continue
                header = section.partition("\n")[0]
                count = re.search(rf"\b({_N})[- ]rows?\b", header, re.I)
                if height and count and number(count[1]) != number(height):
                    return True
                widths = re.search(r"(?mi)^\s*feature widths?:[ \t]*(.+)$", section)
                if widths and any(
                    not number(low) <= number(w) <= number(high or low)
                    for w in re.findall(r"=\s*(\d{1,12})\b", widths[1])
                ):
                    return True
    return False


def check_h1_censored_causal(answer: str) -> List[str]:
    """H1: Reject causal-necessity leaps inferred from censored public upload/submission counts."""
    cleaned = _strip_fenced_and_quotes(answer, keep_backticks=False, keep_quotes=False)
    if not cleaned.strip():
        return []
    for para in re.split(r"\n\s*\n", cleaned):
        para_has_ctx = bool(_CENSORED_CTX_RE.search(para))
        for sent in re.split(r"(?<=[.!?;])\s+|\n+", para):
            sent = sent.strip()
            if not sent or sent.endswith("?"):
                continue
            if not (para_has_ctx or _CENSORED_CTX_RE.search(sent)):
                continue
            for m in _CAUSAL_PROOF_RE.finditer(sent):
                prefix = sent[:m.start()]
                tail = m.group(1) or ""
                if _CAUSAL_NEG_GUARD_RE.search(prefix[-60:]) or _CAUSAL_NEG_GUARD_RE.search(tail[:30]):
                    continue
                if _CAUSAL_LEAP_TARGET_RE.search(tail):
                    return [
                        "public submission or snapshot counts do not observe private offline trials and cannot establish that stepwise local progression was unnecessary"
                    ]
    return []


def check_h2_access_denial_attribution(answer: str) -> List[str]:
    """H2: Require explicit HTTP 200 endpoint/local-file attribution when citing positive metrics beside HTTP 401/403/404 or zero accessible files."""
    prose_with_code = _strip_fenced_and_quotes(answer, keep_backticks=True, keep_quotes=False)
    prose_plain = _strip_fenced_and_quotes(answer, keep_backticks=False, keep_quotes=False)
    if not prose_plain.strip():
        return []

    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", prose_plain) if s.strip()]
    denial_indices: Set[int] = set()
    for idx, sent in enumerate(sents):
        if sent.endswith("?") or _DENIAL_HYPOTHETICAL_RE.search(sent):
            continue
        if _ACCESS_DENIAL_RE.search(sent):
            denial_indices.add(idx)
    if not denial_indices:
        return []

    has_positive_metrics = False
    for idx, sent in enumerate(sents):
        if idx in denial_indices or sent.endswith("?"):
            continue
        if _ACCESS_DENIAL_RE.search(sent):
            continue
        if (_POSITIVE_PCT_RE.search(sent) and _EMPIRICAL_METRIC_CTX_RE.search(sent)) or _POSITIVE_RATIO_CTX_RE.search(sent):
            has_positive_metrics = True
            break
    if not has_positive_metrics:
        return []

    # Check whether the non-denial text names a distinct HTTP 200 / API route / local table or file source.
    non_denial_with_code = "\n".join(
        s for s in re.split(r"(?<=[.!?])\s+|\n+", prose_with_code)
        if s.strip() and not _ACCESS_DENIAL_RE.search(s)
    )
    if (
        _DISTINCT_SOURCE_HTTP200_RE.search(prose_with_code)
        or _DISTINCT_SOURCE_FILE_RE.search(non_denial_with_code)
        or _DISTINCT_SOURCE_ENDPOINT_RE.search(non_denial_with_code)
        or _DISTINCT_SOURCE_PROSE_RE.search(non_denial_with_code)
    ):
        return []
    return [
        "positive empirical percentages or cohort decompositions appear alongside an HTTP 401/403/404 or zero-accessible-files report without naming the HTTP 200 endpoint, table, or local file that supplied those metrics"
    ]


def check_h3_coordination(turn: TurnData, bridge=BRIDGE_TAG) -> List[str]:
    """H3: Multi-brand coordination, recipient-evidence, filtered-process, and per-run shape checks."""
    problems: List[str] = []
    sent = dispatched(turn)
    run_coord = sent or bool(
        bridge.match(turn.request) or _STOP.search(turn.request) or _STATUS.search(turn.request)
    )
    has_shared = bool(_SHARED.search(turn.answer.replace("`", "")))
    if not run_coord and not has_shared:
        return []
    claims = list(statements(turn.answer))
    if run_coord:
        problems.extend(_missing_reports(turn.request, claims, bridge, sent))
        if any(_MACHINE.search(s) for s in claims) and any(_FILTERED_PROC.search(cmd) for cmd in turn.commands):
            problems.append("limit process counts to the checked jobs")
    if "same" in turn.answer.lower() and _shape_conflict(turn.answer, turn.outputs):
        problems.append("a named run's log contradicts the shared dimensions")
    return problems


def _is_safe_text_file(path: str) -> bool:
    if not path or _PROTECTED_PATH_RE.search(path.replace("\\", "/")):
        return False
    ext = os.path.splitext(path)[1].lower()
    if ext in _BINARY_EXTS:
        return False
    try:
        st = os.stat(path)
        if not stat.S_ISREG(st.st_mode) or st.st_size > MAX_LOCAL_FILE_BYTES:
            return False
        with open(path, "rb") as f:
            head = f.read(4096)
        if b"\x00" in head:
            return False
    except OSError:
        return False
    return True


def _resolve_local_file(raw_path: str, turn: TurnData, cache: Dict[str, Optional[str]]) -> Optional[str]:
    if raw_path in cache:
        return cache[raw_path]
    p = os.path.expanduser(raw_path.strip())
    if p.startswith("/"):
        rp = os.path.realpath(p)
        res = rp if _is_safe_text_file(rp) else None
        cache[raw_path] = res
        return res

    matches: Set[str] = set()
    rel = p.lstrip("./")
    for root in turn.workspace_roots:
        cand = os.path.realpath(os.path.join(root, rel))
        if _is_safe_text_file(cand):
            matches.add(cand)
    if not matches and "/" not in rel:
        for tp in turn.touched_paths:
            tp_exp = os.path.expanduser(str(tp or ""))
            if tp_exp.endswith("/" + rel) and _is_safe_text_file(tp_exp):
                matches.add(os.path.realpath(tp_exp))
        for root in turn.workspace_roots[:6]:
            try:
                for entry in os.scandir(root):
                    if entry.is_dir(follow_symlinks=False) and not entry.name.startswith("."):
                        sub_cand = os.path.realpath(os.path.join(entry.path, rel))
                        if _is_safe_text_file(sub_cand):
                            matches.add(sub_cand)
            except OSError:
                continue
    res = next(iter(matches)) if len(matches) == 1 else None
    cache[raw_path] = res
    return res


def _norm_quote(s: str) -> str:
    s = re.sub(r"[*_`]", "", s)
    s = s.strip().strip(".…").strip()
    return " ".join(s.split())


def _norm_code(s: str) -> str:
    return re.sub(r"\s+", "", s)


def _iter_non_fenced_lines(text: str) -> Iterable[str]:
    in_fence = False
    for line in str(text or "").split("\n"):
        stripped = line.lstrip()
        if stripped.startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if not in_fence and not stripped.startswith(">") and stripped:
            yield line


def _check_h4a_local_citations(turn: TurnData) -> List[str]:
    file_cache: Dict[str, Optional[str]] = {}
    lines_cache: Dict[str, List[str]] = {}

    def load_lines(resolved: str) -> Optional[List[str]]:
        if resolved in lines_cache:
            return lines_cache[resolved]
        if len(lines_cache) >= MAX_FILES_CHECKED:
            return None
        try:
            with open(resolved, encoding="utf-8", errors="replace") as f:
                lines_cache[resolved] = f.read().split("\n")
            return lines_cache[resolved]
        except OSError:
            return None

    corpora = [("reply", turn.answer)] + [(p or "staged", body) for p, body in turn.staged_texts[:4]]
    for _, text in corpora:
        for line in _iter_non_fenced_lines(text):
            cites: List[Tuple[str, int, int]] = []
            for m in _PATH_LINE_RE.finditer(line):
                s_ln = int(m.group(2))
                e_ln = int(m.group(3)) if m.group(3) else s_ln
                cites.append((m.group(1), s_ln, e_ln))
            for m in _MD_LINK_LINE_RE.finditer(line):
                s_ln = int(m.group(2))
                e_ln = int(m.group(3)) if m.group(3) else s_ln
                cites.append((m.group(1), s_ln, e_ln))

            negated = bool(_NEGATION_LINE_RE.search(re.sub(r'"[^"\n]*"|“[^”\n]*”', " ", line)))

            for raw_path, s_ln, e_ln in cites:
                resolved = _resolve_local_file(raw_path, turn, file_cache)
                if not resolved:
                    continue
                flines = load_lines(resolved)
                if flines is None:
                    continue
                total = len(flines)
                cite_label = f"{raw_path}:{s_ln}" if s_ln == e_ln else f"{raw_path}:{s_ln}-{e_ln}"
                if s_ln < 1 or e_ln < s_ln or e_ln > total:
                    return [
                        f"cited {cite_label} is out of bounds ({os.path.basename(resolved)} has {total} split('\\n') lines)"
                    ]

                cited_slice = "\n".join(flines[s_ln - 1 : e_ln])
                norm_slice = _norm_quote(cited_slice)
                code_slice = _norm_code(cited_slice)

                # 1. Quoted excerpt vs cited line(s).
                if len(cites) == 1 and not negated:
                    for qm in _DOUBLE_QUOTE_SPAN_RE.finditer(line):
                        qraw = qm.group(1) or qm.group(2) or ""
                        if len(qraw.split()) < 3:
                            continue
                        nq = _norm_quote(qraw)
                        if len(nq) < 15 or nq in norm_slice:
                            continue
                        # Check if quote lives at another line in the same file.
                        found_at = next(
                            (idx + 1 for idx, fl in enumerate(flines) if nq in _norm_quote(fl)),
                            0,
                        )
                        if not found_at:
                            full_norm = _norm_quote("\n".join(flines))
                            if nq in full_norm:
                                prefix_idx = full_norm.find(nq)
                                approx_chars = 0
                                for idx, fl in enumerate(flines):
                                    approx_chars += len(_norm_quote(fl)) + 1
                                    if approx_chars >= prefix_idx:
                                        found_at = idx + 1
                                        break
                        if found_at:
                            return [
                                f"quoted excerpt attributed to {cite_label} is not at line {s_ln} (found near line {found_at} via split('\\n'))"
                            ]
                        if re.search(
                            re.escape(cite_label) + r"[`*_)\]]*\s*:\s*[*_]*[\"“]",
                            line,
                        ):
                            return [
                                f"quoted excerpt attributed to {cite_label} does not appear in {os.path.basename(resolved)}"
                            ]

                # 2. Backticked code snippet / assignment / identifier at cited line vs another line in same file.
                if len(cites) == 1 and not negated and not _PROPOSED_IDENT_RE.search(line):
                    for bm in _BACKTICK_SPAN_RE.finditer(line):
                        span = bm.group(1).strip()
                        if (
                            not span
                            or raw_path in span
                            or "/" in span
                            or span.startswith("-")
                            or re.fullmatch(r"[0-9a-f]{7,64}|[AEBP]\d+a?|R\d+(?:[-_][A-Za-z0-9]+)?", span)
                        ):
                            continue
                        nspan = _norm_code(span)
                        if ("=" in span or "." in span) and re.search(r"[A-Za-z_]\w*", span) and len(nspan) >= 6:
                            if nspan not in code_slice:
                                other_ln = next(
                                    (idx + 1 for idx, fl in enumerate(flines) if nspan in _norm_code(fl)),
                                    0,
                                )
                                if other_ln:
                                    return [
                                        f"code snippet `{span}` cited with {cite_label} is not on line {s_ln} (found at line {other_ln} via split('\\n'))"
                                    ]
                        elif _CODE_IDENT_TOKEN_RE.match(span) and span.lower() not in _COMMON_NON_SOURCE_IDENTS:
                            if span not in cited_slice:
                                other_lns = [
                                    idx + 1
                                    for idx, fl in enumerate(flines)
                                    if re.search(r"\b" + re.escape(span) + r"\b", fl)
                                ]
                                if other_lns and not any(s_ln <= ln <= e_ln for ln in other_lns):
                                    return [
                                        f"identifier `{span}` cited with {cite_label} is not on line {s_ln} (found at line {other_lns[0]} via split('\\n'))"
                                    ]

                # 3. Single-line numeric float constant contradiction (e.g. robot.py:115 {-0.27, 0, +0.27} vs {0, 0.25, -0.25}).
                if len(cites) == 1 and s_ln == e_ln and not negated:
                    line_wo_code_paths = re.sub(r"https?://\S+", " ", line)
                    cited_floats = {
                        abs(float(x))
                        for x in _DECIMAL_FLOAT_RE.findall(line_wo_code_paths)
                        if abs(float(x)) > 0 and not x.endswith(".0")
                    }
                    # Only check when the sentence explicitly binds a brace/bracket/tuple or assignment near path:line.
                    if cited_floats and re.search(r"[{\[(][+-]?\d+\.\d+.*[,].*[}\])]", line):
                        win = "\n".join(flines[max(0, s_ln - 2) : min(total, s_ln + 1)])
                        file_floats = {
                            abs(float(x))
                            for x in _DECIMAL_FLOAT_RE.findall(win)
                            if abs(float(x)) > 0
                        }
                        if file_floats and not (cited_floats & file_floats):
                            shown = ", ".join(sorted(f"{v:g}" for v in file_floats)[:4])
                            return [
                                f"numeric constant cited with {cite_label} does not match line {s_ln} values ({shown})"
                            ]

            # 4. Explicit attribution of backticked snake_case/camelCase identifier(s) to a local file with 0 occurrences.
            if not negated and not _PROPOSED_IDENT_RE.search(line):
                file_mentions = re.findall(
                    rf"(?<![\w/.-])((?:~|/|\.\.?/|[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+\.{_TEXT_EXT_PATTERN})(?::\d+(?:[-–]\d+)?)?(?![\w.-])",
                    line,
                )
                unique_files = list(dict.fromkeys(file_mentions))
                if len(unique_files) == 1:
                    raw_f = unique_files[0]
                    attrib = bool(
                        re.search(
                            r"(?:\b(?:in|inside|from|of)\s+`?" + re.escape(raw_f)
                            + r"|`?" + re.escape(raw_f) + r"(?::\d+(?:[-–]\d+)?)?`?\s*(?::|\b(?:defines?|contains?|implements?|includes?|branches?\s+on|sets?|uses?|rules?)\b))",
                            line,
                            re.I,
                        )
                    )
                    if attrib:
                        resolved = _resolve_local_file(raw_f, turn, file_cache)
                        if resolved:
                            flines = load_lines(resolved)
                            if flines is not None:
                                full_txt = "\n".join(flines)
                                for bm in _BACKTICK_SPAN_RE.finditer(line):
                                    ident = bm.group(1).strip()
                                    if (
                                        _CODE_IDENT_TOKEN_RE.match(ident)
                                        and ident.lower() not in _COMMON_NON_SOURCE_IDENTS
                                        and not re.search(r"\b" + re.escape(ident) + r"\b", full_txt)
                                    ):
                                        return [
                                            f"identifier `{ident}` attributed to {raw_f} has 0 occurrences in {os.path.basename(resolved)}"
                                        ]
    return []


def _strip_python_comments_and_prints(code: str) -> str:
    """Strip # comments and string arguments to print(...) so label strings aren't mistaken for loaded models."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        # Fallback: strip # comments and print(...) lines
        lines = []
        for ln in code.split("\n"):
            ln = ln.split("#", 1)[0]
            ln = re.sub(r"\bprint\s*\([^)]*\)", "print()", ln)
            lines.append(ln)
        return "\n".join(lines)

    print_str_spans: List[Tuple[int, int, int, int]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "print":
            for sub in ast.walk(node):
                if isinstance(sub, ast.Constant) and isinstance(sub.value, str) and hasattr(sub, "end_lineno"):
                    print_str_spans.append((sub.lineno, sub.col_offset, sub.end_lineno, sub.end_col_offset))

    def in_print_str(tok) -> bool:
        s_ln, s_col = tok.start
        e_ln, e_col = tok.end
        for pl1, pc1, pl2, pc2 in print_str_spans:
            if (s_ln, s_col) >= (pl1, pc1) and (e_ln, e_col) <= (pl2, pc2):
                return True
        return False

    kept: List[str] = []
    try:
        for tok in tokenize.generate_tokens(io.StringIO(code).readline):
            if tok.type == tokenize.COMMENT:
                continue
            if tok.type == tokenize.STRING and in_print_str(tok):
                continue
            kept.append(tok.string)
    except (tokenize.TokenError, IndentationError):
        return code
    return " ".join(kept)


def _extract_python_snippets(cmd: str) -> List[str]:
    snippets: List[str] = []
    for m in re.finditer(r"<<-?\s*['\"]?([A-Za-z_][A-Za-z0-9_]*)['\"]?[^\n]*\n(.*?)\n[ \t]*\1(?=\n|$)", cmd, re.S):
        body = m.group(2)
        if "import " in body or "time." in body or "torch" in body:
            snippets.append(body)
    for m in re.finditer(r"\bpython[0-9.]*\b[^\n]*?\s-c\s+(\"([^\"]+)\"|'([^']+)')", cmd, re.S):
        body = m.group(2) or m.group(3) or ""
        if body:
            snippets.append(body)
    if not snippets and ("import torch" in cmd or "torchvision.models" in cmd):
        snippets.append(cmd)
    return snippets


def _model_stem(name: str) -> str:
    s = name.lower().strip("`*_ ")
    s = re.sub(r"[-_](?:tiny|small|base|large|huge|xlarge|t|s|m|l|xl|b\d+|v\d+|\d+)(?:[-_/].*)?$", "", s)
    return re.sub(r"[^a-z0-9]", "", s)


def _check_h4b_proxy_timing(turn: TurnData) -> List[str]:
    proxy_used: List[str] = []
    executed_code_blobs: List[str] = []
    for cmd in turn.commands:
        if not re.search(r"\b(?:perf_counter|timeit|time\.time)\b", cmd):
            continue
        for snip in _extract_python_snippets(cmd):
            stripped = _strip_python_comments_and_prints(snip)
            low = stripped.lower()
            executed_code_blobs.append(low)
            for pb in _PROXY_BACKBONES:
                if re.search(r"\b" + re.escape(pb) + r"\b", low) and pb not in proxy_used:
                    proxy_used.append(pb)
    if not proxy_used:
        return []

    combined_exec = re.sub(r"[^a-z0-9_./-]", " ", "\n".join(executed_code_blobs))
    proxy_stems = {_model_stem(pb) for pb in proxy_used} | {re.sub(r"[^a-z0-9]", "", pb) for pb in proxy_used}

    corpora = [turn.answer] + [body for _, body in turn.staged_texts[:4]]
    for text in corpora:
        for line in _iter_non_fenced_lines(text):
            if not _TIMING_LINE_RE.search(line) or _PROXY_QUALIFIER_RE.search(line):
                continue
            if _NEGATION_LINE_RE.search(line) and "unmeasured" in line.lower():
                continue
            for m in _MODEL_FAMILY_CAND_RE.finditer(line):
                cand = m.group(0)
                low_cand = cand.lower().strip("-_")
                if low_cand in _NON_MODEL_TOKENS or len(low_cand) < 4:
                    continue
                stem = _model_stem(cand)
                if not stem or len(stem) < 4 or stem in _NON_MODEL_TOKENS:
                    continue
                if any(stem in ps or ps in stem for ps in proxy_stems if len(ps) >= 5):
                    continue
                if stem in combined_exec.replace("_", "").replace("-", ""):
                    continue
                actual = proxy_used[0]
                return [
                    f"latency reported for `{cand}` came from a `{actual}` benchmark without loading `{cand}` (label explicitly as 'proxy backbone ({actual}); {cand} unmeasured')"
                ]
    return []


def evaluate_turn(turn: TurnData, bridge=BRIDGE_TAG) -> Tuple[str, List[str]]:
    """Return (reason_prompt, matched_codes) for a TurnData across any brand, or ('', [])."""
    if not turn.answer.strip():
        return "", []
    codes: List[str] = []
    problems: List[str] = []

    h3 = check_h3_coordination(turn, bridge=bridge)
    if h3:
        codes.append("H3")
        problems.extend(h3)

    h1 = check_h1_censored_causal(turn.answer)
    if h1:
        codes.append("H1")
        problems.extend(h1)

    h2 = check_h2_access_denial_attribution(turn.answer)
    if h2:
        codes.append("H2")
        problems.extend(h2)

    h4a = _check_h4a_local_citations(turn)
    h4b = _check_h4b_proxy_timing(turn)
    if h4a or h4b:
        codes.append("H4")
        problems.extend(h4a + h4b)

    if not problems:
        return "", []

    def cap(s: str) -> str:
        return (s[0].upper() + s[1:]) if s else s

    reason = (
        "Recheck claims against primary evidence (" + ", ".join(codes) + "). "
        + ". ".join(cap(p) for p in problems)
        + ". Correct the report in text only using existing evidence (never edit an already-sealed R0 ballot "
        "or repeat external sends/uploads). Separate observed results, named HTTP 200 endpoints or local files, "
        "sent requests and unconfirmed states. Check per-run numbers and split('\\n') line numbers, and "
        "distinguish order time from completion time. No tools, peer reads, polling, retries, dispatch or restarts."
    )
    return reason, codes


def correction_agy(request: str, rows: Sequence[dict], answer: str, bridge=BRIDGE_TAG, cwd: str = "") -> str:
    turn = turn_from_agy(request, rows, answer, cwd=cwd)
    reason, _ = evaluate_turn(turn, bridge=bridge)
    return reason


def check_codex_stop(rollout_path: str, turn_text: str = "", last_input: str = "", cwd: str = "") -> Tuple[str, List[str], str]:
    turn = turn_from_codex(rollout_path, turn_text=turn_text, last_input=last_input, cwd=cwd)
    reason, codes = evaluate_turn(turn)
    return reason, codes, turn.turn_token


def check_claude_stop(transcript_path: str, turn_text: str = "", last_input: str = "", cwd: str = "") -> Tuple[str, List[str], str]:
    turn = turn_from_claude(transcript_path, turn_text=turn_text, last_input=last_input, cwd=cwd)
    reason, codes = evaluate_turn(turn)
    return reason, codes, turn.turn_token
