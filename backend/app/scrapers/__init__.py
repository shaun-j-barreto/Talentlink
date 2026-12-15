from __future__ import annotations

from ..config import Settings
from .base import RawJob
from .browser import BrowserManager
from .fake import FakeAdapter
from .hirist import HiristAdapter
from .indeed import IndeedAdapter
from .linkedin import LinkedInAdapter
from .naukri import NaukriAdapter
from .protocol import AdapterContext, PlatformAdapter, ProgressCallback
from .wellfound import WellfoundAdapter

__all__ = [
    "AdapterContext",
    "BrowserManager",
    "FakeAdapter",
    "HiristAdapter",
    "IndeedAdapter",
    "LinkedInAdapter",
    "NaukriAdapter",
    "PlatformAdapter",
    "ProgressCallback",
    "RawJob",
    "WellfoundAdapter",
    "build_adapters",
]


def build_adapters(
    settings: Settings,
    browser: BrowserManager | None = None,
) -> dict[str, PlatformAdapter]:
    """Instantiate available adapters.

    Real platform adapters are registered here as they land. The orchestrator
    marks any selected-but-missing platform as skipped instead of failing the
    whole run. Browser-backed adapters stay out of the registry when they are
    disabled, so tests and offline use never launch a browser.
    """

    adapters: dict[str, PlatformAdapter] = {}
    if settings.demo_platform:
        adapters["fake"] = FakeAdapter()
    if settings.enable_browser_adapters:
        manager = browser or BrowserManager(settings)
        adapters["naukri"] = NaukriAdapter(manager)
        adapters["hirist"] = HiristAdapter(manager)
        adapters["linkedin"] = LinkedInAdapter(manager)
        adapters["indeed"] = IndeedAdapter(manager)
        adapters["wellfound"] = WellfoundAdapter(manager)
    return adapters
