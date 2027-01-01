"""Claude Code Task/Agent handling."""

import copy
import re
from typing import Any, Dict, List, Optional, Tuple

from ..common import (
    CLAUDE_BUILTIN_AGENT_TYPES,
    CLAUDE_EFFORT_LEVELS,
    CLAUDE_PLUGIN_PREFIX,
    CLAUDE_SUBAGENT_MODELS,
    Decision,
    SCOUT_TYPE,
    WORKER_TYPE,
    _allow,
    _deny,
    _get,
    _get_env,
    _no_opinion,
    is_claude_code_payload,
    is_codex_hook_payload,
)
from .. import heartbeat
from ..guards import _iter_strings
from ..models import _delegation_hint, claude_tier_effort, claude_tier_model
from .codex import _codex_agent_key, _is_opaque_message
from ..report import (
    report_block_reason,
    _append_report_format_enabled,
    append_report_format,
    prompt_has_report_format,
    _report_problem,
    store_report_problem,
)
from ..pin_verify import claude_handback_report, claude_transcript_models, record_pin_verdict, record_resolved_model_verdict
from ..routing import (EXECUTION_RE, NUMBERED_RULE_RE, _blank_run_objects, decide_subagent, find_heavy,
                       find_lite, find_mutation, find_polite_request, find_run_command, find_run_directive, find_run_task,
                       find_shell_mutation, needs_web)
from ..state import (
    apply_escalation,
    escalation_for_record,
    report_failure_status,
    start_escalation,
    _peek_state,
    _record_routing,
    _record_tier,
    load_state,
    save_state,
    sync_subagents,
)


CLAUDE_AGENT_ID_RE = re.compile(r"agentId\"?\s*[:=]\s*\"?([0-9a-f]{8,})", re.IGNORECASE)


def _claude_subagent_in_scope(subagent_type: str) -> Tuple[bool, str]:
    """Return (in_scope, reason). Only this plugin's own agent types and untyped calls are pinned."""
    raw = (subagent_type or "").strip()
    if not raw:
        return True, "untyped Agent call"
    prefix, bare = "", raw.lower()
    if ":" in bare:
        prefix, bare = bare.split(":", 1)
        prefix, bare = prefix.strip(), bare.strip()
    if bare in (WORKER_TYPE, SCOUT_TYPE) and prefix in ("", CLAUDE_PLUGIN_PREFIX):
        return True, f"{bare} type"
    if prefix and prefix != CLAUDE_PLUGIN_PREFIX:
        return False, f"agent '{raw}' belongs to plugin '{prefix}'"
    if bare in CLAUDE_BUILTIN_AGENT_TYPES:
        return False, f"built-in agent type '{raw}'"
    return False, f"unknown agent type '{raw}' left untouched"


def _pin_builtins_mode() -> str:
    """CLAUDE_MITOSIS_PIN_BUILTINS: '1' = "all" (Explore always scout, general-purpose pinned), '0' = "off",
    unset/empty/anything else = "tiered" (Explore routed by prompt, everything else untouched)."""
    value = (_get_env("CLAUDE_MITOSIS_PIN_BUILTINS", default="") or "").strip()
    return "all" if value == "1" else ("off" if value == "0" else "tiered")


def _pin_builtins_enabled() -> bool:
    """CLAUDE_MITOSIS_PIN_BUILTINS=1: the full opt-in (Explore always scout, general-purpose pinned)."""
    return _pin_builtins_mode() == "all"


def _pinnable_builtin(subagent_type: str) -> str:
    """'explore' or 'general-purpose' for an unprefixed built-in type the current mode pins, else ''."""
    bare = (subagent_type or "").strip().lower()
    mode = _pin_builtins_mode()
    if bare == "explore" and mode in ("all", "tiered"):
        return bare
    if bare == "general-purpose" and mode == "all":
        return bare
    return ""


def _passthrough_tier(subagent_type: str, model_req: str) -> str:
    bare = subagent_type.split(":")[-1].strip().lower()
    if bare == SCOUT_TYPE:
        return "flash_lite"
    if bare == WORKER_TYPE:
        return "flash"
    if model_req in ("haiku", "flash_lite"):
        return "flash_lite"
    return "flash"


