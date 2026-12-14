from __future__ import annotations

from ..config import Settings
from .base import RawJob
from .fake import FakeAdapter
from .protocol import AdapterContext, PlatformAdapter, ProgressCallback

__all__ = [
    "AdapterContext",
    "FakeAdapter",
    "PlatformAdapter",
    "ProgressCallback",
    "RawJob",
    "build_adapters",
]


def build_adapters(settings: Settings) -> dict[str, PlatformAdapter]:
    """Instantiate available adapters.

    Real platform adapters are registered here as they land in M2-M4. The
    orchestrator marks any selected-but-missing platform as skipped instead
    of failing the whole run.
    """

    adapters: dict[str, PlatformAdapter] = {}
    if settings.demo_platform:
        adapters["fake"] = FakeAdapter()
    return adapters
