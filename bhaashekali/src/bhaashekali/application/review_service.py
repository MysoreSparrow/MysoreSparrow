from datetime import timedelta

from bhaashekali.application.base import Clock, ServiceBase, invalid, not_allowed
from bhaashekali.config import LearningSettings, LimitSettings
from bhaashekali.domain.ids import new_id, utc_now
from bhaashekali.domain.learning import (
    AttemptOutcome,
    GradedBy,
    LearningItem,
    ReviewAttempt,
    ReviewPrompt,
    SessionMode,
    SessionState,
)
from bhaashekali.domain.lessons import normalise_answer
from bhaashekali.domain.schedule import POLICY_VERSION, decide, local_date, local_day_start
from bhaashekali.storage.database import Database
from bhaashekali.storage.repositories import Store, not_found


class ReviewService(ServiceBase):
    def __init__(
        self,
        db: Database,
        learning: LearningSettings,
        limits: LimitSettings,
        clock: Clock = utc_now,
    ) -> None:
        super().__init__(db, clock)
        self._learning = learning
        self._limits = limits

    def due(self, profile_id: str) -> list[ReviewPrompt]:
        """Items due now, capped per learner-local day. Never shows target or alternatives."""
        with self._db.session() as session:
            store = Store(session)
            profile = self.profile_of(store, profile_id)
            now = self._clock()
            day = local_date(now, profile.timezone)
            start = local_day_start(day, profile.timezone)
            end = local_day_start(day + timedelta(days=1), profile.timezone)
            remaining = self._learning.daily_review_cap - store.reviews_between(
                profile_id, start, end
            )
            items = store.due_items(profile_id, now, remaining)
            return [ReviewPrompt(item_id=i.id, prompt=i.prompt) for i in items]

    def submit(
        self,
        profile_id: str,
        session_id: str,
        item_id: str,
        response: str,
        idempotency_key: str,
        *,
        revealed_first: bool = False,
    ) -> ReviewAttempt:
        """Correct on a match. Otherwise UNCERTAIN: alternatives are never exhaustive.

        An uncertain result waits for the learner's own judgement (`resolve`) and never counts
        as success by itself.
        """
        response = response.strip()
        if not response:
            raise invalid("empty answer")
        if len(response) > self._limits.max_draft_chars:
            raise invalid("answer too long")
        if not idempotency_key or len(idempotency_key) > 80:
            raise invalid("bad idempotency key")
        with self._db.session() as session:
            store = Store(session)
            existing = store.review_by_key(idempotency_key)
            if existing is not None:
                if (
                    existing.item_id != item_id
                    or existing.session_id != session_id
                    or existing.response != response
                ):
                    raise invalid("idempotency key already used for a different answer")
                return existing
            profile = self.profile_of(store, profile_id)
            learning = store.get_session(session_id)
            if learning is None or learning.profile_id != profile_id:
                raise not_found()
            if learning.state is not SessionState.ACTIVE or learning.mode is not SessionMode.REVIEW:
                raise not_allowed("not an active review session")
            item = store.get_item(profile_id, item_id)
            if item is None or item.status.value != "active":
                raise not_found()
            now = self._clock()
            delayed = now >= item.due_at
            accepted = {normalise_answer(item.target)} | {
                normalise_answer(a) for a in item.accepted_alternatives
            }
            correct = normalise_answer(response) in accepted
            outcome = AttemptOutcome.CORRECT if correct else AttemptOutcome.UNCERTAIN
            stage_after, interval_after, due_after = item.stage, item.interval_days, item.due_at
            resolved_at = None
            if correct:
                decision = decide(
                    stage=item.stage,
                    interval_days=item.interval_days,
                    due_at=item.due_at,
                    outcome=outcome,
                    supported=revealed_first,
                    delayed=delayed,
                    now=now,
                    timezone=profile.timezone,
                )
                stage_after, interval_after, due_after = (
                    decision.stage,
                    decision.interval_days,
                    decision.due_at,
                )
                store.update_item(
                    item_id,
                    stage=stage_after,
                    interval_days=interval_after,
                    due_at=due_after,
                    last_reviewed_at=now,
                    updated_at=now,
                )
                resolved_at = now
            attempt = ReviewAttempt(
                id=new_id(),
                item_id=item_id,
                session_id=session_id,
                response=response,
                initial_outcome=outcome,
                outcome=outcome,
                graded_by=GradedBy.DETERMINISTIC,
                supported=revealed_first,
                delayed=delayed,
                stage_before=item.stage,
                interval_days_before=item.interval_days,
                due_before=item.due_at,
                stage_after=stage_after,
                interval_days_after=interval_after,
                due_after=due_after,
                policy_version=POLICY_VERSION,
                idempotency_key=idempotency_key,
                reviewed_at=now,
                resolved_at=resolved_at,
            )
            store.add_review_attempt(attempt)
            return attempt

    def item_prompt(self, profile_id: str, item_id: str) -> str | None:
        with self._db.session() as session:
            item = Store(session).get_item(profile_id, item_id)
            return None if item is None else item.prompt

    def reveal_target(self, profile_id: str, item_id: str) -> tuple[str, tuple[str, ...]]:
        """Show-the-answer-first. The caller then submits with `revealed_first=True`."""
        with self._db.session() as session:
            item = Store(session).get_item(profile_id, item_id)
            if item is None:
                raise not_found()
            return item.target, item.accepted_alternatives

    def target_for_comparison(
        self, profile_id: str, attempt_id: str
    ) -> tuple[str, tuple[str, ...]]:
        """The model answer, released only for an attempt that is waiting for self-assessment."""
        with self._db.session() as session:
            store = Store(session)
            _, item = self._unresolved_pair(store, profile_id, attempt_id)
            return item.target, item.accepted_alternatives

    def resolve(self, profile_id: str, attempt_id: str, *, recalled: bool) -> ReviewAttempt:
        """The learner's own judgement on an uncertain answer. Recorded as self-assessment."""
        with self._db.session() as session:
            store = Store(session)
            found = store.get_review_attempt(attempt_id)
            if found is None:
                raise not_found()
            if found.resolved_at is not None:
                return found
            attempt, item = self._unresolved_pair(store, profile_id, attempt_id)
            profile = self.profile_of(store, profile_id)
            now = self._clock()
            outcome = AttemptOutcome.CORRECT if recalled else AttemptOutcome.INCORRECT
            decision = decide(
                stage=attempt.stage_before,
                interval_days=attempt.interval_days_before,
                due_at=attempt.due_before,
                outcome=outcome,
                supported=attempt.supported,
                delayed=attempt.delayed,
                now=now,
                timezone=profile.timezone,
            )
            store.update_item(
                item.id,
                stage=decision.stage,
                interval_days=decision.interval_days,
                due_at=decision.due_at,
                last_reviewed_at=now,
                updated_at=now,
            )
            store.update_review_attempt(
                attempt_id,
                outcome=outcome.value,
                graded_by=GradedBy.LEARNER_SELF_ASSESSMENT.value,
                stage_after=decision.stage,
                interval_days_after=decision.interval_days,
                due_after=decision.due_at,
                resolved_at=now,
            )
            resolved = store.get_review_attempt(attempt_id)
            if resolved is None:
                raise not_found()
            return resolved

    def _unresolved_pair(
        self, store: Store, profile_id: str, attempt_id: str
    ) -> tuple[ReviewAttempt, LearningItem]:
        attempt = store.get_review_attempt(attempt_id)
        if attempt is None:
            raise not_found()
        item = store.get_item(profile_id, attempt.item_id)
        if item is None:
            raise not_found()
        if (
            attempt.resolved_at is not None
            or attempt.initial_outcome is not AttemptOutcome.UNCERTAIN
        ):
            raise not_allowed("this answer was already marked")
        return attempt, item
