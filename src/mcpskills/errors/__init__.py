"""The error contract: the single type tools and services raise.

Re-exported here so callers name the concern rather than the file: `from ..errors import
AppToolError`. Every failure this server can produce is one of these codes, documented in the
README; a tool that raises anything else is a bug and is masked from the caller.
"""

from .error import AppToolError, ErrorCode

__all__ = [
    "AppToolError",
    "ErrorCode",
]
