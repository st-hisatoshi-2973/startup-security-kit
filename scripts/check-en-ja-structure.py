#!/usr/bin/env python3
"""Check that docs/en and docs/ja have the same file structure.

English (docs/en) is the primary language and Japanese (docs/ja) is the
translation, so every file must exist on both sides with the same relative
path. Other directories under docs/ (e.g. docs/ai-review) are not checked.

Python standard library only. Usage: python3 scripts/check-en-ja-structure.py [ROOT]
Exit status: 0 = structures match, 1 = mismatch found.
"""

from __future__ import annotations

import os
import sys

LANG_DIRS = ("en", "ja")


def list_files(base: str) -> set[str]:
    files = set()
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = [d for d in dirnames if not d.startswith(".")]
        for name in filenames:
            if name.startswith("."):
                continue
            rel = os.path.relpath(os.path.join(dirpath, name), base)
            files.add(rel.replace(os.sep, "/"))
    return files


def main() -> int:
    root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
    trees = {}
    for lang in LANG_DIRS:
        base = os.path.join(root, "docs", lang)
        if not os.path.isdir(base):
            print(f"docs/{lang}/ not found")
            return 1
        trees[lang] = list_files(base)

    en, ja = trees["en"], trees["ja"]
    errors = [f"missing in docs/ja/: {p} (exists in docs/en/)" for p in sorted(en - ja)]
    errors += [f"missing in docs/en/: {p} (exists in docs/ja/)" for p in sorted(ja - en)]

    for e in errors:
        print(e)
    print(
        f"check-en-ja-structure: en={len(en)} files, ja={len(ja)} files, "
        f"{len(errors)} mismatches",
        file=sys.stderr,
    )
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
