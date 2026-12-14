from __future__ import annotations


class AdapterError(RuntimeError):
    error_class = "adapter_error"


class NeedsLogin(AdapterError):
    error_class = "needs_login"


class Blocked(AdapterError):
    error_class = "blocked"


class ParseFailed(AdapterError):
    error_class = "parse_error"


class NavigationTimeout(AdapterError):
    error_class = "timeout"


class NetworkError(AdapterError):
    error_class = "network_error"


class CancelledByUser(AdapterError):
    error_class = "cancelled"


class BrowserUnavailable(AdapterError):
    error_class = "browser_unavailable"
