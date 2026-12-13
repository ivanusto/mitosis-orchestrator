#!/usr/bin/env python3
"""2.9.2: files the Claude primary edits through Bash (tool_response.bashEditDiff) count toward the direct-edit budget.
Run: python3 -m unittest tests.test_v292 -v"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v290_hooks as v290  # noqa: E402
import test_v290_heartbeat_doctor as hbt  # noqa: E402

eo = v290.eo
doctor = hbt.doctor
handlers = sys.modules["mitosis_hook.handlers"]


def diff(*changed, created=(), deleted=(), listed=()):
    out = {"files": [{"filePath": p, "hunks": [{"lines": ["+SECRET-HUNK"]}]} for p in listed],
           "moreFiles": 0, "changedFiles": list(changed)}
    if created:
        out["createdFiles"] = list(created)
    if deleted:
        out["deletedFiles"] = list(deleted)
    return out


class Base(v290.Base):
    def setUp(self):
        super().setUp()
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.ws = str(Path(self._tmp.name).resolve())

    def p(self, name):
        return os.path.join(self.ws, *name.split("/"))

    def bash(self, edit_diff, **extra):
        response = {"stdout": "", "stderr": "", "interrupted": False}
        if edit_diff is not None:
            response["bashEditDiff"] = edit_diff
        payload = v290.claude_payload("PostToolUse", tool="Bash", cwd=self.ws, tool_response=response, **extra)
        return eo.HANDLERS["post-tool-use"](payload)

    def edited(self):
        return self.state().get("turn_edited_files") or []

    @staticmethod
    def context(result):
        return ((result or {}).get("hookSpecificOutput") or {}).get("additionalContext") or ""


class TestPaths(Base):
    def paths(self, edit_diff):
        return handlers.bash_edit_paths({"cwd": self.ws, "tool_response": {"bashEditDiff": edit_diff}})

    def test_changed_created_deleted_and_listed_files_count(self):
        got = self.paths(diff(self.p("a.py"), created=[self.p("b.txt")], deleted=[self.p("c.txt")], listed=[self.p("d.md")]))
        self.assertEqual(sorted(got), sorted(self.p(n) for n in ("a.py", "b.txt", "c.txt", "d.md")))

    def test_build_output_and_outside_paths_are_left_out(self):
        got = self.paths(diff(self.p("__pycache__/x.cpython-312.pyc"), self.p("build/out.txt"), self.p("pkg.egg-info/PKG-INFO"),
                              self.p("node_modules/a/index.js"), self.p(".git/index"), self.p("run.log"), self.p(".coverage"),
                              "/etc/hosts", "relative.py", self.p("src/kept.py"), self.p("src/kept.py")))
        self.assertEqual(got, [self.p("src/kept.py")])

    def test_odd_shapes_never_crash(self):
        for value in (None, [], "x", {"changedFiles": "x"}, {"files": ["x", {"filePath": 3}]}, {"changedFiles": [None, 1]}):
            self.assertEqual(self.paths(value), [])
        self.assertEqual(handlers.bash_edit_paths({"tool_response": "text"}), [])


class TestBudget(Base):
    def test_bash_edits_join_the_turn_budget(self):
        self.assertEqual(self.context(self.bash(diff(self.p("a.py"), self.p("b.py")))), "")
        self.assertEqual(sorted(self.edited()), [self.p("a.py"), self.p("b.py")])
        self.bash(diff(self.p("a.py")))  # an already counted file is not counted twice
        self.assertEqual(len(self.edited()), 2)

    def test_over_the_limit_advises_once(self):
        note = self.context(self.bash(diff(*(self.p("f%d.py" % i) for i in range(4)))))
        self.assertIn("Advice, not a block", note)
        self.assertIn("Bash edits included", note)
        self.assertEqual(self.context(self.bash(diff(self.p("g.py")))), "")
        self.assertNotIn("SECRET-HUNK", str(self.state()))

    def test_enforce_mode_text_and_later_edit_denied(self):
        os.environ["CLAUDE_MITOSIS_FASTPATH_MODE"] = "enforce"
        note = self.context(self.bash(diff(*(self.p("f%d.py" % i) for i in range(4)))))
        self.assertIn("Further direct edits this turn are denied", note)
        verdict = eo.HANDLERS["pre-tool-use"](v290.claude_payload(
            "PreToolUse", tool="Edit", cwd=self.ws, tool_input={"file_path": self.p("z.py"), "old_string": "a", "new_string": "b"}))
        self.assertEqual(verdict["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_subagent_bash_and_missing_diff_are_ignored(self):
        self.bash(diff(self.p("a.py")), agent_id="abcdef01", agent_type="mitosis-orchestrator:flash-worker")
        self.bash(None)
        self.assertEqual(self.edited(), [])

    def test_fastpath_off(self):
        os.environ["CLAUDE_MITOSIS_FASTPATH_MODE"] = "off"
        self.bash(diff(self.p("a.py")))
        self.assertEqual(self.edited(), [])


class TestDoctorRow(unittest.TestCase):
    def row(self, value, source="the environment"):
        ctx = hbt.FakeCtx(tempfile.gettempdir())
        doctor.check_bash_edit_diff(ctx, value, source)
        return ctx.rows["claude.fastpath.bash_edits"]

    def test_set_and_unset(self):
        status, message = self.row("1", "~/.claude/settings.json")
        self.assertEqual(status, "OK")
        self.assertIn("count toward", message)
        for value in (None, "", "0", "false"):
            status, message = self.row(value)
            self.assertEqual(status, "OK")
            self.assertIn("info: files edited through Bash are not counted", message)


if __name__ == "__main__":
    unittest.main()
