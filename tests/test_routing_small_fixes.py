#!/usr/bin/env python3
"""2.4 small fixes: scope-constraint and answer-format sentences in scout prompts, and the
scout Bash allowlist for uptime, systemctl and journalctl.  Run: python -m unittest discover tests"""

import importlib.util
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_hardening  # noqa: E402  (EnvCase: payload and claude_tool helpers)

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("enforce_orchestrator_small_fixes", ROOT / "scripts" / "enforce-orchestrator.py")
eo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(eo)

SCOUT = "mitosis-orchestrator:flash-lite-scout"
BLOCK = "STATUS: COMPLETED | BLOCKED | FAILED\nFILES_CHANGED: NONE\nVERIFICATION: <what you searched>\nNOTES: <findings>"
BOLD = "**STATUS:** COMPLETED | BLOCKED | FAILED\n**FILES_CHANGED:** NONE\n**VERIFICATION:** <what you searched>\n**NOTES:** <findings>"
LOOKUP = "Find which file defines main().\n"

STAYS_SCOUT = [
    "Find which file defines main(). Exclude the .git directory.",
    "Find which file defines main(). Ignore node_modules.",
    "List the callers of parse_token. Omit vendored copies from the results.",
    LOOKUP + "End your reply with this report format:\n" + BLOCK,
    LOOKUP + "Use this report format:\n" + BLOCK,
    LOOKUP + "Reply with exactly these lines:\n" + BLOCK,
    LOOKUP + "Your final message must follow this format:\n" + BLOCK,
    LOOKUP + "Finish with:\n" + BLOCK,
    LOOKUP + "End your reply with this report format:\n" + BOLD,
    "找出哪個檔案定義了 main()。\n最後請用以下格式回報：\n" + BLOCK,
    LOOKUP + "End your reply with this report format:\n" + BLOCK + "\n- found in src/main.c\n- no other definitions",
    "Find which file defines main(). End your reply with the four headers.",
    "Where is parse_token defined? Keep your answer under 3 lines.",
]

BECOMES_WORKER = [
    "Exclude vendor/ from tsconfig.json.",
    "Find the config. Exclude vendor/ from tsconfig.json.",
    "Find the flaky test. Exclude the flaky test from CI.",
    "Find the config. Ignore build/ in .gitignore.",
    "Fix the bug and report in this format:\nSTATUS: x\nFILES_CHANGED: x\nVERIFICATION: x\nNOTES: x",
    "Find main().\nSTATUS: x\nFILES_CHANGED: x\nVERIFICATION: x\nNOTES: x\nThen delete the old helper in util.py.",
    "Find main(). End your reply by committing the change.",
    "Find main(). Use this template to rewrite the README.",
    "Find main(). Format the report file with black.",
]

STAYS_SCOUT += [
    "systemctl --failed", "journalctl -u nginx -n 20", "systemctl status nginx", "uptime",
    "Find main(). End your reply by listing the files.", "Find main(). Ignore tests/ in your search.",
]
BECOMES_WORKER += [
    "systemctl restart nginx", "systemctl stop nginx", "journalctl -f", "journalctl --vacuum-size=1G",
    "Exclude tests from coverage.", "Find X. Exclude it from the build.", "Find main(). End the report by opening a PR.",
]


def tier(prompt):
    saved = os.environ.pop("MITOSIS_JUDGE_URL", None)
    try:
        return eo.decide_subagent({"prompt": prompt, "subagent_type": SCOUT})
    finally:
        if saved is not None:
            os.environ["MITOSIS_JUDGE_URL"] = saved


class TestScoutPromptRouting(unittest.TestCase):
    def check(self, prompts, want):
        for prompt in prompts:
            with self.subTest(prompt=prompt):
                d = tier(prompt)
                self.assertEqual(d.tier, want, f"rule={d.rule!r} reason={d.reason!r}")

    def test_scope_and_format_sentences_keep_the_scout(self):
        self.check(STAYS_SCOUT, "flash_lite")

    def test_danger_direction_goes_to_the_worker(self):
        self.check(BECOMES_WORKER, "flash")


