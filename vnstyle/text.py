"""Basic Vietnamese text handling: normalisation, paragraphs, sentences, syllable tokens.

Everything here is rule-based and dependency-free. A "word" in this package is a
syllable (âm tiết): Vietnamese is written with spaces between syllables, so
splitting on whitespace is a cheap and predictable approximation. Proper word
segmentation (underthesea / pyvi) is deliberately not used.
"""

from __future__ import annotations

import re
import unicodedata

__all__ = [
    "normalize",
    "split_lines",
    "split_paragraphs",
    "split_sentences",
    "split_line",
    "tokenize",
    "is_bullet_line",
    "is_heading_line",
    "strip_markdown",
    "find_bold",
    "ABBREVIATIONS",
]

# Abbreviations that are followed by a dot but do not end a sentence
# (they normally precede a name or a noun). Compared case-sensitively and
# also in a lower-cased form for the purely lowercase ones.
ABBREVIATIONS: frozenset[str] = frozenset(
    {
        "TP", "Tp", "TS", "PGS", "GS", "ThS", "BS", "KS", "CN", "NXB", "Th.S",
        "PGS.TS", "GS.TS", "TT", "Q", "P", "Tr", "tr", "St", "Mr", "Mrs", "Ms",
        "Dr", "Prof", "ông", "bà", "v.v", "vv", "tp", "q", "p", "No", "Vol",
        "Nxb", "TCN", "SCN", "Lt", "Sr", "Jr",
    }
)

_BULLET_RE = re.compile(r"^\s*(?:[-*•+–]|\d{1,3}[.)])\s+")
_HEADING_RE = re.compile(r"^\s*#{1,6}\s+\S")
_BOLD_RE = re.compile(r"\*\*(?=\S)([^*\n]+?)(?<=\S)\*\*|__(?=\S)([^_\n]+?)(?<=\S)__")
# A sentence terminator run, optionally followed by closing quotes/brackets.
_TERM_RE = re.compile(r"(\.{3,}|…|[.!?]+)([\"”’»)\]]*)(?=\s|$)")
_EDGE_PUNCT_RE = re.compile(r"^[^\w]+|[^\w]+$")
_UPPER_START_RE = re.compile(r"[\"“‘«(\[\-–—]*\s*([^\s])")


def normalize(text: str) -> str:
    """Return *text* in Unicode NFC with ``\\n`` line endings and no NBSP/zero-width chars."""
    text = unicodedata.normalize("NFC", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace(" ", " ").replace("\u200b", "").replace("﻿", "")
    return text


def split_lines(text: str) -> list[str]:
    """Non-empty, right-stripped lines of the normalised text."""
    return [ln.rstrip() for ln in normalize(text).split("\n") if ln.strip()]


def is_bullet_line(line: str) -> bool:
    """True for list lines starting with ``-``, ``*``, ``•``, ``+`` or ``1.`` / ``1)``."""
    return bool(_BULLET_RE.match(line))


def is_heading_line(line: str) -> bool:
    """True for markdown headings (``#`` … ``######``)."""
    return bool(_HEADING_RE.match(line))


def find_bold(text: str) -> list[str]:
    """Return the inner text of every ``**bold**`` / ``__bold__`` span."""
    return [a or b for a, b in _BOLD_RE.findall(text)]


def strip_markdown(line: str) -> str:
    """Remove heading marks, bullet marks and bold markers from one line."""
    line = re.sub(r"^\s*#{1,6}\s+", "", line)
    line = _BULLET_RE.sub("", line)
    line = _BOLD_RE.sub(lambda m: m.group(1) or m.group(2), line)
    return line.strip()


def split_paragraphs(text: str, include_headings: bool = False) -> list[str]:
    """Split into paragraphs.

    A paragraph is any non-empty line: blank lines *and* single newlines both
    separate paragraphs (web text often uses one newline per paragraph).
    Markdown headings are dropped unless ``include_headings`` is True.
    """
    out: list[str] = []
    for ln in split_lines(text):
        if not include_headings and is_heading_line(ln):
            continue
        out.append(ln.strip())
    return out


def _word_before(s: str) -> str:
    m = re.search(r"(\S+)$", s)
    if not m:
        return ""
    return m.group(1).lstrip("\"“‘«([")


def _is_abbreviation(word: str) -> bool:
    if not word:
        return False
    if word in ABBREVIATIONS or word.lower() in {"v.v", "vv"}:
        return True
    # Single capital initial: "Nguyễn V. A."
    if len(word) == 1 and word.isalpha() and word.isupper():
        return True
    return False


def _next_starts_sentence(rest: str) -> bool:
    """Does the text after a dot look like the start of a new sentence?"""
    if not rest.strip():
        return True
    m = _UPPER_START_RE.match(rest.lstrip())
    if not m:
        return True
    ch = m.group(1)
    return ch.isupper() or ch.isdigit() or not ch.isalpha()


def _split_line(line: str) -> list[str]:
    sents: list[str] = []
    start = 0
    for m in _TERM_RE.finditer(line):
        term = m.group(1)
        rest = line[m.end():]
        if "!" in term or "?" in term:
            boundary = True
        else:
            boundary = _next_starts_sentence(rest)
            if boundary and term == ".":
                word = _word_before(line[start:m.start()])
                # "v.v." may legitimately close a sentence; titles never do.
                if word.lower() in {"v.v", "vv"}:
                    boundary = not rest.strip() or rest.lstrip()[:1].isupper()
                elif _is_abbreviation(word):
                    boundary = False
        if boundary:
            piece = line[start:m.end()].strip()
            if piece:
                sents.append(piece)
            start = m.end()
    tail = line[start:].strip()
    if tail:
        sents.append(tail)
    return sents


def split_line(line: str) -> list[str]:
    """Split a single line (one paragraph, markdown already stripped) into sentences."""
    return _split_line(line)


def split_sentences(text: str) -> list[str]:
    """Split Vietnamese text into sentences.

    Rules: ``.``, ``!``, ``?``, ``…`` and ``...`` end a sentence when followed by
    whitespace (or end of line); a plain dot or ellipsis only counts when the next
    word starts with an upper-case letter, a digit or punctuation. Common
    abbreviations (TP., TS., PGS., GS., ThS., BS., single initials) never split;
    ``v.v.`` splits only before a capitalised word. Decimal numbers (1.000, 3,5),
    ``Th.S`` and ``TP.HCM`` never split because no whitespace follows the dot.
    Every line break is a hard boundary; headings are skipped and markdown
    bullet/bold markers removed.
    """
    out: list[str] = []
    for para in split_paragraphs(text):
        out.extend(_split_line(strip_markdown(para)))
    return out


def tokenize(text: str) -> list[str]:
    """Syllable tokens: whitespace split, edge punctuation removed, lower-cased.

    Inner punctuation is kept (``covid-19``, ``1.000``, ``tp.hcm``). Markdown bold
    markers and bullets are not tokens.
    """
    toks: list[str] = []
    for raw in normalize(text).split():
        t = _EDGE_PUNCT_RE.sub("", raw)
        if t and t != "_":
            toks.append(t.lower())
    return toks
