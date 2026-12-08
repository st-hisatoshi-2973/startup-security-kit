"""Shared helpers for the docs check script tests (standard library only)."""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest

SCRIPTS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_script(name: str):
    """Import scripts/<name>.py as a module without writing __pycache__."""
    sys.dont_write_bytecode = True
    path = os.path.join(SCRIPTS_DIR, name + ".py")
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ScriptTestCase(unittest.TestCase):
    """Runs a script against a temporary repository (self.repo)."""

    script = ""  # e.g. "check-links.py"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        self.repo = os.path.join(self.tmp, "repo")
        os.mkdir(self.repo)

    def write(self, rel: str, content: str = "") -> str:
        path = os.path.join(self.repo, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return path

    def run_script(self, timeout: float = 30):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
        return subprocess.run(
            [sys.executable, os.path.join(SCRIPTS_DIR, self.script), self.repo],
            capture_output=True, text=True, encoding="utf-8", env=env, timeout=timeout,
        )

    def assertSafeOutput(self, result, prefix: str):
        """Every output line must start with the fixed prefix (no '::' at line start)."""
        for stream in (result.stdout, result.stderr):
            for line in stream.splitlines():
                self.assertTrue(line.startswith(prefix), f"unexpected line: {line!r}")
                self.assertFalse(line.startswith("::"))
