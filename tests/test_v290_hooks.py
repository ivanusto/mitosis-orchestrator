#!/usr/bin/env python3
"""v2.9.0 hook behaviour: live primary model (Claude), hook-model pin evidence, Codex spawn overrides and role files."""

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_real_payloads as trp  # noqa: E402

eo = trp.eo
SID = "v290-session-1"


def claude_payload(event, model=None, tool="Bash", **extra):
    payload = {"hook_event_name": event, "session_id": SID, "cwd": "/tmp"}
    if event in ("PreToolUse", "PostToolUse"):
        payload["tool_name"] = tool
        payload["tool_input"] = {"command": "ls"}
    if model is not None:
        payload["model"] = model
    payload.update(extra)
    return payload


class Base(trp.Base):
    def state(self, session=SID):
        return eo.load_state({"session_id": session})

    def pre(self, **kw):
        return eo.HANDLERS["pre-tool-use"](claude_payload("PreToolUse", **kw))

    def post(self, **kw):
        return eo.HANDLERS["post-tool-use"](claude_payload("PostToolUse", **kw))

    def stop(self, model="claude-opus-5-5", **kw):
        return eo.HANDLERS["stop"](claude_payload("Stop", model=model, **kw))


class TestLivePrimaryModel(Base):
    def test_headless_pre_tool_use_sets_primary_model(self):
        replay = self.replay("claude", "2.1.346", "headless-auto")
        first = replay.records[0]
        self.assertEqual(first["mode"], "session-start")
        self.assertNotIn("model", first["payload"])
        replay.run(first)
        self.assertFalse(replay.state(first).get("primary_model"))
        record = next(r for r in replay.records if r["mode"] == "pre-tool-use" and "agent_id" not in r["payload"])
        replay.run(record)
        self.assertEqual(replay.state(record).get("primary_model"), "claude-opus-5-5")

    def test_subagent_events_never_touch_primary_model(self):
        replay = self.replay("claude", "2.1.346", "headless-auto")
        for record in replay.records:
            if "agent_id" in record["payload"]:
                replay.run(record)
                self.assertFalse(replay.state(record).get("primary_model"), record["payload"]["hook_event_name"])
        self.pre(model="claude-opus-5-5", agent_id="abc12345", agent_type="")
        self.pre(model="claude-haiku-5-5", agent_id="abc12345", agent_type="")
        self.assertFalse(self.state().get("primary_model"))
        eo.HANDLERS["subagent-stop"](claude_payload("SubagentStop", model="claude-haiku-5-5", agent_id="fork0001", agent_type=""))
        self.assertFalse(self.state().get("primary_model"))

    def test_unchanged_model_is_not_saved_again(self):
        self.pre(model="claude-opus-5-5")
        saves = []
        original = eo.claude.save_state
        import mitosis_hook.handlers as handlers
        real = handlers.save_state
        handlers.save_state = lambda p, s: (saves.append(1), real(p, s))[1]
        try:
            self.pre(model="claude-opus-5-5")
        finally:
            handlers.save_state = real
        self.assertEqual(saves, [])
        self.assertIs(eo.claude.save_state, original)

    def test_post_tool_use_and_stop_update_it(self):
        self.post(model="claude-opus-5")
        self.assertEqual(self.state()["primary_model"], "claude-opus-5")
        self.stop(model="claude-fable-5-1")
        self.assertEqual(self.state()["primary_model"], "claude-fable-5-1")
        self.assertEqual(self.state().get("primary_warn_pending"), None)

    def test_switch_to_haiku_warns_once_and_back_clears(self):
        self.pre(model="claude-opus-5-5")
        self.pre(model="claude-haiku-5-5")
        self.assertEqual(self.state()["primary_model"], "claude-haiku-5-5")
        first = self.stop(model="claude-haiku-5-5")
        self.assertIn("'claude-haiku-5-5', not a frontier model", first["systemMessage"])
        self.assertTrue(first["systemMessage"].startswith("[Mitosis Orchestrator] The primary model is now"))
        self.assertNotIn("decision", first)
        self.pre(model="claude-haiku-5-5")
        self.assertEqual(self.stop(model="claude-haiku-5-5"), {})
        self.pre(model="claude-opus-5-5")
        self.assertNotIn("primary_warned_model", self.state())
        self.pre(model="claude-haiku-5-5")
        self.assertIn("systemMessage", self.stop(model="claude-haiku-5-5"))

    def test_silenced_by_env(self):
        os.environ["CLAUDE_MITOSIS_ALLOW_NON_PRIMARY"] = "1"
        self.pre(model="claude-haiku-5-5")
        self.assertEqual(self.state()["primary_model"], "claude-haiku-5-5")
        self.assertEqual(self.stop(model="claude-haiku-5-5"), {})

    def test_warning_merges_with_block_decision(self):
        self.pre(model="claude-haiku-5-5")
        state = self.state()
        state["subagents"] = {"w1": {"role": "worker", "active_branch": True}}
        eo.save_state({"session_id": SID}, state)
        result = self.stop(model="claude-haiku-5-5")
        self.assertEqual(result["decision"], "block")
        self.assertIn("not a frontier model", result["systemMessage"])

    def test_model_switch_fixture_replays(self):
        replay = self.replay("claude", "2.1.346", "interactive-model-switch")
        stops = []
        for record in replay.records:
            result = replay.run(record)
            if record["mode"] == "stop":
                stops.append(result)
        self.assertEqual(replay.state(replay.records[0]).get("primary_model"), "claude-haiku-5-5")
        self.assertEqual(sum(1 for s in stops if "not a frontier model" in s.get("systemMessage", "")), 1)


