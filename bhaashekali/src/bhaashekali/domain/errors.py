"""Stable error contract (MASTER_BRIEF §10.1).

Errors carry a safe learner-facing message, a retryable flag and a correlation ID.
Internal detail (paths, stack traces, provider payloads) stays in `detail`, which is
for logs only and is never rendered in the browser.
"""

import uuid
from enum import StrEnum


class ErrorCode(StrEnum):
    SOURCE_NOT_CONFIRMED = "SOURCE_NOT_CONFIRMED"
    CONTENT_UNAVAILABLE = "CONTENT_UNAVAILABLE"
    AUDIO_EMPTY = "AUDIO_EMPTY"
    MEDIA_LIMIT_EXCEEDED = "MEDIA_LIMIT_EXCEEDED"
    PROVIDER_TIMEOUT = "PROVIDER_TIMEOUT"
    OUTPUT_INVALID = "OUTPUT_INVALID"
    UNSUPPORTED_LANGUAGE = "UNSUPPORTED_LANGUAGE"
    STORAGE_FAILED = "STORAGE_FAILED"
    JOB_INTERRUPTED = "JOB_INTERRUPTED"
    INVALID_INPUT = "INVALID_INPUT"
    ACTION_NOT_ALLOWED = "ACTION_NOT_ALLOWED"
    PROVIDER_NOT_CONFIGURED = "PROVIDER_NOT_CONFIGURED"
    INTERNAL_ERROR = "INTERNAL_ERROR"


_SAFE_MESSAGES: dict[ErrorCode, str] = {
    ErrorCode.SOURCE_NOT_CONFIRMED: "Please confirm the source text before building a lesson.",
    ErrorCode.CONTENT_UNAVAILABLE: "This content is not available.",
    ErrorCode.AUDIO_EMPTY: "No speech was detected. Please try recording again.",
    ErrorCode.MEDIA_LIMIT_EXCEEDED: "This file is longer or larger than allowed.",
    ErrorCode.PROVIDER_TIMEOUT: "The tutor took too long to answer. Please try again.",
    ErrorCode.OUTPUT_INVALID: "The tutor's answer could not be checked. Your work is saved.",
    ErrorCode.UNSUPPORTED_LANGUAGE: "Audio is not available in this language; text is shown.",
    ErrorCode.STORAGE_FAILED: "Your progress could not be saved.",
    ErrorCode.JOB_INTERRUPTED: "This task was interrupted. You can resume or restart it.",
    ErrorCode.INVALID_INPUT: "Something in this request is not valid. Please check and retry.",
    ErrorCode.ACTION_NOT_ALLOWED: "This action is not available right now.",
    ErrorCode.PROVIDER_NOT_CONFIGURED: (
        "A tutor tool you selected is not set up on this computer yet."
    ),
    ErrorCode.INTERNAL_ERROR: "Something went wrong on our side. Your work is saved.",
}

_RETRYABLE = {
    ErrorCode.AUDIO_EMPTY,
    ErrorCode.PROVIDER_TIMEOUT,
    ErrorCode.OUTPUT_INVALID,
    ErrorCode.STORAGE_FAILED,
    ErrorCode.JOB_INTERRUPTED,
}


class BhaasheKaliError(Exception):
    def __init__(
        self,
        code: ErrorCode,
        detail: str = "",
        *,
        correlation_id: str | None = None,
    ) -> None:
        super().__init__(f"{code}: {detail}" if detail else str(code))
        self.code = code
        self.detail = detail
        self.correlation_id = correlation_id or uuid.uuid4().hex

    @property
    def user_message(self) -> str:
        return _SAFE_MESSAGES[self.code]

    @property
    def retryable(self) -> bool:
        return self.code in _RETRYABLE
