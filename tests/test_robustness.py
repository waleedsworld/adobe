"""Robustness tests for the terminal/UI layer and CLI edge cases.

Pure stdlib (``unittest``) so it runs with zero extra dependencies:

    python -m unittest discover -s tests -v
"""

import io
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import ui  # noqa: E402


class _Tty(io.StringIO):
    """A StringIO that claims to be (or not be) a terminal."""

    def __init__(self, tty: bool):
        super().__init__()
        self._tty = tty

    def isatty(self) -> bool:  # noqa: D401
        return self._tty


class ColorPolicyTests(unittest.TestCase):
    def setUp(self):
        ui.set_color(None)
        self._env = {
            k: os.environ.pop(k)
            for k in ("NO_COLOR", "FORCE_COLOR", "CLICOLOR_FORCE", "TERM")
            if k in os.environ
        }

    def tearDown(self):
        ui.set_color(None)
        for k in ("NO_COLOR", "FORCE_COLOR", "CLICOLOR_FORCE", "TERM"):
            os.environ.pop(k, None)
        os.environ.update(self._env)

    def test_non_tty_disables_color(self):
        self.assertFalse(ui.color_enabled(_Tty(False)))

    def test_tty_enables_color(self):
        self.assertTrue(ui.color_enabled(_Tty(True)))

    def test_no_color_env_wins_over_force(self):
        os.environ["NO_COLOR"] = "1"
        os.environ["FORCE_COLOR"] = "1"
        self.assertFalse(ui.color_enabled(_Tty(True)))

    def test_force_color_on_pipe(self):
        os.environ["FORCE_COLOR"] = "1"
        self.assertTrue(ui.color_enabled(_Tty(False)))

    def test_term_dumb_disables_color(self):
        os.environ["TERM"] = "dumb"
        self.assertFalse(ui.color_enabled(_Tty(True)))

    def test_explicit_override_beats_env(self):
        os.environ["NO_COLOR"] = "1"
        ui.set_color(True)
        self.assertTrue(ui.color_enabled(_Tty(False)))

    def test_style_noop_without_color(self):
        ui.set_color(False)
        self.assertEqual(ui.style("hi", "red", "bold"), "hi")

    def test_style_wraps_with_color(self):
        ui.set_color(True)
        out = ui.style("hi", "red")
        self.assertTrue(out.startswith("\033["))
        self.assertTrue(out.endswith("\033[0m"))


class WidthTests(unittest.TestCase):
    def setUp(self):
        self._cols = os.environ.pop("COLUMNS", None)

    def tearDown(self):
        if self._cols is not None:
            os.environ["COLUMNS"] = self._cols
        else:
            os.environ.pop("COLUMNS", None)

    def test_columns_env_respected(self):
        os.environ["COLUMNS"] = "42"
        self.assertEqual(ui.term_width(), 42)

    def test_garbage_columns_falls_back(self):
        os.environ["COLUMNS"] = "not-a-number"
        self.assertGreaterEqual(ui.term_width(default=77), 1)

    def test_width_never_below_one(self):
        os.environ["COLUMNS"] = "0"
        self.assertGreaterEqual(ui.term_width(), 1)

    def test_wrap_on_degenerate_width_does_not_crash(self):
        os.environ["COLUMNS"] = "1"
        out = ui.wrap("a fairly long sentence that cannot wrap to one column")
        self.assertIn("fairly", out)

    def test_rule_fits_width(self):
        os.environ["COLUMNS"] = "10"
        self.assertEqual(ui.rule("="), "=" * 10)

    def test_wrap_indent_applied(self):
        os.environ["COLUMNS"] = "20"
        out = ui.wrap("one two three four five six", indent=">>")
        self.assertTrue(all(line.startswith(">>") for line in out.split("\n")))


class EmitTests(unittest.TestCase):
    def test_kv_stacks_when_too_narrow(self):
        os.environ["COLUMNS"] = "8"
        try:
            buf = _Tty(False)
            ui.kv("host", "example.com/some/long/path", stream=buf)
            self.assertIn("host", buf.getvalue())
        finally:
            os.environ.pop("COLUMNS", None)

    def test_semantic_helpers_write(self):
        buf = _Tty(False)
        ui.info("hello", stream=buf)
        ui.success("done", stream=buf)
        text = buf.getvalue()
        self.assertIn("hello", text)
        self.assertIn("done", text)


if __name__ == "__main__":
    unittest.main()
