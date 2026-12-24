from collections import deque
from collections.abc import Iterable

from bhaashekali.adapters.base import LLMRequest, LLMResult
from bhaashekali.domain.contracts import Language, ProviderCapabilities


class FakeLLM:
    """Returns scripted responses in order, then `default` once the script runs out.

    Every request is recorded in `calls` so tests can inspect the prompts that
    services build. Scripts may include deliberately invalid output to exercise
    validation and the bounded repair path.
    """

    model = "fake-llm"

    def __init__(self, responses: Iterable[str] = (), default: str = "{}") -> None:
        self._script = deque(responses)
        self._default = default
        self.calls: list[LLMRequest] = []

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            name=self.model,
            kind="llm",
            languages=frozenset(Language),
            execution="local",
            structured_output=True,
        )

    def generate(self, request: LLMRequest) -> LLMResult:
        self.calls.append(request)
        content = self._script.popleft() if self._script else self._default
        return LLMResult(content=content, model=self.model)
