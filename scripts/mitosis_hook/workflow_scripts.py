"""Which agent() calls of a workflow script run on the primary model (agy run_workflow, Claude Code Workflow).

Loaded only for those two tools: `ast` would add about 3 ms to every other hook call.
"""

import ast
import json
import os
import re
import stat
import warnings
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .common import ALLOWED_SUBAGENT_MODELS, lazy_re
from .models import agy_worker_model, model_key


AGENT_CALL_RE = lazy_re(r"\bagent\s*\(")


MODEL_KWARG_RE = lazy_re(r"""\bmodel\s*=\s*(?:["']([^"']*)["']|([A-Za-z_][A-Za-z0-9_.]*))""")


def _agent_call_bodies(script: str) -> List[str]:
    """Return the argument text of every top-level agent(...) call (balanced parens)."""
    bodies = []
    for m in AGENT_CALL_RE.finditer(script):
        depth, i, start = 1, m.end(), m.end()
        while i < len(script) and depth:
            ch = script[i]
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
            i += 1
        bodies.append(script[start : i - 1] if depth == 0 else script[start:])
    return bodies


def _is_agy_worker_model(literal: str) -> bool:
    """The Gemini Helium worker chosen with AGY_MITOSIS_WORKER_MODEL (id or display label)."""
    chosen = agy_worker_model()
    return chosen != "flash" and model_key(literal) == model_key(chosen)


def _workflow_text_violations(script: str) -> List[str]:
    """Text fallback for a script `ast` cannot parse (syntax newer than the hook's Python, or broken)."""
    violations = []
    for n, body in enumerate(_agent_call_bodies(script), 1):
        m = MODEL_KWARG_RE.search(body)
        if not m:
            violations.append(f"agent() call #{n} has no model= argument")
            continue
        literal = m.group(1)
        if literal is not None and not _workflow_model_allowed(literal):
            violations.append(f"agent() call #{n} uses model={literal!r}")
        # A bare identifier (variable) is accepted; it cannot be checked statically.
    return violations


def _workflow_model_allowed(literal: str) -> bool:
    return literal.strip().lower() in ALLOWED_SUBAGENT_MODELS or _is_agy_worker_model(literal)


def _is_agent_ref(node: Any) -> bool:
    """`agent`, or `scope.agent` inside with_budget()."""
    return (isinstance(node, ast.Name) and node.id == "agent") or (isinstance(node, ast.Attribute) and node.attr == "agent")


def _literal_models(node: Any, constants: Dict[str, List[Any]], depth: int = 0) -> List[Optional[str]]:
    """Every literal value a model= expression can take (None for the None literal). Anything else is not checkable."""
    if isinstance(node, ast.Constant) and (node.value is None or isinstance(node.value, str)):
        return [node.value]
    if depth < 4:
        parts: List[Any] = []
        if isinstance(node, ast.NamedExpr):
            parts = [node.value]
        elif isinstance(node, ast.IfExp):
            parts = [node.body, node.orelse]
        elif isinstance(node, ast.BoolOp):
            parts = list(node.values)
        elif isinstance(node, ast.Name):
            parts = constants.get(node.id, [])
        return [value for part in parts for value in _literal_models(part, constants, depth + 1)]
    return []


# Position of `model` in agent(prompt, schema, role, type_name, workspace, model).
_AGENT_MODEL_POSITION = 5


def _collect_constants(target: Any, value: Any, constants: Dict[str, List[Any]]) -> None:
    if isinstance(target, ast.Name):
        constants.setdefault(target.id, []).append(value)
    elif isinstance(target, (ast.Tuple, ast.List)) and isinstance(value, (ast.Tuple, ast.List)) and len(target.elts) == len(value.elts):
        for one, item in zip(target.elts, value.elts):
            _collect_constants(one, item, constants)


