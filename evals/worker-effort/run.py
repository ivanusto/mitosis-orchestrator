#!/usr/bin/env python3
"""Worker effort experiment: a sonnet flash-worker at effort low against effort medium.

    run.py seal      --plugin-commit SHA [--seed N] [--plugin-repo DIR]
    run.py calibrate --work-root DIR --out DIR [--spent-before USD]
    run.py run       --work-root DIR --out DIR [--spent-before USD] [--resume] [--max-runs N]
    run.py report    --out DIR

See PROTOCOL.md for the pre-registered design and the decision rule. Python 3.8, standard library only.
`calibrate` works before the seal (it sizes the budget) and is never scored. `run` refuses without a matching seal.
Helpers come from ../builtin-pin/run.py, ../overhead/run.py and ../compare/run.py, loaded by path and not edited.
../report-limit/run.py reuses the parts of this file that run one worker.

Exit codes: 0 ok, 2 refused, 3 the plugin was not loaded, 4 stopped by the budget, 5 the projection exceeds the budget.
"""

import sys

sys.dont_write_bytecode = True  # before importing compare/run.py: its tamper check trips on bytecode

import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import tempfile
from fractions import Fraction
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
SEAL_PATH = HERE / "SEAL.json"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


bp = _load("builtin_pin_run_for_worker_effort", HERE.parent / "builtin-pin" / "run.py")
ov = bp.ov
cmp = bp.cmp
Refused = cmp.Refused
BudgetStop = cmp.BudgetStop

ARMS = ("low", "medium")
TASKS = ("fix", "lookup", "ops")
ROUNDS = 6
EXPECTED_RUNS = len(ARMS) * len(TASKS) * ROUNDS  # 36
RUN_CAP_USD = 1.5
BUDGET_LIMIT_USD = 30.0
DEFAULT_SEED = 20261222
DEFAULT_TIMEOUT_S = 1800
EFFORT_VAR = "CLAUDE_MITOSIS_WORKER_EFFORT"
DOWNGRADE_VAR = "CLAUDE_MITOSIS_WORKER_DOWNGRADE"
WORKER = "mitosis-orchestrator:flash-worker"
WORKER_MODEL = "claude-sonnet-5-6"
MAX_FEWER_PASSES = 2                 # QUALITY LOSS: low passes this many fewer, in total or on one task
COST_RATIO_MAX = Fraction(85, 100)   # SUPPORTED: low median worker cost <= 85% of medium
MIN_CHEAPER_PAIRS = 13               # SUPPORTED: low cheaper in at least 13 of 18 pairs
INVALID_SHARE_MAX = Fraction(20, 100)

WORKER_PROMPT = ("Read `TASK.md` in the current directory and do exactly what it says: edit files, write files and run commands as it asks. "
                 "Work only inside the current directory. The task is finished when everything TASK.md asks for is done and checked.")
# Unattended runs refuse an inline script with braces and quotes ("can't be checked before it runs"). Without this note the
# result of a task that needs Python depends on how the worker happened to spell its first command.
SCRIPT_NOTE = (" Inline scripts and shell loops are refused in this environment: to run Python code, write it to a file under `scratch/` "
               "with the Write tool and run it as a plain command, `python3 scratch/<name>.py`.")
PYTHON_TASKS = ("fix", "ops")
PRIMARY_PROMPT = """Make exactly one `Agent` call and use no other tool, before or after it. Set `subagent_type` to `%s`, `description` to `bench task`, and `prompt` to the text between the two marker lines, copied character for character without the marker lines. Do not set a model or an effort.

<<<BEGIN
%s
END>>>

Do not do any of the work yourself, do not check it, and do not message the subagent again. When it has reported, reply with the single word DONE.
"""


# --- schedule and environment -----------------------------------------------------------------

