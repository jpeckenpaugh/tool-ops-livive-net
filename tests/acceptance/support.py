"""Paths and constants shared by the Stage 08 acceptance modules."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(os.environ.get("TOOLOPS_REPO_ROOT", Path.cwd())).resolve()
BASE_URL = os.environ.get("TOOLOPS_VERIFY_URL", "http://127.0.0.1:8095")
DB_PATH = Path(os.environ.get("TOOLOPS_DB", ROOT / "var" / "verify08" / "main.db"))
EVIDENCE = Path(
    os.environ.get("TOOLOPS_VERIFY_EVIDENCE", ROOT / "var" / "verify08")
).resolve()