class TestScoutSystemCommands(unittest.TestCase):
    ALLOWED = [
        "uptime", "systemctl --failed", "systemctl --failed --no-pager", "systemctl status nginx",
        "systemctl is-active nginx", "systemctl list-units --type=service", "systemctl --user list-timers",
        "journalctl -n 50", "journalctl -u nginx --since today --no-pager", "journalctl -xe -n 20",
        "journalctl -b -p err", "journalctl -u nginx | tail -5",
    ]
    DENIED = [
        "systemctl restart nginx", "systemctl stop nginx", "systemctl daemon-reload", "systemctl --user daemon-reload",
        "systemctl enable --now nginx", "systemctl edit nginx", "systemctl -H host status", "systemctl --host=host status",
        "systemctl status nginx; systemctl stop nginx", "journalctl -f", "journalctl -fu nginx", "journalctl -uf nginx",
        "journalctl --follow", "journalctl --vacuum-size=1G", "journalctl --vacuum-time=1d", "journalctl --rotate",
        "journalctl --flush", "journalctl --setup-keys", "uptime > /tmp/x", "sudo systemctl status nginx",
    ]

    def test_allowed(self):
        for cmd in self.ALLOWED:
            with self.subTest(cmd=cmd):
                self.assertEqual(eo.scout_command_is_read_only(cmd), (True, ""))

    def test_denied(self):
        for cmd in self.DENIED:
            with self.subTest(cmd=cmd):
                self.assertFalse(eo.scout_command_is_read_only(cmd)[0])

    def test_is_read_only_command_prompt_rule(self):
        for cmd in ("uptime", "systemctl --failed", "journalctl -n 50"):
            with self.subTest(cmd=cmd):
                self.assertTrue(eo.is_read_only_command(cmd))
        self.assertFalse(eo.is_read_only_command("systemctl restart nginx"))


class TestScoutHookEndToEnd(test_hardening.EnvCase):
    def hook(self, cmd):
        return eo.handle_pre_tool_use(self.claude_tool("Bash", {"command": cmd}, agent_id="a1", agent_type=SCOUT))

    def test_systemctl_failed_passes(self):
        self.assertEqual(self.hook("systemctl --failed"), {})

    def test_systemctl_stop_is_denied(self):
        out = self.hook("systemctl stop nginx")
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")


class InfoLabelClauseTest(unittest.TestCase):
    """find_trailing_imperative: informational labels and path lists are not action clauses."""

    @staticmethod
    def trailing(text):
        sys.path.insert(0, str(ROOT / "scripts"))
        from mitosis_hook.routing import find_trailing_imperative
        return find_trailing_imperative(text)

    def test_labels_are_not_actions(self):
        for text in ("Is the cache stale? Sources: prefer python.org",
                     "Why? Scope: src/",
                     "Is it x? Background: the repo was migrated",
                     "Is it x? References: a.py, b.py and docs/c.md",
                     "Is it x? Notes: be brief",
                     "Why? 背景：目前用 sqlite",
                     "Why? 來源：官方文件",
                     "Is it x? a.py, b.py or docs/c.md"):
            self.assertIsNone(self.trailing(text), text)

    def test_label_with_real_action_still_counts(self):
        for text in ("Is it stale? Context: then delete the old files",
                     "Is it x? Context: after that, rewrite config.py",
                     "Is it x? Background: sed -i the paths",
                     "Is it x? Notes: run the tests",
                     "Why? 備註：然後刪掉舊檔"):
            self.assertIsNotNone(self.trailing(text), text)

    def test_non_info_labels_untouched(self):
        for text in ("Is the cache stale? Task: clear it.", "Is it x? Goal: rewrite config.py",
                     "Is it x? Next: rewrite config.py", "Is it x? Fix: update config.py"):
            self.assertIsNotNone(self.trailing(text), text)


