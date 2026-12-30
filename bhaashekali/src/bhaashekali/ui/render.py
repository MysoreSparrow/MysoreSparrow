"""Views to HTML. Every string is escaped: lesson and source text is data, never markup."""

from html import escape

from bhaashekali.ui import copy
from bhaashekali.ui.views import (
    DraftReviewView,
    ErrorView,
    HelpView,
    HubView,
    LearnScreen,
    ProgressView,
    ReviewFeedback,
    SettingsView,
    SourceCard,
    StepView,
)


def e(text: str) -> str:
    return escape(text, quote=True)


def wrap(inner: str) -> str:
    return f'<div class="bk">{inner}</div>'


def message(text: str, tone: str = "uncertain") -> str:
    return wrap(f'<div class="fb {e(tone)}">{e(text)}</div>')


def error_html(error: ErrorView) -> str:
    ref = (
        f'<span class="small mute"> (reference {e(error.reference)})</span>'
        if error.reference
        else ""
    )
    retry = " You can try again." if error.retryable else ""
    return wrap(f'<div class="fb incorrect"><b>{e(error.message)}</b>{e(retry)}{ref}</div>')


def _help(items: tuple[HelpView, ...], *, open_: bool) -> str:
    if not items:
        return ""
    body = "".join(
        f"<p>{e(h.text)} "
        + (f'<span class="chip warn">{e(copy.PROVISIONAL_HELP)}</span>' if h.provisional else "")
        + "</p>"
        for h in items
    )
    label = e(items[0].language)
    return f'<details class="help"{" open" if open_ else ""}><summary>Help · {label}</summary>{body}</details>'


def home_html(view: HubView) -> str:
    chips = "".join(f'<span class="chip">{e(c)}</span>' for c in view.chips)
    lessons = (
        "".join(
            f'<div class="card"><b>{e(item.title)}</b> <span class="chip">{e(item.status)}</span></div>'
            for item in view.lessons
        )
        or f'<p class="mute">{e(copy.NO_LESSONS)}</p>'
    )
    due = (
        f"<b>{view.due_count}</b> thing{'s' if view.due_count != 1 else ''} to review today."
        if view.due_count
        else "Nothing to review right now."
    )
    note = f'<p class="small mute">{e(view.note)}</p>' if view.note else ""
    return wrap(
        f"<h1>{e(view.headline)}</h1><p class='mute'>{e(view.sub)}</p>{chips}"
        f'<div class="card">{due} Open the <b>Review</b> tab to start.</div>'
        f"<h2>Your lessons</h2>{lessons}"
        f'<p class="small mute">Open the <b>Learn</b> tab, pick a lesson and press Start.</p>{note}'
    )


def library_html(cards: tuple[SourceCard, ...], *, can_import: bool) -> str:
    if not cards:
        body = '<p class="mute">No sources yet.</p>'
    else:
        body = "".join(
            f'<div class="card"><b>{e(c.title)}</b> <span class="chip">{e(c.status)}</span> '
            f'<span class="chip">{c.lesson_count} lesson{"s" if c.lesson_count != 1 else ""}</span></div>'
            for c in cards
        )
    note = (
        ""
        if can_import
        else '<p class="small mute">This profile uses prepared lessons. A grown-up adds new ones.</p>'
    )
    return wrap(
        f"<h1>Library</h1><p class='mute'>A lesson is built from text you have confirmed. "
        f"A link on its own is only a note.</p>{note}{body}"
    )


def draft_review_html(view: DraftReviewView) -> str:
    rows = []
    for s in view.steps:
        if not s.expected:
            body = f"<p class='small mute'>{e(s.prompt)} (explanation, no answer)</p>"
        else:
            alts = (
                f"<div class='small'>Also accepted: {e('; '.join(s.accepted_alternatives))}</div>"
                if s.accepted_alternatives
                else ""
            )
            rubric = (
                f"<div class='small'>Rubric: {e('; '.join(s.rubric))}</div>" if s.rubric else ""
            )
            hints = f"<div class='small'>Hints: {e(' / '.join(s.hints))}</div>" if s.hints else ""
            context = f"<div class='fr'>{e(s.context_text)}</div>" if s.context_text else ""
            body = (
                f"<div><b>{e(s.prompt)}</b></div>{context}"
                f"<div>Answer: <b>{e(s.expected)}</b> <span class='chip'>{e(s.grading)}</span></div>"
                f"{alts}{rubric}{hints}<div class='small mute'>Why: {e(s.rationale)}</div>"
            )
        rows.append(
            f"<div class='card'><span class='chip'>Step {s.position} · {e(s.kind)}</span>{body}</div>"
        )
    return wrap(
        f"<h1>Check this lesson</h1><p class='mute'>{e(view.objective)}</p>"
        f"{message(view.warning)}{''.join(rows)}"
    )


