#!/usr/bin/env python3
"""2.9.1: auto mode SubagentHandback reports are validated; heartbeat lives in a .v2 file that older hooks never write.
Run: python3 -m unittest tests.test_v291 -v"""

import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v290_hooks as v290  # noqa: E402
import test_v290_heartbeat_doctor as hbt  # noqa: E402

eo = v290.eo
hb = hbt.hb
doctor = hbt.doctor
ROOT = Path(__file__).resolve().parent.parent

GOOD_WORKER = ("STATUS: COMPLETED\nFILES_CHANGED: calc.py\n"
               "VERIFICATION: python3 test_calc.py exited 0.\nNOTES: Added cube(x) with one assertion.")
LONG_WORKER = GOOD_WORKER + " " + "x" * 2600
WORKER = "mitosis-orchestrator:flash-worker"
SCOUT = "mitosis-orchestrator:flash-lite-scout"


class TestHandback(v290.Base):
    def handback(self, message, agent_id="a1b2c3d4e5", agent_type=WORKER, **extra):
        return eo.HANDLERS["pre-tool-use"](v290.claude_payload(
            "PreToolUse", tool="SubagentHandback", agent_id=agent_id, agent_type=agent_type,
            tool_input={"message": message}, **extra))

    @staticmethod
    def denied(result):
        return (result or {}).get("hookSpecificOutput", {}).get("permissionDecision") == "deny"

    def test_malformed_worker_report_is_denied_once(self):
        first = self.handback(LONG_WORKER)
        self.assertTrue(self.denied(first))
        reason = first["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertIn("four-header report", reason)
        self.assertIn("2,400", reason)
        self.assertIn("a1b2c3d4e5", self.state().get("report_nagged", []))
        self.assertFalse(self.denied(self.handback(LONG_WORKER)))  # second try goes through

    def test_valid_report_and_other_agents_pass(self):
        self.assertFalse(self.denied(self.handback(GOOD_WORKER)))
        self.assertFalse(self.denied(self.handback(LONG_WORKER, agent_type="Explore")))
        self.assertFalse(self.denied(self.handback(LONG_WORKER, agent_type="general-purpose")))
        self.assertFalse(self.denied(self.handback("", agent_id="e0e0e0e0")))
        self.assertFalse(self.denied(self.handback(LONG_WORKER, agent_id="")))

    def test_scout_uses_scout_limit(self):
        scout_report = GOOD_WORKER.replace("python3 test_calc.py exited 0.", "grep found it at line 3.") + " " + "y" * 1700
        self.assertTrue(self.denied(self.handback(scout_report, agent_id="5c0u7000", agent_type=SCOUT)))
        self.assertFalse(self.denied(self.handback(scout_report, agent_id="w0rk3r00", agent_type=WORKER)))

    def test_enforce_off(self):
        os.environ["CLAUDE_MITOSIS_ENFORCE_REPORT"] = "0"
        self.assertFalse(self.denied(self.handback(LONG_WORKER)))

    def test_counted_in_heartbeat_by_class(self):
        hb._PENDING.clear()
        self.handback(LONG_WORKER)
        self.assertEqual(hb._PENDING.get("report", {}).get("bad"), 1)
        self.assertEqual(hb._PENDING.get("report_bad_worker"), {"too_long": 1})
        hb._PENDING.clear()

    def test_subagent_stop_does_not_block_after_handback_denial(self):
        self.handback(LONG_WORKER)
        stop = eo.HANDLERS["subagent-stop"](v290.claude_payload(
            "SubagentStop", agent_id="a1b2c3d4e5", agent_type=WORKER, last_assistant_message=LONG_WORKER))
        self.assertNotEqual((stop or {}).get("decision"), "block")

    def test_matcher_includes_subagent_handback(self):
        hooks = json.loads((ROOT / "hooks" / "claude-hooks.json").read_text(encoding="utf-8"))["hooks"]
        self.assertIn("SubagentHandback", hooks["PreToolUse"][0]["matcher"].split("|"))


class TestLegacyFile(hbt.HeartbeatBase):
    def test_old_writer_cannot_reset_the_v2_file(self):
        self.write_as("2.9.1", report=False, report_problem="too_long")
        # A 2.8.x session still running rewrites the old file in its flat format.
        self.legacy.write_text(json.dumps({"schema": 1, "plugin_version": "2.8.1", "events": 1,
                                           "last_event_at": int(time.time())}), encoding="utf-8")
        before = self.legacy.read_text(encoding="utf-8")
        old = time.time() - 3600
        os.utime(str(self.path), (old, old))
        self.write_as("2.9.1", report=True)
        b = self.read()["buckets"]
        self.assertEqual(set(b), {"2.9.1"})  # the later flat file is not imported again
        self.assertEqual(b["2.9.1"]["report"], {"ok": 1, "bad": 1})
        self.assertEqual(self.legacy.read_text(encoding="utf-8"), before)  # never written

    def test_buckets_of_a_290_file_are_imported_once(self):
        self.dir.mkdir(parents=True)
        self.legacy.write_text(json.dumps({"schema": 2, "version": "2.9.0", "last_error": None, "buckets": {
            "pre-2.9": {"events": 11, "report": {"ok": 1, "bad": 2}},
            "2.9.0": {"events": 3, "first_seen": "2026-12-13T01:00:00Z", "last_seen": "2026-12-13T02:00:00Z"}}}),
            encoding="utf-8")
        self.write_as("2.9.1")
        data = self.read()
        self.assertEqual(data["buckets"]["pre-2.9"]["events"], 11)
        self.assertEqual(data["buckets"]["2.9.0"]["events"], 3)
        self.assertEqual(data["buckets"]["2.9.1"]["events"], 1)
        self.assertIsInstance(data["legacy_imported_at"], int)

    def test_no_legacy_file(self):
        self.write_as("2.9.1")
        data = self.read()
        self.assertEqual(list(data["buckets"]), ["2.9.1"])
        self.assertFalse(self.legacy.exists())


class TestDoctorLegacy(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.ctx = hbt.FakeCtx(self.tmp.name)
        self.now = int(time.time())

    def run_doctor(self, legacy_at, imported_at=None):
        v2 = {"schema": 2, "version": "2.9.1", "plugin_version": "2.9.1", "last_event_at": self.now,
              "legacy_imported_at": imported_at if imported_at is not None else self.now - 600,
              "buckets": {"2.9.1": {"events": 2, "report": {"ok": 1, "bad": 0}}}}
        (self.dir / "heartbeat-claude.v2.json").write_text(json.dumps(v2), encoding="utf-8")
        if legacy_at is not None:
            (self.dir / "heartbeat-claude.json").write_text(json.dumps(
                {"schema": 1, "plugin_version": "2.8.1", "last_event_at": legacy_at, "events": 5}), encoding="utf-8")
        doctor.check_heartbeat(self.ctx, "claude", "2.9.1")
        return self.ctx.rows

    def test_v2_file_is_read_first(self):
        rows = self.run_doctor(self.now - 3600)
        self.assertEqual(rows["claude.heartbeat.version"][0], "OK")
        self.assertIn("2.9.1", rows["claude.heartbeat.cumulative"][1])

    def test_old_hooks_running_after_the_update_warn(self):
        rows = self.run_doctor(self.now - 60)
        status, message = rows["claude.heartbeat.legacy"]
        self.assertEqual(status, "WARN")
        self.assertIn("2.8.1", message)
        self.assertIn("restart", message)

    def test_old_file_from_before_the_update_is_ok(self):
        self.assertEqual(self.run_doctor(self.now - 3600)["claude.heartbeat.legacy"][0], "OK")
        self.assertEqual(TestDoctorLegacy.run_doctor(self, None)["claude.heartbeat.legacy"][0], "OK")

    def test_only_old_file_keeps_working(self):
        (self.dir / "heartbeat-claude.json").write_text(json.dumps(
            {"schema": 1, "plugin_version": "2.9.1", "last_event_at": self.now, "events": 5}), encoding="utf-8")
        doctor.check_heartbeat(self.ctx, "claude", "2.9.1")
        self.assertEqual(self.ctx.rows["claude.heartbeat.version"][0], "OK")
        self.assertNotIn("claude.heartbeat.legacy", self.ctx.rows)


if __name__ == "__main__":
    unittest.main()
