"""v2.9.0: the subagent report limit depends on the tier (scout 1,600, worker 2,400)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import mitosis_generated as gen  # noqa: E402
from mitosis_hook.report import (  # noqa: E402
    MAX_SUBAGENT_REPORT_CHARS,
    REPORT_BLOCK_REASON,
    _report_problem,
    report_block_reason,
    report_max_chars,
    validate_subagent_report,
)

HEAD = "STATUS: COMPLETED\nFILES_CHANGED: NONE\nVERIFICATION: ok\nNOTES: "


def _text(total):
    return HEAD + "n" * (total - len(HEAD))


class ReportLimitTest(unittest.TestCase):
    def test_constants(self):
        self.assertEqual((gen.REPORT_SCOUT_MAX_CHARS, gen.REPORT_WORKER_MAX_CHARS), (1600, 2400))
        self.assertEqual(gen.REPORT_MAX_CHARS, 1600)
        self.assertEqual(MAX_SUBAGENT_REPORT_CHARS, 1600)

    def test_worker_2000_ok_scout_too_long(self):
        text = _text(2000)
        self.assertIsNone(_report_problem(text, require_log_uri=False, scout=False))
        self.assertEqual(_report_problem(text, require_log_uri=False, scout=True)[0], "too_long")

    def test_worker_limit_edges(self):
        self.assertIsNone(_report_problem(_text(2400), scout=False))
        found = _report_problem(_text(2500), scout=False)
        self.assertEqual(found[0], "too_long")
        self.assertIn("2400", found[1])
        self.assertEqual(_report_problem(_text(2401), scout=False)[0], "too_long")

    def test_scout_limit_edges(self):
        self.assertIsNone(_report_problem(_text(1600), scout=True))
        self.assertEqual(_report_problem(_text(1601), scout=True)[0], "too_long")

    def test_unknown_tier_keeps_1600(self):
        self.assertEqual(report_max_chars(None), 1600)
        self.assertIsNone(_report_problem(_text(1600)))
        self.assertEqual(_report_problem(_text(1601))[0], "too_long")
        self.assertIn("1600", validate_subagent_report(_text(2000)))
        self.assertIsNone(validate_subagent_report(_text(2000), scout=False))

    def test_long_link_target_still_counts_for_worker(self):
        text = HEAD + "[a](file:///" + "a" * 2500 + ")"
        self.assertEqual(_report_problem(text, scout=False)[0], "too_long")


class GeneratedTextTest(unittest.TestCase):
    def read(self, rel):
        return (ROOT / rel).read_text(encoding="utf-8")

    def test_agent_files(self):
        for rel in ("agents/flash-worker/agent.md", "agents/flash-worker-helium/agent.md", "claude-agents/flash-worker.md",
                    "codex-agents/flash-worker.toml", "codex-agents/worker.toml"):
            text = self.read(rel)
            self.assertIn("total length <= 2,400 chars", text, rel)
            self.assertNotIn("1,600", text, rel)
        for rel in ("agents/flash-lite-scout/agent.md", "claude-agents/flash-lite-scout.md",
                    "codex-agents/flash-lite-scout.toml", "codex-agents/explorer.toml"):
            path = ROOT / rel
            if not path.exists():
                continue
            text = path.read_text(encoding="utf-8")
            self.assertIn("total length <= 1,600 chars", text, rel)
            self.assertNotIn("2,400", text, rel)

    def test_no_unrendered_placeholder(self):
        for p in list((ROOT / "agents").rglob("*.md")) + list((ROOT / "claude-agents").glob("*.md")) \
                + list((ROOT / "codex-agents").glob("*.toml")):
            self.assertNotIn("{max_chars}", p.read_text(encoding="utf-8"), str(p))

    def test_block_reason_per_tier(self):
        self.assertIn("{max_chars}", REPORT_BLOCK_REASON)
        scout = report_block_reason("e", True)
        worker = report_block_reason("e", False)
        unknown = report_block_reason("e")
        self.assertIn("at most 1,600 characters", scout)
        self.assertIn("at most 2,400 characters", worker)
        self.assertIn("at most 1,600 characters", unknown)
        self.assertNotIn("2,400", scout)
        self.assertNotIn("{", worker.replace("{error}", ""))

    def test_docs_state_both_limits(self):
        self.assertIn("2,400", self.read("README.md"))
        self.assertIn("2,400", self.read("README.zh-TW.md"))
        self.assertIn("2,400", self.read("rules/AGENTS.md"))


if __name__ == "__main__":
    unittest.main()