class TestHookModelEvidence(Base):
    AID = "abcdef0123456789"

    def seed(self, **record):
        base = {"role": "mitosis-orchestrator:flash-lite-scout", "type": "mitosis-orchestrator:flash-lite-scout",
                "pinned_model": "haiku", "active_branch": False}
        base.update(record)
        eo.save_state({"session_id": SID}, {"subagents": {self.AID: base}})

    def rec(self):
        return self.state()["subagents"][self.AID]

    def event(self, model, hook="pre"):
        getattr(self, hook)(model=model, agent_id=self.AID, agent_type="mitosis-orchestrator:flash-lite-scout")

    def test_matching_model_gives_verified_hook_model(self):
        self.seed()
        self.event("claude-haiku-5-5")
        self.assertIs(self.rec()["pin_verified"], True)
        self.assertEqual(self.rec()["pin_source"], "hook-model")
        self.assertEqual(self.rec()["actual_model"], "claude-haiku-5-5")

    def test_mismatch_warns_once(self):
        self.seed()
        self.event("claude-sonnet-5-5")
        self.event("claude-sonnet-5-5", "post")
        self.assertIs(self.rec()["pin_verified"], False)
        self.assertEqual(len(self.state()["pin_warnings"]), 1)

    def test_transcript_verdict_is_never_overridden(self):
        self.seed(pin_verified=True, pin_source="transcript", actual_model="claude-haiku-5-5")
        self.event("claude-sonnet-5-5")
        self.assertIs(self.rec()["pin_verified"], True)
        self.assertEqual(self.rec()["pin_source"], "transcript")

    def test_later_transcript_wins(self):
        from mitosis_hook.pin_verify import record_hook_model_verdict, record_pin_verdict
        record = {}
        self.assertIs(record_hook_model_verdict(record, "haiku", "claude-sonnet-5-5"), False)
        record_pin_verdict(record, "haiku", ["claude-haiku-5-5"])
        self.assertEqual((record["pin_verified"], record["pin_source"]), (True, "transcript"))
        self.assertIs(record_hook_model_verdict(record, "haiku", "claude-sonnet-5-5"), True)
        self.assertEqual(record["pin_source"], "transcript")

    def test_unchanged_evidence_does_not_save(self):
        self.seed()
        self.event("claude-haiku-5-5")
        import mitosis_hook.handlers as handlers
        real, saves = handlers.save_state, []
        handlers.save_state = lambda p, s: (saves.append(1), real(p, s))[1]
        try:
            self.event("claude-haiku-5-5")
            self.event("claude-haiku-5-5", "post")
        finally:
            handlers.save_state = real
        self.assertEqual(saves, [])

    def test_unpinned_or_unknown_agent_is_ignored(self):
        self.seed(pinned_model="")
        self.event("claude-sonnet-5-5")
        self.assertNotIn("pin_source", self.rec())
        self.pre(model="claude-sonnet-5-5", agent_id="ffff00001111", agent_type="x")
        self.assertEqual(list(self.state()["subagents"]), [self.AID])


