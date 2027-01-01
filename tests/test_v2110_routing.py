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
                       "部署到 staging，什麼都不要改。", "重啟 nginx，什麼都不要動。", "請勿修改檔案，重啟 nginx。", "重現一下登入錯誤，不要動任何程式碼。",
                       "Set the timeout to 30 in config.py. Do not change anything else."):
            for kind in ("", "flash-lite-scout", "flash-worker"):
                with self.subTest(prompt, kind=kind):
                    self.assertEqual(tier(prompt, kind), "flash")
            self.assertEqual(explore_tier("", prompt)[0], "flash", prompt)

    def test_a_ban_that_protects_one_thing_does_not_hide_the_edit(self):
        for prompt in ("更新 README.md 的安裝說明，不要動程式碼。", "把 a.py 重新命名為 b.py，不要改內容", "幫 utils.py 加上註解，不要改程式碼。",
                       "刪除 tmp 資料夾，不要動任何程式碼", "修復登入後不能編輯任何檔案", "修正訪客不可以更改任何文件，目前會報 500",
                       "不能修改密碼的問題處理一下"):
            with self.subTest(prompt):
                self.assertEqual(tier(prompt, "flash-lite-scout"), "flash")
                self.assertEqual(explore_tier("", prompt)[0], "flash")

    def test_an_everyday_mention_is_not_work(self):
        for prompt in ("找出其他修正登入錯誤的 commit，不要修改任何檔案", "看一下其他模組怎麼實作快取，不要修改", "總結其他遷移與重構的計畫，不要修改任何檔案",
                       "請列出部署到 staging 的服務", "幫我查部署到 production 的版本", "請說明部署到 staging 與 production 的差異",
                       "麻煩找出部署到 staging 的 workflow 檔", "staging 重新部署失敗的原因", "列出服務重啟的次數", "nginx 什麼時候重啟？", "使用者回報登入恢復正常，找出相關的 commit",
                       "找出 a.py 的用法。使用者說頁面恢復正常"):
            with self.subTest(prompt):
                self.assertEqual(tier(prompt, "flash-lite-scout"), "flash_lite")

    def test_an_everyday_ban_alone_does_not_prove_a_lookup(self):
        self.assertTrue(READ_ONLY_RE.search("不要動任何程式碼"))
        self.assertFalse(READ_ONLY_EVIDENCE_RE.search("不要動任何程式碼"))


if __name__ == "__main__":
    unittest.main()
