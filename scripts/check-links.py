#!/usr/bin/env python3
"""Check relative links in Markdown files.

- Checks inline links / images, reference-style link definitions and
  HTML href/src attributes in every Markdown file of the repository.
- External URLs (http:, https:, mailto:, ...) are NOT checked, to avoid flaky
  results caused by network or third-party sites.
- Relative paths must exist in the repository (files or directories).
- Anchors (#heading) are checked for links to Markdown files in this
  repository, using GitHub-style heading IDs.
- Links inside fenced code blocks and inline code spans are ignored.

Python standard library only. Usage: python3 scripts/check-links.py [ROOT]
Exit status: 0 = no broken links, 1 = broken links found.
"""

from __future__ import annotations

import os
import re
import sys
import unicodedata
from urllib.parse import unquote

SKIP_DIRS = {".git", "node_modules"}

FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
INLINE_CODE_RE = re.compile(r"(`+)(?:(?!\1).)+?\1")
# [text](target "title") / ![alt](target)
INLINE_LINK_RE = re.compile(
    r"!?\[(?:[^\[\]]|\[[^\[\]]*\])*\]\(\s*(<[^>]*>|[^\s)]+)(?:\s+(?:\"[^\"]*\"|'[^']*'|\([^)]*\)))?\s*\)"
)
# [label]: target
REF_DEF_RE = re.compile(r"^ {0,3}\[[^\]]+\]:\s*(<[^>]*>|\S+)")
# <a href="..."> / <img src="...">
HTML_ATTR_RE = re.compile(r"""\b(?:href|src)\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
HEADING_RE = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.*?)[ \t]*#*[ \t]*$")
HTML_ID_RE = re.compile(r"""<a\s[^>]*\b(?:name|id)\s*=\s*["']([^"']+)["']""", re.IGNORECASE)


def iter_markdown_files(root: str):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            d for d in dirnames
            if d not in SKIP_DIRS and (not d.startswith(".") or d == ".github")
        )
        for name in sorted(filenames):
            if name.lower().endswith(".md"):
                yield os.path.join(dirpath, name)


def read_lines(path: str) -> list[str]:
    with open(path, encoding="utf-8") as f:
        return f.read().splitlines()


def non_code_lines(lines: list[str]):
    """Yield (line_number, text) outside fenced code blocks, inline code removed."""
    fence = None
    for i, line in enumerate(lines, start=1):
        m = FENCE_RE.match(line)
        if fence is None:
            if m:
                fence = m.group(1)
                continue
            yield i, INLINE_CODE_RE.sub("", line)
        else:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) \
                    and line.strip() == m.group(1):
                fence = None


def strip_inline_markup(text: str) -> str:
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)  # links / images -> text
    text = re.sub(r"<[^>]+>", "", text)  # HTML tags
    text = text.replace("`", "")
    text = re.sub(r"(\*{1,3})(\S.*?\S|\S)\1", r"\2", text)  # *emphasis*
    text = re.sub(r"(?<!\w)(_{1,3})(\S.*?\S|\S)\1(?!\w)", r"\2", text)  # _emphasis_
    return text


def github_slug(text: str) -> str:
    """Approximate GitHub's heading ID generation (github-slugger)."""
    text = strip_inline_markup(text).strip().lower()
    kept = []
    for ch in text:
        cat = unicodedata.category(ch)
        if ch in (" ", "-", "_") or cat[0] in ("L", "N", "M"):
            kept.append(ch)
    return "".join(kept).replace(" ", "-")


_anchor_cache: dict[str, set[str]] = {}


def anchors_of(path: str) -> set[str]:
    if path in _anchor_cache:
        return _anchor_cache[path]
    anchors: set[str] = set()
    counts: dict[str, int] = {}
    for _, line in non_code_lines(read_lines(path)):
        for m in HTML_ID_RE.finditer(line):
            anchors.add(m.group(1))
        h = HEADING_RE.match(line)
        if not h:
            continue
        slug = github_slug(h.group(2))
        n = counts.get(slug, 0)
        counts[slug] = n + 1
        anchors.add(slug if n == 0 else f"{slug}-{n}")
    _anchor_cache[path] = anchors
    return anchors


def check_target(root: str, md_path: str, target: str) -> str | None:
    """Return an error message, or None if the link is OK or not checked."""
    if target.startswith("<") and target.endswith(">"):
        target = target[1:-1]
    target = target.strip()
    if not target or SCHEME_RE.match(target) or target.startswith("//"):
        return None  # empty or external URL: not checked

    path_part, _, anchor = target.partition("#")
    path_part = unquote(path_part.split("?", 1)[0])
    anchor = unquote(anchor)

    if path_part == "":
        resolved = md_path  # same-file anchor
    elif path_part.startswith("/"):
        resolved = os.path.join(root, path_part.lstrip("/"))
    else:
        resolved = os.path.join(os.path.dirname(md_path), path_part)
    resolved = os.path.normpath(resolved)

    if os.path.relpath(resolved, root).startswith(".."):
        return "points outside the repository"
    if not os.path.exists(resolved):
        return "target not found"
    if anchor and os.path.isfile(resolved) and resolved.lower().endswith(".md"):
        if anchor.lower() not in {a.lower() for a in anchors_of(resolved)}:
            return f"anchor '#{anchor}' not found"
    return None


def main() -> int:
    root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
    errors = []
    checked = 0
    files = 0
    for md_path in iter_markdown_files(root):
        files += 1
        for lineno, line in non_code_lines(read_lines(md_path)):
            targets = [m.group(1) for m in INLINE_LINK_RE.finditer(line)]
            targets += [m.group(1) for m in HTML_ATTR_RE.finditer(line)]
            m = REF_DEF_RE.match(line)
            if m:
                targets.append(m.group(1))
            for target in targets:
                checked += 1
                err = check_target(root, md_path, target)
                if err:
                    rel = os.path.relpath(md_path, root)
                    errors.append(f"{rel}:{lineno}: {target} ({err})")

    for e in errors:
        print(e)
    print(
        f"check-links: {files} files, {checked} links, {len(errors)} broken",
        file=sys.stderr,
    )
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
