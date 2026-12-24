"""Review schedule, policy "schedule-v1" (MASTER_BRIEF §11.1).

A transparent heuristic, not a scientifically validated optimum. Due times are stored in
UTC but computed on the learner's local calendar, so a due day starts at local midnight
and daylight-saving changes never shift it.

- New item: due the next local day (stage 0, interval 1).
- Delayed, independent success: advance 1 -> 3 -> 7 -> 14 days (stays at 14).
- Supported success, partial or uncertain: stage unchanged, due the next local day.
- Incorrect: back to stage 0, due the next local day.
- Not delayed (before the due time, or an immediate retry): recorded, schedule unchanged.
"""

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict

from bhaashekali.domain.learning import AttemptOutcome

POLICY_VERSION = "schedule-v1"
LADDER_DAYS = (1, 3, 7, 14)
SHORT_INTERVAL_DAYS = 1


class ScheduleDecision(BaseModel):
    model_config = ConfigDict(frozen=True)

    stage: int
    interval_days: int
    due_at: datetime
    changed: bool


def local_day_start(day: date, timezone: str) -> datetime:
    """Midnight at the start of `day` in `timezone`, as UTC."""
    zone = ZoneInfo(timezone)
    return datetime.combine(day, time.min, tzinfo=zone).astimezone(UTC)


def local_date(moment: datetime, timezone: str) -> date:
    return moment.astimezone(ZoneInfo(timezone)).date()


def due_in_days(now: datetime, timezone: str, days: int) -> datetime:
    return local_day_start(local_date(now, timezone) + timedelta(days=days), timezone)


def initial_state(now: datetime, timezone: str) -> ScheduleDecision:
    return ScheduleDecision(
        stage=0,
        interval_days=LADDER_DAYS[0],
        due_at=due_in_days(now, timezone, LADDER_DAYS[0]),
        changed=True,
    )


def decide(
    *,
    stage: int,
    interval_days: int,
    due_at: datetime,
    outcome: AttemptOutcome,
    supported: bool,
    delayed: bool,
    now: datetime,
    timezone: str,
) -> ScheduleDecision:
    if not delayed:
        return ScheduleDecision(
            stage=stage, interval_days=interval_days, due_at=due_at, changed=False
        )
    if outcome is AttemptOutcome.CORRECT and not supported:
        new_stage = min(stage + 1, len(LADDER_DAYS) - 1)
        days = LADDER_DAYS[new_stage]
    elif outcome is AttemptOutcome.INCORRECT:
        new_stage, days = 0, LADDER_DAYS[0]
    else:  # supported success, partial, uncertain: do not advance, see it again soon
        new_stage, days = stage, SHORT_INTERVAL_DAYS
    return ScheduleDecision(
        stage=new_stage,
        interval_days=days,
        due_at=due_in_days(now, timezone, days),
        changed=True,
    )
