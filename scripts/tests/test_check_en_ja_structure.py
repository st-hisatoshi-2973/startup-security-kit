"""Tests for scripts/check-en-ja-structure.py.

Run: PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s scripts/tests -t scripts/tests
"""

from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ScriptTestCase  # noqa: E402

PREFIX = "check-en-ja-structure: "


class StructureCases(ScriptTestCase):
    script = "check-en-ja-structure.py"

    def setUp(self):
        super().setUp()
        for lang in ("en", "ja"):
            self.write(f"docs/{lang}/README.md", "# x\n")
            self.write(f"docs/{lang}/topic/overview.md", "# x\n")
        self.write("docs/ai-review/only-here.md", "# x\n")

    def test_matching_structure_passes(self):
        r = self.run_script()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("en=2 files, ja=2 files, 0 errors", r.stderr)
        self.assertSafeOutput(r, PREFIX)

    def test_missing_files_detected(self):
        os.remove(os.path.join(self.repo, "docs/ja/topic/overview.md"))
        self.write("docs/ja/extra.md", "# x\n")
        r = self.run_script()
        self.assertEqual(r.returncode, 1)
        self.assertIn("missing in docs/ja/: topic/overview.md (exists in docs/en/)", r.stdout)
        self.assertIn("missing in docs/en/: extra.md (exists in docs/ja/)", r.stdout)
        self.assertSafeOutput(r, PREFIX)

    def test_symlinks_are_errors(self):
        outside = os.path.join(self.tmp, "outside")
        os.mkdir(outside)
        with open(os.path.join(outside, "secret.md"), "w") as f:
            f.write("x\n")
        os.symlink(outside, os.path.join(self.repo, "docs/en/linkdir"))
        os.symlink(os.path.join(outside, "secret.md"), os.path.join(self.repo, "docs/ja/link.md"))
        r = self.run_script()
        self.assertEqual(r.returncode, 1)
        self.assertIn("docs/en/linkdir: symbolic link (not allowed, not followed)", r.stdout)
        self.assertIn("docs/ja/link.md: symbolic link (not allowed, not followed)", r.stdout)
        self.assertNotIn("secret.md", r.stdout)

    def test_symlinked_language_directory_is_error(self):
        os.rename(os.path.join(self.repo, "docs/ja"), os.path.join(self.tmp, "ja"))
        os.symlink(os.path.join(self.tmp, "ja"), os.path.join(self.repo, "docs/ja"))
        r = self.run_script()
        self.assertEqual(r.returncode, 1)
        self.assertIn("docs/ja: symbolic link (not allowed, not followed)", r.stdout)

    @unittest.skipUnless(sys.platform.startswith("linux"), "file names with newlines need Linux")
    def test_newline_in_file_name_is_escaped(self):
        self.write("docs/ja/x\n::error title=spoof::injected.md", "# x\n")
        r = self.run_script()
        self.assertEqual(r.returncode, 1)
        self.assertIn("missing in docs/en/: x\\x0a::error title=spoof::injected.md", r.stdout)
        self.assertSafeOutput(r, PREFIX)


if __name__ == "__main__":
    unittest.main()
