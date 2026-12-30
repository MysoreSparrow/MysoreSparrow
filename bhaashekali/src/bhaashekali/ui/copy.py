"""All learner-facing wording in one place. Plain words, no developer terms."""

from datetime import datetime

from bhaashekali.domain.learning import ProgressLevel
from bhaashekali.domain.lessons import LessonStatus, StepType
from bhaashekali.domain.profiles import LearnerMode
from bhaashekali.domain.schedule import local_date
from bhaashekali.domain.sources import SourceStatus

APP_NAME = "BhaasheKali"
TAGLINE = "Swiss French, with Kannada help"

GREETING = {
    LearnerMode.INDEPENDENT: (
        "Bonjour. Ready when you are.",
        "French first. Help is one tap away.",
    ),
    LearnerMode.GUIDED: (
        "Bonsoir. Let's go through it together.",
        "Help in your own language is on, and you can switch it off any time.",
    ),
    LearnerMode.PLAY: ("Coucou! Let's play.", "Little steps, one at a time."),
}
PLAY_NOTE = (
    "Prepared lessons only · no open chat · no recordings kept · a grown-up leaves this screen."
)

STEP_KIND = {
    StepType.COMPREHENSION_CHECK: "Understand",
    StepType.EXPLANATION: "Learn",
    StepType.GUIDED_PRACTICE: "Practise",
    StepType.INDEPENDENT_PRODUCTION: "Say it yourself",
    StepType.SWISS_TRANSFER: "In Switzerland",
    StepType.REVIEW_CANDIDATE: "Save for tomorrow",
}

SOURCE_STATUS = {
    SourceStatus.REGISTERED: "Link saved",
    SourceStatus.EXTRACTING: "Reading",
    SourceStatus.NEEDS_CONFIRMATION: "Waiting for you to confirm the text",
    SourceStatus.CONFIRMED: "Text confirmed",
    SourceStatus.BUILDING: "Building a lesson",
    SourceStatus.READY: "Lesson ready",
    SourceStatus.NEEDS_REVIEW: "Needs a look",
    SourceStatus.FAILED: "Could not be built",
    SourceStatus.DELETED: "Deleted",
}
LESSON_STATUS = {
    LessonStatus.READY: "Ready",
    LessonStatus.DRAFT: "Draft: an adult must approve it first",
    LessonStatus.NEEDS_REVIEW: "Needs a look",
    LessonStatus.STALE: "Out of date: the text was corrected, build it again",
}
LEVEL = {
    ProgressLevel.NOT_STARTED: "Not started",
    ProgressLevel.PRACTISED: "Practised",
    ProgressLevel.SUCCEEDED_WITH_HELP: "Succeeded with help",
    ProgressLevel.SUCCEEDED_INDEPENDENTLY: "Succeeded independently",
}

SOURCE_LOCKED = (
    "The teacher's sentence stays hidden until you have answered or asked to see the answer."
)
PROVISIONAL_HELP = "help text not yet checked by a person"
NO_LESSONS = "No lessons yet. Add some text in the Library and build a lesson from it."
NOTHING_DUE = "Nothing to review right now. Come back tomorrow."
LESSON_DONE = "Lesson finished."
ALL_DONE_REVIEW = "That is everything due for now."
UNCERTAIN_HEAD = "I can't mark this one automatically."
PROGRESS_NOTE = (
    "Each step has its own level. There is no overall score, and answers the app could not "
    "mark are never counted as success."
)
FRIENDLY_VALIDATION = {
    "title must not be blank": "Please give the source a title.",
    "a link source needs original_url": "Please paste the link.",
    "link host is not on the allowlist": "Only YouTube links can be saved here.",
    "only https links are accepted": "Please use a link that starts with https://",
}
GENERIC_PROBLEM = "Something in what you entered is not right. Please check it and try again."


def feedback_headline(outcome: str, *, retry: bool, with_help: bool) -> str:
    if outcome == "correct":
        base = "Correct this time" if retry else "Correct"
        return base + (", with help." if with_help else ".")
    return {
        "incorrect": "Not quite.",
        "partial": "Partly right.",
        "uncertain": UNCERTAIN_HEAD,
    }[outcome]


def when(due: datetime, now: datetime, timezone: str) -> str:
    days = (local_date(due, timezone) - local_date(now, timezone)).days
    if days <= 0:
        return "today"
    if days == 1:
        return "tomorrow"
    return f"in {days} days"


def review_headline(outcome: str, *, delayed: bool, supported: bool) -> str:
    if not delayed:
        return "Practised."
    if outcome == "correct":
        return "Correct, after seeing the answer." if supported else "Remembered."
    if outcome == "incorrect":
        return "Not yet."
    return UNCERTAIN_HEAD


def review_next(*, delayed: bool, due: datetime, now: datetime, timezone: str) -> str:
    if not delayed:
        return "It wasn't due yet, so the schedule didn't change."
    return f"We'll ask again {when(due, now, timezone)}."


BUILT_AS_DRAFT = "Lesson built as a draft. An adult needs to check and approve it in the Library."
APPROVED = "Lesson approved. It can be started now."
DISCARDED = "Draft deleted."
REVIEW_WARNING = (
    "These are the answers. If you are the one who will practise this lesson, looking now "
    "spoils it. Check that each answer is right, that single-word answers are really single "
    "words, and that the hints help without giving the answer away."
)
