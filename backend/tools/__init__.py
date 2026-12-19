"""Backend tools, with access to the disjoint repository tools directory."""
from pathlib import Path as _Path

# Resolve relative to this checkout, not cwd or a later sys.path insertion.
# Keep the backend package first when it was the package initially imported.
_repo_tools = _Path(__file__).resolve().parents[2] / "tools"
if (_repo_tools / "__init__.py").is_file() and str(_repo_tools) not in __path__:
    __path__.append(str(_repo_tools))
