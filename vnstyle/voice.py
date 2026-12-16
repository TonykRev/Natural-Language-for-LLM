"""Personal voice profiles built from a user's own writing samples.

Stored as JSON under ``$VNSTYLE_HOME/profiles/<name>.json`` (default
``~/.vnstyle``). Same shape as a corpus profile (see :mod:`vnstyle.profile`)
plus ``name`` and ``kind="voice"``; sample texts themselves are not stored.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from .io import Doc
from .profile import build_profile, load_profile, save_profile

__all__ = ["vnstyle_home", "profiles_dir", "build_voice_profile", "load_voice_profile", "list_voice_profiles"]

_NAME_RE = re.compile(r"^[\w\-]{1,64}$")


def vnstyle_home() -> Path:
    """``$VNSTYLE_HOME`` or ``~/.vnstyle``."""
    return Path(os.environ.get("VNSTYLE_HOME") or Path.home() / ".vnstyle")


def profiles_dir() -> Path:
    """Directory holding voice profiles."""
    return vnstyle_home() / "profiles"


def _path(name: str) -> Path:
    if not _NAME_RE.match(name):
        raise ValueError("profile name must be 1–64 letters, digits, '_' or '-'")
    return profiles_dir() / f"{name}.json"


def build_voice_profile(samples: list[str], name: str, save: bool = True) -> dict[str, Any]:
    """Build a voice profile from writing samples and (by default) save it.

    Short samples (<50 syllables) are kept only when every sample is short.
    Returns the profile dict, with ``path`` set when saved.
    """
    samples = [s for s in samples if s and s.strip()]
    if not samples:
        raise ValueError("need at least one non-empty sample")
    path = _path(name)
    docs = [Doc(meta={"genre": "voice"}, text=s, id=f"{name}-{i}") for i, s in enumerate(samples)]
    prof = build_profile(docs, group_by=None, kind="voice")
    prof["name"] = name
    prof["n_samples"] = len(samples)
    if save:
        save_profile(prof, path)
        prof["path"] = str(path)
    return prof


def load_voice_profile(name: str) -> dict[str, Any]:
    """Load a saved voice profile (FileNotFoundError if missing)."""
    return load_profile(_path(name))


def list_voice_profiles() -> list[str]:
    """Names of saved voice profiles, sorted."""
    d = profiles_dir()
    if not d.is_dir():
        return []
    return sorted(p.stem for p in d.glob("*.json"))
