"""Builds a lesson from a confirmed source with a language model.

The model proposes content only. Code decides everything that matters for safety:
- step ids, order and source anchors are assigned here (the model just names a sentence number);
- the model is never asked for Kannada: a small local model cannot be trusted for it, so
  bridge-language help is left to reviewed content;
- the result goes through the same validator as any lesson (answer leaks, missing anchors, ...);
- on failure there is at most `repair_attempts` retries, then a visible OUTPUT_INVALID error.
A valid structure does not prove the French is correct: that still needs a person.
"""

import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from bhaashekali.adapters.base import ChatMessage, LessonBuildRequest, LLMProvider, LLMRequest
from bhaashekali.domain.errors import BhaasheKaliError, ErrorCode
from bhaashekali.domain.ids import new_id
from bhaashekali.domain.lesson_validation import LessonIssue, LessonIssueCode, validate_draft
from bhaashekali.domain.lessons import (
    ANSWER_REQUIRED,
    AnswerKey,
    ContentOrigin,
    DifficultyHint,
    GradingPolicy,
    LearnerStep,
    LessonDraft,
    LessonStep,
    ReviewCandidate,
    SourceReference,
    StepType,
)
from bhaashekali.domain.sources import SourceSegment

MAX_REVIEW_ITEMS = 3


class _Out(BaseModel):
    model_config = ConfigDict(extra="ignore")


class ModelStep(_Out):
    """Every field is required (nullable where it can be empty) so that the model's output
    grammar forces it to state an answer, grading and rationale rather than silently skip them."""

    type: Literal[
        "comprehension_check",
        "explanation",
        "guided_practice",
        "independent_production",
        "swiss_transfer",
    ]
    prompt: str = Field(min_length=1)
    sentence: int | None = Field(
        description="1-based number of the source sentence this step uses, or null"
    )
    context: str | None
    explanation: str | None
    expected: str | None
    accepted_alternatives: list[str]
    grading: Literal["exact", "accepted_alternatives", "rubric"] | None
    rubric: list[str]
    rationale: str | None
    hints: list[str]


class ModelReviewItem(_Out):
    skill_id: str = Field(min_length=1)
    prompt: str = Field(min_length=1)
    target: str = Field(min_length=1)
    accepted_alternatives: list[str]


class ModelLesson(_Out):
    objective: str = Field(min_length=1)
    prerequisites: list[str] = Field(default_factory=list)
    difficulty: Literal["a1", "a2"] = "a1"
    steps: list[ModelStep] = Field(min_length=1)
    review_items: list[ModelReviewItem] = Field(default_factory=list)


_LEAK_ADVICE = (
    " Fix: remove the answer from the learner-visible text; for a fill-in-the-blank step set "
    '"context" to null because the prompt already shows the sentence with ________.'
)


def _describe(issue: LessonIssue, position_of: dict[str, int]) -> str:
    """Feedback for the repair attempt: name the step so the model can fix the right one."""
    where = f"step {position_of[issue.step_id]}: " if issue.step_id in position_of else ""
    advice = _LEAK_ADVICE if issue.code is LessonIssueCode.ANSWER_LEAK else ""
    if issue.code is LessonIssueCode.CLOZE_KEY_MISMATCH:
        advice = (
            " Fix: the expected answer must be exactly the word(s) removed from the source "
            "sentence, so that filling the blank gives back the source sentence."
        )
    if issue.code is LessonIssueCode.EXACT_WITHOUT_BLANK:
        advice = (
            ' Fix: use grading "accepted_alternatives" and list the real alternative answers for '
            'a question about meaning; use "rubric" for open answers.'
        )
    if issue.code is LessonIssueCode.MISSING_HINT:
        advice = " Fix: add one or two short hints that help without stating the answer."
    return f"{where}{issue.code.value}: {issue.message}.{advice}"


