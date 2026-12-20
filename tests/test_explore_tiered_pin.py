#!/usr/bin/env python3
"""Default tiered pinning of the built-in Explore (CLAUDE_MITOSIS_PIN_BUILTINS unset).
Run: python -m unittest tests.test_explore_tiered_pin -v"""

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import test_builtin_pin as tb  # noqa: E402
from mitosis_hook.state import _RECENT_DECISIONS  # noqa: E402

Base = tb.Base
eo = tb.eo
LOOKUP = "Locate where parse_token is defined."
WORK = "Run the tests and fix failures."


class TieredDefaultTest(Base):
    def test_lookup_goes_to_scout(self):
        _, out = self.spawn("Explore", LOOKUP)
        hso = out["hookSpecificOutput"]
        self.assertEqual(hso["permissionDecision"], "allow")
        self.assertEqual((hso["updatedInput"]["model"], hso["updatedInput"]["effort"]), ("haiku", "low"))
        pend = self.state()["pending_spawns"][0]
        self.assertEqual((pend["tier"], pend["pinned_model"], pend["builtin"], pend["type"]),
                         ("flash_lite", "haiku", "explore", "Explore"))

    def test_research_goes_to_worker(self):
        _, out = self.spawn("Explore", WORK)
        upd = out["hookSpecificOutput"]["updatedInput"]
        self.assertEqual((upd["model"], upd["effort"]), ("sonnet", "medium"))
        self.assertEqual(self.state()["pending_spawns"][0]["tier"], "flash")

    def test_short_web_lookup_goes_to_worker(self):
        for prompt in ("Read-only fact-check: use WebSearch to confirm the release date of Codex 0.172.0.",
                       "查證這篇文章的三個數字是否正確，用 WebFetch 讀原始來源"):
            _, out = self.spawn("Explore", prompt)
            upd = out["hookSpecificOutput"]["updatedInput"]
            self.assertEqual((upd["model"], upd["effort"]), ("sonnet", "medium"), prompt)
            self.assertEqual(_RECENT_DECISIONS[-1].rule, "builtin-pin-tiered-web")

    def test_short_analysis_goes_to_worker(self):
        for prompt in ("Why does test_login fail? Read the traceback in out.log.",
                       "Is the retry logic in client.py correct?",
                       "Summarize the architecture of this repo.",
                       "How do the hooks get installed on Codex? Look at scripts/setup-codex.py.",
                       "檢查 auth.py 有沒有安全問題",
                       "說明這個專案的架構"):
            _, out = self.spawn("Explore", prompt)
            upd = out["hookSpecificOutput"]["updatedInput"]
            self.assertEqual(upd["model"], "sonnet", prompt)
            self.assertEqual(_RECENT_DECISIONS[-1].rule, "builtin-pin-tiered-analysis", prompt)

    def test_plain_lookups_stay_on_scout(self):
        for prompt in ("Where is parse_config defined?", "Which file defines the CLI entry point?",
                       "List every file under src/ that imports requests.", "How many tests are in tests/?",
                       "Show the value of DEBUG in settings.py", "找出所有呼叫 save_state 的地方"):
            _, out = self.spawn("Explore", prompt)
            self.assertEqual(out["hookSpecificOutput"]["updatedInput"]["model"], "haiku", prompt)

    def test_empty_env_is_tiered(self):
        os.environ["CLAUDE_MITOSIS_PIN_BUILTINS"] = ""
        _, out = self.spawn("Explore", LOOKUP)
        self.assertEqual(out["hookSpecificOutput"]["updatedInput"]["model"], "haiku")

    def test_rule_and_reason_recorded(self):
        _, out = self.spawn("Explore", LOOKUP)
        reason = out["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertIn("flash_lite", reason)
        self.assertIn("CLAUDE_MITOSIS_PIN_BUILTINS=0", reason)
        self.assertEqual(_RECENT_DECISIONS[-1].rule, "builtin-pin-tiered")

    def test_other_builtins_untouched(self):
        for t in ("general-purpose", "Plan", "fork"):
            _, out = self.spawn(t, LOOKUP)
            self.assertNotIn("updatedInput", out["hookSpecificOutput"])
        self.assertEqual(self.state().get("pending_spawns", []), [])

    def test_explicit_model_passthrough(self):
        _, out = self.spawn("Explore", LOOKUP, model="opus")
        hso = out["hookSpecificOutput"]
        self.assertNotIn("updatedInput", hso)
        self.assertIn("explicit model", hso["permissionDecisionReason"])

    def test_caller_effort_kept(self):
        _, out = self.spawn("Explore", LOOKUP, effort="high")
        self.assertEqual(out["hookSpecificOutput"]["updatedInput"]["effort"], "high")

    def test_zero_disables(self):
        os.environ["CLAUDE_MITOSIS_PIN_BUILTINS"] = "0"
        _, out = self.spawn("Explore", LOOKUP)
        self.assertNotIn("updatedInput", out["hookSpecificOutput"])

    def test_one_is_old_behaviour(self):
        os.environ["CLAUDE_MITOSIS_PIN_BUILTINS"] = "1"
        _, out = self.spawn("Explore", WORK)
        upd = out["hookSpecificOutput"]["updatedInput"]
        self.assertEqual((upd["model"], upd["effort"]), ("haiku", "low"))
        self.assertEqual(_RECENT_DECISIONS[-1].rule, "builtin-pin")
        _, gp = self.spawn("general-purpose", LOOKUP)
        self.assertIn("updatedInput", gp["hookSpecificOutput"])

    def test_stop_pairs_and_verifies(self):
        self.spawn("Explore", LOOKUP)
        path = self.jsonl([tb.asst(tb.HAIKU)])
        self.stop(tb.EXPLORE_ID, "Explore", path=path)
        rec = self.state()["subagents"][tb.EXPLORE_ID]
        self.assertIs(rec["pin_verified"], True)


class ExploreLookupTest(unittest.TestCase):
    """Short Explore briefs that declare themselves read-only, where a mutation word names the subject, go to the scout."""

    def tier(self, prompt, desc=""):
        from mitosis_hook.platforms.claude import explore_tier
        return explore_tier(desc, prompt)

    def test_subject_use_goes_to_scout(self):
        for prompt in ("Which commit fixes the login bug? Read-only.",
                       "List every call site of the add function in src/. Do not modify anything.",
                       "Which patch rewrote the parser? Paths only, read-only.",
                       "Find the commit that renames parse_hdr and say which file it touched. Read-only.",
                       "找出哪個 commit 修改了 parse_token，不要修改任何檔案"):
            self.assertEqual(self.tier(prompt)[0], "flash_lite", prompt)
        self.assertEqual(self.tier("Which commit fixes the login bug? Read-only."),
                         ("flash_lite", "builtin-pin-tiered-lookup"))

    def test_undeclared_subject_use_stays_on_worker(self):
        # Without a read-only declaration the edit word may be the task: cost, not risk.
        for prompt in ("Which commit fixes the login bug?",
                       "Locate the feature flag and disable it.",
                       "Find the cron job and remove it.",
                       "Locate the feature flag and disable it. Read-only.",
                       "找到那個旗標然後關掉它。不要改其他東西。",
                       # Known cost gap: the colloquial 不要改任何東西 is not read as a read-only declaration.
                       "找出哪個 commit 修改了 parse_token，不要改任何東西"):
            self.assertEqual(self.tier(prompt)[0], "flash", prompt)

    def test_would_edit_or_run_stays_on_worker(self):
        for prompt in ("Run pytest and tell me what fails",
                       "Explain why add() is slow",
                       "Find the latest Python patch on the web",
                       "Is the cache stale? Task: clear it.",
                       "Context: after that, rewrite config.py",
                       "Background: sed -i the paths",
                       "Fix the bug in foo.py",
                       "Please add a retry to client.py",
                       "Could you rewrite config.py for me?",
                       "Which file defines main()? Then run the tests.",
                       "Run the tests and tell me which fix landed",
                       "Find where add is defined, then delete it",
                       "Audit every module for places that patch os.environ across the repo"):
            self.assertEqual(self.tier(prompt)[0], "flash", prompt)

    def test_long_brief_keeps_worker(self):
        prompt = "Which commit fixes the login bug? " + "Check src/auth.py and tests for related changes. " * 14
        self.assertGreater(len(prompt), 600)
        self.assertEqual(self.tier(prompt)[0], "flash")


if __name__ == "__main__":
    unittest.main()