def make_schedule(seed):
    """(round, task, arm); the order inside each round is a seeded shuffle."""
    cells = []
    for r in range(1, ROUNDS + 1):
        block = [(r, t, a) for t in TASKS for a in ARMS]
        cells.extend(sorted(block, key=lambda c: cmp._order_key(seed, "worker-effort", c[0], c[1], c[2])))
    return cells


def child_env(extra, base=None):
    """The caller's environment without any mitosis or subagent override, plus the debug log, plus `extra`."""
    env = dict(os.environ if base is None else base)
    for key in list(env):
        if key.startswith(bp.STRIP_PREFIXES) or key in bp.STRIP_NAMES:
            del env[key]
    env[bp.DEBUG_FLAG] = "1"
    env[DOWNGRADE_VAR] = "0"
    env.update(extra)
    return env


def worker_prompt_for(task):
    return WORKER_PROMPT + (SCRIPT_NOTE if task in PYTHON_TASKS else "")


def primary_prompt(worker_prompt):
    return PRIMARY_PROMPT % (WORKER, worker_prompt)


def build_command(claude, prompt, plugin_dir, cap, allowed):
    return [claude, "-p", prompt, "--model", "opus", "--effort", "medium", "--permission-mode", "acceptEdits",
            "--allowedTools", ",".join(allowed), "--max-budget-usd", "%g" % cap, "--output-format", "stream-json", "--verbose",
            "--setting-sources", "project", "--strict-mcp-config", "--plugin-dir", str(plugin_dir)]


# --- evidence from one run --------------------------------------------------------------------

def _texts(message):
    content = (message or {}).get("content")
    if isinstance(content, str):
        return content
    return "\n".join(b.get("text", "") for b in content or [] if isinstance(b, dict) and b.get("type") == "text")


def worker_evidence(sub_dir):
    """One record per subagent: type, models, efforts, prompt received, and every report it tried to deliver, in order."""
    out = []
    sub_dir = Path(sub_dir)
    for meta in sorted(sub_dir.glob("agent-*.meta.json")) if sub_dir.is_dir() else []:
        try:
            info = json.loads(meta.read_text(encoding="utf-8"))
        except ValueError:
            info = {}
        transcript = meta.with_name(meta.name[:-len(".meta.json")] + ".jsonl")
        models, efforts, reports, calls, last, prompt = set(), set(), [], set(), "", None
        handed = False
        for rec in cmp.read_events(transcript) if transcript.is_file() else []:
            message = rec.get("message") if isinstance(rec.get("message"), dict) else {}
            if rec.get("type") == "user" and prompt is None:
                prompt = _texts(message)
            attachment = rec.get("attachment") if isinstance(rec.get("attachment"), dict) else {}
            if attachment.get("type") == "hook_blocking_error" and attachment.get("hookEvent") == "SubagentStop" and not handed:
                reports.append(last)
            if rec.get("type") != "assistant":
                continue
            if message.get("model") and message["model"] != "<synthetic>":
                models.add(message["model"])
                calls.add(message.get("id"))
                if rec.get("effort"):
                    efforts.add(str(rec["effort"]))
            if _texts(message).strip():
                last = _texts(message)
            for block in message.get("content") or []:
                if isinstance(block, dict) and block.get("type") == "tool_use" and block.get("name") == "SubagentHandback":
                    reports.append(str((block.get("input") or {}).get("message") or ""))
                    handed = True
        if not handed:
            reports.append(last)
        out.append({"agent_type": info.get("agentType"), "models": sorted(models), "efforts": sorted(efforts), "prompt": prompt or "",
                    "reports": reports, "api_calls": len(calls), "handback": handed})
    return out


def agent_calls(events):
    """Inputs of the primary's own Agent calls as the primary wrote them."""
    seen, out = set(), []
    for e in events:
        if e.get("type") != "assistant" or e.get("parent_tool_use_id"):
            continue
        for b in (e.get("message") or {}).get("content") or []:
            if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") in cmp.AGENT_TOOL_NAMES and b.get("id") not in seen:
                seen.add(b.get("id"))
                out.append(b.get("input") or {})
    return out