def _handle_claude_task_or_agent(payload: Dict[str, Any], tool_name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    prompt = str(args.get("prompt") or "").strip()
    if not prompt:
        return _deny(f"{tool_name} prompt cannot be empty.", payload)

    subagent_type = str(args.get("subagent_type") or args.get("subagentType") or "").strip()
    description = str(args.get("description") or args.get("role") or "").strip()
    isolation = str(args.get("isolation") or args.get("workspace") or "inherit").strip().lower()
    workspace = "branch" if isolation == "worktree" else isolation
    model_req = str(args.get("model") or "inherit").strip().lower()

    def _passthrough(reason: str) -> Dict[str, Any]:
        # Still track worktree spawns so the Stop reminder can nag about live branches.
        if workspace == "branch":
            state = load_state(payload)
            state.setdefault("pending_spawns", []).append({
                "role": description or subagent_type or tool_name.lower(),
                "type": subagent_type,
                "model": model_req,
                "tier": _passthrough_tier(subagent_type, model_req),
                "workspace": workspace,
                "active_branch": True,
            })
            save_state(payload, state)
        return _allow(f"Mitosis Orchestrator: {reason}; not pinned.", payload=payload)

    if _get_env("CLAUDE_MITOSIS_PIN_SUBAGENTS", default="1") == "0":
        return _passthrough("subagent pinning disabled (CLAUDE_MITOSIS_PIN_SUBAGENTS=0)")

    builtin = _pinnable_builtin(subagent_type)
    if builtin:
        if model_req in CLAUDE_SUBAGENT_MODELS or (builtin == "explore" and model_req not in ("", "inherit")):
            return _passthrough(f"explicit model '{model_req}' honoured")
        if builtin == "explore":
            if _pin_builtins_mode() == "tiered":
                tiered = _pin_explore_tiered(payload, args, description, workspace, prompt)
                if tiered is None:
                    return _passthrough("built-in Explore routed to the primary tier (CLAUDE_MITOSIS_PIN_BUILTINS=0 disables tiered pinning)")
                return tiered
            return _pin_explore(payload, tool_name, args, description, workspace, prompt)
    else:
        in_scope, scope_reason = _claude_subagent_in_scope(subagent_type)
        if not in_scope:
            return _passthrough(scope_reason)

        # Untyped call with an explicit, valid Claude model: honour the caller's choice.
        if not subagent_type and model_req in CLAUDE_SUBAGENT_MODELS:
            return _passthrough(f"explicit model '{model_req}' honoured")

    # A pinned general-purpose call is routed, recorded and escalated exactly like an untyped one.
    routed_type = "" if builtin else subagent_type

    prefix = ""
    bare_type = routed_type
    if ":" in bare_type:
        prefix_part, bare_type = bare_type.split(":", 1)
        prefix = f"{prefix_part}:"
        bare_type = bare_type.strip()

    # Map Claude Code model strings for classification
    internal_model = "flash_lite" if model_req in ("haiku", "flash_lite") else ("flash" if model_req in ("sonnet", "flash") else model_req)

    item = {
        "TypeName": routed_type,
        "Role": description,
        "Prompt": prompt,
        "Workspace": workspace,
        "Model": internal_model,
    }

    decision = decide_subagent(item)
    target_tier, type_override, reason = decision.tier, decision.type_override, decision.reason
    # Failure escalation: runs under the state lock, after any judge/network call in decide_subagent.
    state = load_state(payload)
    decision, esc_info = apply_escalation(state, decision, "claude", payload)
    target_tier, type_override, reason = decision.tier, decision.type_override, decision.reason
    if esc_info and esc_info["mode"] == "flash" and bare_type.strip().lower() == SCOUT_TYPE:
        type_override = WORKER_TYPE  # untyped calls stay untyped (model + effort only)
    claude_model = esc_info["model"] if esc_info and esc_info["mode"] == "primary" else claude_tier_model(target_tier)

    updated_input = copy.deepcopy(args)
    updated_input["model"] = claude_model
    # Effort: honour an explicit, valid caller value; otherwise pin per tier
    # (scouts low, workers medium) unless CLAUDE_MITOSIS_PIN_EFFORT=0.
    caller_effort = str(args.get("effort") or "").strip().lower()
    if caller_effort in CLAUDE_EFFORT_LEVELS:
        claude_effort: Optional[str] = caller_effort
        effort_note = f"effort {caller_effort} (caller)"
    else:
        claude_effort = claude_tier_effort(target_tier)
        if claude_effort:
            updated_input["effort"] = claude_effort
            effort_note = f"effort {claude_effort}"
        else:
            if caller_effort:
                updated_input.pop("effort", None)  # drop an invalid caller value
            effort_note = "effort unpinned"
    if type_override:
        if prefix and not type_override.startswith(prefix):
            type_override = f"{prefix}{type_override}"
        if "subagentType" in updated_input and "subagent_type" not in updated_input:
            updated_input["subagentType"] = type_override
        else:
            updated_input["subagent_type"] = type_override

    if _append_report_format_enabled() and not prompt_has_report_format(prompt):
        updated_input["prompt"] = append_report_format(prompt, target_tier)
        effort_note += ", REPORT FORMAT appended"

    target_type = type_override or routed_type
    _record_routing(payload, decision, claude_model, updated_input.get("effort") or claude_effort, "claude",
                    target_type or (SCOUT_TYPE if target_tier == "flash_lite" else WORKER_TYPE))
    spawns = [{
        "role": description or target_type or tool_name.lower(),
        "type": target_type,
        "model": target_tier,
        "tier": target_tier,
        "pinned_model": claude_model,
        "workspace": workspace,
        "active_branch": workspace == "branch",
    }]
    if builtin:
        spawns[0]["builtin"] = builtin
    if esc_info:
        spawns[0]["escalated"] = True
    state.setdefault("pending_spawns", []).extend(spawns)
    save_state(payload, state)

    reason_msg = f"Mitosis Orchestrator pinned subagent model: {claude_model}, {effort_note} ({reason})"
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "allow",
            "permissionDecisionReason": reason_msg,
            "updatedInput": updated_input,
        }
    }


