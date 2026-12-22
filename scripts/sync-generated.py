#!/usr/bin/env python3
"""Regenerate every file derived from spec/ (requires Python 3.11+ for tomllib).

    python3 scripts/sync-generated.py          write all outputs
    python3 scripts/sync-generated.py --check  write nothing, list stale paths, exit 1 if any
"""

import re
import sys
import tomllib
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parent.parent
SPEC = ROOT / "spec"

BEGIN = "<!-- BEGIN GENERATED: report-format -->"
END = "<!-- END GENERATED: report-format -->"
NOTICE_MD = "<!-- Generated from spec/agents/{name}.md and spec/models.toml; edit the spec and run scripts/sync-generated.py. -->"
NOTICE_TOML = (
    "# Generated from spec/ ({src}); edit the spec and run scripts/sync-generated.py.\n"
)

AGENTS_PROMPT_HEAD = """TASK: <single-sentence objective>

RULES:
1. Open `<file_path>`.
2. <one imperative instruction, under 20 words>.
3. Do not change any file outside `<allowed_files>`.
4. Run `<test_command>` to check the result.
5. On failure, write raw output to `<scratch_dir>/<task_id>.log`.
"""

CLAUDE_SCOUT_TOOL_RULE = (
    "Use `Read`, `Grep`, and `Glob`. Read whole files only when the prompt asks for it.\n"
    "   `Bash` is for read-only checks only (`git status`, `git log`, `git diff`, `ls`, `rg`, `wc`, `tail`). "
    "The hook denies any other command, any `>` redirection and any `$(...)`."
)
AGY_SCOUT_TOOL_RULE = (
    "Read files with `read_file` (`view_file` on agy before 1.5), using line ranges for large files, "
    "only at the paths named in the prompt. agy 1.5 and later give the scout no search, directory-listing or shell tool, "
    "so if the lookup needs a path or a search the prompt did not give, stop and report STATUS: BLOCKED "
    "naming what is needed (do not guess paths). Older agy versions that still offer "
    "`find_by_name`/`grep_search`/`list_dir` may use them."
)
CODEX_SCOUT_TOOL_RULE = (
    "Read files with slice bounds when inspecting large files. Shell is for read-only commands only "
    "(`rg`, `ls`, `git status`, `git log`, `git diff`, `wc`, `tail`); never run commands that write, install, or push."
)

CLAUDE_SCOUT_TOOLS = ["Read", "Grep", "Glob", "Bash"]
CLAUDE_WORKER_TOOLS = ["Read", "Write", "Edit", "Grep", "Glob", "Bash", "WebFetch", "WebSearch", "NotebookEdit"]
# agy tool names. agy 1.5.x renamed the file tools and keeps the old names as aliases:
# view_file -> read_file, replace_file_content -> edit_file, write_to_file -> write_file.
# Listing an old name next to its new name fails to build the agent
# ("tool name conflict: multiple tools resolved with name ..."), so only the old
# alias is listed: it resolves on agy 1.5.x and still exists on earlier versions.
# find_by_name, grep_search, list_dir, read_url_content, multi_replace_file_content and
# notebook_edit are retired on 1.5.x and silently dropped; they stay for earlier agy.
# The scout gets no run_command: agy runs no hooks inside subagents, so it could not be held read-only.
AGY_TOOL_ALIASES = {"view_file": "read_file", "replace_file_content": "edit_file", "write_to_file": "write_file"}
AGY_SCOUT_TOOLS = ["send_message", "view_file", "find_by_name", "grep_search", "list_dir"]
AGY_WORKER_TOOLS = [
    "send_message", "view_file", "find_by_name", "grep_search", "list_dir", "read_url_content",
    "search_web", "multi_replace_file_content", "replace_file_content", "write_to_file",
    "run_command", "manage_task", "notebook_edit",
]


def load_toml(path: Path) -> dict:
    with open(path, "rb") as fh:
        return tomllib.load(fh)


def report_lines(report: dict, role: str, zh: bool = False) -> List[str]:
    src = report["zh"][role] if zh else report[role]
    return [
        "STATUS: " + " | ".join(report["status_values"]),
        "FILES_CHANGED: " + src["files_changed"],
        "VERIFICATION: " + src["verification"],
        "NOTES: " + src["notes"],
    ]


