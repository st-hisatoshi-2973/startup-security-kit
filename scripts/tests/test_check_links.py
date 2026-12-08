"""Tests for scripts/check-links.py.

Run: PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s scripts/tests -t scripts/tests
"""

from __future__ import annotations

import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ScriptTestCase, load_script  # noqa: E402

PREFIX = "check-links: "
SECRET = "leaked-token-ABC123"


class NormalCases(ScriptTestCase):
    script = "check-links.py"

    def test_valid_links_pass(self):
        self.write("docs/a.md", "# Title\n\n## 概要と目的\n\n## CI/CD のセキュリティ設計パターン\n")
        self.write("docs/b.md", "\n".join([
            "[file](./a.md)",
            "[ja anchor](./a.md#概要と目的)",
            "[ja anchor encoded](./a.md#%E6%A6%82%E8%A6%81%E3%81%A8%E7%9B%AE%E7%9A%84)",
            "[mixed](a.md#cicd-のセキュリティ設計パターン)",
            "[self](#local-heading)",
            "[root](/docs/a.md)",
            "[dir](../docs/)",
            "[ext](https://example.com/does-not-exist)",
            "",
            "## Local heading",
            "",
        ]))
        r = self.run_script()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("2 files, 8 links, 0 errors", r.stderr)
        self.assertSafeOutput(r, PREFIX)

    def test_broken_link_and_anchor_detected(self):
        self.write("docs/a.md", "# Title\n")
        self.write("docs/b.md", "[x](./missing.md)\n[y](./a.md#no-such-heading)\n")
        r = self.run_script()
        self.assertEqual(r.returncode, 1)
        self.assertIn("docs/b.md:1: ./missing.md (target not found)", r.stdout)
        self.assertIn("docs/b.md:2: ./a.md#no-such-heading (anchor '#no-such-heading' not found)",
                      r.stdout)
        self.assertSafeOutput(r, PREFIX)

    def test_links_in_code_are_ignored(self):
        self.write("docs/a.md", "\n".join([
            "Inline `[x](./missing1.md)` code, ``[y](./missing2.md) ` x`` too.",
            "```",
            "[z](./missing3.md)",
            "```",
            "~~~~md",
            "[w](./missing4.md)",
            "~~~~",
            "",
        ]))
        r = self.run_script()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("0 links", r.stderr)

    def test_outside_repository(self):
        self.write("docs/a.md", "[x](../../outside.md)\n")
        with open(os.path.join(self.tmp, "outside.md"), "w") as f:
            f.write("x\n")
        r = self.run_script()
        self.assertEqual(r.returncode, 1)
        self.assertIn("(points outside the repository)", r.stdout)


class SymlinkCases(ScriptTestCase):
    """S1: symbolic links are reported and never read or followed."""

    script = "check-links.py"

    def setUp(self):
        super().setUp()
        self.outside_dir = os.path.join(self.tmp, "outside")
        os.mkdir(self.outside_dir)
        self.outside_file = os.path.join(self.outside_dir, "secret.md")
        with open(self.outside_file, "w") as f:
            f.write(f"[x]({SECRET})\n# {SECRET}\n")
        self.write("README.md", "# Readme\n")

    def test_symlink_file_to_outside(self):
        os.symlink(self.outside_file, os.path.join(self.repo, "evil.md"))
        r = self.run_script()
        self.assertEqual(r.returncode, 1)
        self.assertIn("evil.md: symbolic link (not allowed, not followed)", r.stdout)
        self.assertNotIn(SECRET, r.stdout + r.stderr)

    def test_symlink_directory_to_outside(self):
        os.symlink(self.outside_dir, os.path.join(self.repo, "evildir"))
        r = self.run_script()
        self.assertEqual(r.returncode, 1)
        self.assertIn("evildir: symbolic link (not allowed, not followed)", r.stdout)
        self.assertNotIn(SECRET, r.stdout + r.stderr)

    def test_link_and_anchor_through_symlink_not_read(self):
        os.symlink(self.outside_dir, os.path.join(self.repo, "evildir"))
        self.write("docs/a.md", f"[x](../evildir/secret.md#{SECRET.lower()})\n")
        r = self.run_script()
        self.assertEqual(r.returncode, 1)
        self.assertIn("(points outside the repository)", r.stdout)
        # the anchor must not be confirmed by reading the outside file
        self.assertNotIn("anchor", r.stdout)

    def test_symlink_inside_repository_is_reported(self):
        os.symlink("README.md", os.path.join(self.repo, "alias.md"))
        self.write("docs/a.md", "[x](../alias.md#readme)\n")
        r = self.run_script()
        self.assertEqual(r.returncode, 1)
        self.assertIn("alias.md: symbolic link (not allowed, not followed)", r.stdout)
        self.assertIn("docs/a.md:1: ../alias.md#readme (goes through a symbolic link)", r.stdout)


