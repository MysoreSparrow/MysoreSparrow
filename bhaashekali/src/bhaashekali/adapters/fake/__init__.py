"""Deterministic fake providers for engineering tests only, never for language-quality claims."""

from bhaashekali.adapters.fake.lesson_builder import FixtureLessonBuilder
from bhaashekali.adapters.fake.llm import FakeLLM
from bhaashekali.adapters.fake.stt import FakeSTT
from bhaashekali.adapters.fake.tts import FakeTTS

__all__ = ["FakeLLM", "FakeSTT", "FakeTTS", "FixtureLessonBuilder"]
