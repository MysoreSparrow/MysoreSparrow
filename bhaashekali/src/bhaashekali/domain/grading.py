"""Deterministic grading (MASTER_BRIEF §8.4, Appendix G4).

Only what string matching can honestly decide is decided:
- EXACT: a mismatch is incorrect (a single constrained answer, such as a cloze word).
- ACCEPTED_ALTERNATIVES: a match is correct; a mismatch is UNCERTAIN, because the list of
  accepted answers is never exhaustive and a valid paraphrase must not be marked wrong.
- RUBRIC: open production is never decided here; it needs a rubric grader.
"""

from bhaashekali.domain.learning import AttemptOutcome
from bhaashekali.domain.lessons import AnswerKey, GradingPolicy


def grade_answer(key: AnswerKey, response: str) -> tuple[AttemptOutcome, str]:
    if key.grading_policy is GradingPolicy.RUBRIC:
        return (
            AttemptOutcome.UNCERTAIN,
            "Open answer: it cannot be graded automatically. Compare it with the model answer.",
        )
    if key.matches(response):
        return AttemptOutcome.CORRECT, "Matches an accepted answer."
    if key.grading_policy is GradingPolicy.EXACT:
        return AttemptOutcome.INCORRECT, "Does not match the expected answer."
    return (
        AttemptOutcome.UNCERTAIN,
        "Not in the list of accepted answers, but it may still be right. Compare it with the "
        "model answer.",
    )