def _explore_pin(payload: Dict[str, Any], args: Dict[str, Any], description: str, workspace: str,
                 tier: str, rule: str, reason: str) -> Dict[str, Any]:
    """Pin the built-in Explore to a tier's model and effort and record it for pin verification and stop pairing.

    Deliberately skips apply_escalation (an armed escalation must survive) and the REPORT FORMAT
    (the report contract is not enforced for built-ins).
    """
    claude_model = claude_tier_model(tier)
    updated_input = copy.deepcopy(args)
    updated_input["model"] = claude_model
    caller_effort = str(args.get("effort") or "").strip().lower()
    if caller_effort in CLAUDE_EFFORT_LEVELS:
        effort: Optional[str] = caller_effort
        effort_note = f"effort {caller_effort} (caller)"
    else:
        effort = claude_tier_effort(tier)
        if effort:
            updated_input["effort"] = effort
            effort_note = f"effort {effort}"
        else:
            if caller_effort:
                updated_input.pop("effort", None)
            effort_note = "effort unpinned"
    decision = Decision(tier, None, effort, 1.0, "rule", rule, reason)
    _record_routing(payload, decision, claude_model, effort, "claude", "Explore")
    state = load_state(payload)
    state.setdefault("pending_spawns", []).append({
        "role": description or "Explore",
        "type": str(args.get("subagent_type") or args.get("subagentType") or "Explore").strip(),
        "model": tier,
        "tier": tier,
        "pinned_model": claude_model,
        "workspace": workspace,
        "active_branch": workspace == "branch",
        "builtin": "explore",
    })
    save_state(payload, state)
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "allow",
            "permissionDecisionReason": f"Mitosis Orchestrator pinned built-in Explore: {claude_model}, {effort_note} ({reason})",
            "updatedInput": updated_input,
        }
    }


def _pin_explore(payload: Dict[str, Any], tool_name: str, args: Dict[str, Any], description: str,
                 workspace: str, prompt: str) -> Dict[str, Any]:
    """CLAUDE_MITOSIS_PIN_BUILTINS=1: pin the built-in Explore agent to the scout model and effort."""
    return _explore_pin(payload, args, description, workspace, "flash_lite", "builtin-pin",
                        "built-in Explore pinned (CLAUDE_MITOSIS_PIN_BUILTINS=1)")


# An Explore prompt that asks for judgment rather than a lookup. Explore replaces a subagent that would otherwise
# inherit the primary model, so analysis stays on the worker model even when the router calls it read-only.
_EXPLORE_ANALYSIS_RE = re.compile(
    r"\b(?:why|explain\w*|summar(?:y|i[sz]e\w*)|review\w*|audit\w*|compar(?:e|es|ed|ing|ison)|assess\w*|"
    r"analy[sz]\w*|evaluat\w*|judge\w*|correct(?:ly|ness)?|race(?:s|d)?|root[- ]cause|architecture|design|"
    r"secur\w*|vulnerab\w*|investigat\w*|diagnos\w*|trade-?offs?|reason(?:s|ing)?|how\s+(?:\S+\s+){0,6}?works?|"
    r"how\s+(?:do|does|did|is|are|was|were|can|should|would))\b|"
    r"為什麼|为什么|為何|为何|說明|说明|解釋|解释|架構|架构|審查|审查|評估|评估|分析|比較|比较|安全|原因|根因|摘要|總結|总结|"
    r"正確|正确|合理|怎麼|怎么|如何|設計|设计",
    re.IGNORECASE)


