#!/usr/bin/env python3
"""2.9.0: per-version heartbeat buckets, doctor reading both formats, Codex hooks.python row.
Run: python3 -m unittest tests.test_v290_heartbeat_doctor -v"""

import importlib.util
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _support  # noqa: E402,F401

_s = importlib.util.spec_from_file_location("enforce_orchestrator_v290", ROOT / "scripts" / "enforce-orchestrator.py")
eo = importlib.util.module_from_spec(_s)
_s.loader.exec_module(eo)
hb = eo.heartbeat
_d = importlib.util.spec_from_file_location("mitosis_doctor_v290", ROOT / "scripts" / "mitosis-doctor.py")
doctor = importlib.util.module_from_spec(_d)
_d.loader.exec_module(doctor)

PAYLOAD = {"hook_event_name": "PreToolUse", "session_id": "v290", "tool_name": "Bash", "tool_input": {"command": "ls"}}
SECRET = "SECRET-PROMPT-7c1e"


class FakeCtx:
    def __init__(self, directory):
        self.dir = Path(directory)
        self.rows = {}

    def heartbeat_dir(self):
        return self.dir

    def add(self, platform, cid, status, message):
        self.rows["%s.%s" % (platform, cid)] = (status, message)


class HeartbeatBase(unittest.TestCase):
    def setUp(self):
        self._env = dict(os.environ)
        for k in list(os.environ):
            if k.startswith(("AGY_", "CLAUDE_", "CODEX_", "MITOSIS_")):
                os.environ.pop(k, None)
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name) / "hb"
        os.environ["MITOSIS_HEARTBEAT_DIR"] = str(self.dir)
        hb._PENDING.clear()
        hb._EVENTS_PENDING[0] = 0
        self.path = self.dir / "heartbeat-claude.json"

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._env)
        hb._PENDING.clear()
        hb._EVENTS_PENDING[0] = 0
        hb._VERSION.clear()
        self.tmp.cleanup()

    def write_as(self, version, **note):
        hb._VERSION[:] = [version]
        if note:
            hb.note(**note)
        hb.record_event(PAYLOAD, "pre-tool-use", error_class=None, replacement_chars=0)

    def read(self):
        return json.loads(self.path.read_text(encoding="utf-8"))


