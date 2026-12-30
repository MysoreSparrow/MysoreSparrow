"""Builds a lesson from a confirmed source with a language model.

The model proposes content only. Code decides everything that matters for safety:
- step ids, order and source anchors are assigned here (the model just names a sentence number);
- all Kannada/English help is marked PROVISIONAL, never REVIEWED;
- the result goes through the same validator as any lesson (answer leaks, missing anchors, ...);
- on failure there is at most `repair_attempts` retries, then a visible OUTPUT_INVALID error.
A valid structure does not prove the French is correct: that still needs a person.
"""

import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from bhaashekali.adapters.base import ChatMessage, LessonBuildRequest, LLMProvider, LLMRequest
from bhaashekali.domain.contracts import Language
from bhaashekali.domain.errors import BhaasheKaliError, ErrorCode
from bhaashekali.domain.ids import new_id
from bhaashekali.domain.lesson_validation import validate_draft
from bhaashekali.domain.lessons import (
    ANSWER_REQUIRED,
    AnswerKey,
    ContentOrigin,
    DifficultyHint,
    GradingPolicy,
    HelpText,
    LearnerStep,
    LessonDraft,
    LessonStep,
    ReviewCandidate,
    ReviewStatus,
    SourceReference,
    StepType,
)
from bhaashekali.domain.sources import SourceSegment

MAX_REVIEW_ITEMS = 3


class _Out(BaseModel):
    model_config = ConfigDict(extra="ignore")


class ModelStep(_Out):
    type: Literal[
        "comprehension_check",
        "explanation",
        "guided_practice",
        "independent_production",
        "swiss_transfer",
    ]
    prompt: str = Field(min_length=1)
    sentence: int | None = Field(
        default=None, description="1-based number of the source sentence this step is based on"
    )
    context: str | None = None
    explanation: str | None = None
    help_kn: str | None = None
    help_en: str | None = None
    expected: str | None = None
    accepted_alternatives: list[str] = Field(default_factory=list)
    grading: Literal["exact", "accepted_alternatives", "rubric"] | None = None
    rubric: list[str] = Field(default_factory=list)
    rationale: str | None = None
    hints: list[str] = Field(default_factory=list)


class ModelReviewItem(_Out):
    skill_id: str = Field(min_length=1)
    prompt: str = Field(min_length=1)
    target: str = Field(min_length=1)
    accepted_alternatives: list[str] = Field(default_factory=list)


class ModelLesson(_Out):
    objective: str = Field(min_length=1)
    prerequisites: list[str] = Field(default_factory=list)
    difficulty: Literal["a1", "a2"] = "a1"
    steps: list[ModelStep] = Field(min_length=1)
    review_items: list[ModelReviewItem] = Field(default_factory=list)


SYSTEM_PROMPT = """You write short French practice lessons for an adult learner who lives in Vaud, \
Switzerland (tasks at level A1 to A2). You receive the learner's confirmed source text, split into \
numbered sentences. Build ONE lesson that uses only the ideas and words of that text, plus one or \
two invented Swiss everyday situations for transfer.

Steps, in this order: comprehension_check, explanation, guided_practice, independent_production, \
swiss_transfer (you may add a second swiss_transfer). 5 to 7 steps.

Hard rules:
- NEVER write an answer inside any prompt, context, explanation, help text or hint. Hints must \
help without stating the answer. In a fill-in-the-blank, replace the missing word with ________.
- comprehension_check, guided_practice, independent_production and swiss_transfer need: expected, \
grading, rationale, and 1 to 3 hints. An explanation step has no answer and no hints.
- grading "exact" only for one short fixed word. Use "accepted_alternatives" for meaning answers \
and list real alternatives. Use "rubric" for open answers and give 2 to 4 short rubric criteria.
- "sentence" is the number of the source sentence the step uses; use null if none.
- Write prompts, explanations and rationales in plain English. French only where French is the \
point. help_kn is a short Kannada hint or null: leave it null unless you are confident.
- A swiss_transfer scene is invented: say so in its explanation. Do not use real people or places.
- review_items: 1 to 3 short items to ask again tomorrow. The prompt must not contain the target.
Return JSON only, matching the schema."""


def _schema() -> dict[str, object]:
    return ModelLesson.model_json_schema()


def _numbered(segments: list[tuple[int, str]]) -> str:
    return "\n".join(f"{n}. {text}" for n, text in segments)


