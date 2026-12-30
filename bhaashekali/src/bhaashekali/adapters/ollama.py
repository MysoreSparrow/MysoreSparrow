"""Ollama language model adapter (local HTTP API). Unit-checked against a stand-in server only;
it has not yet been run against a real model on the family laptop."""

import httpx

from bhaashekali.adapters.base import LLMRequest, LLMResult
from bhaashekali.domain.contracts import Language, ProviderCapabilities
from bhaashekali.domain.errors import BhaasheKaliError, ErrorCode


class OllamaLLM:
    def __init__(
        self,
        host: str,
        model: str,
        timeout_seconds: float,
        client: httpx.Client | None = None,
    ) -> None:
        self._host = host.rstrip("/")
        self._model = model
        self._client = client or httpx.Client(timeout=timeout_seconds)

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            name=f"ollama:{self._model}",
            kind="llm",
            # Kannada quality of small local models is unproven, so it is not declared.
            languages=frozenset({Language.FRENCH, Language.ENGLISH}),
            execution="local",
            structured_output=True,
        )

    def generate(self, request: LLMRequest) -> LLMResult:
        payload: dict[str, object] = {
            "model": self._model,
            "messages": [{"role": m.role, "content": m.content} for m in request.messages],
            "stream": False,
            "options": {"temperature": request.temperature},
        }
        if request.json_schema is not None:
            payload["format"] = request.json_schema
        try:
            response = self._client.post(f"{self._host}/api/chat", json=payload)
        except httpx.TimeoutException as exc:
            raise BhaasheKaliError(ErrorCode.PROVIDER_TIMEOUT, "ollama timed out") from exc
        except httpx.TransportError as exc:
            raise BhaasheKaliError(
                ErrorCode.PROVIDER_NOT_CONFIGURED, "ollama is not reachable: is it running?"
            ) from exc
        if response.status_code == 404:
            raise BhaasheKaliError(
                ErrorCode.PROVIDER_NOT_CONFIGURED,
                f"model {self._model!r} is not available: pull it first",
            )
        if response.status_code >= 500:
            raise BhaasheKaliError(
                ErrorCode.PROVIDER_TIMEOUT, f"ollama error {response.status_code}"
            )
        if response.status_code >= 400:
            raise BhaasheKaliError(
                ErrorCode.INTERNAL_ERROR, f"ollama rejected request {response.status_code}"
            )
        try:
            data = response.json()
            content = data["message"]["content"]
        except (ValueError, KeyError, TypeError) as exc:
            raise BhaasheKaliError(ErrorCode.OUTPUT_INVALID, "unreadable ollama response") from exc
        if not isinstance(content, str):
            raise BhaasheKaliError(ErrorCode.OUTPUT_INVALID, "ollama content is not text")
        return LLMResult(
            content=content,
            model=self._model,
            input_tokens=data.get("prompt_eval_count"),
            output_tokens=data.get("eval_count"),
        )
