"""vnstyle: đo giọng văn tiếng Việt và giúp LLM viết như người.

Main entry points:

* :func:`vnstyle.metrics.compute` – per-document style metrics
* :func:`vnstyle.profile.build_profile` / :func:`vnstyle.profile.compare`
* :func:`vnstyle.checker.check` / :func:`vnstyle.checker.suggest`
* :mod:`vnstyle.server` – MCP server (``python -m vnstyle.server``)
"""

from .checker import check, suggest
from .metrics import compute

__all__ = ["check", "suggest", "compute", "__version__"]
__version__ = "0.1.0"
