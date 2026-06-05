#!/usr/bin/env python3
"""Regenerate CSV fixtures. Run from repo root after `pip install -e .` or with PYTHONPATH=src."""

from __future__ import annotations

import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[1]
_SRC = _REPO / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from eligibility_triage.simulator import main_cli  # noqa: E402

if __name__ == "__main__":
    main_cli()
