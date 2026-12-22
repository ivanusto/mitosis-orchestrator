#!/usr/bin/env python3
"""Tests for evals/worker-effort and evals/report-limit: schedules, environment, validity, evidence, decision rules, seals.

No CLI is started and nothing here spends money.
"""

import importlib.util
import json
import os
import shutil
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _support  # noqa: E402,F401

REPO = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location("report_limit_run_under_test", str(REPO / "evals" / "report-limit" / "run.py"))
rl = importlib.util.module_from_spec(_spec)
_modules_before = dict(sys.modules)
sys.modules[_spec.name] = rl
_spec.loader.exec_module(rl)
sys.modules.update(_modules_before)  # the older harness tests look up their own copies of the runners by name
we = rl.we


def effort_records(low_cost=0.8, low_fail=(), invalid=()):
    out = []
    for r, t, a in we.make_schedule(1):
        cell = (r, t, a)
        out.append({"round": r, "task": t, "arm": a, "valid": cell not in invalid, "passed": cell not in low_fail,
                    "worker_cost": low_cost if a == "low" else 1.0})
    return out


def limit_records(**high):
    base = {"valid": True, "rejected": False, "covered": Fraction(8), "contradicted": Fraction(0), "total_cost": 1.0}
    out = []
    for r, _t, a in rl.make_schedule(1):
        rec = dict(base, arm=a)
        if a == "2400":
            rec["rejected"] = r == 1  # 4 of 12
        else:
            rec.update(high)
        out.append(rec)
    return out


class EffortRuleTests(unittest.TestCase):
    def test_schedule_is_complete_and_seeded(self):
        cells = we.make_schedule(7)
        self.assertEqual(len(cells), we.EXPECTED_RUNS)
        self.assertEqual(len(set(cells)), 36)
        self.assertEqual(cells, we.make_schedule(7))
        self.assertNotEqual(cells, we.make_schedule(8))

    def test_supported_and_the_cost_edge(self):
        self.assertEqual(we.decide(effort_records(0.85))["outcome"], "SUPPORTED")
        self.assertEqual(we.decide(effort_records(0.86))["outcome"], "INCONCLUSIVE")

    def test_quality_loss_comes_before_cost(self):
        one = we.decide(effort_records(0.1, low_fail=[(1, "fix", "low")]))
        self.assertEqual(one["outcome"], "SUPPORTED")
        two = we.decide(effort_records(0.1, low_fail=[(1, "fix", "low"), (2, "ops", "low")]))
        self.assertEqual(two["outcome"], "QUALITY LOSS")
        masked = we.decide(effort_records(0.1, low_fail=[(1, "fix", "low"), (2, "fix", "low"), (1, "ops", "medium"), (2, "lookup", "medium")]))
        self.assertEqual(masked["outcome"], "QUALITY LOSS", "a loss on one task is not hidden by another task")

    def test_dropped_pairs_count_as_not_cheaper_and_too_many_invalid_stop(self):
        bad = [(r, "ops", "low") for r in range(1, 7)]
        d = we.decide(effort_records(0.1, invalid=bad))
        self.assertEqual((d["outcome"], d["cheaper_pairs"], d["n_pairs"]), ("INCONCLUSIVE", 12, 12))
        more = bad + [(r, "fix", "low") for r in (1, 2)]
        self.assertIn("8 invalid", we.decide(effort_records(0.1, invalid=more))["reason"])
        self.assertEqual(we.decide(effort_records()[:-1])["outcome"], "INCONCLUSIVE")


class RunEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(self.tmp), True)

    def test_child_env_drops_the_callers_overrides(self):
        env = we.child_env({we.EFFORT_VAR: "low"}, {"PATH": "x", "CLAUDE_MITOSIS_PIN_EFFORT": "0", "CLAUDE_CODE_SUBAGENT_MODEL": "opus"})
        self.assertEqual(env, {"PATH": "x", "CLAUDE_MITOSIS_DEBUG": "1", we.DOWNGRADE_VAR: "0", we.EFFORT_VAR: "low"})

    def write(self, records):
        (self.tmp / "agent-1.meta.json").write_text(json.dumps({"agentType": we.WORKER}), encoding="utf-8")
        (self.tmp / "agent-1.jsonl").write_text("\n".join(json.dumps(r) for r in records), encoding="utf-8")
        return we.worker_evidence(self.tmp)[0]

    @staticmethod
    def said(text, n, **extra):
        return dict({"type": "assistant", "effort": "low", "message": {"id": "m%d" % n, "model": we.WORKER_MODEL, "content": [{"type": "text", "text": text}]}}, **extra)

    def test_both_reports_around_a_send_back_are_kept(self):
        block = {"type": "attachment", "attachment": {"type": "hook_blocking_error", "hookEvent": "SubagentStop"}}
        got = self.write([{"type": "user", "message": {"content": "do it"}}, self.said("long", 1), block, self.said("short", 2)])
        self.assertEqual((got["reports"], got["prompt"], got["efforts"], got["api_calls"]), (["long", "short"], "do it", ["low"], 2))

    def test_handback_reports_replace_the_last_text(self):
        def hand(text, n):
            return {"type": "assistant", "effort": "low", "message": {"id": "h%d" % n, "model": we.WORKER_MODEL, "content": [
                {"type": "tool_use", "name": "SubagentHandback", "input": {"message": text}}]}}
        self.assertEqual(self.write([hand("one", 1), hand("two", 2), self.said("bye", 3)])["reports"], ["one", "two"])

    def reasons(self, run=None, worker=None, call=None, counts=None):
        w = dict({"agent_type": we.WORKER, "models": [we.WORKER_MODEL], "efforts": ["low"]}, **(worker or {}))
        c = dict({"prompt": "P\n", "subagent_type": we.WORKER}, **(call or {}))
        r = dict({"timed_out": False, "capped": False, "has_result": True, "leaks": []}, **(run or {}))
        return we.invalid_reasons(r, [w], [c], counts or {"Agent": 1}, "P", "low")

    def test_validity(self):
        self.assertEqual(self.reasons(), [])
        self.assertEqual(self.reasons(run={"timed_out": True, "has_result": False}), [])
        for kwargs, want in (({"run": {"has_result": False}}, "no_result_event"), ({"worker": {"efforts": ["medium"]}}, "wrong_effort"),
                             ({"worker": {"models": [we.WORKER_MODEL, "claude-sonnet-5-5"]}}, "wrong_model"), ({"call": {"prompt": "Q"}}, "prompt_rewritten"),
                             ({"call": {"model": "opus"}}, "primary_set"), ({"counts": {"Agent": 1, "Read": 2}}, "primary_used:Read"),
                             ({"run": {"leaks": ["x"]}}, "leak_suspect")):
            got = self.reasons(**kwargs)
            self.assertEqual(len(got), 1, got)
            self.assertTrue(got[0].startswith(want), got)
        self.assertTrue(we.invalid_reasons({"timed_out": False, "capped": False, "has_result": True, "leaks": []}, [], [], {}, "P", "low"))

    def test_status(self):
        self.assertEqual(we.status_of("STATUS: BLOCKED\nx"), "BLOCKED")
        self.assertIsNone(we.status_of("all good"))


class LimitTests(unittest.TestCase):
    def test_rule(self):
        self.assertEqual(rl.decide(limit_records())["outcome"], "SUPPORTS 3200")
        self.assertEqual(rl.decide(limit_records(total_cost=1.05))["outcome"], "SUPPORTS 3200")
        self.assertEqual(rl.decide(limit_records(total_cost=1.06))["checks"]["cost_within_5_percent"], False)
        self.assertEqual(rl.decide(limit_records(contradicted=Fraction(1, 2)))["outcome"], "KEEP 2400")
        self.assertEqual(rl.decide(limit_records(rejected=True))["outcome"], "KEEP 2400")
        self.assertEqual(rl.decide(limit_records(rejected=True, covered=Fraction(9)))["outcome"], "SUPPORTS 3200")
        self.assertEqual(rl.decide(limit_records()[1:])["outcome"], "INCONCLUSIVE")

    def test_checklists(self):
        for task in rl.TASKS:
            facts = rl.load_facts(task)
            self.assertEqual([f["id"] for f in facts], ["f%02d" % i for i in range(1, 13)])
            brief = (rl.HERE / "tasks" / (task + ".md")).read_text(encoding="utf-8")
            self.assertNotIn("report-limit", brief)

    def test_judge_answer_must_be_complete(self):
        good = '```json\n{"R1": {"f01": "covered", "f02": "missing"}}\n```'
        self.assertEqual(rl.parse_verdicts(good, ["R1"], ["f01", "f02"]), {"R1": {"f01": "covered", "f02": "missing"}})
        for bad in ("", "no", '{"R1": {"f01": "covered"}}', '{"R1": {"f01": "covered", "f02": "maybe"}}'):
            self.assertIsNone(rl.parse_verdicts(bad, ["R1"], ["f01", "f02"]))

    @unittest.skipIf(os.name == "nt", "the runners are POSIX-only")
    def test_set_limit_changes_the_validator_too(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(tmp), True)
        tree = tmp / "plugin"
        shutil.copytree(str(REPO), str(tree), ignore=shutil.ignore_patterns(".git", "evals", "__pycache__", "node_modules", ".claude"))
        before = we.cmp.tree_hash(tree)
        shipped = we.report_checker(REPO)
        current = int(rl.re.search(r"(?m)^worker_max_chars = (\d+)$", (tree / "spec" / "report.toml").read_text(encoding="utf-8")).group(1))
        rl.set_limit(tree, current)
        self.assertEqual(we.cmp.tree_hash(tree), before, "setting the shipped limit changes nothing")
        rl.set_limit(tree, 3200)
        report = "STATUS: COMPLETED\nFILES_CHANGED: NONE\nVERIFICATION: ran it\nNOTES: " + "x" * 2800
        self.assertIsNone(we.report_checker(tree)([report])[0][0])
        self.assertEqual(shipped([report])[0][0], "too_long" if current < 2800 else None)


class SealTests(unittest.TestCase):
    """The published results belong to these files. After a seal, a change here needs a new experiment."""

    @unittest.skipIf(os.name == "nt", "a Windows checkout may convert line endings, which changes every hash")
    def test_files_match_their_seals(self):
        for module in (we, rl):
            if module.SEAL_PATH.is_file():
                we.check_seal(module.SEAL_PATH, module.sealed_files(), module.make_schedule)


if __name__ == "__main__":
    unittest.main()
