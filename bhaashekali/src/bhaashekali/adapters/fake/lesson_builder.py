"""Deterministic Appendix C lesson, for engineering tests and demos only.

Illustrative fixture, not extracted from a real channel. All Kannada help is marked
PROVISIONAL because no reviewer has checked it. The régie scene is fictional.
"""

from bhaashekali.adapters.base import LessonBuildRequest
from bhaashekali.domain.contracts import Language
from bhaashekali.domain.errors import BhaasheKaliError, ErrorCode
from bhaashekali.domain.ids import new_id
from bhaashekali.domain.lessons import (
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

FIXTURE_SENTENCES = (
    "Bonjour, je voudrais prendre rendez-vous.",
    "Est-ce que mardi matin est possible ?",
)
FIXTURE_TEXT = " ".join(FIXTURE_SENTENCES)


def _kn(text: str) -> HelpText:
    return HelpText(language=Language.KANNADA, text=text, review_status=ReviewStatus.PROVISIONAL)


def _en(text: str) -> HelpText:
    return HelpText(language=Language.ENGLISH, text=text, review_status=ReviewStatus.PROVISIONAL)


def _ref(segment: SourceSegment) -> SourceReference:
    return SourceReference(
        segment_id=segment.id,
        start_offset=segment.start_offset,
        end_offset=segment.end_offset,
    )


class FixtureLessonBuilder:
    name = "fixture-lesson-v1"

    def build(self, request: LessonBuildRequest) -> LessonDraft:
        ordered = sorted(request.segments, key=lambda s: s.start_offset)
        text = request.version.confirmed_text
        if len(ordered) < 2 or tuple(s.text_in(request.version) for s in ordered[:2]) != (
            FIXTURE_SENTENCES
        ):
            raise BhaasheKaliError(
                ErrorCode.INVALID_INPUT,
                "the fixture builder only handles the Appendix C passage",
            )
        first, second = ordered[0], ordered[1]
        sentence = text[first.start_offset : first.end_offset]

        def step(
            position: int,
            type_: StepType,
            origin: ContentOrigin,
            prompt: str,
            *,
            context: str | None = None,
            explanation: str | None = None,
            help_: tuple[HelpText, ...] = (),
            refs: tuple[SourceReference, ...] = (),
            answer: AnswerKey | None = None,
            hints: tuple[str, ...] = (),
        ) -> LessonStep:
            return LessonStep(
                learner=LearnerStep(
                    id=new_id(),
                    position=position,
                    type=type_,
                    origin=origin,
                    prompt=prompt,
                    context_text=context,
                    explanation=explanation,
                    help=help_,
                    hint_count=len(hints),
                    requires_answer=answer is not None,
                    source_refs=refs,
                ),
                answer=answer,
                hints=hints,
            )

        steps = (
            step(
                1,
                StepType.COMPREHENSION_CHECK,
                ContentOrigin.SOURCE_DERIVED,
                "What does the speaker want?",
                context=sentence,
                help_=(_kn("ಸುಳಿವು: 'rendez-vous' ಎಂದರೆ ಭೇಟಿ."),),
                refs=(_ref(first),),
                answer=AnswerKey(
                    expected="to make an appointment",
                    accepted_alternatives=(
                        "to book an appointment",
                        "make an appointment",
                        "book an appointment",
                        "to take an appointment",
                        "an appointment",
                    ),
                    grading_policy=GradingPolicy.ACCEPTED_ALTERNATIVES,
                    rationale=(
                        "« prendre rendez-vous » means to make (literally: take) an appointment."
                    ),
                    reveal_help=(_kn("'prendre rendez-vous' ಅಂದರೆ ಭೇಟಿಗೆ ಸಮಯ ಕಾಯ್ದಿರಿಸುವುದು."),),
                ),
                hints=(
                    "Look at the last two words of the sentence.",
                    "« rendez-vous » is something you arrange with a doctor or an office.",
                ),
            ),
            step(
                2,
                StepType.EXPLANATION,
                ContentOrigin.ADAPTED_EXPLANATION,
                "Polite requests with « je voudrais »",
                explanation=(
                    "To ask for something politely, French uses « je voudrais » (I would like) "
                    "followed by the thing or an action. « Je veux » (I want) sounds more direct."
                ),
                help_=(
                    _kn(
                        "'Je voudrais' ಅಂದರೆ 'ನನಗೆ ... ಬೇಕಿತ್ತು' ಎಂದು ವಿನಯದಿಂದ ಕೇಳುವುದು. "
                        "'Je veux' ಸ್ವಲ್ಪ ನೇರವಾಗಿ ಕೇಳಿಸುತ್ತದೆ."
                    ),
                ),
                refs=(_ref(first),),
            ),
            step(
                3,
                StepType.GUIDED_PRACTICE,
                ContentOrigin.SOURCE_DERIVED,
                "Complete the sentence.",
                context=sentence.replace("voudrais", "________"),
                refs=(_ref(first),),
                answer=AnswerKey(
                    expected="voudrais",
                    grading_policy=GradingPolicy.EXACT,
                    rationale="« Je voudrais » + an action is the polite request pattern.",
                    reveal_help=(_kn("'Je voudrais' + ಕ್ರಿಯಾಪದ: ವಿನಯದಿಂದ ಕೇಳುವ ರೀತಿ."),),
                ),
                hints=(
                    "Think of the polite way to say « I would like ».",
                    "It starts with « v » and ends in « -ais ».",
                ),
            ),
            step(
                4,
                StepType.INDEPENDENT_PRODUCTION,
                ContentOrigin.GENERATED_ADDITION,
                "Ask whether Thursday morning is possible, aloud or in writing.",
                refs=(_ref(second),),
                answer=AnswerKey(
                    expected="Est-ce que jeudi matin est possible ?",
                    accepted_alternatives=(
                        "Jeudi matin, c'est possible ?",
                        "Est-ce que jeudi est possible ?",
                    ),
                    grading_policy=GradingPolicy.RUBRIC,
                    rubric=(
                        "Names a different day (Thursday)",
                        "Asks whether it is possible",
                        "Understandable and polite",
                    ),
                    rationale=(
                        "Reuse « Est-ce que … est possible ? » from the passage with a new day."
                    ),
                ),
                hints=("Reuse the second sentence of the passage.",),
            ),
            step(
                5,
                StepType.SWISS_TRANSFER,
                ContentOrigin.GENERATED_ADDITION,
                "A régie in Vaud replies in this made-up scene. What time do they propose?",
                context="« Jeudi à quatorze heures, ça vous convient ? »",
                explanation="Fictional scene: not a real office.",
                answer=AnswerKey(
                    expected="Thursday at 2 pm",
                    accepted_alternatives=(
                        "Thursday 2 pm",
                        "Thursday at 2pm",
                        "Thursday 2pm",
                        "Thursday at 14:00",
                        "Thursday at 14h",
                    ),
                    grading_policy=GradingPolicy.ACCEPTED_ALTERNATIVES,
                    rationale="« quatorze heures » is 14:00, which is 2 pm.",
                ),
                hints=("« quatorze » is fourteen. French often uses the 24-hour clock.",),
            ),
            step(
                6,
                StepType.SWISS_TRANSFER,
                ContentOrigin.GENERATED_ADDITION,
                "Write a short message to the régie confirming the appointment time they proposed.",
                answer=AnswerKey(
                    expected="Bonjour, jeudi à quatorze heures me convient très bien. "
                    "Merci et bonne journée.",
                    accepted_alternatives=("Bonjour, jeudi à 14 h me convient. Merci.",),
                    grading_policy=GradingPolicy.RUBRIC,
                    rubric=(
                        "Confirms Thursday",
                        "Gives the time (14 h or quatorze heures)",
                        "Polite greeting and thanks",
                    ),
                    rationale="A short, polite confirmation with the day and the time.",
                ),
                hints=("Greet, confirm the day and time, then thank them.",),
            ),
            step(
                7,
                StepType.REVIEW_CANDIDATE,
                ContentOrigin.ADAPTED_EXPLANATION,
                "Save this pattern for tomorrow's review",
                explanation=(
                    "We will save « je voudrais + action » and ask you to use it in a new "
                    "situation tomorrow."
                ),
            ),
        )

        return LessonDraft(
            objective="Ask for an appointment and confirm availability.",
            prerequisites=("Basic greetings", "Days of the week"),
            difficulty_hint=DifficultyHint.A1_TASK,
            steps=steps,
            review_candidates=(
                ReviewCandidate(
                    id=new_id(),
                    skill_id="polite_request_je_voudrais",
                    prompt="Ask politely for an appointment on Friday afternoon.",
                    target="Je voudrais prendre rendez-vous vendredi après-midi.",
                    accepted_alternatives=("Je voudrais un rendez-vous vendredi après-midi.",),
                ),
            ),
            builder=self.name,
        )
