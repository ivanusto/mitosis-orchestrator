"""2.11.0: workflow scripts (agy run_workflow, Claude Code Workflow) and agy workflow agents, which run hooks themselves."""

import importlib.util
import json
import os
import sys
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _support  # noqa: E402

spec = importlib.util.spec_from_file_location("enforce_orchestrator_v2110", _support.ROOT / "scripts" / "enforce-orchestrator.py")
eo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(eo)
from mitosis_hook import workflow_scripts as ws  # noqa: E402

GOOD = 'r = await agent("Find add", {"type": "string"}, model="flash_lite")\nlog(r)\n'
BAD = 'r = await agent("Find add", {"type": "string"}, role="Scout")\nlog(r)\n'


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(_support.release_state_locks)
        self.tmp = Path(tmp.name)
        keep = {k: v for k, v in os.environ.items() if not k.startswith(("AGY_", "CLAUDE_", "CODEX_", "MITOSIS_"))}
        patcher = mock.patch.dict(os.environ, keep, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)


class TestAgyScriptCheck(unittest.TestCase):
    def check(self, script, bad):
        found = ws.workflow_model_violations(script)
        self.assertEqual(bool(found), bad, (script, found))

    def test_pinned_calls_pass(self):
        for script in (
            GOOD,
            'await agent("fix 1) the bug", model="flash")',
            '# agent(...) is a helper\nawait agent("x", model="flash")',
            'await agent("x", {}, "Role", "self", "inherit", "flash")',
            'M = "flash"\nawait agent("x", model=M)',
            'await agent("x", model=args["model"])',
            'r = await agent("x", model="flash")\nreturn r',
            'log("agent(1)")',
        ):
            with self.subTest(script):
                self.check(script, False)

    def test_unpinned_calls_are_found(self):
        for script in (
            BAD,
            'await agent("explain model=\'flash\' usage")',
            'await agent("see (a")\nawait agent("y", model="flash")',
            'await agent("x", model="inherit")',
            'await agent("x", model=None)',
            'await agent("x", model="pro" if hard else "flash")',
            'M = "pro"\nawait agent("x", model=M)',
            'await agent("x", {}, "Role", "self", "inherit", "pro")',
            'await agent("x", **options)',
            'async def run(scope):\n    await scope.agent("x")',
            'await parallel(items, agent)',
            'await pipeline(items, lambda x: x, agent)',
            'M: str = "pro"\nawait agent("x", model=M)',
            'A, B = "pro", "flash"\nawait agent("x", model=A)',
            'await agent("x", model=(M := "pro"))',
            'await agent("x" role=',  # not parseable: text fallback
        ):
            with self.subTest(script):
                self.check(script, True)

    def test_a_script_with_an_invalid_escape_prints_no_warning(self):
        with mock.patch("sys.stderr") as err:
            self.check('await agent("\\d+", model="flash")', False)
        err.write.assert_not_called()


