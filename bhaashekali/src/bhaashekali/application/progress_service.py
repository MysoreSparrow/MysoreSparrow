from bhaashekali.application.base import ServiceBase
from bhaashekali.domain.learning import (
    AttemptOutcome,
    LessonProgress,
    ProgressLevel,
    StepProgress,
)
from bhaashekali.storage.repositories import Store, not_found


class ProgressService(ServiceBase):
    """Separate levels per step. There is deliberately no overall percentage."""

    def lesson_progress(self, profile_id: str, lesson_id: str) -> LessonProgress:
        with self._db.session() as session:
            store = Store(session)
            if store.lesson_owner(lesson_id) != profile_id:
                raise not_found()
            lesson = store.get_lesson(lesson_id)
            if lesson is None:
                raise not_found()
            attempts = store.attempts_for_lesson(profile_id, lesson_id)
            watched = store.watched_steps(profile_id, lesson_id)
            steps: list[StepProgress] = []
            for step in lesson.steps:
                mine = [a for a in attempts if a.step_id == step.id]
                if not mine:
                    level = (
                        ProgressLevel.PRACTISED if step.id in watched else ProgressLevel.NOT_STARTED
                    )
                else:
                    correct = [a for a in mine if a.outcome is AttemptOutcome.CORRECT]
                    if not correct:
                        level = ProgressLevel.PRACTISED  # uncertain/incorrect is never success
                    elif any(a.hints_used == 0 and not a.answer_revealed for a in correct):
                        level = ProgressLevel.SUCCEEDED_INDEPENDENTLY
                    else:
                        level = ProgressLevel.SUCCEEDED_WITH_HELP
                steps.append(StepProgress(step_id=step.id, position=step.position, level=level))
            total, recalled = store.recalled_later_count(profile_id, lesson_id)
            return LessonProgress(
                lesson_id=lesson_id,
                watched=bool(watched) or bool(attempts),
                steps=tuple(steps),
                items_total=total,
                items_recalled_later=recalled,
            )
