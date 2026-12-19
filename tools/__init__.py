"""Repository tools, with access to the disjoint backend tools directory."""
from pathlib import Path as _Path

# Both directories historically use the top-level name ``tools``.  Preserve
# the first-loaded package's precedence, but permit imports from its sibling.
_backend_tools = _Path(__file__).resolve().parents[1] / "backend" / "tools"
if (_backend_tools / "__init__.py").is_file() and str(_backend_tools) not in __path__:
    __path__.append(str(_backend_tools))