def _bar(index: int, total: int, *, finished: bool) -> str:
    cells = "".join(
        f'<i class="{"done" if finished or n < index else "cur" if n == index else ""}"></i>'
        for n in range(total)
    )
    return f'<div class="bar">{cells}</div>'


def _step(step: StepView) -> str:
    out = [f'<span class="chip">Step {step.position} of {step.total} · {e(step.kind)}</span>']
    out.append(f"<h2>{e(step.prompt)}</h2>")
    if step.context_text:
        out.append(f'<div class="fr">{e(step.context_text)}</div>')
    if step.explanation:
        out.append(f"<p>{e(step.explanation)}</p>")
    out.append(_help(step.help, open_=step.help_open))
    if step.source_excerpt:
        out.append(
            f'<div class="help"><b>From the teacher\'s sentence:</b> {e(step.source_excerpt)}</div>'
        )
    if step.source_locked_note:
        out.append(f'<div class="help locked">{e(step.source_locked_note)}</div>')
    if step.hints_shown:
        items = "".join(f"<li>{e(h)}</li>" for h in step.hints_shown)
        out.append(f'<div class="help"><b>Hints so far</b><ol>{items}</ol></div>')
    if step.feedback:
        fb = step.feedback
        out.append(f'<div class="fb {e(fb.tone)}"><b>{e(fb.headline)}</b>{e(fb.detail)}</div>')
    if step.reveal:
        r = step.reveal
        alt = (
            f"<br><span class='small'>Also accepted: {e(' · '.join(r.alternatives))}</span>"
            if r.alternatives
            else ""
        )
        rubric = (
            f"<br><span class='small'>What a good answer does: {e(' · '.join(r.rubric))}</span>"
            if r.rubric
            else ""
        )
        out.append(
            f'<div class="help"><b>Answer:</b> {e(r.expected)}{alt}'
            f"<br><span class='small'>{e(r.rationale)}</span>{rubric}{_help(r.help, open_=True)}</div>"
        )
    return "".join(out)


def learn_html(screen: LearnScreen | None) -> str:
    if screen is None:
        return wrap('<h1>Learn</h1><p class="mute">Pick a lesson above and press Start.</p>')
    head = f'<p class="small mute">{e(screen.objective)}</p>'
    bar = _bar(screen.index, screen.total, finished=screen.finished)
    if screen.finished or screen.step is None:
        return wrap(f"{head}{bar}<h2>{e(screen.summary or copy.LESSON_DONE)}</h2>")
    return wrap(f"{head}{bar}{_step(screen.step)}")


def review_html(
    *,
    prompt: str | None,
    note: str | None,
    revealed_answer: str | None,
    feedback: ReviewFeedback | None,
) -> str:
    parts = ["<h1>Review</h1>"]
    if note:
        parts.append(f'<div class="card">{e(note)}</div>')
    if prompt:
        parts.append(f"<h2>{e(prompt)}</h2>")
    if revealed_answer:
        parts.append(f'<div class="help"><b>Answer:</b> {e(revealed_answer)}</div>')
    if feedback:
        extra = ""
        if feedback.model_answer:
            alt = (
                f"<br><span class='small'>Also fine: {e(' · '.join(feedback.alternatives))}</span>"
                if feedback.alternatives
                else ""
            )
            extra = f'<div class="help"><b>Model answer:</b> {e(feedback.model_answer)}{alt}</div>'
        parts.append(
            f'<div class="fb {e(feedback.tone)}"><b>{e(feedback.headline)}</b>{e(feedback.detail)}</div>{extra}'
        )
    return wrap("".join(parts))


def progress_html(view: ProgressView | None) -> str:
    if view is None:
        return wrap('<h1>Progress</h1><p class="mute">Pick a lesson above.</p>')
    rows = "".join(
        f"<tr><td>{r.position}</td><td>{e(r.label)}</td><td><span class='chip'>{e(r.level)}</span></td></tr>"
        for r in view.rows
    )
    recalled = f"{view.items_recalled_later} of {view.items_total}"
    return wrap(
        f"<h1>Progress</h1><h2>{e(view.lesson_title)}</h2>"
        f"<table><tr><th>#</th><th>Step</th><th>Level</th></tr>{rows}</table>"
        f"<p>Remembered later: <b>{e(recalled)}</b> review item(s).</p>"
        f'<p class="small mute">{e(view.note)}</p>'
    )


def settings_html(view: SettingsView) -> str:
    providers = "".join(f"<li>{e(p)}</li>" for p in view.providers)
    checks = "".join(
        f'<tr><td>{e(name)}</td><td><span class="chip {e(status)}">{e(status)}</span></td>'
        f"<td>{e(msg)}</td></tr>"
        for name, status, msg in view.checks
    )
    return wrap(
        f"<h1>Settings</h1><div class='card'><b>Privacy</b><p>{e(view.privacy)}</p></div>"
        f"<div class='card'><b>Tutor tools in use</b><ul>{providers}</ul></div>"
        f"<div class='card'><b>Health</b><table>{checks}</table></div>"
    )