def hook_format(report: dict, role: str) -> str:
    return "REPORT FORMAT:\n" + report["hook_lead"] + "\n" + "\n".join(report_lines(report, role))


def fmt_chars(n: int) -> str:
    return "{:,}".format(n)


def render_body(template: str, tier: str, tool_rule: str, report: dict, role: str, fenced: bool,
                scratch_dir: str = "<artifactDirectoryPath>/scratch") -> str:
    block = "\n".join(report_lines(report, role))
    if fenced:
        block = "```\n" + block + "\n```"
    out = template.replace("{{tier}}", tier).replace("{{tool_rule}}", tool_rule).replace("{{scratch_dir}}", scratch_dir)
    out = out.replace("{{report_lead}}", report["agent_lead"].replace(
        "{max_chars}", fmt_chars(int(report[role + "_max_chars"])))).replace("{{report_block}}", block)
    return out


def yaml_list(items: List[str]) -> str:
    return "".join("  - " + i + "\n" for i in items)


def md_agent(name: str, front: str, body: str) -> str:
    return "---\n" + front + "---\n\n" + NOTICE_MD.format(name=name) + "\n\n" + body


def toml_agent(name: str, description: str, model: str, effort: str, body: str, src: str) -> str:
    if "'''" in body:
        raise SystemExit("agent body must not contain triple single quotes")
    return (
        NOTICE_TOML.format(src=src)
        + 'name = "' + name + '"\n'
        + 'description = "' + description + '"\n'
        + 'model = "' + model + '"\n'
        + 'model_reasoning_effort = "' + effort + '"\n'
        + "developer_instructions = '''\n" + body.rstrip("\n") + "\n'''\n"
    )


