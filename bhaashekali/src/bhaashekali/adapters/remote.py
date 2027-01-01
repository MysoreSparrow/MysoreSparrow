"""One HTTPS JSON exchange with a remote provider, with every failure mapped to a stable code.

Messages never include the key or the response body.
"""

from typing import Any

import httpx

from bhaashekali.domain.errors import BhaasheKaliError, ErrorCode


def post_json(
    client: httpx.Client,
    url: str,
    headers: dict[str, str],
    payload: dict[str, Any],
    *,
    name: str,
    not_found_hint: str = "check the address",
) -> dict[str, Any]:
    try:
        response = client.post(url, json=payload, headers=headers)
    except httpx.TimeoutException as exc:
        raise BhaasheKaliError(ErrorCode.PROVIDER_TIMEOUT, f"{name} timed out") from exc
    except httpx.TransportError as exc:
        raise BhaasheKaliError(ErrorCode.PROVIDER_TIMEOUT, f"{name} is not reachable") from exc
    status = response.status_code
    if status in (401, 403):
        raise BhaasheKaliError(
            ErrorCode.PROVIDER_NOT_CONFIGURED, f"{name} rejected the api key or its permissions"
        )
    if status == 404:
        raise BhaasheKaliError(
            ErrorCode.PROVIDER_NOT_CONFIGURED, f"{name} not found: {not_found_hint}"
        )
    if status == 429 or status >= 500:
        raise BhaasheKaliError(ErrorCode.PROVIDER_TIMEOUT, f"{name} error {status}")
    if status >= 300:
        raise BhaasheKaliError(ErrorCode.INTERNAL_ERROR, f"{name} rejected request {status}")
    try:
        data = response.json()
    except ValueError as exc:
        raise BhaasheKaliError(ErrorCode.OUTPUT_INVALID, f"unreadable {name} response") from exc
    if not isinstance(data, dict):
        raise BhaasheKaliError(ErrorCode.OUTPUT_INVALID, f"unreadable {name} response")
    return data
