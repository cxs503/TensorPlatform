"""CLI 入口：python -m github_exchange <cmd> ..."""

import sys
from .cli import main

if __name__ == "__main__":
    sys.exit(main())
