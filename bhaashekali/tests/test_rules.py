"""The rules that must not break: honest grading, spaced review, privacy settings."""

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from bhaashekali.config import Settings
from bhaashekali.domain.grading import grade_answer
from bhaashekali.domain.learning import AttemptOutcome
from bhaashekali.domain.lessons import AnswerKey, GradingPolicy, normalise_answer
from bhaashekali.domain.schedule import LADDER_DAYS, decide

NOW = datetime(2027, 1, 1, 9, 0, tzinfo=UTC)


def key(policy: GradingPolicy, **extra: object) -> AnswerKey:
    return AnswerKey(expected="voudrais", grading_policy=policy, rationale="polite form", **extra)  # type: ignore[arg-type]


def test_normalise_ignores_case_and_spacing() -> None:
    assert normalise_answer("  Voudrais ") == normalise_answer("voudrais")


def test_exact_match_is_correct_and_mismatch_is_incorrect() -> None:
    assert grade_answer(key(GradingPolicy.EXACT), "Voudrais")[0] is AttemptOutcome.CORRECT
    assert grade_answer(key(GradingPolicy.EXACT), "veux")[0] is AttemptOutcome.INCORRECT


def test_alternative_mismatch_is_uncertain_never_incorrect() -> None:
    k = key(GradingPolicy.ACCEPTED_ALTERNATIVES, accepted_alternatives=("je voudrais",))
    assert grade_answer(k, "je voudrais")[0] is AttemptOutcome.CORRECT
    assert grade_answer(k, "something else")[0] is AttemptOutcome.UNCERTAIN


def test_rubric_is_never_decided_by_string_matching() -> None:
    k = key(GradingPolicy.RUBRIC, rubric=("polite",))
    assert grade_answer(k, "voudrais")[0] is AttemptOutcome.UNCERTAIN


def _decide(
    outcome: AttemptOutcome, *, supported: bool = False, delayed: bool = True, stage: int = 2
):
    return decide(
        stage=stage,
        interval_days=LADDER_DAYS[stage],
        due_at=NOW,
        outcome=outcome,
        supported=supported,
        delayed=delayed,
        now=NOW,
        timezone="Europe/Zurich",
    )


def test_unsupported_success_advances_the_ladder() -> None:
    assert _decide(AttemptOutcome.CORRECT).stage == 3


def test_supported_success_and_uncertain_do_not_advance() -> None:
    assert _decide(AttemptOutcome.CORRECT, supported=True).stage == 2
    assert _decide(AttemptOutcome.UNCERTAIN).stage == 2


def test_incorrect_resets_to_the_start() -> None:
    assert _decide(AttemptOutcome.INCORRECT).stage == 0


def test_same_day_answers_change_nothing() -> None:
    assert not _decide(AttemptOutcome.CORRECT, delayed=False).changed


def test_local_mode_cannot_enable_a_remote_provider() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, enabled_remote_providers=("runpod",))


def test_remote_language_model_needs_hybrid_naming_and_a_key() -> None:
    models = {"llm_provider": "runpod", "llm_model": "m", "runpod_endpoint_id": "abcdef123"}
    for kwargs in (
        {},  # local mode
        {"privacy_mode": "hybrid"},  # provider not named
        {"privacy_mode": "hybrid", "enabled_remote_providers": ("runpod",)},  # no key
    ):
        with pytest.raises(ValidationError):
            Settings(_env_file=None, models=models, **kwargs)  # type: ignore[arg-type]


def test_exposed_app_needs_a_password() -> None:
    server = {"host": "0.0.0.0", "allow_lan_bind": True}
    with pytest.raises(ValidationError):
        Settings(_env_file=None, server=server)  # type: ignore[arg-type]
    Settings(_env_file=None, server=server, auth_password="a long household pass")  # type: ignore[arg-type]