def build_agent_outputs(models: dict, report: dict) -> Dict[str, str]:
    out: Dict[str, str] = {}
    tpl = {
        "scout": (SPEC / "agents" / "flash-lite-scout.md").read_text(encoding="utf-8"),
        "worker": (SPEC / "agents" / "flash-worker.md").read_text(encoding="utf-8"),
    }
    cl, cx, ag = models["claude"], models["codex"], models["agy"]

    # Claude Code
    cs = render_body(tpl["scout"], cl["scout"]["model"], CLAUDE_SCOUT_TOOL_RULE, report, "scout", True)
    cw = render_body(tpl["worker"], cl["worker"]["model"], "", report, "worker", True)
    cs_front = (
        "name: flash-lite-scout\n"
        "description: Fast read-only reconnaissance subagent pinned to the " + cl["scout"]["model"] + " model tier for single-hop "
        "file/symbol lookups, grep/glob searches, git/log checks, and single-file inspection. No web access, no edits.\n"
        "model: " + cl["scout"]["model"] + "\ncolor: cyan\ntools:\n" + yaml_list(CLAUDE_SCOUT_TOOLS)
    )
    cw_front = (
        "name: flash-worker\n"
        "description: Execution and research subagent pinned to the " + cl["worker"]["model"] + " model tier for multi-file "
        "codebase research, web/documentation synthesis, writing and running tests, and scoped code edits or debugging "
        "within an explicit file allowlist.\n"
        "model: " + cl["worker"]["model"] + "\ncolor: green\ntools:\n" + yaml_list(CLAUDE_WORKER_TOOLS)
    )
    out["claude-agents/flash-lite-scout.md"] = md_agent("flash-lite-scout", cs_front, cs)
    out["claude-agents/flash-worker.md"] = md_agent("flash-worker", cw_front, cw)

    # agy
    asb = render_body(tpl["scout"], ag["scout"]["model"], AGY_SCOUT_TOOL_RULE, report, "scout", True)
    awb = render_body(tpl["worker"], ag["worker"]["model"], "", report, "worker", True)
    as_front = (
        "name: flash-lite-scout\n"
        "description: Fast read-only subagent pinned to the " + ag["scout"]["model"] + " model tier for single-hop "
        "file/symbol lookups, grep/glob searches, git/log checks and single-file inspection. No web access, no writes.\n"
        "model: " + ag["scout"]["model"] + "\nsubagent: true\ntools:\n" + yaml_list(AGY_SCOUT_TOOLS)
        + "inheritCustomizations: false\ninheritMcp: false\n"
    )
    aw_front = (
        "name: flash-worker\n"
        "description: Execution subagent pinned to the " + ag["worker"]["model"] + " model tier for multi-file codebase "
        "research, web/documentation synthesis, writing and running tests, and scoped code edits or debugging within an "
        "explicit file allowlist.\n"
        "model: " + ag["worker"]["model"] + "\nsubagent: true\ntools:\n" + yaml_list(AGY_WORKER_TOOLS)
        + "inheritCustomizations: false\ninheritMcp: true\n"
    )
    out["agents/flash-lite-scout/agent.md"] = md_agent("flash-lite-scout", as_front, asb)
    out["agents/flash-worker/agent.md"] = md_agent("flash-worker", aw_front, awb)
    # Same worker without a fixed model: agy lets an agent definition's `model` win over invoke_subagent's
    # `Model` (agy 1.6.1), so AGY_MITOSIS_WORKER_MODEL needs a definition that leaves the model to the hook.
    awh_front = (
        "name: flash-worker-helium\n"
        "description: The flash-worker execution subagent without a fixed model, used only when "
        "AGY_MITOSIS_WORKER_MODEL selects a Gemini Helium level; the Mitosis hook routes workers here and writes "
        "the model. Choose flash-worker instead.\n"
        "subagent: true\ntools:\n" + yaml_list(AGY_WORKER_TOOLS)
        + "inheritCustomizations: false\ninheritMcp: true\n"
    )
    out["agents/flash-worker-helium/agent.md"] = md_agent("flash-worker-helium", awh_front, awb)

    # Codex (unfenced report block)
    xs = render_body(tpl["scout"], cx["scout"]["model"], CODEX_SCOUT_TOOL_RULE, report, "scout", False)
    xw = render_body(tpl["worker"], cx["worker"]["model"], "", report, "worker", False, "<workspace>/scratch")
    xs_desc = (
        "Fast read-only reconnaissance subagent (" + cx["scout"]["model"] + ", " + cx["scout"]["effort"]
        + " reasoning effort) for single-hop file/symbol lookups, grep/glob searches, git/log checks, "
        "and single-file inspection. Never edits files."
    )
    xw_desc = (
        "Execution and testing subagent (" + cx["worker"]["model"] + ", " + cx["worker"]["effort"]
        + " reasoning effort) for multi-file codebase research, writing and running tests, "
        "and scoped code edits within an explicit file allowlist."
    )
    for fname, name in (("flash-lite-scout", "flash-lite-scout"), ("explorer", "explorer")):
        out["codex-agents/" + fname + ".toml"] = toml_agent(
            name, xs_desc, cx["scout"]["model"], cx["scout"]["effort"], xs, "spec/agents/flash-lite-scout.md")
    for fname, name in (("flash-worker", "flash-worker"), ("worker", "worker")):
        out["codex-agents/" + fname + ".toml"] = toml_agent(
            name, xw_desc, cx["worker"]["model"], cx["worker"]["effort"], xw, "spec/agents/flash-worker.md")

    # Codex profiles
    for role, cmd, what in (("scout", "<read-only lookup task>", "scout"), ("worker", "<scoped edit / test task>", "worker")):
        p = cx[role]
        out["codex-config/mitosis-" + role + ".config.toml"] = (
            "# Mitosis Orchestrator " + what + " profile for OpenAI Codex CLI (>= 0.134).\n"
            "# Usage: codex exec --profile mitosis-" + role + ' "' + cmd + '"\n'
            "# Installed to $CODEX_HOME/mitosis-" + role + ".config.toml by scripts/setup-codex.py.\n"
            "# Generated from spec/models.toml; edit the spec and run scripts/sync-generated.py.\n"
            'model = "' + p["model"] + '"\n'
            'model_reasoning_effort = "' + p["effort"] + '"\n'
            'sandbox_mode = "' + p["sandbox"] + '"\n'
        )
    return out