@unittest.skipUnless(sys.platform.startswith("linux"), "file names with newlines need Linux")
class LogInjectionCases(ScriptTestCase):
    """S2: crafted names / targets cannot start a workflow command line."""

    script = "check-links.py"

    def test_newline_in_file_name(self):
        self.write("x\n::error title=spoof::injected/a.md", "[x](./missing.md)\n")
        r = self.run_script()
        self.assertEqual(r.returncode, 1)
        self.assertIn("x\\x0a::error title=spoof::injected/a.md:1: ./missing.md", r.stdout)
        self.assertSafeOutput(r, PREFIX)

    def test_workflow_command_as_file_name(self):
        self.write("::error::spoof.md", "[x](./missing.md)\n")
        r = self.run_script()
        self.assertEqual(r.returncode, 1)
        self.assertSafeOutput(r, PREFIX)

    def test_control_characters_in_target(self):
        # (CR / LF split lines, so they are covered by the file name tests)
        self.write("a.md", "[x](<./a\x1b[31m::error::b\x07\u202e.md>)\n")
        r = self.run_script()
        self.assertEqual(r.returncode, 1)
        self.assertIn("<./a\\x1b[31m::error::b\\x07\\u202e.md> (target not found)", r.stdout)
        self.assertSafeOutput(r, PREFIX)


class RedosCases(ScriptTestCase):
    """S3: link extraction runs in linear time; very long lines are errors."""

    script = "check-links.py"
    # Under the old regex, 20,000 repetitions of "[a](" took about 38 seconds.
    PATTERNS = ["[a](", "[a](<", "![", "[", "[[a]", "`", "``a`", "<a ", "href=\"", "[a](b \"", "_a "]
    REPEAT = 100_000
    LIMIT_SECONDS = 3.0

    @classmethod
    def setUpClass(cls):
        cls.mod = load_script("check-links")

    def test_extract_targets_is_linear(self):
        for pattern in self.PATTERNS:
            line = pattern * self.REPEAT
            with self.subTest(pattern=pattern):
                start = time.monotonic()
                self.mod.extract_targets(self.mod.strip_code_spans(line))
                self.assertLess(time.monotonic() - start, self.LIMIT_SECONDS)

    def test_heading_and_slug_are_linear(self):
        for line in ["# " + " " * self.REPEAT + "x", "# " + "# " * self.REPEAT + "x",
                     "## " + "_a " * self.REPEAT, "# " + "*a " * self.REPEAT]:
            with self.subTest(line=line[:8]):
                start = time.monotonic()
                self.mod.github_slug(self.mod.heading_text(line))
                self.assertLess(time.monotonic() - start, self.LIMIT_SECONDS)

    def test_long_line_is_reported_quickly(self):
        self.write("p.md", "[a](" * self.REPEAT + "\n")
        start = time.monotonic()
        r = self.run_script()
        self.assertLess(time.monotonic() - start, 10)
        self.assertEqual(r.returncode, 1)
        self.assertIn("p.md:1: line too long (more than 10000 characters, not checked)", r.stdout)

    def test_line_at_limit_is_checked_quickly(self):
        self.write("p.md", ("[a](" * 2500)[:10_000] + "\n")
        start = time.monotonic()
        r = self.run_script()
        self.assertLess(time.monotonic() - start, 10)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