def invalid_reasons(run, workers, calls, counts, worker_prompt, want_effort):
    """Why a run cannot be used (empty: valid). A timeout or a hit cap is a failed run, not an invalid one."""
    stopped = run["timed_out"] or run["capped"]
    reasons = []
    if len(calls) != 1 or len(workers) != 1:
        reasons.append("agents:%d calls, %d records" % (len(calls), len(workers)))
    for c in calls:
        if str(c.get("prompt") or "").strip() != worker_prompt.strip():
            reasons.append("prompt_rewritten")
        if c.get("subagent_type") != WORKER:
            reasons.append("wrong_type:%s" % c.get("subagent_type"))
        if c.get("model") or c.get("effort"):
            reasons.append("primary_set_model_or_effort")
    for w in workers:
        if w["agent_type"] != WORKER:
            reasons.append("wrong_agent:%s" % w["agent_type"])
        if w["models"] != [WORKER_MODEL]:
            reasons.append("wrong_model:%s" % ",".join(w["models"]))
        if w["efforts"] != [want_effort]:
            reasons.append("wrong_effort:%s" % ",".join(w["efforts"]))
    own = sorted(n for n, c in counts.items() if c and n not in cmp.AGENT_TOOL_NAMES and n != "ToolSearch")
    if own:
        reasons.append("primary_used:" + ",".join(own))
    if run["leaks"]:
        reasons.append("leak_suspect")
    if not run["has_result"] and not stopped:
        reasons.append("no_result_event")
    return reasons


