"""Replies are shown as plain text: turn the Markdown a model sometimes writes into plain lines.

The chat, Sathi and the morning brief show text as it is, so `**bold**`, `### headings` and Markdown tables
would appear as raw symbols. The prompts ask for plain text; this is the safety net.
"""

from __future__ import annotations

import re

_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+")
_STAR_BULLET = re.compile(r"^(\s*)[*•]\s+")
_BOLD = re.compile(r"(\*\*|__)(?=\S)(.+?)(?<=\S)\1")
_ITALIC = re.compile(r"(?<![\w*])\*(?=[^\s*])([^*\n]+?)(?<=[^\s*])\*(?![\w*])")
_SEPARATOR_CELL = re.compile(r":?-{2,}:?")


def _cells(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def _is_row(line: str) -> bool:
    s = line.strip()
    return s.startswith("|") and s.count("|") >= 2


def _is_separator(line: str) -> bool:
    cells = [c for c in _cells(line) if c]
    return bool(cells) and all(_SEPARATOR_CELL.fullmatch(c) for c in cells)


def _table(lines: list[str]) -> list[str]:
    """A Markdown table becomes one "- " line per row; with a header row, each value gets its column name."""
    if len(lines) >= 2 and _is_separator(lines[1]):
        head = _cells(lines[0])
        out = []
        for line in lines[2:]:
            if _is_separator(line):
                continue
            row = _cells(line)
            parts = [f"{h}: {v}" if h else v for h, v in zip(head, row, strict=False) if v]
            parts += [v for v in row[len(head):] if v]
            if parts:
                out.append("- " + "; ".join(parts))
        return out or ["- " + " · ".join(c for c in head if c)]
    return ["- " + " · ".join(c for c in _cells(line) if c)
            for line in lines if not _is_separator(line) and any(_cells(line))]


def plain_text(text: str) -> str:
    """Remove Markdown symbols and keep the words, the line breaks and "- " lists."""
    if not text:
        return text
    lines = text.replace("\r\n", "\n").split("\n")
    out: list[str] = []
    i = 0
    while i < len(lines):
        if _is_row(lines[i]):
            j = i
            while j < len(lines) and _is_row(lines[j]):
                j += 1
            out.extend(_table(lines[i:j]))
            i = j
            continue
        line = _HEADING.sub("", lines[i])
        line = _STAR_BULLET.sub(r"\1- ", line)
        out.append(line)
        i += 1
    s = "\n".join(out)
    s = _BOLD.sub(r"\2", s)
    s = s.replace("**", "")
    s = _ITALIC.sub(r"\1", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()
