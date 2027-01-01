"""Lazily compiled patterns: nothing compiles on import, and every pattern is valid and behaves like re.Pattern."""

import copy
import importlib
import re
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _support  # noqa: E402

sys.path.insert(0, str(_support.ROOT / "scripts"))
common = importlib.import_module("mitosis_hook.common")
MODULES = ("routing", "guards")


def patterns():
    for name in MODULES:
        module = importlib.import_module("mitosis_hook." + name)
        for attr, value in vars(module).items():
            if isinstance(value, common.LazyPattern):
                yield name + "." + attr, value


class TestLazyPatterns(unittest.TestCase):
    def test_every_pattern_compiles(self):
        found = dict(patterns())
        self.assertGreater(len(found), 200)
        for name, value in found.items():
            with self.subTest(name):
                self.assertIsInstance(value.compiled(), re.Pattern)

    def test_import_compiles_none_of_them(self):
        code = (
            "import sys; sys.path.insert(0, 'scripts')\n"
            "from mitosis_hook import common, guards, routing\n"
            "done = [n for m in (guards, routing) for n, v in vars(m).items()\n"
            "        if isinstance(v, common.LazyPattern) and v._compiled is not None]\n"
            "sys.exit('compiled on import: %s' % done if done else 0)\n"
        )
        run = subprocess.run([sys.executable, "-c", code], cwd=str(_support.ROOT), capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_behaves_like_a_compiled_pattern(self):
        lazy, real = common.lazy_re(r"(a)(b)?", re.I), re.compile(r"(a)(b)?", re.I)
        self.assertEqual(lazy.pattern, real.pattern)
        self.assertIsNone(lazy._compiled)
        self.assertEqual(lazy.flags, real.flags)
        self.assertEqual(lazy.sub("x", "ABa"), real.sub("x", "ABa"))
        self.assertEqual([m.span() for m in lazy.finditer("ABa")], [m.span() for m in real.finditer("ABa")])
        self.assertEqual(copy.copy(lazy).split("xay"), real.split("xay"))
        with self.assertRaises(AttributeError):
            lazy.no_such_method


if __name__ == "__main__":
    unittest.main()