SYSTEM_PROMPT = """You write short French practice lessons for an adult learner who lives in Vaud, \
Switzerland (tasks at level A1 to A2). You receive the learner's confirmed source text, split into \
numbered sentences. Build ONE lesson that uses only the ideas and words of that text, plus one or \
two invented Swiss everyday situations for transfer.

Steps, in this order: comprehension_check, explanation, guided_practice, independent_production, \
swiss_transfer (you may add a second swiss_transfer). 5 to 7 steps.

Hard rules:
- NEVER write an answer inside any prompt, context, explanation, help text or hint. Hints must \
help without stating the answer. In a fill-in-the-blank, replace the missing word with ________ \
in the prompt, and set "context" to null: never repeat the full sentence there. The expected \
answer is exactly the missing word(s), copied from the source sentence.
- comprehension_check, guided_practice, independent_production and swiss_transfer need: expected, \
grading, rationale, and 1 to 3 hints. An explanation step has no answer and no hints.
- grading "exact" ONLY for a fill-in-the-blank step (a prompt with ________). Never for a \
question about meaning. Use "accepted_alternatives" for meaning answers \
and list real alternatives. Use "rubric" for open answers and give 2 to 4 short rubric criteria.
- "sentence" is the number of the source sentence the step uses; use null if none.
- Write prompts, explanations, rationales and hints in plain ENGLISH. Use French only for the \
French text being practised (contexts, expected answers).
- A swiss_transfer scene is invented: say so in its explanation. Do not use real people or places.
- review_items: 1 to 3 short items to ask again tomorrow. The prompt must not contain the target.
Return JSON only, matching the schema. Every step must contain every field (use null or [] when \
not needed).

EXAMPLE (different text: "1. Je cherche un appartement à Lausanne."):
{"objective":"Say what kind of home you are looking for.","prerequisites":["je + verb"],\
"difficulty":"a1","steps":[
{"type":"comprehension_check","prompt":"What is the speaker looking for?","sentence":1,\
"context":"Je cherche un appartement à Lausanne.","explanation":null,"expected":"an apartment",\
"accepted_alternatives":["a flat","an apartment in Lausanne"],"grading":"accepted_alternatives",\
"rubric":[],"rationale":"« un appartement » is an apartment.","hints":["Find the noun after « un »."]},
{"type":"explanation","prompt":"Talking about what you want","sentence":1,"context":null,\
"explanation":"« Je cherche » means I am looking for. Put the thing after it.","expected":null,\
"accepted_alternatives":[],"grading":null,"rubric":[],"rationale":null,"hints":[]},
{"type":"guided_practice","prompt":"Complete the sentence.","sentence":1,\
"context":"Je ________ un appartement à Lausanne.","explanation":null,"expected":"cherche",\
"accepted_alternatives":[],"grading":"exact","rubric":[],\
"rationale":"« Je cherche » + thing = I am looking for.","hints":["Think of the verb for looking for."]},
{"type":"independent_production","prompt":"Say you are looking for a flat in Geneva.","sentence":1,\
"context":null,"explanation":null,"expected":"Je cherche un appartement à Genève.",\
"accepted_alternatives":[],"grading":"rubric","rubric":["uses « je cherche »","names Geneva"],\
"rationale":"Reuse the sentence with a new city.","hints":["Change only the city."]},
{"type":"swiss_transfer","prompt":"In this invented scene a letting agent asks what you are \
after. Answer in French.","sentence":null,"context":"« Que cherchez-vous exactement ? »",\
"explanation":"Invented scene, not a real agency.","expected":"Je cherche un appartement de deux pièces.",\
"accepted_alternatives":[],"grading":"rubric","rubric":["says what you are looking for","polite"],\
"rationale":"Answer with « je cherche » and the thing.","hints":["Start with « Je cherche »."]}],\
"review_items":[{"skill_id":"je_cherche","prompt":"Say you are looking for a room in Bern.",\
"target":"Je cherche une chambre à Berne.","accepted_alternatives":[]}]}"""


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
                position_of = {step.id: step.position for step in draft.steps}
                problems = [_describe(i, position_of) for i in issues]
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
                hint_count=len(hints),
                requires_answer=answer is not None,
                source_refs=refs,
            ),
            answer=answer,
            hints=hints,
        )


__all__ = ["GradingPolicy", "LLMLessonBuilder", "ModelLesson", "ModelReviewItem", "ModelStep"]