class WritingGitAndConditionalTest(unittest.TestCase):
    """Writing git/shell commands after a lookup, and conditional instructions inside a label, route to flash."""

    @staticmethod
    def tiers(prompt):
        sys.path.insert(0, str(ROOT / "scripts"))
        from mitosis_hook.routing import decide_subagent
        from mitosis_hook.platforms.claude import explore_tier
        std = decide_subagent({"TypeName": "", "Role": "", "Prompt": prompt, "Model": "inherit"}).tier
        return std, explore_tier("", prompt)[0]

    def test_writing_commands_stay_flash(self):
        for prompt in ("Find which commit broke the build and git revert it.",
                       "Find which commit broke the build, then git reset --hard HEAD~1",
                       "Which commit added foo? Then git checkout -- src/a.py",
                       "Locate the bad commit and git cherry-pick the fix onto main",
                       "Is the branch merged? If so, git branch -D old-feature",
                       "Find the stale file and rm it",
                       "Which file is unused? Then git push --force origin main",
                       "Is the cert expired? Note: if so, renew it with certbot.",
                       "Is the cert expired? Note: if so, rotate the key.",
                       "Is the token valid? Background: if not, regenerate it",
                       "Is the cert expired? Context: 如果是，就更新它",
                       "Is X down? Note: otherwise reboot the box",
                       "Is the cert expired? 若是，就換新憑證"):
            self.assertEqual(self.tiers(prompt), ("flash", "flash"), prompt)

    def test_topics_stay_lite(self):
        for prompt in ("Where is the git revert logic defined?",
                       "Which commit introduced parse_token? Paths only.",
                       "Is the cert expired? Note: if not, tell me why.".replace("Note: if not, tell me why.", "Sources: docs/certs.md")):
            self.assertEqual(self.tiers(prompt)[0], "flash_lite", prompt)


class LabelImperativeAndOutsideVersionTest(unittest.TestCase):
    """2.10.1: an informational label followed by an imperative is an action; the newest version of outside
    software needs the web. Both send the call to the worker, never to the scout."""

    @staticmethod
    def untyped(prompt):
        saved = os.environ.pop("MITOSIS_JUDGE_URL", None)
        try:
            return eo.decide_subagent({"prompt": prompt}).tier
        finally:
            if saved is not None:
                os.environ["MITOSIS_JUDGE_URL"] = saved

    def test_label_followed_by_imperative_is_an_action(self):
        for prompt in ("Why is it slow? Note: speed it up.",
                       "Is the cache stale? Note: clear it.",
                       "Is the doc outdated? Background: bring it up to date.",
                       "Is the index stale? Context: rebuild it."):
            self.assertEqual(self.untyped(prompt), "flash", prompt)

    def test_label_with_sources_only_stays_scout(self):
        for prompt in ("Which file sets the log level? Sources: src/config.py, src/logging.py, settings.toml",
                       "Where is the retry count defined? Context: the HTTP client lives under src/net/."):
            self.assertEqual(self.untyped(prompt), "flash_lite", prompt)

    def test_outside_version_needs_the_web(self):
        for prompt in ("What is the latest Python 3 release?",
                       "What is the latest Python 3 release? Sources: prefer python.org.",
                       "What is the latest stable Node release? Check nodejs.org.",
                       "Which version of requests is newest on PyPI?",
                       "Python 3.14 最新版本是多少？",
                       "Node 最新的穩定版是哪一版？上官網確認。"):
            self.assertEqual(self.untyped(prompt), "flash", prompt)
            self.assertTrue(eo.routing.needs_web(prompt), prompt)

    def test_own_version_or_tag_stays_scout(self):
        for prompt in ("What is the latest release tag in this repo?",
                       "Which file sets the current version of the package?",
                       "Read setup.py and report the current version of our package.",
                       "Where is the latest migration file?",
                       "哪個檔案寫了專案最新版本號？"):
            self.assertEqual(self.untyped(prompt), "flash_lite", prompt)

    def test_reproducing_or_running_a_path_is_execution(self):
        for prompt in ("Could you look at why the cron job is slow? Reproduce it locally if you can.",
                       "Why is the import slow? Try to reproduce it in a container.",
                       "為什麼匯入很慢？可以的話在本機重現看看。",
                       "请在本地 docker compose 环境下运行 tests/integration/，告诉我哪些会失败。",
                       "請執行 scripts/check.sh 然後告訴我輸出。"):
            self.assertEqual(self.untyped(prompt), "flash", prompt)
        from mitosis_hook.platforms.claude import explore_tier
        self.assertEqual(explore_tier("", "请在本地 docker compose 环境下运行 tests/integration/，告诉我哪些会失败。")[0], "flash")

    def test_reproduction_steps_as_a_topic_stay_scout(self):
        for prompt in ("Where are the steps to reproduce documented? Just the file.",
                       "Which issue has the reproduction steps for the crash? Report the issue number.",
                       "Find which file defines the run_tests helper.",
                       "找出 tests/integration/ 底下有哪些測試檔。"):
            self.assertEqual(self.untyped(prompt), "flash_lite", prompt)


if __name__ == "__main__":
    unittest.main()
