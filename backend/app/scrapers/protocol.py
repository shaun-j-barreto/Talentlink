from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Protocol

from ..config import Settings
from ..schemas import SearchParams
from .base import RawJob

ProgressCallback = Callable[[int, int], Awaitable[None]]


class AdapterContext:
    """Per-platform scratch space for a run.

    The browser manager lands in M2; for now this carries cancellation and
    settings so adapters stay testable without Playwright.
    """

    def __init__(self, settings: Settings, cancel_token: asyncio.Event):
        self.settings = settings
        self.cancel_token = cancel_token
        self.diagnostics: dict[str, object] = {}

    @property
    def cancelled(self) -> bool:
        return self.cancel_token.is_set()

    def note_keywords(self, requested: int, used: int) -> None:
        self.diagnostics["keywords_requested"] = requested
        self.diagnostics["keywords_used"] = used
        self.diagnostics["keywords_truncated"] = max(0, requested - used)

    async def pause(self, seconds: float) -> None:
        try:
            await asyncio.wait_for(self.cancel_token.wait(), timeout=seconds)
        except TimeoutError:
            return
        raise asyncio.CancelledError


class PlatformAdapter(Protocol):
    name: str

    async def search(
        self,
        params: SearchParams,
        ctx: AdapterContext,
        progress: ProgressCallback | None = None,
    ) -> list[RawJob]: ...


__all__ = ["AdapterContext", "PlatformAdapter", "ProgressCallback", "RawJob"]
