"""Runpod language model adapter (remote, OpenAI-compatible route of a vLLM Serverless endpoint).

This is a *remote* provider: text leaves the computer. It exists only behind hybrid privacy mode
with "runpod" named in `enabled_remote_providers`, and never serves the child (play) profile.
Unit-checked against a stand-in server only; it has not been run against a real endpoint.

The API key can only be sent to `api.runpod.ai`: the host is a constant, the endpoint id is
validated, and redirects are not followed, so a bad setting cannot forward the key elsewhere.
Error messages never include the key or the response body.
"""

import re
import time
from collections.abc import Callable
from typing import Any

import httpx

from bhaashekali.adapters.base import LLMRequest, LLMResult
from bhaashekali.domain.contracts import Language, ProviderCapabilities
from bhaashekali.domain.errors import BhaasheKaliError, ErrorCode

RUNPOD_API_BASE = "https://api.runpod.ai/v2"
ENDPOINT_ID_PATTERN = re.compile(r"^[A-Za-z0-9]{6,40}$")
# The worker scales to zero after its idle timeout (30 s on our endpoint) and a cold start can
# outlast the gateway (about 300 s), which drops the job. So a tiny message goes first whenever
# the worker may have gone cold, and the real request is only sent once that has been answered.
WARM_FOR_SECONDS = 20.0
WARM_UP_ATTEMPTS = 3


class RunpodLLM:
    def __init__(
        self,
        endpoint_id: str,
        model: str,
        api_key: str,
        timeout_seconds: float,
        client: httpx.Client | None = None,
        base_url: str = RUNPOD_API_BASE,
        clock: Callable[[], float] = time.monotonic,
        warm_up_attempts: int = WARM_UP_ATTEMPTS,
    ) -> None:
        if not ENDPOINT_ID_PATTERN.fullmatch(endpoint_id):
            raise BhaasheKaliError(
                ErrorCode.PROVIDER_NOT_CONFIGURED, "runpod endpoint id is invalid"
            )
        if not api_key.strip():
            raise BhaasheKaliError(ErrorCode.PROVIDER_NOT_CONFIGURED, "runpod api key is not set")
        self._url = f"{base_url.rstrip('/')}/{endpoint_id}/openai/v1/chat/completions"
        self._model = model
        self._headers = {"Authorization": f"Bearer {api_key.strip()}"}
        # Redirects are never followed, so the key cannot be forwarded to another host.
        self._client = client or httpx.Client(timeout=timeout_seconds, follow_redirects=False)
        self._clock = clock
        self._warm_up_attempts = max(1, warm_up_attempts)
        self._last_answer_at: float | None = None

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            name=f"runpod:{self._model}",
            kind="llm",
            languages=frozenset({Language.FRENCH, Language.ENGLISH}),
            execution="remote",
            structured_output=True,
        )

    def generate(self, request: LLMRequest) -> LLMResult:
        self._warm_up_if_cold()
        payload: dict[str, object] = {
            "model": self._model,
            "messages": [{"role": m.role, "content": m.content} for m in request.messages],
            "temperature": request.temperature,
            "stream": False,
        }
        if request.json_schema is not None:
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "output", "schema": request.json_schema, "strict": True},
            }
        data = self._send(payload)
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise BhaasheKaliError(ErrorCode.OUTPUT_INVALID, "unreadable runpod response") from exc
        if not isinstance(content, str):
            raise BhaasheKaliError(ErrorCode.OUTPUT_INVALID, "runpod content is not text")
        usage = data.get("usage")
        usage = usage if isinstance(usage, dict) else {}
        return LLMResult(
            content=content,
            model=self._model,
            input_tokens=usage.get("prompt_tokens"),
            output_tokens=usage.get("completion_tokens"),
        )

    def _warm_up_if_cold(self) -> None:
        last = self._last_answer_at
        if last is not None and self._clock() - last < WARM_FOR_SECONDS:
            return
        ping: dict[str, object] = {
            "model": self._model,
            "messages": [{"role": "user", "content": "Reply with the single word: ok"}],
            "max_tokens": 4,
            "temperature": 0,
            "stream": False,
        }
        for attempt in range(self._warm_up_attempts):
            try:
                self._send(ping)
                return
            except BhaasheKaliError as error:
                # Only "still starting" is worth waiting for; a bad key or endpoint is not.
                if error.code is not ErrorCode.PROVIDER_TIMEOUT or (
                    attempt == self._warm_up_attempts - 1
                ):
                    raise

    def _send(self, payload: dict[str, object]) -> dict[str, Any]:
        """One HTTP exchange with Runpod. Maps every failure to a stable error code."""
        try:
            response = self._client.post(self._url, json=payload, headers=self._headers)
        except httpx.TimeoutException as exc:
            raise BhaasheKaliError(ErrorCode.PROVIDER_TIMEOUT, "runpod timed out") from exc
        except httpx.TransportError as exc:
            raise BhaasheKaliError(ErrorCode.PROVIDER_TIMEOUT, "runpod is not reachable") from exc
        status = response.status_code
        if status in (401, 403):
            raise BhaasheKaliError(
                ErrorCode.PROVIDER_NOT_CONFIGURED, "runpod rejected the api key or its permissions"
            )
        if status == 404:
            raise BhaasheKaliError(
                ErrorCode.PROVIDER_NOT_CONFIGURED,
                "runpod endpoint not found: check the endpoint id",
            )
        if status == 429 or status >= 500:
            raise BhaasheKaliError(ErrorCode.PROVIDER_TIMEOUT, f"runpod error {status}")
        if status >= 300:
            raise BhaasheKaliError(ErrorCode.INTERNAL_ERROR, f"runpod rejected request {status}")
        try:
            data = response.json()
        except ValueError as exc:
            raise BhaasheKaliError(ErrorCode.OUTPUT_INVALID, "unreadable runpod response") from exc
        if not isinstance(data, dict):
            raise BhaasheKaliError(ErrorCode.OUTPUT_INVALID, "unreadable runpod response")
        self._last_answer_at = self._clock()
        return data
