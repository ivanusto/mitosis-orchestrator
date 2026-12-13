"""v2.9.0: gpt-6.3-astra classification and documentation checks."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


class TestV290ModelsDocs(unittest.TestCase):
    def test_astra_63_is_frontier(self):
        from mitosis_hook.models import is_frontier_tier as is_frontier
        for name in ("gpt-6.3-astra", "GPT-6.3-Astra", "gpt-6.3-astra-high"):
            self.assertTrue(is_frontier(name), name)

    def test_readmes_mention_model(self):
        for name in ("README.md", "README.zh-TW.md"):
            self.assertIn("gpt-6.3-astra", (ROOT / name).read_text(encoding="utf-8"), name)

    def test_no_em_dash(self):
        for name in ("README.md", "README.zh-TW.md", "rules/AGENTS.md", "skills/orchestrate/SKILL.md"):
            self.assertNotIn("—", (ROOT / name).read_text(encoding="utf-8"), name)


if __name__ == "__main__":
    unittest.main()