# Rules that send a prompt to flash because it "would edit". Explore has no Edit or Write tools, so on a short
# read-only brief the matched word usually names the subject ("find where `add` is defined"), not the task.
# Only "mutation" is relaxed: trailing-imperative, scout-imperative and polite-request fire on an action clause
# ("Task: clear it.", "Could you add ..."), which is a real request, so those stay on the worker model.
_EXPLORE_EDIT_RULES = frozenset({"mutation"})
_CLAUSE_SPLIT_RE = re.compile(r"[.?!;:\n,，。；：！？]+")
_LEAD_FILLER_RE = re.compile(
    r"^\W*(?:(?:and|then|also|please|pls|just|so|next|after that|afterwards|finally|to|you should|you must|you need to|"
    r"if so|if not|if yes|if it(?:'s| is)|otherwise|如果是|若是|如果有|若有|如果不是|是的話|是的话|否則|否则|就|則|则|"
    r"(?:could|can|would|will)\s+you|i\s+(?:need|want)\s+you\s+to|go ahead and|let's|lets|"
    r"並|并|然後|然后|再|請|请|順便|顺便|幫我|帮我)\s*)*", re.IGNORECASE)


def _imperative_mutation(text: str) -> bool:
    """A mutation verb that opens its clause ("Fix X", "then rewrite Y") is a command, not a subject."""
    for clause in _CLAUSE_SPLIT_RE.split(text):
        stripped = _LEAD_FILLER_RE.sub("", clause)
        hit = find_mutation(stripped)
        if hit and stripped.lower().startswith(hit.lower()):
            return True
        # "Find the flag and disable it", "找到後關掉": a mutation verb joined to a lookup is a second command.
        if hit and re.search(r"(?:\b(?:and|then|also)\s+|然後|然后|並且|并且|並|并|再|後|后)\s*" + re.escape(hit.split()[-1]),
                             stripped, re.IGNORECASE):
            return True
    return False
_EXPLORE_LOOKUP_MAX = 600


def _explore_lookup_only(description: str, prompt: str) -> bool:
    """A short Explore brief with no web, analysis, heavy or execution signal: the edit word is only a subject."""
    text = f"{description}\n{prompt}"
    if len(text) > _EXPLORE_LOOKUP_MAX:
        return False
    if needs_web(text) or _EXPLORE_ANALYSIS_RE.search(text) or _imperative_mutation(text):
        return False
    blanked = _blank_run_objects(text)
    if (find_heavy(text, find_lite(text) is not None) or EXECUTION_RE.search(blanked) or find_run_directive(text)
            or find_run_command(text) or find_run_task(text) or find_shell_mutation(text) or find_polite_request(text)):
        return False
    return True


def explore_tier(description: str, prompt: str, workspace: str = "") -> Optional[Tuple[str, str]]:
    """(tier, rule) for a built-in Explore call routed by prompt, or None when the router picks neither tier.

    Pure: no state, no payload. The routing eval scores Explore cases through this function.
    """
    decision = decide_subagent({"TypeName": "", "Role": description, "Prompt": prompt,
                                "Workspace": workspace, "Model": "inherit"})
    if decision.tier not in ("flash_lite", "flash"):
        return None
    tier, rule = decision.tier, "builtin-pin-tiered"
    if tier == "flash_lite" and needs_web(f"{description}\n{prompt}"):
        # Explore has web tools, so the router leaves short web lookups on the scout tier. Web research and
        # fact-checking quality was never measured on the scout model: keep it on the worker model.
        tier, rule = "flash", "builtin-pin-tiered-web"
    elif tier == "flash_lite" and _EXPLORE_ANALYSIS_RE.search(f"{description}\n{prompt}"):
        tier, rule = "flash", "builtin-pin-tiered-analysis"
    elif (tier == "flash" and decision.rule in _EXPLORE_EDIT_RULES and "prompt declares read-only" in decision.reason
          and _explore_lookup_only(description, prompt)):
        # Only when the brief itself says read-only: an undeclared "find X and remove it" stays on the worker.
        tier, rule = "flash_lite", "builtin-pin-tiered-lookup"
    return tier, rule