class TestCodexSpawn(Base):
    def setUp(self):
        super().setUp()
        self.home = Path(self.tmp.name) / "codex-home"
        (self.home / "agents").mkdir(parents=True)
        os.environ["CODEX_HOME"] = str(self.home)
        eo.codex._ROLE_PIN_CACHE.clear()

    def tearDown(self):
        eo.codex._ROLE_PIN_CACHE.clear()
        super().tearDown()

    def spawn(self, args, session="codex-v290"):
        payload = {"hook_event_name": "PreToolUse", "platform": "codex", "session_id": session, "cwd": "/tmp",
                   "model": "gpt-6.2-sol", "tool_name": "collaborationspawn_agent", "tool_input": args}
        out = eo.HANDLERS["pre-tool-use"](payload)["hookSpecificOutput"]
        record = next(iter(eo.load_state({"session_id": session}).get("subagents", {}).values()))
        return out, record

    def role(self, name, text):
        (self.home / "agents" / (name + ".toml")).write_text(text, encoding="utf-8")

    BASE = {"agent_type": "explorer", "message": "gAAAAAFAKEOPAQUETOKENFAKEOPAQUETOKEN", "task_name": "t1"}

    def test_override_rewritten_to_tier_pin(self):
        from mitosis_hook.models import codex_tier_effort, codex_tier_model
        out, record = self.spawn(dict(self.BASE, fork_turns="none", model="gpt-6.2-sol", reasoning_effort="high"))
        upd = out["updatedInput"]
        self.assertEqual(upd["model"], codex_tier_model("flash_lite"))
        self.assertEqual(upd["reasoning_effort"], codex_tier_effort("flash_lite"))
        self.assertEqual(upd["fork_turns"], "none")
        self.assertTrue(record["override_rewritten"])
        self.assertIn("set to the tier pin", out["permissionDecisionReason"])

    def test_only_model_without_fork_none_sets_just_model(self):
        out, record = self.spawn(dict(self.BASE, model="gpt-6.2-sol"), session="codex-v290-b")
        upd = out["updatedInput"]
        self.assertIn("model", upd)
        self.assertNotIn("reasoning_effort", upd)
        self.assertNotIn("fork_turns", upd)
        self.assertTrue(record["override_rewritten"])

    def test_only_model_with_fork_none_sets_both(self):
        out, _ = self.spawn(dict(self.BASE, fork_turns="none", model="x"), session="codex-v290-c")
        self.assertIn("reasoning_effort", out["updatedInput"])

    def test_fork_none_without_override_gets_the_pin(self):
        # fork_turns "none" accepts overrides, so the pin is set even when the primary sent none.
        from mitosis_hook.models import codex_tier_effort, codex_tier_model
        out, record = self.spawn(dict(self.BASE, fork_turns="none"))
        upd = out["updatedInput"]
        self.assertEqual(upd["model"], codex_tier_model("flash_lite"))
        self.assertEqual(upd["reasoning_effort"], codex_tier_effort("flash_lite"))
        self.assertEqual(upd["fork_turns"], "none")
        self.assertTrue(record["override_rewritten"])
        self.assertIn("pinned subagent model", out["permissionDecisionReason"])

    def test_full_fork_without_override_gets_no_injection(self):
        self.role("explorer", 'model = "gpt-6-luna"\n')
        out, record = self.spawn(dict(self.BASE))
        self.assertNotIn("model", out["updatedInput"])
        self.assertNotIn("reasoning_effort", out["updatedInput"])
        self.assertNotIn("override_rewritten", record)

    def test_role_file_single_quoted_model_counts(self):
        self.role("explorer", "model = 'gpt-6-luna'\n")
        out, _ = self.spawn(dict(self.BASE))
        self.assertIn("pinned subagent model", out["permissionDecisionReason"])

    def test_fork_turns_not_added(self):
        self.role("explorer", 'model = "gpt-6-luna"\n')
        out, _ = self.spawn(dict(self.BASE))
        self.assertNotIn("fork_turns", out["updatedInput"])

    def test_role_file_present_keeps_pinned_reason(self):
        self.role("explorer", '# c\nmodel = "gpt-6-luna"\n')
        out, record = self.spawn(dict(self.BASE))
        self.assertEqual(out["permissionDecision"], "allow")
        self.assertIn("pinned subagent model", out["permissionDecisionReason"])
        self.assertTrue(record["model"])

    def test_role_file_missing_is_honest(self):
        out, record = self.spawn(dict(self.BASE))
        self.assertEqual(out["permissionDecision"], "allow")
        reason = out["permissionDecisionReason"]
        self.assertIn("could not pin", reason)
        self.assertIn(str(self.home / "agents" / "explorer.toml"), reason)
        self.assertIn("setup-codex.py", reason)
        self.assertNotIn("pinned subagent model", reason)
        self.assertTrue(record["model"])  # expected model kept for pin verification

    def test_role_file_without_model_is_honest(self):
        self.role("explorer", 'model_reasoning_effort = "low"\n# model = "x"\n')
        out, _ = self.spawn(dict(self.BASE))
        self.assertIn("could not pin", out["permissionDecisionReason"])

    def test_worker_role_checked_separately(self):
        self.role("explorer", 'model = "gpt-6-luna"\n')
        args = dict(self.BASE, agent_type="worker")
        args["message"] = "gAAAAAFAKEOPAQUETOKENFAKEOPAQUETOKEN"
        out, _ = self.spawn(args, session="codex-v290-w")
        self.assertIn("could not pin", out["permissionDecisionReason"])
        self.assertIn("worker.toml", out["permissionDecisionReason"])

    def test_fixture_override_replay(self):
        self.role("explorer", 'model = "gpt-6-luna"\n')
        replay = self.replay("codex", "0.177.4", "spawn-model-override")
        record = next(r for r in replay.records if r["mode"] == "pre-tool-use" and "agent_id" not in r["payload"]
                      and trp.tool_of(r["payload"]) == "collaborationspawn_agent")
        for earlier in replay.records:
            replay.run(earlier)
            if earlier is record:
                break
        sub = next(iter(replay.state(record)["subagents"].values()))
        self.assertTrue(sub.get("override_rewritten"))


if __name__ == "__main__":
    unittest.main()
