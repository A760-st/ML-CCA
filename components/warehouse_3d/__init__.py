"""Optional read-only Three.js warehouse visualization component."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import streamlit.components.v1 as components

_FRONTEND_BUILD = Path(__file__).parent / "frontend" / "build"
_COMPONENT = None


def _component():
    global _COMPONENT
    if _COMPONENT is None:
        if not _FRONTEND_BUILD.is_dir():
            raise RuntimeError("Three.js frontend assets have not been built.")
        _COMPONENT = components.declare_component(
            "smartfulfill_warehouse_3d", path=str(_FRONTEND_BUILD)
        )
    return _COMPONENT


def enabled() -> bool:
    """Feature flag defaults off to preserve the production Streamlit view."""
    return os.getenv("WAREHOUSE_3D_ENABLED", "false").strip().lower() in {
        "1", "true", "yes", "on"
    }


def warehouse_3d(data: dict[str, Any], *, key: str = "warehouse_3d"):
    """Render a read-only snapshot; selection events never mutate application data."""
    return _component()(data=data, key=key, default=None)