def _pin_explore_tiered(payload: Dict[str, Any], args: Dict[str, Any], description: str, workspace: str,
                        prompt: str) -> Optional[Dict[str, Any]]:
    """Default mode: route the built-in Explore by prompt. None when the router picks neither scout nor worker."""
    routed = explore_tier(description, prompt, workspace)
    if routed is None:
        return None
    tier, rule = routed
    reason = f"built-in Explore routed to tier {tier} by prompt (CLAUDE_MITOSIS_PIN_BUILTINS=0 disables)"
    return _explore_pin(payload, args, description, workspace, tier, rule, reason)


def _handle_claude_workflow(payload: Dict[str, Any], args: Dict[str, Any]) -> Dict[str, Any]:
    """Advice for a Workflow script whose agent() calls set no model and so run on the primary model.

    Never a permission decision (the user's approval prompt stays) and never a rewrite: leaving the model out is
    Claude Code's own default. A resumed run is left alone, since changing its calls would drop its cache.
    """
    if (_get_env("CLAUDE_MITOSIS_WORKFLOW_ADVICE", default="") or "").strip() == "0" or _get(args, "resumeFromRunId"):
        return {}
    from ..workflow_scripts import claude_workflow_unpinned, read_workflow_script

    script = _get(args, "script")
    if not (isinstance(script, str) and script.strip()):
        path = _get(args, "scriptPath")
        script = read_workflow_script(path.strip(), [payload.get("cwd")])[1] if isinstance(path, str) and path.strip() else None
    if not script:
        return {}
    unpinned, total = claude_workflow_unpinned(script)
    if not unpinned:
        return {}
    model = str(payload.get("model") or "").strip()
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": (
        f"[Mitosis Orchestrator] Note, not a block: {unpinned} of {total} agent() call(s) in this workflow script set no "
        f"model, so they run on the primary model{f' ({model})' if model else ''}. In later scripts, pass "
        f"model: '{claude_tier_model('flash_lite')}' for lookups and model: '{claude_tier_model('flash')}' for edits, tests "
        "and research, and keep the primary model for stages that need its judgment. "
        "CLAUDE_MITOSIS_WORKFLOW_ADVICE=0 turns this note off."
    )}}


