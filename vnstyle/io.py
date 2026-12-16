"""Reading corpus files.

File format (UTF-8 ``.txt``)::

    genre: blog_essay
    source: example.com
    date: 2019-05-01
    ---
    Văn bản ở đây...

The header (``key: value`` lines) ends at the first line that is exactly ``---``.
A file without such a line is treated as plain text with empty metadata.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from .text import normalize

__all__ = ["Doc", "parse_doc", "read_doc", "read_dir"]

_META_RE = re.compile(r"^\s*([A-Za-z_][\w\-]*)\s*:\s*(.*?)\s*$")


@dataclass
class Doc:
    """One document: metadata dict, text, and the file it came from (if any)."""

    meta: dict[str, str]
    text: str
    path: str | None = None
    id: str = field(default="")

    def __post_init__(self) -> None:
        if not self.id:
            self.id = self.meta.get("id") or (Path(self.path).stem if self.path else "")


def parse_doc(raw: str, path: str | None = None) -> Doc:
    """Parse the header/``---``/body format from a string."""
    raw = normalize(raw)
    lines = raw.split("\n")
    sep = None
    for i, ln in enumerate(lines):
        if ln.strip() == "---":
            sep = i
            break
        if ln.strip() and not _META_RE.match(ln):
            break  # a non "key: value" line before '---' -> no header
    if sep is None:
        return Doc(meta={}, text=raw.strip(), path=path)
    meta: dict[str, str] = {}
    for ln in lines[:sep]:
        m = _META_RE.match(ln)
        if m:
            meta[m.group(1).lower()] = m.group(2)
    body = "\n".join(lines[sep + 1:]).strip()
    return Doc(meta=meta, text=body, path=path)


def read_doc(path: str | os.PathLike[str]) -> Doc:
    """Read one file."""
    p = Path(path)
    return parse_doc(p.read_text(encoding="utf-8", errors="replace"), path=str(p))


def read_dir(root: str | os.PathLike[str], infer_genre: bool = True, pattern: str = "*.txt") -> list[Doc]:
    """Read every ``*.txt`` under *root* recursively (sorted), skipping files whose name starts with ``_``.

    If ``infer_genre`` and a file has no ``genre`` key, the name of its parent
    folder is used when that folder is below *root* (e.g. ``human/academic/x.txt``
    read from ``human/`` gets ``genre: academic``).
    """
    rootp = Path(root)
    if not rootp.is_dir():
        raise NotADirectoryError(str(rootp))
    docs: list[Doc] = []
    for p in sorted(rootp.rglob(pattern)):
        if not p.is_file() or p.name.startswith("_"):
            continue
        d = read_doc(p)
        if infer_genre and "genre" not in d.meta and p.parent != rootp:
            d.meta["genre"] = p.parent.name
        docs.append(d)
    return docs
