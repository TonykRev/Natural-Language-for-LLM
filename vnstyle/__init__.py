"""vnstyle: đo giọng văn tiếng Việt và giúp LLM viết như người.

Main entry points:

* :func:`vnstyle.metrics.compute` – per-document style metrics
* :func:`vnstyle.profile.build_profile` / :func:`vnstyle.profile.compare`
* :func:`vnstyle.checker.check` / :func:`vnstyle.checker.suggest`
* :func:`vnstyle.rewrite.rewrite_hints` / :func:`vnstyle.rewrite.apply_rewrites`
* :mod:`vnstyle.voice` – personal voice profiles
* :mod:`vnstyle.server` – MCP server (``python -m vnstyle.server``)
"""

from .checker import check, suggest
from .metrics import compute
from .rewrite import apply_rewrites, rewrite_hints

__all__ = ["check", "suggest", "compute", "rewrite_hints", "apply_rewrites", "__version__"]
__version__ = "0.3.0"