class TestAgyRunWorkflow(Base):
    def call(self, **args):
        return eo.handle_pre_tool_use({
            "hookEventName": "PreToolUse", "conversationId": str(uuid.uuid4()), "cwd": str(self.tmp),
            "artifactDirectoryPath": str(self.tmp / "art"), "workspacePaths": [str(self.tmp)],
            "modelName": "gemini-4-hydrogen-high", "toolCall": {"name": "run_workflow", "args": args}})

    def write(self, name, text):
        path = self.tmp / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_inline_script(self):
        self.assertEqual(self.call(Script=GOOD)["decision"], "allow")
        self.assertEqual(self.call(Script=BAD)["decision"], "deny")

    def test_script_path_is_read(self):
        bad = self.write("bad.py", BAD)
        res = self.call(ScriptPath=str(bad))
        self.assertEqual(res["decision"], "deny")
        self.assertIn("bad.py", res["reason"])
        self.assertIn("line 1", res["reason"])
        self.assertEqual(self.call(ScriptPath=str(self.write("good.py", GOOD)))["decision"], "allow")

    def test_relative_script_path_uses_cwd(self):
        self.write("sub/bad.py", BAD)
        self.assertEqual(self.call(ScriptPath="bad.py", Cwd=str(self.tmp / "sub"))["decision"], "deny")
        self.assertEqual(self.call(ScriptPath="sub/bad.py")["decision"], "deny")

    def test_saved_workflow_is_named_but_not_blocked(self):
        self.write("workflows/lib/workflow.json", '{"name": "lib"}')
        res = self.call(ScriptPath=str(self.write("workflows/lib/main.py", BAD)))
        self.assertEqual(res["decision"], "allow")
        self.assertIn("saved workflow", res["reason"])

    def test_an_unrelated_workflow_json_is_no_exemption(self):
        self.write("workflow.json", "{}")
        self.assertEqual(self.call(ScriptPath=str(self.write("wf.py", BAD)))["decision"], "deny")
        self.write("workflows/x/workflow.json", "not json")
        self.assertEqual(self.call(ScriptPath=str(self.write("workflows/x/wf.py", BAD)))["decision"], "deny")

    def test_unreadable_script_is_left_to_agy(self):
        self.assertEqual(self.call(ScriptPath=str(self.tmp / "missing.py")), {"decision": "allow"})
        self.assertEqual(self.call(ScriptPath=str(self.tmp)), {"decision": "allow"})
        big = self.write("big.py", "#" * (ws.WORKFLOW_SCRIPT_MAX_BYTES + 1) + "\n" + BAD)
        self.assertEqual(self.call(ScriptPath=str(big)), {"decision": "allow"})

    @unittest.skipUnless(hasattr(os, "mkfifo"), "needs FIFOs")
    def test_a_fifo_does_not_hang_the_hook(self):
        os.mkfifo(str(self.tmp / "pipe.py"))
        self.assertEqual(self.call(ScriptPath=str(self.tmp / "pipe.py")), {"decision": "allow"})

    def test_description_is_not_read_as_a_script(self):
        self.assertEqual(self.call(Script=GOOD, Description="demo of agent(x)")["decision"], "allow")


class TestAgyWorkflowAgent(Base):
    """agy 1.6.7: run_workflow agents fire every hook with the starter's rootConversationId."""

    def payload(self, event, child, **extra):
        root = str(uuid.uuid4())
        return dict({"hookEventName": event, "conversationId": str(uuid.uuid4()) if child else root, "rootConversationId": root,
                     "cwd": str(self.tmp), "workspacePaths": [str(self.tmp)], "artifactDirectoryPath": str(self.tmp / "art"),
                     "modelName": "gemini-3.5-flash-lite"}, **extra)

    def test_no_orchestrator_messages_for_a_workflow_agent(self):
        self.assertEqual(eo.handle_session_start(self.payload("SessionStart", True)), {})
        self.assertEqual(eo.handle_pre_invocation(self.payload("PreInvocation", True, invocationNum=0)), {})

    def test_a_workflow_agent_still_gets_failure_advice(self):
        base = self.payload("PreInvocation", True)
        eo.handle_pre_invocation(dict(base, invocationNum=0))
        for _ in range(3):
            eo.handle_post_tool_use(dict(base, hookEventName="PostToolUse", toolCall={"name": "run_command", "args": {"CommandLine": "make"}},
                                         toolResult={"exitCode": 2, "error": "exit status 2"}, error="exit status 2"))
        res = eo.handle_pre_invocation(dict(base, invocationNum=3))
        self.assertIn("failed in a row", json.dumps(res))

    def test_the_primary_still_gets_them(self):
        self.assertIn("injectSteps", eo.handle_session_start(self.payload("SessionStart", False)))
        self.assertIn("injectSteps", eo.handle_pre_invocation(self.payload("PreInvocation", False, invocationNum=0)))

    def test_a_workflow_agent_may_read_logs_and_edit_past_the_primary_budget(self):
        log = self.tmp / "build.log"
        log.write_text("x" * 200000)
        read = {"toolCall": {"name": "read_file", "args": {"Path": str(log)}}}
        self.assertEqual(eo.handle_pre_tool_use(self.payload("PreToolUse", False, **read))["decision"], "deny")
        self.assertEqual(eo.handle_pre_tool_use(self.payload("PreToolUse", True, **read))["decision"], "allow")
        os.environ["AGY_MITOSIS_FASTPATH_MODE"] = "enforce"
        for child, last in ((False, "deny"), (True, "allow")):
            base = self.payload("PreToolUse", child)
            for i in range(8):
                res = eo.handle_pre_tool_use(dict(base, toolCall={"name": "write_file", "args": {"Path": str(self.tmp / f"f{i}.py")}}))
            self.assertEqual(res["decision"], last, child)