def workflow_model_violations(script: str) -> List[str]:
    """agent(...) calls of an agy run_workflow script that would not run on a pinned subagent model."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # an invalid escape in the script must not reach the hook's stderr
            tree = ast.parse(script)  # accepts top-level `await` and `return`, which agy allows
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return _workflow_text_violations(script)
    calls: List[Any] = []
    constants: Dict[str, List[Any]] = {}
    violations: List[Tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                _collect_constants(target, node.value, constants)
        elif isinstance(node, ast.AnnAssign) and node.value is not None or isinstance(node, ast.NamedExpr):
            _collect_constants(node.target, node.value, constants)
        elif isinstance(node, ast.Call):
            if _is_agent_ref(node.func):
                calls.append(node)
            elif isinstance(node.func, ast.Name) and node.func.id in ("parallel", "pipeline"):
                if any(_is_agent_ref(arg) for arg in node.args[1:] + [k.value for k in node.keywords if k.arg == "fn"]):
                    violations.append((node.lineno, f"{node.func.id}(items, agent) on line {node.lineno} sets no model "
                                                    "(use a lambda that passes model=)"))
    for call in calls:
        model = next((k.value for k in call.keywords if k.arg == "model"), None)
        if model is None and len(call.args) > _AGENT_MODEL_POSITION:
            model = call.args[_AGENT_MODEL_POSITION]
        if model is None:
            violations.append((call.lineno, f"agent() call on line {call.lineno} has no model= argument"))
            continue
        bad = [v for v in _literal_models(model, constants) if v is None or not _workflow_model_allowed(v)]
        if bad:
            violations.append((call.lineno, f"agent() call on line {call.lineno} uses model={bad[0]!r}"))
        # Anything that is not a literal is accepted; it cannot be checked statically.
    return [text for _, text in sorted(violations, key=lambda v: v[0])]


# agy reads workflow scripts up to this size.
WORKFLOW_SCRIPT_MAX_BYTES = 1024 * 1024


def read_workflow_script(raw_path: str, bases: List[Any]) -> Tuple[Optional[Path], Optional[str]]:
    """(path, text) of a workflow script file, or (None, None) when there is no readable regular file."""
    try:
        path = Path(os.path.expanduser(raw_path))
        candidates = [path] if path.is_absolute() else [Path(str(base)) / path for base in bases if base]
        for candidate in candidates:
            try:
                info = os.stat(str(candidate))
            except (OSError, ValueError):
                continue
            if not stat.S_ISREG(info.st_mode) or info.st_size > WORKFLOW_SCRIPT_MAX_BYTES:
                return None, None
            with open(str(candidate), "rb") as fh:
                return candidate, fh.read(WORKFLOW_SCRIPT_MAX_BYTES).decode("utf-8-sig", "replace")
    except (OSError, ValueError, RuntimeError):
        pass
    return None, None


def is_saved_workflow(script: Path) -> bool:
    """agy keeps saved workflows in <customization root>/workflows/<name>/, with a workflow.json beside the script."""
    if script.parent.parent.name != "workflows":
        return False
    _, manifest = read_workflow_script(str(script.parent / "workflow.json"), [])
    try:
        return isinstance(json.loads(manifest or ""), dict)
    except ValueError:
        return False


# Built-in Claude Code agents that run on the caller's model when none is given. Any other type may set its own.
_CLAUDE_INHERITING_TYPES = frozenset({"Explore", "Plan", "general-purpose", "claude", "workflow-subagent"})
_JS_SKIP_RE = lazy_re(
    r"//[^\n]*|/\*.*?\*/|'(?:\\.|[^'\\\n])*'|\"(?:\\.|[^\"\\\n])*\"|`(?:\\.|[^`\\])*`",
    re.DOTALL,
)
_JS_AGENT_CALL_RE = lazy_re(r"(?<![\w$.])agent\s*\(")
_JS_MODEL_KEY_RE = lazy_re(r"(?<![\w$.])model\s*(?=[:,}])")
_JS_AGENT_TYPE_RE = lazy_re(r"(?<![\w$.])agentType['\"]?\s*:\s*(?:['\"`]([^'\"`]*)['\"`])?")


def _blank_js_token(m: Any) -> str:
    """Same-length blank: a string keeps its quotes, a comment disappears, a quoted `model` key loses its quotes."""
    text = m.group(0)
    if text[1:-1] == "model" and re.match(r"\s*:", m.string[m.end():]):
        return " model "
    return " " * len(text) if text[0] == "/" else text[0] + " " * (len(text) - 2) + text[-1]


def claude_workflow_unpinned(script: str) -> Tuple[int, int]:
    """(calls without a model, all calls) for the agent() calls of a Claude Code Workflow script.

    A call counts as unpinned only when its options are visible: none at all, or an object literal with no `model`
    and no agent type that may set its own. Options passed as a variable or a spread are left out.
    """
    masked = _JS_SKIP_RE.sub(_blank_js_token, script)
    unpinned = total = 0
    for m in _JS_AGENT_CALL_RE.finditer(masked):
        if re.search(r"\bfunction\s*$", masked[:m.start()]):
            continue
        total += 1
        depth, i, comma = 1, m.end(), None
        while i < len(masked) and depth:
            ch = masked[i]
            if ch in "([{":
                depth += 1
            elif ch in ")]}":
                depth -= 1
            elif ch == "," and depth == 1 and comma is None:
                comma = i
            i += 1
        options = masked[comma + 1:i - 1] if comma is not None else ""
        if options.strip():
            kind = _JS_AGENT_TYPE_RE.search(script[comma + 1:i - 1])
            if (not options.lstrip().startswith("{") or "..." in options or _JS_MODEL_KEY_RE.search(options)
                    or (kind and (kind.group(1) or "").strip() not in _CLAUDE_INHERITING_TYPES)):
                continue
        unpinned += 1
    return unpinned, total