def build_module(models: dict, report: dict, compat: dict) -> str:
    cl, cx, ag = models["claude"], models["codex"], models["agy"]
    prices = {k: tuple(float(x) for x in v) for k, v in sorted(models["prices"].items())}
    aliases = dict(sorted(models["price_aliases"].items()))
    items = [
        ("DEFAULT_CLAUDE_PRIMARY_MODEL", cl["primary"]),
        ("DEFAULT_CLAUDE_SCOUT_MODEL", cl["scout"]["model"]),
        ("DEFAULT_CLAUDE_WORKER_MODEL", cl["worker"]["model"]),
        ("DEFAULT_CLAUDE_SCOUT_EFFORT", cl["scout"]["effort"]),
        ("DEFAULT_CLAUDE_WORKER_EFFORT", cl["worker"]["effort"]),
        ("DEFAULT_CODEX_PRIMARY_MODEL", cx["primary"]),
        ("DEFAULT_CODEX_SCOUT_MODEL", cx["scout"]["model"]),
        ("DEFAULT_CODEX_WORKER_MODEL", cx["worker"]["model"]),
        ("DEFAULT_CODEX_SCOUT_EFFORT", cx["scout"]["effort"]),
        ("DEFAULT_CODEX_WORKER_EFFORT", cx["worker"]["effort"]),
        ("DEFAULT_PRIMARY_MODEL", ag["primary"]),
        ("AGY_SCOUT_MODEL", ag["scout"]["model"]),
        ("AGY_WORKER_MODEL", ag["worker"]["model"]),
        ("PRICES", prices),
        ("PRICE_ALIASES", aliases),
        ("CACHE_1H_WRITE_MULTIPLIER", float(models["cache"]["one_hour_write_multiplier"])),
        ("FAST_MODE_MULTIPLIER", float(models["fast"]["multiplier"])),
        ("LONG_CONTEXT", {k: (int(v[0]), float(v[1])) for k, v in sorted(models["long_context"].items())}),
        ("REPORT_HEADERS", tuple(report["headers"])),
        ("REPORT_STATUS_VALUES", tuple(report["status_values"])),
        ("REPORT_SCOUT_MAX_CHARS", int(report["scout_max_chars"])),
        ("REPORT_WORKER_MAX_CHARS", int(report["worker_max_chars"])),
        ("REPORT_MAX_CHARS", int(report["scout_max_chars"])),  # alias of the scout limit
        ("REPORT_MAX_BULLETS", int(report["max_bullets"])),
        ("REPORT_FORMAT_SCOUT", hook_format(report, "scout")),
        ("REPORT_FORMAT_WORKER", hook_format(report, "worker")),
        ("REPORT_BLOCK_REASON", report["block_reason"]),
        ("COMPAT", {k: {f: compat[k][f] for f in ("verified", "verified_on", "method", "note", "fixtures") if f in compat[k]}
                    for k in ("claude", "codex", "agy")}),
    ]
    lines = ["# Generated by scripts/sync-generated.py from spec/. Do not edit.", ""]
    for name, value in items:
        if isinstance(value, dict):
            lines.append(name + " = {")
            for k, v in value.items():
                lines.append("    " + repr(k) + ": " + repr(v) + ",")
            lines.append("}")
        else:
            lines.append(name + " = " + repr(value))
    return "\n".join(lines) + "\n"


def with_region(text: str, block: str, fence_start: str, name: str = "report-format",
                insert_before: str = "") -> str:
    """Replace the marked region. If absent: with insert_before, put the region (and a blank line) before the
    first line starting with it; otherwise wrap the first fence that begins with fence_start."""
    begin = "<!-- BEGIN GENERATED: " + name + " -->"
    end = "<!-- END GENERATED: " + name + " -->"
    region = begin + "\n" + block + "\n" + end
    if begin in text and end in text:
        head, rest = text.split(begin, 1)
        _, tail = rest.split(end, 1)
        return head + region + tail
    if insert_before:
        m = re.search(r"^" + re.escape(insert_before), text, re.M)
        if not m:
            raise SystemExit("cannot find anchor %r for region %s" % (insert_before, name))
        return text[:m.start()] + region + "\n\n" + text[m.start():]
    m = re.search(r"^```markdown\n" + re.escape(fence_start) + r".*?^```$", text, re.S | re.M)
    if not m:
        raise SystemExit("cannot find report block to wrap (fence starting with %r)" % fence_start)
    return text[:m.start()] + region + text[m.end():]


