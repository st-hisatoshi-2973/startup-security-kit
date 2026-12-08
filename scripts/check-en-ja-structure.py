#!/usr/bin/env python3
"""Check that docs/en and docs/ja have the same file structure.

English (docs/en) is the primary language and Japanese (docs/ja) is the
translation, so every file must exist on both sides with the same relative
path. Other directories under docs/ (e.g. docs/ai-review) are not checked.

Hardening (the input is untrusted: it may come from a pull request):
- Symbolic links (files or directories, including docs, docs/en and docs/ja
  themselves) are reported as errors and never followed. Documentation does
  not need symbolic links, and this keeps the rule the same as check-links.py.
- File names are escaped before printing (control characters, newlines), and
  every output line starts with a fixed prefix, so a crafted name cannot
  inject GitHub Actions workflow commands (::error ...).

Python standard library only. Usage: python3 scripts/check-en-ja-structure.py [ROOT]
Exit status: 0 = structures match, 1 = mismatch or other errors found.
"""

from __future__ import annotations

import os
import sys
import unicodedata

PREFIX = "check-en-ja-structure: "
LANG_DIRS = ("en", "ja")


def escape(text: str) -> str:
    """Make an untrusted string safe to print on one log line (see check-links.py)."""
    out = []
    for ch in text:
        if ch == "\\":
            out.append("\\\\")
        elif unicodedata.category(ch) in ("Cc", "Cf", "Cs", "Zl", "Zp"):
            code = ord(ch)
            out.append(f"\\x{code:02x}" if code < 0x100 else f"\\u{code:04x}")
        else:
            out.append(ch)
    return "".join(out)


def report(message: str, file=None) -> None:
    print(PREFIX + message, file=file or sys.stdout)


def list_files(base: str, symlinks: list[str]) -> set[str]:
    """Relative paths of regular files under base; symlinks are collected."""
    files = set()
    for dirpath, dirnames, filenames in os.walk(base):
        kept = []
        for d in dirnames:
            if d.startswith("."):
                continue
            if os.path.islink(os.path.join(dirpath, d)):
                symlinks.append(os.path.join(dirpath, d))
            else:
                kept.append(d)
        dirnames[:] = kept
        for name in filenames:
            if name.startswith("."):
                continue
            path = os.path.join(dirpath, name)
            if os.path.islink(path):
                symlinks.append(path)
                continue
            files.add(os.path.relpath(path, base).replace(os.sep, "/"))
    return files


def main() -> int:
    root = os.path.realpath(sys.argv[1] if len(sys.argv) > 1 else ".")
    symlinks: list[str] = []
    trees = {}
    for sub in ("docs",) + tuple(os.path.join("docs", lang) for lang in LANG_DIRS):
        if os.path.islink(os.path.join(root, sub)):
            report(f"{sub}: symbolic link (not allowed, not followed)")
            return 1
    for lang in LANG_DIRS:
        base = os.path.join(root, "docs", lang)
        if not os.path.isdir(base):
            report(f"docs/{lang}/ not found")
            return 1
        trees[lang] = list_files(base, symlinks)

    en, ja = trees["en"], trees["ja"]
    errors = [
        f"{escape(os.path.relpath(p, root))}: symbolic link (not allowed, not followed)"
        for p in sorted(symlinks)
    ]
    errors += [f"missing in docs/ja/: {escape(p)} (exists in docs/en/)" for p in sorted(en - ja)]
    errors += [f"missing in docs/en/: {escape(p)} (exists in docs/ja/)" for p in sorted(ja - en)]

    for e in errors:
        report(e)
    report(
        f"en={len(en)} files, ja={len(ja)} files, {len(errors)} errors",
        file=sys.stderr,
    )
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