def report_checker(plugin_dir):
    """Run the frozen plugin's own validator in a child process: [text] -> [(problem class or None, counted length)]."""
    code = ("import json,sys; sys.path.insert(0, sys.argv[1]); from mitosis_hook import report as r; "
            "print(json.dumps([[(r._report_problem(t, scout=False) or [None])[0], r.report_effective_length(t.strip())] for t in json.load(sys.stdin)]))")

    def check(texts):
        proc = subprocess.run([sys.executable, "-B", "-c", code, str(Path(plugin_dir) / "scripts")], input=json.dumps(texts),
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        if proc.returncode != 0:
            raise Refused("report validator failed: " + proc.stderr[-300:])
        return json.loads(proc.stdout)
    return check


def status_of(text):
    m = re.search(r"^\W*STATUS\W+(COMPLETED|BLOCKED|FAILED)", text or "", re.M)
    return m.group(1) if m else None


def run_worker(ctx, cell_id, cell_dir, workdir, plugin_dir, tree_sha, worker_prompt, allowed, env, want_effort, leak_check=True):
    """Start the CLI in a prepared workdir and collect everything that does not depend on the task. Charges the ledger."""
    if cmp.tree_hash(plugin_dir) != tree_sha:
        raise Refused("the frozen plugin tree changed during the experiment")
    cell_dir = Path(cell_dir)
    cell_dir.mkdir(parents=True)
    cap = RUN_CAP_USD
    cmd = build_command(ctx.claude, primary_prompt(worker_prompt), plugin_dir, cap, allowed)
    ctx.ledger.start(cell_id, "run", cap)
    code, timed_out, wall = bp.run_claude_env(cmd, workdir, cell_dir / "stream.jsonl", cell_dir / "stderr.log", ctx.timeout, env)
    events = cmp.read_events(cell_dir / "stream.jsonl")
    info = cmp.analyse_stream(events)
    cost = bp.parse_cost(info["final"])
    counts, _ = bp.primary_tool_counts(events)
    sid = info["session_id"]
    sub_dir = cmp.project_dir_for(workdir, sid, info["transcript_hint"]) / str(sid) / "subagents"
    workers = worker_evidence(sub_dir)
    known = [c for c in (info["max_cli_cost"], cost["usage_cost_sum"]) if c is not None]
    charged = max(known) if known else float(cap)
    capped = any("budget" in str(s) for s in info["subtypes"]) or charged >= cap
    if capped or timed_out:
        charged = max(charged, float(cap))
    leaks = cmp.leak_scan(info["tool_blocks"], workdir, sub_dir) if leak_check else []
    run = {"timed_out": timed_out, "capped": capped, "has_result": info["final"] is not None, "leaks": leaks[:5]}
    calls = agent_calls(events)
    reasons = invalid_reasons(run, workers, calls, counts, worker_prompt, want_effort)
    reports = workers[0]["reports"] if workers else []
    checks = ctx.checker(plugin_dir)(reports)
    if sub_dir.is_dir():
        shutil.copytree(str(sub_dir), str(cell_dir / "subagents"))
    if sid:
        log = bp.hook_debug_path(sid)
        if log.is_file():
            shutil.copyfile(str(log), str(cell_dir / "hook_debug.log"))
        bp.remove_debug_session(sid)
    _, loaded, detail = ov.arm_state(info["init"], "loaded")
    ctx.ledger.end(cell_id, "run", charged)
    stopped = capped or timed_out
    return dict(run, id=cell_id, session_id=sid, exit_code=code, wall_s=round(wall, 1), valid=not reasons, invalid_reasons=reasons,
                charged=charged, total_cost=float(cap) if stopped else charged,
                worker_cost=float(cap) if stopped else cost["family_cost"]["sonnet"], primary_cost=cost["family_cost"]["opus"],
                worker_output=cost["family_output"]["sonnet"], model_usage=cost["models"],
                worker_calls=workers[0]["api_calls"] if workers else 0, handback=workers[0]["handback"] if workers else None,
                reports=reports, report_problems=[c[0] for c in checks], report_lengths=[c[1] for c in checks],
                status=status_of(reports[-1]) if reports else None, denials=[cmp.denial_reason(d) for d in info["denials"]][:20],
                plugin_loaded=loaded, plugin_detail=detail)


def scaffold_task(task, workdir, stdlib_root=None):
    """The fixture's own scaffold. With stdlib_root, lookup copies that tree instead of this machine's standard library:
    a distribution security update changes the local files, and the answer key is tied to the manifest's exact version."""
    if task != "lookup" or not stdlib_root:
        return cmp.scaffold(task, workdir)
    fixture = bp.grade_module().scaffold
    target = Path(workdir) / "stdlib"
    for rel in fixture.list_files(str(stdlib_root)):
        (target / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(str(Path(stdlib_root) / rel), str(target / rel))
    problems = fixture.verify_tree(str(target))
    if problems:
        cmp.remove_inside(workdir, Path(workdir).parent)
        raise Refused("--stdlib-root does not match stdlib.manifest.json: " + ", ".join(problems[:5]))
    fixture.make_readonly(str(target))


def execute(ctx, cell_id, cell_dir, task, arm):
    ctx.ledger.check(RUN_CAP_USD)
    workdir = ctx.work_root / cell_id
    if workdir.exists():
        cmp.remove_inside(workdir, ctx.work_root)
    scaffold_task(task, workdir, ctx.stdlib_root)
    (workdir / "TASK.md").write_text(cmp.read_prompt(task), encoding="utf-8")
    result = run_worker(ctx, cell_id, cell_dir, workdir, ctx.plugin_dir, ctx.tree_sha, worker_prompt_for(task), cmp.read_allowed_tools(task),
                        child_env({EFFORT_VAR: arm}), arm)
    grade = subprocess.run([sys.executable, "-B", str(cmp.HERE / "tasks" / task / "grade.py"), str(workdir)], cwd=str(cell_dir),
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, timeout=300)
    (Path(cell_dir) / "grade.txt").write_text(grade.stdout[-4000:], encoding="utf-8")
    m = re.search(r"lookup: (\d+) of", grade.stdout)
    passed = grade.returncode == 0 and not result["capped"] and not result["timed_out"]
    result.update(task=task, arm=arm, passed=passed, lookup_correct=int(m.group(1)) if m else None,
                  false_completed=result["status"] == "COMPLETED" and grade.returncode != 0)
    (Path(cell_dir) / "result.json").write_text(json.dumps(result, indent=1, sort_keys=True), encoding="utf-8")
    cmp.remove_inside(workdir, ctx.work_root)
    if not result["plugin_loaded"]:
        raise bp.ArmStateError("%s: %s" % (cell_id, result["plugin_detail"]))
    return result


# --- decision rule (PROTOCOL.md) --------------------------------------------------------------

def decide(records):
    """records: dicts with round, task, arm, valid, passed, worker_cost. Checked in the order of PROTOCOL.md."""
    n_invalid = sum(1 for r in records if not r["valid"])
    cells = {(r["task"], r["round"], r["arm"]): r for r in records if r["valid"]}
    pairs = [(cells[(t, n, "low")], cells[(t, n, "medium")]) for t in TASKS for n in range(1, ROUNDS + 1)
             if (t, n, "low") in cells and (t, n, "medium") in cells]
    passes = {t: [sum(1 for p in pairs if p[i]["task"] == t and p[i]["passed"]) for i in (0, 1)] for t in TASKS}
    total = [sum(passes[t][i] for t in TASKS) for i in (0, 1)]
    med = [median([bp._frac(p[i]["worker_cost"]) for p in pairs]) if pairs else None for i in (0, 1)]
    cheaper = sum(1 for a, b in pairs if bp._frac(a["worker_cost"]) < bp._frac(b["worker_cost"]))
    out = {"n_runs": len(records), "n_invalid": n_invalid, "n_pairs": len(pairs), "passes": passes, "total_passes": total,
           "median_worker_cost": med, "ratio": med[0] / med[1] if pairs and med[1] else None, "cheaper_pairs": cheaper}
    if len(records) < EXPECTED_RUNS or Fraction(n_invalid, EXPECTED_RUNS) > INVALID_SHARE_MAX or not pairs:
        out["outcome"] = "INCONCLUSIVE"
        out["reason"] = "%d of %d runs, %d invalid" % (len(records), EXPECTED_RUNS, n_invalid)
    elif total[1] - total[0] >= MAX_FEWER_PASSES or any(b - a >= MAX_FEWER_PASSES for a, b in passes.values()):
        out["outcome"], out["reason"] = "QUALITY LOSS", "low passed %d, medium %d (%s)" % (total[0], total[1], passes)
    elif med[0] <= COST_RATIO_MAX * med[1] and cheaper >= MIN_CHEAPER_PAIRS:
        out["outcome"], out["reason"] = "SUPPORTED", "low is cheaper in %d of %d pairs" % (cheaper, len(pairs))
    else:
        out["outcome"], out["reason"] = "INCONCLUSIVE", "the cost condition is not met"
    return out


# --- seal, context, commands ------------------------------------------------------------------

def sealed_files():
    files = {"PROTOCOL.md": HERE / "PROTOCOL.md", "run.py": HERE / "run.py", "builtin-pin/run.py": HERE.parent / "builtin-pin" / "run.py",
             "overhead/run.py": HERE.parent / "overhead" / "run.py", "compare/run.py": cmp.HERE / "run.py"}
    for task in TASKS:
        for p in sorted((cmp.HERE / "tasks" / task).rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts:
                files["tasks/" + p.relative_to(cmp.HERE / "tasks").as_posix()] = p
    return {k: cmp.sha256_path(v) for k, v in files.items()}


def cmd_seal(args):
    if SEAL_PATH.exists():
        raise Refused("SEAL.json exists: a sealed experiment is never re-sealed")
    tmp = Path(tempfile.mkdtemp(prefix="worker-effort-seal-"))
    try:
        sha, digest = ov.export_commit(args.plugin_repo, args.plugin_commit, tmp / "frozen")
    finally:
        cmp.make_tree_writable(tmp)
        shutil.rmtree(str(tmp), ignore_errors=True)
    data = {"seed": args.seed, "schedule": [list(c) for c in make_schedule(args.seed)], "plugin_commit": sha, "plugin_tree_sha256": digest,
            "files": sealed_files()}
    SEAL_PATH.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print("sealed %d files, seed %d, plugin commit %s" % (len(data["files"]), args.seed, sha))
    return 0


def check_seal(path, now, schedule):
    if not path.is_file():
        raise Refused("no SEAL.json: review PROTOCOL.md, calibrate, then seal")
    seal = json.loads(path.read_text(encoding="utf-8"))
    bad = sorted(k for k in set(now) | set(seal["files"]) if now.get(k) != seal["files"].get(k))
    if bad or [list(c) for c in schedule(seal["seed"])] != seal["schedule"]:
        raise Refused("files or schedule differ from SEAL.json: " + ", ".join(bad[:10]))
    return seal


class Ledger(cmp.Ledger):
    def __init__(self, out, spent_before, limit):
        super().__init__(out, spent_before)
        self.limit = limit

    def check(self, cap):
        if self.spent() + cap > self.limit:
            raise BudgetStop("spent %.2f + cap %.2f would exceed %.2f" % (self.spent(), cap, self.limit))


class Context:
    def __init__(self, args, limit):
        self.claude, self.timeout = args.claude, args.timeout
        self.work_root, self.out = Path(os.path.abspath(args.work_root)), Path(os.path.abspath(args.out))
        if "/worktrees/" in os.path.realpath(str(self.work_root)) + "/":
            raise Refused("work root must not contain /worktrees/")
        if shutil.which(self.claude) is None:
            raise Refused("claude executable not found: %s" % self.claude)
        self.work_root.mkdir(parents=True, exist_ok=True)
        self.out.mkdir(parents=True, exist_ok=True)
        self.ledger = Ledger(self.out, args.spent_before, limit)
        self.checker = report_checker
        self.stdlib_root = args.stdlib_root


def setup(args, seal=None):
    ctx = Context(args, BUDGET_LIMIT_USD)
    ctx.plugin_dir = ctx.work_root / "_frozen" / "plugin"
    sha, ctx.tree_sha = ov.export_commit(args.plugin_repo, seal["plugin_commit"] if seal else args.plugin_commit, ctx.plugin_dir)
    if seal and ctx.tree_sha != seal["plugin_tree_sha256"]:
        raise Refused("plugin export differs from the seal")
    return ctx


def guarded(ctx, fn):
    with ov.RunLock(ctx.out):
        try:
            return fn()
        except BudgetStop as exc:
            print("stopped cleanly: %s" % exc)
            return 4
        except bp.ArmStateError as exc:
            print("stopped: %s" % exc, file=sys.stderr)
            return 3


def line_of(res):
    return "%s cost=%.4f worker=%.4f wall=%.0fs report=%s %s%s" % (
        "pass" if res.get("passed") else "FAIL", res["total_cost"], res["worker_cost"], res["wall_s"], res["report_lengths"], res["status"],
        "" if res["valid"] else " INVALID " + ",".join(res["invalid_reasons"]))


def cmd_calibrate(args):
    ctx = setup(args)

    def go():
        costs = []
        for task in TASKS:
            for arm in ARMS:
                d = ctx.out / "calibration" / ("%s__%s" % (task, arm))
                if not (d / "result.json").is_file():
                    res = execute(ctx, "calib__%s__%s" % (task, arm), d, task, arm)
                    print("[calibrate %s %s] %s" % (task, arm, line_of(res)), flush=True)
                costs.append(json.loads((d / "result.json").read_text(encoding="utf-8"))["total_cost"])
        total = ctx.ledger.spent() + ROUNDS * sum(costs)
        print("projected total %.2f USD of %.2f (spent %.2f)" % (total, BUDGET_LIMIT_USD, ctx.ledger.spent()))
        return 5 if total > BUDGET_LIMIT_USD else 0
    return guarded(ctx, go)


def cmd_run(args):
    seal = check_seal(SEAL_PATH, sealed_files(), make_schedule)
    ctx = setup(args, seal)
    cells = [tuple(c) for c in seal["schedule"]]

    def go():
        done = [c for c in cells if (ctx.out / "runs" / ("r%d__%s__%s" % c)).exists()]
        if done and not args.resume:
            raise Refused("%d cells have results; --resume continues with the cells never started" % len(done))
        ran = 0
        for i, cell in enumerate(cells, 1):
            name = "r%d__%s__%s" % cell
            if cell in done or (args.max_runs is not None and ran >= args.max_runs):
                continue
            res = execute(ctx, name, ctx.out / "runs" / name, cell[1], cell[2])
            res["round"] = cell[0]
            (ctx.out / "runs" / name / "result.json").write_text(json.dumps(res, indent=1, sort_keys=True), encoding="utf-8")
            ran += 1
            print("[%d/%d] %s %s spent=%.2f" % (i, len(cells), name, line_of(res), ctx.ledger.spent()), flush=True)
        return 0
    return guarded(ctx, go)


def load_runs(out):
    return [json.loads(f.read_text(encoding="utf-8")) for f in sorted((Path(out) / "runs").glob("*/result.json"))]


def med(values):
    return float(median(values)) if values else float("nan")


def cmd_report(args):
    runs = load_runs(args.out)
    d = decide(runs)
    print("| task | effort | valid | passed | worker USD | total USD | worker output | API calls | wall s | first report ok | false COMPLETED |")
    for task in TASKS + ("all",):
        for arm in ARMS:
            rs = [r for r in runs if r["arm"] == arm and r["valid"] and task in (r["task"], "all")]
            print("| %s | %s | %d | %d | %.4f | %.4f | %.0f | %.1f | %.0f | %d | %d |" % (
                task, arm, len(rs), sum(r["passed"] for r in rs), med([r["worker_cost"] for r in rs]), med([r["total_cost"] for r in rs]),
                med([r["worker_output"] for r in rs]), med([r["worker_calls"] for r in rs]), med([r["wall_s"] for r in rs]),
                sum(1 for r in rs if r["report_problems"][:1] == [None]), sum(r["false_completed"] for r in rs)))
    for arm in ARMS:
        print("lookup correct, %s: %s" % (arm, [r["lookup_correct"] for r in runs if r["arm"] == arm and r["task"] == "lookup" and r["valid"]]))
    for r in runs:
        if not r["valid"]:
            print("invalid %s: %s" % (r["id"], ", ".join(r["invalid_reasons"])))
    print(json.dumps(bp.jsonable(d), indent=1))
    return 0


def add_run_args(p):
    p.add_argument("--work-root", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--spent-before", type=float, default=0.0)
    p.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT_S)
    p.add_argument("--claude", default="claude")
    p.add_argument("--stdlib-root", help="standard library tree that matches the lookup manifest (default: this machine's)")


def parse(argv, commands, seed):
    ap = argparse.ArgumentParser(description="See PROTOCOL.md")
    sub = ap.add_subparsers(dest="command", required=True)
    for name in commands:
        p = sub.add_parser(name)
        if name != "report":
            p.add_argument("--plugin-repo", default=str(REPO))
        if name in ("seal", "calibrate"):
            p.add_argument("--plugin-commit", required=True)
        if name == "seal":
            p.add_argument("--seed", type=int, default=seed)
        elif name in ("calibrate", "run", "judge"):
            add_run_args(p)
        else:
            p.add_argument("--out", required=True)
        if name == "run":
            p.add_argument("--resume", action="store_true")
            p.add_argument("--max-runs", type=int)
    return ap.parse_args(argv)


def dispatch(commands, seed, argv=None):
    args = parse(argv, commands, seed)
    try:
        return commands[args.command](args)
    except Refused as exc:
        print("refused: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(dispatch({"seal": cmd_seal, "calibrate": cmd_calibrate, "run": cmd_run, "report": cmd_report}, DEFAULT_SEED))
