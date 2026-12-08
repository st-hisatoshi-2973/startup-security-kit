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

Hardening (the input is untrusted: it may come from a pull request):
- Symbolic links in the repository are reported as errors and never read or
  followed. Link targets are resolved with realpath and must stay inside the
  repository; targets that go through a symbolic link are not read.
- File names and link targets are escaped before printing (control
  characters, newlines), and every output line starts with a fixed prefix, so
  a crafted name cannot inject GitHub Actions workflow commands (::error ...).
- All regular expressions run in linear time, and lines longer than
  MAX_LINE_LENGTH are reported as errors and not parsed.

Python standard library only. Usage: python3 scripts/check-links.py [ROOT]
Exit status: 0 = no broken links, 1 = broken links or other errors found.
"""

from __future__ import annotations

import os
import re
import sys
import unicodedata
from urllib.parse import unquote

PREFIX = "check-links: "
SKIP_DIRS = {".git", "node_modules"}
# Longest line in the current documents is < 500 characters.
MAX_LINE_LENGTH = 10_000

FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
BACKTICKS_RE = re.compile(r"`+")
# [text](target "title") / ![alt](target)
# Linear time: the link text cannot contain unbalanced brackets, and the
# destination cannot contain "(", ")", "<" or whitespace, so a scan started at
# one "[" never runs past the next link candidate.
INLINE_LINK_RE = re.compile(
    r"!?\[(?:[^\[\]]|\[[^\[\]]*\])*\]"
    r"\(\s*(<[^<>]*>|[^\s()<]+)"
    r"(?:\s+(?:\"[^\"]*\"|'[^']*'|\([^()]*\)))?\s*\)"
)
# [label]: target
REF_DEF_RE = re.compile(r"^ {0,3}\[[^\[\]]+\]:\s*(<[^<>]*>|\S+)")
# <a href="..."> / <img src="...">
HTML_ATTR_RE = re.compile(r"""\b(?:href|src)\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
HEADING_RE = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*))?$")
HTML_ID_RE = re.compile(r"""<a\s[^<>]*?\b(?:name|id)\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
MD_LINK_TEXT_RE = re.compile(r"!?\[([^\[\]]*)\]\([^()]*\)")
HTML_TAG_RE = re.compile(r"<[^<>]+>")
UNDERSCORES_RE = re.compile(r"_+")


def escape(text: str) -> str:
    """Make an untrusted string safe to print on one log line.

    Control characters (including newlines and CR), format characters (e.g.
    bidi overrides), line/paragraph separators and lone surrogates (undecodable
    file name bytes) are written as \\xNN / \\uNNNN; backslashes are doubled.
    """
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


def is_within(path: str, root: str) -> bool:
    return path == root or path.startswith(root.rstrip(os.sep) + os.sep)


def iter_entries(root: str):
    """Yield ("md", path) for Markdown files and ("symlink", path) for links.

    Symbolic links (files or directories) are never followed or read.
    """
    for dirpath, dirnames, filenames in os.walk(root):
        kept = []
        for d in sorted(dirnames):
            if d in SKIP_DIRS or (d.startswith(".") and d != ".github"):
                continue
            path = os.path.join(dirpath, d)
            if os.path.islink(path):
                yield "symlink", path
            else:
                kept.append(d)
        dirnames[:] = kept
        for name in sorted(filenames):
            path = os.path.join(dirpath, name)
            if os.path.islink(path):
                yield "symlink", path
            elif name.lower().endswith(".md"):
                yield "md", path


def read_lines(path: str) -> list[str]:
    with open(path, encoding="utf-8") as f:
        return f.read().splitlines()


def strip_code_spans(line: str) -> str:
    """Remove inline code spans (CommonMark backtick runs) in linear time."""
    runs = [(m.start(), m.end()) for m in BACKTICKS_RE.finditer(line)]
    if not runs:
        return line
    # next_same[i] = index of the next run with the same length as run i
    next_same = [-1] * len(runs)
    last_by_len: dict[int, int] = {}
    for i in range(len(runs) - 1, -1, -1):
        length = runs[i][1] - runs[i][0]
        next_same[i] = last_by_len.get(length, -1)
        last_by_len[length] = i
    out = []
    pos = 0
    i = 0
    while i < len(runs):
        j = next_same[i]
        if j == -1:
            i += 1  # unmatched backticks are literal text
            continue
        out.append(line[pos:runs[i][0]])
        pos = runs[j][1]
        i = j + 1
    out.append(line[pos:])
    return "".join(out)


def non_code_lines(lines: list[str], long_lines: list[int] | None = None):
    """Yield (line_number, text) outside fenced code blocks, inline code removed.

    Lines longer than MAX_LINE_LENGTH are skipped (their numbers are appended
    to long_lines when given).
    """
    fence = None
    for i, line in enumerate(lines, start=1):
        if len(line) > MAX_LINE_LENGTH:
            if long_lines is not None:
                long_lines.append(i)
            continue
        m = FENCE_RE.match(line)
        if fence is None:
            if m:
                fence = m.group(1)
                continue
            yield i, strip_code_spans(line)
        else:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) \
                    and line.strip() == m.group(1):
                fence = None


def extract_targets(line: str) -> list[str]:
    targets = [m.group(1) for m in INLINE_LINK_RE.finditer(line)]
    targets += [m.group(1) for m in HTML_ATTR_RE.finditer(line)]
    m = REF_DEF_RE.match(line)
    if m:
        targets.append(m.group(1))
    return targets


def _strip_emphasis_underscores(m: re.Match) -> str:
    s = m.string
    before = s[m.start() - 1] if m.start() > 0 else " "
    after = s[m.end()] if m.end() < len(s) else " "
    # keep intraword underscores (snake_case); drop emphasis delimiters
    if before.isalnum() and after.isalnum():
        return m.group(0)
    return ""


def strip_inline_markup(text: str) -> str:
    text = MD_LINK_TEXT_RE.sub(r"\1", text)  # links / images -> text
    text = HTML_TAG_RE.sub("", text)  # HTML tags
    text = text.replace("`", "")
    # "*" is punctuation and removed by github_slug anyway
    return UNDERSCORES_RE.sub(_strip_emphasis_underscores, text)  # _emphasis_


def heading_text(line: str) -> str | None:
    h = HEADING_RE.match(line)
    if not h:
        return None
    text = (h.group(2) or "").rstrip(" \t")
    # optional closing sequence: " ###" (or the whole content being "###")
    without_hashes = text.rstrip("#")
    if without_hashes == "":
        return ""
    if without_hashes != text and without_hashes[-1] in " \t":
        text = without_hashes.rstrip(" \t")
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
    """Lower-cased anchors of a Markdown file (path must be checked by caller)."""
    if path in _anchor_cache:
        return _anchor_cache[path]
    anchors: set[str] = set()
    counts: dict[str, int] = {}
    try:
        lines = read_lines(path)
    except (OSError, UnicodeDecodeError):
        lines = []  # reported when the file itself is checked
    for _, line in non_code_lines(lines):
        for m in HTML_ID_RE.finditer(line):
            anchors.add(m.group(1).lower())
        text = heading_text(line)
        if text is None:
            continue
        slug = github_slug(text)
        n = counts.get(slug, 0)
        counts[slug] = n + 1
        anchors.add((slug if n == 0 else f"{slug}-{n}").lower())
    _anchor_cache[path] = anchors
    return anchors


def check_target(root: str, md_path: str, target: str) -> str | None:
    """Return an error message, or None if the link is OK or not checked.

    root must be a realpath; md_path must be a regular file under it.
    """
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

    if not is_within(resolved, root):
        return "points outside the repository"
    real = os.path.realpath(resolved)
    if not is_within(real, root):
        return "points outside the repository"
    if real != resolved:
        return "goes through a symbolic link"
    if not os.path.exists(real):
        return "target not found"
    if anchor and os.path.isfile(real) and real.lower().endswith(".md"):
        if anchor.lower() not in anchors_of(real):
            return f"anchor '#{anchor}' not found"
    return None


def main() -> int:
    root = os.path.realpath(sys.argv[1] if len(sys.argv) > 1 else ".")
    errors = []
    checked = 0
    files = 0
    for kind, path in iter_entries(root):
        rel = os.path.relpath(path, root)
        if kind == "symlink":
            errors.append(f"{escape(rel)}: symbolic link (not allowed, not followed)")
            continue
        files += 1
        try:
            lines = read_lines(path)
        except (OSError, UnicodeDecodeError) as e:
            errors.append(f"{escape(rel)}: cannot read as UTF-8 ({type(e).__name__})")
            continue
        long_lines: list[int] = []
        for lineno, line in non_code_lines(lines, long_lines):
            for target in extract_targets(line):
                checked += 1
                err = check_target(root, path, target)
                if err:
                    errors.append(f"{escape(rel)}:{lineno}: {escape(target)} ({escape(err)})")
        for lineno in long_lines:
            errors.append(
                f"{escape(rel)}:{lineno}: line too long "
                f"(more than {MAX_LINE_LENGTH} characters, not checked)"
            )

    for e in errors:
        report(e)
    report(f"{files} files, {checked} links, {len(errors)} errors", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
