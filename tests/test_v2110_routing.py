"""2.11.0: "do not change anything" in everyday Chinese, against limits on where an edit goes."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from mitosis_hook.platforms.claude import explore_tier  # noqa: E402
from mitosis_hook.routing import READ_ONLY_EVIDENCE_RE, READ_ONLY_RE, decide_subagent  # noqa: E402

BANS = ["不要改任何東西。", "什麼都不要改。", "不要動任何檔案。", "別改東西。", "只看不改。", "不要修改任何檔案。", "請勿修改檔案。",
        "不要更動任何內容。", "不要改任何东西。", "别动任何文件。", "檔案都不要動。", "啥都别改。", "禁止任何修改。", "唯讀。"]
LIMITS = ["不要改任何其他東西。", "不要動其他檔案。", "其他什麼都不要改。", "除了 a.py 之外不要改任何檔案。", "別忘了更新文件。",
          "Do not change anything else.", "Do not modify any files except a.py."]


def tier(prompt, kind=""):
    return decide_subagent({"subagent_type": kind, "prompt": prompt}).tier


class TestNoEditDeclarations(unittest.TestCase):
    def test_bans_are_declarations_and_limits_are_not(self):
        for text in BANS:
            self.assertTrue(READ_ONLY_RE.search(text), text)
        for text in LIMITS:
            self.assertFalse(READ_ONLY_RE.search(text), text)

    def test_a_lookup_stays_a_lookup_with_any_ban(self):
        for ban in BANS:
            for question in ("找出 add 函式定義在哪個檔案。", "找出刪除快取的函式在哪裡。"):
                with self.subTest(question + ban):
                    self.assertEqual(tier(question + ban), "flash_lite")
                    self.assertEqual(tier(question + ban, "flash-lite-scout"), "flash_lite")
            self.assertEqual(explore_tier("", "查哪個 commit 修好了登入錯誤。" + ban)[0], "flash_lite", ban)

    def test_work_with_a_ban_or_a_limit_stays_on_the_worker(self):
        for prompt in ("修好登入錯誤，不要動其他檔案。", "找到那個 flag 然後關掉它，其他什麼都不要改。", "執行測試，不要改任何東西。",
                       "部署到 staging，什麼都不要改。", "重啟 nginx，什麼都不要動。", "重現一下登入錯誤，不要動任何程式碼。",
                       "Set the timeout to 30 in config.py. Do not change anything else."):
            for kind in ("", "flash-lite-scout", "flash-worker"):
                with self.subTest(prompt, kind=kind):
                    self.assertEqual(tier(prompt, kind), "flash")
            self.assertEqual(explore_tier("", prompt)[0], "flash", prompt)

    def test_an_everyday_ban_alone_does_not_prove_a_lookup(self):
        self.assertTrue(READ_ONLY_RE.search("不要動任何程式碼"))
        self.assertFalse(READ_ONLY_EVIDENCE_RE.search("不要動任何程式碼"))


if __name__ == "__main__":
    unittest.main()
