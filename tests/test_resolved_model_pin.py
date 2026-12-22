#!/usr/bin/env python3
"""Pin verification from tool_response.resolvedModel of the Agent PostToolUse.
Run: python -m unittest tests.test_resolved_model_pin -v"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_builtin_pin as tb  # noqa: E402
from test_builtin_pin import eo  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from mitosis_hook import pin_verify as pv  # noqa: E402

Base = tb.Base
AID = "b2b2b2b2b2b2b2b2"


class RecordTest(unittest.TestCase):
    def test_match_mismatch_and_empty(self):
        for resolved, want in (("claude-haiku-5-5", True), ("claude-sonnet-5-5", False)):
            rec = {}
            self.assertIs(pv.record_resolved_model_verdict(rec, "haiku", resolved), want)
            self.assertEqual((rec["pin_verified"], rec["pin_source"]), (want, "resolvedModel"))
        rec = {}
        self.assertIsNone(pv.record_resolved_model_verdict(rec, "haiku", ""))
        self.assertNotIn("pin_verified", rec)

    def test_5_6_worker(self):
        for resolved, want in (("claude-sonnet-5-6", True), ("claude-opus-5-6", False)):
            rec = {}
            self.assertIs(pv.record_resolved_model_verdict(rec, "sonnet", resolved), want)

    def test_transcript_overrides(self):
        rec = {}
        pv.record_resolved_model_verdict(rec, "haiku", "claude-haiku-5-5")
        pv.record_pin_verdict(rec, "haiku", ["claude-sonnet-5-5"])
        self.assertEqual((rec["pin_verified"], rec["pin_source"]), (False, "transcript"))
        pv.record_resolved_model_verdict(rec, "haiku", "claude-haiku-5-5")
        self.assertIs(rec["pin_verified"], False)


class PostToolUseTest(Base):
    def post(self, resolved, status="async_launched", aid=AID, ttype=tb.SCOUT_T):
        resp = {"agentId": aid, "status": status}
        if resolved is not None:
            resp["resolvedModel"] = resolved
        return eo.handle_post_tool_use(self.tool("PostToolUse", "Agent",
                                                 {"prompt": tb.LOOKUP, "description": "x", "subagent_type": ttype},
                                                 tool_response=resp))

    def test_async_match(self):
        self.spawn(tb.SCOUT_T)
        self.post("claude-haiku-5-5")
        rec = self.state()["subagents"][AID]
        self.assertEqual((rec["pin_verified"], rec["pin_source"]), (True, "resolvedModel"))

    def test_async_mismatch_warns_at_stop(self):
        self.spawn(tb.SCOUT_T)
        self.post("claude-sonnet-5-5")
        rec = self.state()["subagents"][AID]
        self.assertIs(rec["pin_verified"], False)
        self.stop(AID, tb.SCOUT_T, msg=tb.FAILED.replace("FAILED", "COMPLETED"))
        st = self.state()
        self.assertTrue(st["subagents"][AID]["pin_warned"])
        self.assertTrue(st["pin_warnings"])

    def test_transcript_mismatch_wins_later(self):
        self.spawn(tb.SCOUT_T)
        self.post("claude-haiku-5-5")
        self.stop(AID, tb.SCOUT_T, path=self.jsonl([tb.asst(tb.SONNET)]))
        rec = self.state()["subagents"][AID]
        self.assertEqual((rec["pin_verified"], rec["pin_source"]), (False, "transcript"))

    def test_missing_resolved_model_is_none(self):
        self.spawn(tb.SCOUT_T)
        self.post(None)
        self.assertNotIn("pin_verified", self.state()["subagents"][AID])

    def test_sync_after_stop_gets_verdict(self):
        self.spawn(tb.SCOUT_T)
        self.stop(AID, tb.SCOUT_T)
        self.post("claude-sonnet-5-5", status="completed")
        st = self.state()
        self.assertIs(st["subagents"][AID]["pin_verified"], False)
        self.assertTrue(st["pin_warnings"])


if __name__ == "__main__":
    unittest.main()