class LLMLessonBuilder:
    def __init__(self, llm: LLMProvider, *, repair_attempts: int = 1) -> None:
        self._llm = llm
        self._repairs = max(0, repair_attempts)

    @property
    def name(self) -> str:
        return f"llm:{self._llm.capabilities.name}"

    def build(self, request: LessonBuildRequest) -> LessonDraft:
        ordered = sorted(request.segments, key=lambda s: s.start_offset)
        if not ordered:
            raise BhaasheKaliError(ErrorCode.INVALID_INPUT, "the source has no sentences")
        texts = [(i + 1, s.text_in(request.version)) for i, s in enumerate(ordered)]
        messages = [
            ChatMessage(role="system", content=SYSTEM_PROMPT),
            ChatMessage(
                role="user",
                content=f"Source sentences:\n{_numbered(texts)}\n\nBuild the lesson as JSON.",
            ),
        ]
        problems: list[str] = []
        for attempt in range(self._repairs + 1):
            result = self._llm.generate(LLMRequest(messages=tuple(messages), json_schema=_schema()))
            draft, problems = self._parse(result.content, request, ordered)
            if draft is not None:
                issues = validate_draft(
                    draft,
                    request.version,
                    list(request.segments),
                    max_review_candidates=MAX_REVIEW_ITEMS,
                )
                if not issues:
                    return draft
                problems = [f"{i.code.value}: {i.message}" for i in issues]
            if attempt < self._repairs:
                messages = [
                    *messages,
                    ChatMessage(role="assistant", content=result.content),
                    ChatMessage(
                        role="user",
                        content="That lesson had problems:\n- "
                        + "\n- ".join(problems)
                        + "\nReturn the corrected, complete lesson as JSON only.",
                    ),
                ]
        raise BhaasheKaliError(ErrorCode.OUTPUT_INVALID, "; ".join(problems) or "invalid lesson")

    # ------------------------------------------------------------------ mapping
    def _parse(
        self, content: str, request: LessonBuildRequest, ordered: list[SourceSegment]
    ) -> tuple[LessonDraft | None, list[str]]:
        try:
            raw = ModelLesson.model_validate_json(content)
        except (ValidationError, json.JSONDecodeError, ValueError) as exc:
            return None, [f"output is not a valid lesson: {str(exc)[:200]}"]
        problems: list[str] = []
        steps: list[LessonStep] = []
        for position, item in enumerate(raw.steps, start=1):
            step = self._step(position, item, ordered, problems)
            if step is not None:
                steps.append(step)
        if problems:
            return None, problems
        candidates = tuple(
            ReviewCandidate(
                id=new_id(),
                skill_id=r.skill_id,
                prompt=r.prompt,
                target=r.target,
                accepted_alternatives=tuple(r.accepted_alternatives),
            )
            for r in raw.review_items[:MAX_REVIEW_ITEMS]
        )
        try:
            draft = LessonDraft(
                objective=raw.objective[:300],
                prerequisites=tuple(raw.prerequisites),
                difficulty_hint=(
                    DifficultyHint.A2_TASK if raw.difficulty == "a2" else DifficultyHint.A1_TASK
                ),
                steps=tuple(steps),
                review_candidates=candidates,
                builder=self.name,
            )
        except ValidationError as exc:
            return None, [f"lesson shape: {str(exc)[:200]}"]
        return draft, []

    @staticmethod
    def _step(
        position: int, item: ModelStep, ordered: list[SourceSegment], problems: list[str]
    ) -> LessonStep | None:
        step_type = StepType(item.type)
        refs: tuple[SourceReference, ...] = ()
        if item.sentence is not None and 1 <= item.sentence <= len(ordered):
            seg = ordered[item.sentence - 1]
            refs = (
                SourceReference(
                    segment_id=seg.id, start_offset=seg.start_offset, end_offset=seg.end_offset
                ),
            )
        if step_type is StepType.EXPLANATION:
            origin = ContentOrigin.ADAPTED_EXPLANATION
        elif step_type in {StepType.COMPREHENSION_CHECK, StepType.GUIDED_PRACTICE} and refs:
            origin = ContentOrigin.SOURCE_DERIVED
        else:
            origin = ContentOrigin.GENERATED_ADDITION
        help_items: list[HelpText] = []
        for language, text in ((Language.KANNADA, item.help_kn), (Language.ENGLISH, item.help_en)):
            if text and text.strip():
                help_items.append(
                    HelpText(
                        language=language, text=text.strip(), review_status=ReviewStatus.PROVISIONAL
                    )
                )
        answer: AnswerKey | None = None
        hints: tuple[str, ...] = ()
        if step_type in ANSWER_REQUIRED:
            if not (item.expected and item.expected.strip() and item.rationale and item.grading):
                problems.append(f"step {position} needs expected, grading and rationale")
                return None
            try:
                answer = AnswerKey(
                    expected=item.expected.strip(),
                    accepted_alternatives=(
                        tuple(a for a in item.accepted_alternatives if a.strip())
                        if item.grading == "accepted_alternatives"
                        else ()
                    ),
                    grading_policy=GradingPolicy(item.grading),
                    rubric=tuple(item.rubric) if item.grading == "rubric" else (),
                    rationale=item.rationale.strip(),
                )
            except ValueError as exc:
                problems.append(f"step {position} answer key: {str(exc)[:160]}")
                return None
            hints = tuple(h.strip() for h in item.hints if h.strip())
        return LessonStep(
            learner=LearnerStep(
                id=new_id(),
                position=position,
                type=step_type,
                origin=origin,
                prompt=item.prompt.strip(),
                context_text=item.context.strip() if item.context else None,
                explanation=item.explanation.strip() if item.explanation else None,
                help=tuple(help_items),
                hint_count=len(hints),
                requires_answer=answer is not None,
                source_refs=refs,
            ),
            answer=answer,
            hints=hints,
        )


__all__ = ["GradingPolicy", "LLMLessonBuilder", "ModelLesson", "ModelReviewItem", "ModelStep"]