class TestClaudeWorkflowAdvice(Base):
    def call(self, **tool_input):
        return eo.handle_pre_tool_use({
            "hook_event_name": "PreToolUse", "session_id": str(uuid.uuid4()), "cwd": str(self.tmp),
            "transcript_path": str(self.tmp / "t.jsonl"), "permission_mode": "default", "model": "claude-opus-5-6",
            "tool_name": "Workflow", "tool_input": tool_input})

    def test_counts(self):
        for script, want in (
            ("await agent('a')", (1, 1)),
            ("await agent('a',)", (1, 1)),
            ("agent('a (b', {label: 'x', model: 'haiku'})", (0, 1)),
            ("agent('use model: x', {label: 'model: y'})", (1, 1)),
            ("agent(p, {agentType: 'mitosis-orchestrator:flash-worker'})", (0, 1)),
            ("agent(p, {agentType: 'Explore'})", (1, 1)),
            ("agent(p, {agentType: 'my-haiku-agent'})", (0, 1)),
            ("agent(p, {agentType: kind})", (0, 1)),
            ("agent(p, {'model': 'haiku'})", (0, 1)),
            ('agent(p, {"agentType": "x:flash-worker"})', (0, 1)),
            ("agent('model', {label: 'model'})", (1, 1)),
            ("agent(p, opts)", (0, 1)),
            ("agent(p, {...opts})", (0, 1)),
            ("agent(p, {label, model})", (0, 1)),
            ("// agent(x (\nagent(p, {model: 'haiku'})", (0, 1)),
            ("parallel(xs.map(x => () => agent(`a ${x} , (`, {schema: {a: 1}})))", (1, 1)),
            ("log('agent(1)')", (0, 0)),
        ):
            with self.subTest(script):
                self.assertEqual(ws.claude_workflow_unpinned(script), want)

    def test_advice_is_context_only(self):
        res = self.call(script="await agent('a', {model: 'haiku'})\nawait agent('b')")
        out = res["hookSpecificOutput"]
        self.assertEqual(set(out), {"hookEventName", "additionalContext"})  # no permissionDecision, no updatedInput
        self.assertIn("1 of 2", out["additionalContext"])
        self.assertIn("claude-opus-5-6", out["additionalContext"])

    def test_script_path(self):
        (self.tmp / "wf.js").write_text("await agent('b')", encoding="utf-8")
        self.assertIn("1 of 1", json.dumps(self.call(scriptPath=str(self.tmp / "wf.js"))))
        self.assertEqual(self.call(scriptPath=str(self.tmp / "missing.js")), {})

    def test_silent_cases(self):
        self.assertEqual(self.call(script="await agent('a', {model: 'haiku'})"), {})
        self.assertEqual(self.call(name="saved-workflow"), {})
        self.assertEqual(self.call(script="await agent('b')", resumeFromRunId="wf_abcdef"), {})
        os.environ["CLAUDE_MITOSIS_WORKFLOW_ADVICE"] = "0"
        self.assertEqual(self.call(script="await agent('b')"), {})

    def test_matcher_sends_workflow_calls_to_the_hook(self):
        hooks = json.loads((_support.ROOT / "hooks" / "claude-hooks.json").read_text(encoding="utf-8"))["hooks"]
        self.assertIn("Workflow", hooks["PreToolUse"][0]["matcher"].split("|"))


if __name__ == "__main__":
    unittest.main()
