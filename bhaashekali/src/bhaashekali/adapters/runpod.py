"""Runpod language model adapter (remote, OpenAI-compatible route of a vLLM Serverless endpoint).

This is a *remote* provider: text leaves the computer. It exists only behind hybrid privacy mode
with "runpod" named in `enabled_remote_providers`, and never serves the child (play) profile.
Unit-checked against a stand-in server only; it has not been run against a real endpoint.

The API key can only be sent to `api.runpod.ai`: the host is a constant, the endpoint id is
validated, and redirects are not followed, so a bad setting cannot forward the key elsewhere.
Error messages never include the key or the response body.
"""

import re

import httpx

from bhaashekali.adapters.base import LLMRequest, LLMResult
from bhaashekali.domain.contracts import Language, ProviderCapabilities
from bhaashekali.domain.errors import BhaasheKaliError, ErrorCode

RUNPOD_API_BASE = "https://api.runpod.ai/v2"
ENDPOINT_ID_PATTERN = re.compile(r"^[A-Za-z0-9]{6,40}$")


class RunpodLLM:
    def __init__(
        self,
        endpoint_id: str,
        model: str,
        api_key: str,
        timeout_seconds: float,
        client: httpx.Client | None = None,
        base_url: str = RUNPOD_API_BASE,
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
            content = data["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise BhaasheKaliError(ErrorCode.OUTPUT_INVALID, "unreadable runpod response") from exc
        if not isinstance(content, str):
            raise BhaasheKaliError(ErrorCode.OUTPUT_INVALID, "runpod content is not text")
        usage = data.get("usage") if isinstance(data, dict) else None
        usage = usage if isinstance(usage, dict) else {}
        return LLMResult(
            content=content,
            model=self._model,
            input_tokens=usage.get("prompt_tokens"),
            output_tokens=usage.get("completion_tokens"),
        )
