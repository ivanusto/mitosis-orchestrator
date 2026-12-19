#!/usr/bin/env python3
"""Claude Code 2.1.323..2.1.332 hook changes: subagent SessionStart, block-once Stop, Stop background_tasks."""

import importlib.util
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _support  # noqa: E402
from test_enforce_orchestrator import ClaudeHookBase, eo  # noqa: E402

AGENT_ID = "a0312a7a126e64f00"
AGENT_ID2 = "b7b7b7b7b7b7b7b77"
WORKER = "mitosis-orchestrator:flash-worker"


class TestSubagentSessionStart(ClaudeHookBase):
    def start(self, **kw):
        return eo.handle_session_start(dict(self.payload, hook_event_name="SessionStart", **kw))

    def test_primary_session_start_records_model_and_injects_notice(self):
        res = self.start(model="claude-opus-4-7")
        self.assertIn("additionalContext", res["hookSpecificOutput"])
        self.assertEqual(eo.load_state(self.payload).get("primary_model"), "claude-opus-4-7")

    def test_subagent_session_start_is_no_opinion_and_keeps_primary_model(self):
        self.start(model="claude-opus-4-7")
        res = self.start(model="claude-sonnet-5-5", agent_id=AGENT_ID, agent_type=WORKER, source="compact")
        self.assertEqual(res, {})
        self.assertEqual(eo.load_state(self.payload).get("primary_model"), "claude-opus-4-7")

    def test_subagent_session_start_without_prior_primary_writes_nothing(self):
        self.assertEqual(self.start(model="claude-sonnet-5-5", agent_id=AGENT_ID), {})
        self.assertIsNone(eo.load_state(self.payload).get("primary_model"))

    def test_empty_agent_id_is_still_primary(self):
        res = self.start(model="claude-opus-4-7", agent_id="")
        self.assertIn("hookSpecificOutput", res)

    def test_codex_subagent_session_start_is_no_opinion(self):
        p = {"thread_id": "thr_1", "model": "gpt-6.2-xhigh", "hook_event_name": "SessionStart",
             "artifactDirectoryPath": str(self.artifact_dir)}
        self.assertIn("hookSpecificOutput", eo.handle_session_start(p))
        self.assertEqual(eo.handle_session_start(dict(p, agent_id="agent-1", agent_type="worker")), {})


class TestStopBlocksOnce(ClaudeHookBase):
    def spawn_worktree(self):
        eo.handle_pre_tool_use(self.tool("Task", {
            "prompt": "Fix bug in branch", "description": "Branch Fixer",
            "isolation": "worktree", "subagent_type": "flash-worker"}))

    def stop(self, **kw):
        return eo.handle_stop(dict(self.payload, hook_event_name="Stop", **kw))

    def test_stop_hook_active_never_blocks(self):
        self.spawn_worktree()
        for _ in range(3):
            self.assertEqual(self.stop(stop_hook_active=True), {})
        # and it did not consume the one reminder
        self.assertEqual(self.stop()["decision"], "block")

    def test_same_active_set_blocks_only_once(self):
        self.spawn_worktree()
        results = [self.stop() for _ in range(4)]
        self.assertEqual([r.get("decision") for r in results], ["block", None, None, None])

    def test_handlers_only_emit_block_in_stop(self):
        src = (Path(_support.ROOT) / "scripts" / "mitosis_hook" / "handlers.py").read_text(encoding="utf-8")
        self.assertEqual(src.count('"decision": "block"'), 1)