class TestBuckets(HeartbeatBase):
    def test_layout_and_counters_in_current_bucket(self):
        self.write_as("2.9.0", report=False, report_problem="too_long", report_scout=False)
        data = self.read()
        self.assertEqual(data["version"], "2.9.0")
        self.assertEqual(list(data["buckets"]), ["2.9.0"])
        b = data["buckets"]["2.9.0"]
        self.assertEqual(b["report_bad_worker"], {"too_long": 1})
        self.assertEqual(b["report"], {"ok": 0, "bad": 1})
        self.assertRegex(b["first_seen"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertRegex(b["last_seen"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertNotIn("report", {k for k in data if k != "buckets"})

    def test_two_versions_stay_separate(self):
        self.write_as("2.9.0", report=False, report_problem="too_long")
        self.write_as("2.9.1", report=True)
        b = self.read()["buckets"]
        self.assertEqual(b["2.9.0"]["report"], {"ok": 0, "bad": 1})
        self.assertEqual(b["2.9.1"]["report"], {"ok": 1, "bad": 0})

    def test_migration_from_old_flat_file(self):
        self.dir.mkdir(parents=True)
        flat = {"schema": 1, "plugin_version": "2.8.0", "last_event": "x", "last_event_at": 1, "events": 7,
                "unhandled_spawn_tools": {"foo": 2}, "tool_failures": {}, "stdin_replacement_chars": 3,
                "pin": {"verified": 4, "mismatch": 1, "unknown": 0}, "report": {"ok": 5, "bad": 6},
                "report_bad_worker": {"too_long": 6}, "last_error": None}
        self.path.write_text(json.dumps(flat), encoding="utf-8")
        old = time.time() - 3600
        os.utime(str(self.path), (old, old))
        self.write_as("2.9.0")
        data = self.read()
        legacy = data["buckets"]["pre-2.9"]
        self.assertEqual(legacy["events"], 7)
        self.assertEqual(legacy["stdin_replacement_chars"], 3)
        self.assertEqual(legacy["pin"], {"verified": 4, "mismatch": 1, "unknown": 0})
        self.assertEqual(legacy["report"], {"ok": 5, "bad": 6})
        self.assertEqual(legacy["unhandled_spawn_tools"], {"foo": 2})
        self.assertIsNone(legacy["first_seen"])
        self.assertIsNone(legacy["last_seen"])
        self.assertEqual(data["buckets"]["2.9.0"]["events"], 1)
        self.assertNotIn("events", data)

    def test_bucket_cap_keeps_newest_and_legacy(self):
        self.dir.mkdir(parents=True)
        buckets = {"pre-2.9": {"events": 1, "first_seen": None, "last_seen": None}}
        for i in range(1, 10):
            buckets["2.%d.0" % i] = {"events": i, "first_seen": "2026-01-%02dT00:00:00Z" % i,
                                      "last_seen": "2026-01-%02dT00:00:00Z" % i}
        self.path.write_text(json.dumps({"schema": 2, "version": "2.9.0", "buckets": buckets}), encoding="utf-8")
        old = time.time() - 3600
        os.utime(str(self.path), (old, old))  # past the write throttle
        self.write_as("3.0.0")
        names = set(self.read()["buckets"])
        self.assertIn("pre-2.9", names)
        self.assertIn("3.0.0", names)
        self.assertEqual(len(names), 1 + hb.MAX_BUCKETS)
        self.assertNotIn("2.1.0", names)
        self.assertIn("2.9.0", names)

    def test_corrupt_and_odd_files_never_crash(self):
        self.dir.mkdir(parents=True)
        for text in ("{corrupt" + SECRET, "[]", json.dumps({"buckets": [1, 2]}),
                     json.dumps({"buckets": {"2.9.0": "x", "bad": {"events": "no"}}})):
            self.path.write_text(text, encoding="utf-8")
            old = time.time() - 3600
            os.utime(str(self.path), (old, old))
            self.write_as("2.9.0")
            data = self.read()
            self.assertEqual(data["buckets"]["2.9.0"]["events"], 1)
            self.assertNotIn(SECRET, json.dumps(data))

    def test_public_api_and_privacy(self):
        self.assertTrue(hb.enabled())
        payload = dict(PAYLOAD, tool_input={"command": "echo " + SECRET}, cwd="/home/" + SECRET)
        hb._VERSION[:] = ["2.9.0"]
        hb.note(report=False, report_problem="too_long")
        hb.record_event(payload, "pre-tool-use")
        self.assertNotIn(SECRET, self.path.read_text(encoding="utf-8"))
        os.environ["MITOSIS_HEARTBEAT"] = "0"
        self.assertFalse(hb.enabled())


class TestDoctorHeartbeat(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ctx = FakeCtx(self.tmp.name)

    def put(self, data):
        (Path(self.tmp.name) / "heartbeat-claude.json").write_text(json.dumps(data), encoding="utf-8")
        doctor.check_heartbeat(self.ctx, "claude", "2.9.0")
        return self.ctx.rows

    def test_new_format_main_is_current_bucket_plus_cumulative(self):
        rows = self.put({"schema": 2, "version": "2.9.0", "plugin_version": "2.9.0", "last_event_at": int(time.time()),
                         "last_error": None, "buckets": {
                             "pre-2.9": {"events": 10, "report": {"ok": 1, "bad": 8}, "report_bad_worker": {"too_long": 8},
                                         "unhandled_spawn_tools": {"oldtool": 1}},
                             "2.9.0": {"events": 3, "report": {"ok": 2, "bad": 1}, "report_bad_worker": {"too_long": 1}}}})
        self.assertEqual(rows["claude.heartbeat.unhandled"][0], "OK")  # old bucket's problem is not this release's
        self.assertIn("too_long=1", rows["claude.heartbeat.report"][1])
        self.assertNotIn("too_long=9", rows["claude.heartbeat.report"][1])
        self.assertEqual(rows["claude.heartbeat.version"][0], "OK")
        cum = rows["claude.heartbeat.cumulative"][1]
        self.assertIn("2.9.0: 3 events", cum)
        self.assertIn("13 events", cum)
        self.assertIn("too_long=9", cum)

    def test_old_flat_file_is_pre_29(self):
        rows = self.put({"schema": 1, "plugin_version": "2.8.0", "last_event_at": int(time.time()), "events": 5,
                         "unhandled_spawn_tools": {"xyz": 1}, "pin": {"verified": 0, "mismatch": 2, "unknown": 0},
                         "report": {"ok": 0, "bad": 0}, "last_error": None})
        self.assertEqual(rows["claude.heartbeat.unhandled"][0], "FAIL")
        self.assertEqual(rows["claude.heartbeat.pin"][0], "WARN")
        self.assertEqual(rows["claude.heartbeat.version"][0], "WARN")
        self.assertIn("pre-2.9", rows["claude.heartbeat.cumulative"][1])

    def test_missing_current_bucket_is_empty_not_a_crash(self):
        rows = self.put({"schema": 2, "version": "2.8.9", "last_event_at": int(time.time()),
                         "buckets": {"2.8.9": {"events": 4}}})
        self.assertEqual(rows["claude.heartbeat.unhandled"][0], "OK")
        self.assertIn("1 bucket", rows["claude.heartbeat.cumulative"][1])


class TestHooksPython(unittest.TestCase):
    def test_found(self):
        ctx = FakeCtx(".")
        with mock.patch.object(doctor.shutil, "which", side_effect=lambda n: "/x/" + n if n == "python3" else None):
            doctor.check_hooks_python(ctx, "codex")
        self.assertEqual(ctx.rows["codex.hooks.python"][0], "OK")

    def test_not_found_warns_without_leaking_env(self):
        ctx = FakeCtx(".")
        with mock.patch.object(doctor.shutil, "which", return_value=None), \
                mock.patch.dict(os.environ, {"PATH": "", "DOCTOR_SECRET_V290": SECRET}):
            doctor.check_hooks_python(ctx, "codex")
        status, msg = ctx.rows["codex.hooks.python"]
        self.assertEqual(status, "WARN")
        self.assertIn("no python3/python on PATH: Codex hooks exit 0 and every guard is silently off (fail-open by design)", msg)
        self.assertNotIn(SECRET, msg)

    def test_trust_verified_includes_0177_not_0176(self):
        self.assertIn("0.177", doctor.CODEX_TRUST_VERIFIED)
        self.assertNotIn("0.176", doctor.CODEX_TRUST_VERIFIED)


if __name__ == "__main__":
    unittest.main()
