#!/usr/bin/env python
"""Repository-local shim for the pipeline CLI.

The implementation lives in :mod:`cip.cli` so that the installed console script
(``cip-pipeline``) and this script share exactly one code path. Run with
``PYTHONPATH=src python scripts/run_pipeline.py --data-source synthetic``.
"""

from __future__ import annotations

from cip.cli import main

if __name__ == "__main__":
    main()