class TestStopBackgroundTasks(ClaudeHookBase):
    def spawn_paired(self, agent_id=AGENT_ID, pair=True):
        pre = self.tool("Agent", {"prompt": "Fix bug in branch", "description": "Branch Fixer",
                                  "isolation": "worktree", "subagent_type": WORKER, "model": "inherit"})
        eo.handle_pre_tool_use(pre)
        if pair:
            post = self.tool("Agent", pre["tool_input"], hook_event_name="PostToolUse",
                             tool_response=f"Async agent launched successfully.\nagentId: {agent_id} (internal)")
            eo.handle_post_tool_use(post)

    def stop(self, **kw):
        return eo.handle_stop(dict(self.payload, hook_event_name="Stop", **kw))

    @staticmethod
    def task(agent_id, status="running", agent_type=WORKER, type_="agent"):
        return {"id": agent_id, "agent_type": agent_type, "description": "d", "status": status, "type": type_}

    def test_paired_subagent_exists_with_active_branch(self):
        self.spawn_paired()
        rec = eo.load_state(self.payload)["subagents"][AGENT_ID]
        self.assertTrue(rec["active_branch"])

    def test_running_background_subagent_does_not_block_or_record(self):
        self.spawn_paired()
        self.assertEqual(self.stop(background_tasks=[self.task(AGENT_ID)]), {})
        self.assertEqual(eo.load_state(self.payload).get("stop_reminded_sets", []), [])
        # once it is no longer running, the reminder still comes
        res = self.stop(background_tasks=[self.task(AGENT_ID, status="completed")])
        self.assertEqual(res["decision"], "block")

    def test_other_running_id_does_not_hide_subagent(self):
        self.spawn_paired()
        self.assertEqual(self.stop(background_tasks=[self.task(AGENT_ID2)])["decision"], "block")

    def test_missing_or_malformed_background_tasks_behave_as_before(self):
        self.spawn_paired()
        self.assertEqual(self.stop(background_tasks="nope")["decision"], "block")

    def test_empty_list_blocks(self):
        self.spawn_paired()
        self.assertEqual(self.stop(background_tasks=[])["decision"], "block")

    def test_monitor_task_is_ignored_unless_id_matches(self):
        self.spawn_paired()
        mon = self.task("m1", type_="monitor", agent_type="")
        self.assertEqual(self.stop(background_tasks=[mon])["decision"], "block")

    def test_pending_spawn_matched_by_running_agent_type(self):
        self.spawn_paired(pair=False)
        self.assertEqual(self.stop(background_tasks=[self.task("zzz")]), {})
        self.assertEqual(eo.load_state(self.payload).get("stop_reminded_sets", []), [])
        self.assertEqual(self.stop(background_tasks=[self.task("zzz", agent_type="fork")])["decision"], "block")

    def test_agy_stop_ignores_background_tasks(self):
        # Antigravity payloads (no Claude keys) never read background_tasks.
        src = (Path(_support.ROOT) / "scripts" / "mitosis_hook" / "handlers.py").read_text(encoding="utf-8")
        self.assertEqual(src.count("_drop_background_running("), 2)  # def + the single Claude call


class TestSanitizeNewKeys(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location(
            "sanitize_payloads", Path(_support.ROOT) / "scripts" / "sanitize-payloads.py")
        cls.sp = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = cls.sp
        spec.loader.exec_module(cls.sp)

    def san(self, payload):
        return self.sp.Sanitizer().value(payload, "payload", "")

    def test_session_start_keys(self):
        out = self.san({
            "hook_event_name": "SessionStart", "context_tokens": 123456, "estimated_cache_write_usd": 1.25,
            "prompt_cache_likely_expired": True, "seconds_since_last_response": 42.5, "platform": "darwin",
            "prompt_id": "abc-123", "effort": {"level": "xhigh"}})
        self.assertIsInstance(out["context_tokens"], int)
        self.assertIsInstance(out["estimated_cache_write_usd"], float)
        self.assertIs(out["prompt_cache_likely_expired"], True)
        self.assertIsInstance(out["seconds_since_last_response"], float)
        self.assertEqual(out["platform"], "darwin")
        self.assertTrue(out["prompt_id"].startswith("__ID"))
        self.assertEqual(out["effort"], {"level": "xhigh"})
        self.assertEqual(self.san({"platform": "my-secret-os"})["platform"], "__STR__")
        for level in ("low", "medium", "high", "xhigh", "max"):
            self.assertEqual(self.san({"effort": {"level": level}})["effort"]["level"], level)

    def test_helium_model_and_worker_type_kept(self):
        out = self.san({"Subagents": [{"TypeName": "flash-worker-helium", "Model": "Gemini Helium (Medium)"}]})
        item = out["Subagents"][0]
        self.assertEqual(item["TypeName"], "flash-worker-helium")
        self.assertEqual(item["Model"], "Gemini Helium (Medium)")
        self.assertNotEqual(self.san({"Model": "my secret project"})["Model"], "my secret project")
        for keep in ("inherit", "pro", "flash"):
            self.assertEqual(self.san({"Model": keep})["Model"], keep)

    def test_stop_keys(self):
        tasks = [{"id": "a0312a7a126e64f00", "agent_type": WORKER, "description": "x", "status": "running", "type": t}
                 for t in ("shell", "agent", "monitor", "weird-thing")]
        out = self.san({"hook_event_name": "Stop", "session_crons": [], "background_tasks": tasks})
        self.assertEqual(out["session_crons"], [])
        self.assertEqual([t["type"] for t in out["background_tasks"]], ["shell", "agent", "monitor", "__STR__"])
        self.assertTrue(out["background_tasks"][0]["id"].startswith("__ID"))
        self.assertEqual(out["background_tasks"][0]["status"], "running")


if __name__ == "__main__":
    unittest.main()
