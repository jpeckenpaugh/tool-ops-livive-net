"""Runtime configuration for the Tool Ops gateway.

All paths default to the repository root (the process working directory).
Nothing secret is stored in ``configs/``; tokens and the audit key are
runtime files referenced from the environment.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path


def _path(name: str, default: str) -> Path:
    raw = os.environ.get(name, default)
    return Path(raw).expanduser().resolve()


@dataclass(frozen=True)
class Settings:
    root: Path
    db_path: Path
    tokens_path: Path
    endpoints_path: Path
    profiles_dir: Path
    suites_dir: Path
    audit_key_path: Path
    host: str
    port: int
    probe_interval_seconds: int
    demo_ui: bool
    policy_revision: str = "toolops-policy-1"

    @classmethod
    def from_env(cls) -> "Settings":
        root = Path.cwd().resolve()
        return cls(
            root=root,
            db_path=_path("TOOLOPS_DB", str(root / "var" / "toolops.db")),
            tokens_path=_path("TOOLOPS_TOKENS", str(root / "configs" / "tokens.json")),
            endpoints_path=_path("TOOLOPS_ENDPOINTS", str(root / "configs" / "endpoints.json")),
            profiles_dir=_path("TOOLOPS_PROFILES", str(root / "configs" / "profiles")),
            suites_dir=_path("TOOLOPS_SUITES", str(root / "configs" / "suites")),
            audit_key_path=_path("TOOLOPS_AUDIT_KEY", str(root / "var" / "audit.key")),
            host=os.environ.get("TOOLOPS_HOST", "127.0.0.1"),
            port=int(os.environ.get("TOOLOPS_PORT", "8080")),
            probe_interval_seconds=int(os.environ.get("TOOLOPS_PROBE_INTERVAL", "300")),
            demo_ui=os.environ.get("TOOLOPS_DEMO_UI", "").strip().lower()
            in {"1", "true", "yes", "on"},
        )

    def resolve_fixture_paths(self, value: str) -> str:
        """Expand ``${TOOLOPS_PYTHON}`` and ``${TOOLOPS_ROOT}`` placeholders."""
        out = value.replace("${TOOLOPS_PYTHON}", sys.executable)
        return out.replace("${TOOLOPS_ROOT}", str(self.root))