COMPAT_ANCHOR = {"README.md": "### 1. Google Antigravity", "README.zh-TW.md": "### 平台一："}


def compat_block(compat: dict, zh: bool) -> str:
    names = (("claude", "Claude Code"), ("codex", "Codex CLI"), ("agy", "agy"))
    if zh:
        lines = ["### 已驗證的 CLI 版本", "",
                 "下表是本外掛版本實際驗證過的 CLI 版本。你的 CLI 較新只表示尚未驗證，不代表壞掉；`mitosis-doctor` 會以資訊列 `<platform>.cli_verified` 顯示，且不影響結束碼。",
                 "", "| 平台 | 已驗證版本 | 驗證日期 | 方式 |", "| --- | --- | --- | --- |"]
    else:
        lines = ["### Verified CLI versions", "",
                 "The CLI versions this plugin release was actually verified on. A newer CLI is unverified, not broken; `mitosis-doctor` shows it in an info row `<platform>.cli_verified` that never changes the exit code.",
                 "", "| Platform | Verified version | Verified on | Method |", "| --- | --- | --- | --- |"]
    notes = []
    for key, label in names:
        e = compat[key]
        method = e.get("method_zh", e["method"]) if zh else e["method"]
        lines.append("| %s | %s | %s | %s |" % (label, e["verified"], e["verified_on"], method))
        note = (e.get("note_zh") or e.get("note")) if zh else e.get("note")
        if note:
            notes.append("- %s：%s" % (label, note) if zh else "- %s: %s" % (label, note))
    if notes:
        lines += [""] + notes
    return "\n".join(lines)


def build_doc_outputs(report: dict, compat: dict) -> Dict[str, str]:
    out: Dict[str, str] = {}
    agents_block = (
        "```markdown\n" + AGENTS_PROMPT_HEAD + "\n" + hook_format(report, "worker") + "\n```"
    )
    en_block = "```markdown\n" + "\n".join(report_lines(report, "worker")) + "\n```"
    zh_block = "```markdown\n" + "\n".join(report_lines(report, "worker", zh=True)) + "\n```"
    for rel, block, start in (
        ("rules/AGENTS.md", agents_block, "TASK:"),
        ("README.md", en_block, "STATUS:"),
        ("README.zh-TW.md", zh_block, "STATUS:"),
    ):
        text = (ROOT / rel).read_text(encoding="utf-8")
        text = with_region(text, block, start)
        if rel in COMPAT_ANCHOR:
            text = with_region(text, compat_block(compat, rel.endswith("zh-TW.md")), "", "compat", COMPAT_ANCHOR[rel])
        out[rel] = text
    out[".agents/skills/orchestrate/SKILL.md"] = (ROOT / "skills/orchestrate/SKILL.md").read_text(encoding="utf-8")
    return out


def build_all() -> Dict[str, str]:
    models = load_toml(SPEC / "models.toml")
    report = load_toml(SPEC / "report.toml")
    compat = load_toml(SPEC / "compat.toml")
    out = build_agent_outputs(models, report)
    out["scripts/mitosis_generated.py"] = build_module(models, report, compat)
    out.update(build_doc_outputs(report, compat))
    return out


def main(argv: List[str]) -> int:
    check = "--check" in argv
    stale = []
    for rel, content in sorted(build_all().items()):
        path = ROOT / rel
        current = path.read_text(encoding="utf-8") if path.exists() else None
        if current == content:
            continue
        stale.append(rel)
        if not check:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
    if check:
        for rel in stale:
            print("out of date: " + rel)
        if stale:
            print("run: python3 scripts/sync-generated.py")
        return 1 if stale else 0
    for rel in stale:
        print("wrote " + rel)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
