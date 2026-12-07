from typing import Literal

ErrorCode = Literal[
    "invalid_input",
    "not_found",
    "unauthorized",
    "forbidden",
    "rate_limited",
    "timeout",
    "upstream_error",
]


class DomainError(Exception):
    def __init__(self, code: ErrorCode, message: str, retryable: bool = False):
        self.code, self.message, self.retryable = code, message, retryable
        super().__init__(message)