def _handle_agent_message(payload: Dict[str, Any], tool_name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    """Guard follow-up messages (SendMessage, send_message, followup_task) sent to a scout."""
    hook_protocol = is_claude_code_payload(payload) or is_codex_hook_payload(payload)
    # Codex keys agents by task path ("target": "probe" or "/root/probe"); Claude and agy by id.
    recipient = _codex_agent_key(_get(args, "Recipient", "recipient", "target", "task_name", "to", "To", default=""))
    message = str(_get(args, "Message", "message", default=""))
    tool_label = {"SendMessage": "SendMessage.message", "followup_task": "followup_task.message"}.get(
        tool_name, "send_message.message" if hook_protocol else "send_message.Message")

    def deny(reason: str) -> Dict[str, Any]:
        return _deny(reason, payload) if hook_protocol else {"decision": "deny", "reason": reason}

    def allow() -> Dict[str, Any]:
        return _no_opinion(payload) if hook_protocol else {"decision": "allow"}

    if not message.strip():
        return deny(f"{tool_label} cannot be empty.")

    # followup_task starts a new turn on the recipient, so it is routed like a fresh task.
    # Classify before load_state: the judge may be called over HTTP and the lock must not be held.
    followup: Optional[Decision] = None
    if tool_name == "followup_task" and not _is_opaque_message(message):
        peek = _peek_state(payload).get("subagents", {}).get(recipient)
        if peek and _record_tier(peek) == "flash_lite":
            followup = decide_subagent({"Prompt": message, "Role": "", "Workspace": "inherit", "TypeName": ""})

    state = load_state(payload)
    sync_subagents(payload, state)
    save_state(payload, state)

    info = state.get("subagents", {}).get(recipient)
    if not info or _record_tier(info) != "flash_lite":
        return allow()

    scout = f"Recipient '{recipient}' is a flash_lite '{info.get('type') or SCOUT_TYPE}' subagent"
    if _is_opaque_message(message):
        return deny(
            f"{scout}. Codex hides {tool_name} text from hooks, so it cannot be checked for code "
            f"changes: scouts take one lookup each. Spawn a new {_delegation_hint(payload, 'flash_lite')} "
            f"for another lookup, or use {_delegation_hint(payload, 'flash')} for changes or multi-step work."
        )

    mutation = find_mutation(message)
    rule_count = len(NUMBERED_RULE_RE.findall(message))
    if mutation or rule_count > 3:
        why = f"mutation verb '{mutation}'" if mutation else f"{rule_count} numbered steps"
        return deny(
            f"{scout} ({why}). Do not send code changes or multi-step (>3 rules) tasks to "
            f"a scout. Use {_delegation_hint(payload, 'flash')} instead."
        )
    if followup is not None and followup.tier == "flash":
        return deny(
            f"{scout} and this follow-up is worker work ({followup.reason}). "
            f"Use {_delegation_hint(payload, 'flash')} instead."
        )
    return allow()


def _bare_agent_type(type_name: str) -> str:
    bare = (type_name or "").strip().lower()
    return bare.split(":", 1)[1].strip() if ":" in bare else bare


def _pending_spawn_index(pending: List[Dict[str, Any]], hint: str, from_spawn: bool) -> Optional[int]:
    """Which pending spawn belongs to this agent id, or None when it has no claim on any of them.

    SubagentStop also fires for agents nobody dispatched through a pinned call (Claude Code's internal
    forks, built-ins such as Explore), so a stop never takes a pending spawn just because it is the oldest.
    """
    bare = _bare_agent_type(hint)
    if bare:
        for i, spawn in enumerate(pending):
            if _bare_agent_type(str(spawn.get("type") or "")) == bare:
                return i
    plugin_hint = _is_plugin_agent_type(hint)
    if from_spawn:
        # The id comes from an Agent tool response, so this is a real launch. Its type may differ from the
        # pending one (the hook overrode it). A typed built-in call left unpinned has no pending entry.
        if bare == "general-purpose" and _pin_builtins_enabled():
            # CLAUDE_MITOSIS_PIN_BUILTINS=1: only a general-purpose call this plugin pinned (recorded untyped).
            for i, spawn in enumerate(pending):
                if spawn.get("builtin") == "general-purpose":
                    return i
            return None
        if bare and not plugin_hint:
            return None
        accepted = lambda t: not t or _is_plugin_agent_type(t)  # noqa: E731
    elif plugin_hint:
        accepted = _is_plugin_agent_type
    elif bare == "general-purpose":
        accepted = lambda t: not t  # noqa: E731  (an untyped pinned call stops as general-purpose)
    else:
        return None
    for i, spawn in enumerate(pending):
        if accepted(str(spawn.get("type") or "")):
            return i
    return None


# resolvedModel of Agent tool responses seen by _claude_agent_ids_from_response, by agent id. Read once by
# _claude_register_agent in the same hook process (PostToolUse calls the two back to back).
_RESOLVED_MODELS: Dict[str, str] = {}


def claude_resolved_model(payload: Dict[str, Any]) -> str:
    """tool_response.resolvedModel of an Agent PostToolUse ("" when absent or not a string)."""
    resp = payload.get("tool_response")
    value = resp.get("resolvedModel") if isinstance(resp, dict) else None
    return value.strip() if isinstance(value, str) else ""


def _claude_register_agent(state: Dict[str, Any], agent_id: str, agent_type_hint: str = "",
                           from_spawn: bool = False, resolved_model: str = "") -> Optional[Dict[str, Any]]:
    """Pair a Claude Code agent id with its pending spawn, or infer a record for a mitosis agent type.

    from_spawn: the id was read from an Agent tool response rather than a SubagentStop payload.
    """
    agent_id = (agent_id or "").strip().lower()
    if not agent_id:
        return None
    resolved_model = resolved_model or (_RESOLVED_MODELS.pop(agent_id, "") if from_spawn else "")
    subagents: Dict[str, Dict[str, Any]] = state.setdefault("subagents", {})
    if agent_id in subagents:
        existing = subagents[agent_id]
        # A synchronous call stops before its PostToolUse: the record is known, add the resolvedModel evidence.
        if resolved_model and existing.get("pinned_model") and _get_env("CLAUDE_MITOSIS_VERIFY_PIN", default="1") != "0":
            if record_resolved_model_verdict(existing, existing["pinned_model"], resolved_model) is False \
                    and not existing.get("pin_warned"):
                existing["pin_warned"] = True
                state.setdefault("pin_warnings", []).append(
                    f"[Mitosis Orchestrator] Subagent '{existing.get('role') or existing.get('type')}' was pinned to "
                    f"{existing['pinned_model']} but ran on {existing.get('actual_model')}, possibly a model fallback. "
                    "Run scripts/mitosis-doctor.py.")
        return existing
    pending: List[Dict[str, Any]] = state.setdefault("pending_spawns", [])
    hint = (agent_type_hint or "").strip()
    idx = _pending_spawn_index(pending, hint, from_spawn)
    if idx is not None:
        record = pending.pop(idx)
    elif _is_plugin_agent_type(hint):
        tier = "flash_lite" if _bare_agent_type(hint) == SCOUT_TYPE else "flash"
        record = {
            "role": hint, "type": hint, "model": tier, "tier": tier,
            "workspace": "inherit", "active_branch": False,
        }
    else:
        return None
    record["agent_id"] = agent_id
    record["alive"] = True
    if resolved_model and record.get("pinned_model") and _get_env("CLAUDE_MITOSIS_VERIFY_PIN", default="1") != "0":
        record_resolved_model_verdict(record, record["pinned_model"], resolved_model)
    subagents[agent_id] = record
    return record


def _claude_agent_ids_from_response(payload: Dict[str, Any]) -> List[str]:
    ids: List[str] = []
    resp = payload.get("tool_response")
    # Async launches answer {"isAsync": true, "status": "async_launched", "agentId": "..."}.
    if isinstance(resp, dict) and isinstance(resp.get("agentId"), str) and re.fullmatch(r"[0-9a-fA-F]{8,}", resp["agentId"]):
        ids.append(resp["agentId"].lower())
    resolved = claude_resolved_model(payload)
    if resolved:
        for aid in ids:
            _RESOLVED_MODELS[aid] = resolved
    for text in _iter_strings(resp):
        for m in CLAUDE_AGENT_ID_RE.finditer(text):
            aid = m.group(1).lower()
            if aid not in ids:
                ids.append(aid)
                if resolved:
                    _RESOLVED_MODELS[aid] = resolved
    return ids


def _is_plugin_agent_type(type_name: str) -> bool:
    bare = (type_name or "").strip().lower()
    if ":" in bare:
        prefix, bare = bare.split(":", 1)
        if prefix.strip() not in ("", CLAUDE_PLUGIN_PREFIX):
            return False
    return bare.strip() in (SCOUT_TYPE, WORKER_TYPE)


def _handle_claude_subagent_stop(payload: Dict[str, Any]) -> Dict[str, Any]:
    state = load_state(payload)
    agent_id = str(payload.get("agent_id") or "").strip().lower()
    agent_type = str(payload.get("agent_type") or "").strip()
    record = _claude_register_agent(state, agent_id, agent_type)
    _note_builtin_stop(agent_type)
    cleared = False
    if record is not None:
        record["alive"] = False
        record["active_branch"] = False
        cleared = True
    if not cleared and not agent_id:  # a stop naming an unknown agent says nothing about the others
        for meta in state.setdefault("pending_spawns", []):
            meta["active_branch"] = False
        for meta in state.setdefault("subagents", {}).values():
            meta["active_branch"] = False

    # A systemMessage on SubagentStop never reaches the screen, so handle_stop delivers the warning.
    pin_warning = _claude_verify_pin(record, payload)
    if pin_warning:
        state.setdefault("pin_warnings", []).append(pin_warning)

    # Auto mode delivers the report through SubagentHandback. Before Claude Code 2.1.353 that left
    # last_assistant_message unset (PostToolUse keeps the report; the transcript is only a fallback because it
    # may lag behind this event). From 2.1.353 last_assistant_message holds the handed-back report and a block
    # here works; report_nagged, shared with the handback PreToolUse check, still allows one rewrite in all.
    message = str(payload.get("last_assistant_message") or "")
    stored = state.get("handback_reports", {}).pop(agent_id, "") if isinstance(state.get("handback_reports"), dict) else ""
    handback = "" if message.strip() else (stored or claude_handback_report(payload.get("agent_transcript_path")))
    report = handback or message

    # One save for every outcome (the report_nagged flag is part of the same write).
    result: Dict[str, Any] = {}
    type_name = agent_type or (str(record.get("type") or "") if record else "")
    enforce = _get_env("CLAUDE_MITOSIS_ENFORCE_REPORT", default="1") != "0"
    # An untyped pinned Agent call stops as general-purpose: no report contract, but a failure still escalates.
    untyped_pinned = (record is not None and not str(record.get("type") or "").strip()
                      and bool(record.get("pinned_model")) and _bare_agent_type(agent_type) in ("", "general-purpose"))
    if _is_plugin_agent_type(type_name):
        scout = _bare_agent_type(type_name) == SCOUT_TYPE or (record is not None and _record_tier(record) == "flash_lite")
        found = _report_problem(report, require_log_uri=not scout, scout=scout)
        error = found[1] if found else None
        if record is not None and report.strip():
            record["report_ok"] = found is None
            store_report_problem(record, found)
        key = agent_id or type_name
        # A handed-back report is already delivered, and a stop without any report gives nothing to judge.
        will_block = (error is not None and enforce and payload.get("stop_hook_active") is not True and not handback
                      and "last_assistant_message" in payload and key not in state.setdefault("report_nagged", []))
        if will_block:
            state["report_nagged"].append(key)
            result = {"decision": "block", "reason": report_block_reason(error, scout)}
        elif record is not None:
            # No retry can follow, so trust the declared status even when the report is malformed.
            _claude_escalate_on_stop(state, record, report, agent_id)
    elif untyped_pinned:
        _claude_escalate_on_stop(state, record, report, agent_id)
    save_state(payload, state)
    return result


def claude_handback_pre_tool_use(payload: Dict[str, Any], args: Dict[str, Any]) -> Decision:
    """Auto mode: a plugin subagent hands its report back through SubagentHandback, and before Claude Code
    2.1.353 SubagentStop could not block it. Deny one malformed handback per subagent so it resends a valid
    report (on 2.1.353 this still runs first, so SubagentStop sees the rewritten report).

    Shares `report_nagged` with SubagentStop, so a subagent is asked to rewrite at most once.
    """
    if not is_claude_code_payload(payload) or _get_env("CLAUDE_MITOSIS_ENFORCE_REPORT", default="1") == "0":
        return _no_opinion(payload)
    agent_id = str(payload.get("agent_id") or "").strip().lower()
    agent_type = str(payload.get("agent_type") or "").strip()
    report = args.get("message") if isinstance(args, dict) else None
    if not agent_id or not _is_plugin_agent_type(agent_type) or not isinstance(report, str) or not report.strip():
        return _no_opinion(payload)
    state = load_state(payload)
    record = state.get("subagents", {}).get(agent_id) if isinstance(state.get("subagents"), dict) else None
    scout = _bare_agent_type(agent_type) == SCOUT_TYPE or (isinstance(record, dict) and _record_tier(record) == "flash_lite")
    found = _report_problem(report, require_log_uri=not scout, scout=scout)
    nagged = state.setdefault("report_nagged", [])
    if found is None or agent_id in nagged:
        return _no_opinion(payload)
    nagged.append(agent_id)
    save_state(payload, state)
    # Counted like a blocked stop: the resent report is counted again when the subagent stops.
    heartbeat.note(report=False, report_problem=found[0], report_scout=scout)
    return _deny(report_block_reason(found[1], scout), payload)


def _note_builtin_stop(agent_type: str) -> None:
    """Heartbeat counter of built-in agent stops. Only an allowlisted name is ever stored, never text."""
    try:
        bare = _bare_agent_type(agent_type)
        if _is_plugin_agent_type(agent_type) or bare not in CLAUDE_BUILTIN_AGENT_TYPES:
            return
        name = {"explore": "Explore", "plan": "Plan", "general-purpose": "general-purpose"}.get(bare, "other")
        heartbeat.note(builtin=name)
    except Exception:
        pass


def _claude_verify_pin(record: Optional[Dict[str, Any]], payload: Dict[str, Any]) -> str:
    """Compare the pinned model with the subagent's transcript. Returns a one-time warning on a mismatch.

    Only records with pinned_model take part: forks, built-ins and synthetic records were never pinned.
    """
    if record is None or not record.get("pinned_model") or _get_env("CLAUDE_MITOSIS_VERIFY_PIN", default="1") == "0":
        return ""
    models = claude_transcript_models(payload.get("agent_transcript_path"))
    record_pin_verdict(record, record["pinned_model"], models)
    # A resolvedModel mismatch from PostToolUse counts too: the transcript may be empty or lag behind.
    if record.get("pin_verified") is not False or record.get("pin_warned"):
        return ""
    record["pin_warned"] = True
    return (f"[Mitosis Orchestrator] Subagent '{record.get('role') or record.get('type')}' was pinned to "
            f"{record['pinned_model']} but ran on {record.get('actual_model')}, possibly a model fallback. "
            "Run scripts/mitosis-doctor.py.")


def _claude_escalate_on_stop(state: Dict[str, Any], record: Dict[str, Any], message: str, agent_id: str) -> None:
    """Async Agent calls deliver their report only here: start an escalation for a FAILED/BLOCKED one."""
    if record.get("escalation_sent") or report_failure_status(message) is None:
        return
    rtype = str(record.get("type") or "")
    if rtype and not _is_plugin_agent_type(rtype):
        return
    route = escalation_for_record(record)
    if route is None:
        return
    record["escalation_sent"] = True
    start_escalation(state, route, agent_id or str(record.get("role") or "subagent"))
