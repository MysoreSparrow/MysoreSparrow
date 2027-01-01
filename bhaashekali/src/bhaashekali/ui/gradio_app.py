"""Gradio screens. Handlers only call presenters and draw their views; no rules live here."""

import json
import os
from pathlib import Path
from typing import Any

os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")  # a private, local-first app

import gradio as gr
import numpy as np
from fastapi import FastAPI

from bhaashekali.bootstrap import Services, ensure_household
from bhaashekali.ui import copy, render
from bhaashekali.ui.presenters import (
    BASIS_CHOICES,
    HubPresenter,
    LearnPresenter,
    LibraryPresenter,
    ProgressPresenter,
    ReviewPresenter,
    SettingsPresenter,
    VoicePresenter,
)
from bhaashekali.ui.theme import CSS, MOOD_BY_MODE, SET_MOOD_JS
from bhaashekali.ui.views import LearnScreen, Result, ReviewFeedback

HIDE = gr.update(visible=False)
LearnState = dict[str, Any] | None


def _choices(services: Services) -> list[tuple[str, str]]:
    return [(p.display_name, p.id) for p in services.profiles.list()]


def build_ui(services: Services) -> tuple[gr.Blocks, dict[str, str]]:
    profiles = ensure_household(services)
    moods = {p.id: MOOD_BY_MODE[p.mode.value] for p in profiles}
    tutor_ids = {p.id: p.tutor_character.value for p in profiles}

    def tutor_of(pid: str) -> str | None:
        return tutor_ids.get(pid)

    hub, library = HubPresenter(services), LibraryPresenter(services)
    learn, review = LearnPresenter(services), ReviewPresenter(services)
    progress, settings = ProgressPresenter(services), SettingsPresenter(services)
    voice = VoicePresenter(services)

    with gr.Blocks(title=f"{copy.APP_NAME}", analytics_enabled=False) as demo:
        gr.HTML(
            f'<div class="bk"><h1>ಭಾಷೆಕಲಿ {copy.APP_NAME}</h1>'
            f'<p class="mute">{copy.TAGLINE}</p></div>'
        )
        profile = gr.Dropdown(
            choices=_choices(services),
            value=profiles[0].id,
            label="Who is learning?",
            interactive=True,
        )
        loaders: list[tuple[Any, list[Any], list[Any]]] = []

        with gr.Tabs():
            # ------------------------------------------------------------- Home
            with gr.Tab("Home"):
                home = gr.HTML()

                def load_home(pid: str) -> str:
                    r = hub.view(pid)
                    return render.error_html(r.error) if r.error else render.home_html(r.value)  # type: ignore[arg-type]

                loaders.append((load_home, [profile], [home]))

            # --------------------------------------------------------- Library
            with gr.Tab("Library"):
                library_view = gr.HTML()
                with gr.Group() as add_group:
                    gr.Markdown("**Add some text**")
                    title = gr.Textbox(label="Title", placeholder="Appointments, lesson 3")
                    text = gr.Textbox(
                        label="Text (from your notes or your teacher)",
                        lines=4,
                        placeholder="Paste or type the French text here",
                    )
                    basis = gr.Radio(
                        choices=list(BASIS_CHOICES),
                        value="I typed my own notes",
                        label="Where does this text come from?",
                    )
                    url = gr.Textbox(label="YouTube link (optional, saved as a reference only)")
                    add_btn = gr.Button("Add", variant="primary")
                with gr.Group():
                    source_dd = gr.Dropdown(choices=[], label="Choose a source", interactive=True)
                    confirm_tb = gr.Textbox(
                        label="Check the text: fix anything that is wrong, then confirm", lines=4
                    )
                    with gr.Row():
                        confirm_btn = gr.Button("Confirm the text", variant="primary")
                        build_btn = gr.Button("Build a lesson")
                        delete_btn = gr.Button("Delete this source")
                with gr.Group():
                    gr.Markdown("**Lessons waiting for approval**")
                    draft_dd = gr.Dropdown(choices=[], label="Draft lesson", interactive=True)
                    with gr.Row():
                        review_btn = gr.Button("Show the answers to check")
                        approve_btn = gr.Button("Approve this lesson", variant="primary")
                        discard_btn = gr.Button("Delete this draft")
                    review_out = gr.HTML()
                lib_msg = gr.HTML()

                def draft_update(pid: str) -> Any:
                    drafts = library.drafts(pid)
                    choices = [(d.title, d.lesson_id) for d in drafts.value or ()]
                    return gr.update(choices=choices, value=None)

                loaders.append(
                    (lambda pid: (draft_update(pid), ""), [profile], [draft_dd, review_out])
                )

                def load_library(pid: str) -> tuple[Any, ...]:
                    cards = library.cards(pid)
                    can_import = library.can_import(pid)
                    if cards.error or cards.value is None:
                        html = render.error_html(cards.error) if cards.error else ""
                        return (
                            html,
                            gr.update(visible=can_import),
                            gr.update(choices=[], value=None),
                            "",
                        )
                    html = render.library_html(cards.value, can_import=can_import)
                    choices = [(c.title, c.source_id) for c in cards.value]
                    return (
                        html,
                        gr.update(visible=can_import),
                        gr.update(choices=choices, value=None),
                        "",
                    )

                loaders.append(
                    (load_library, [profile], [library_view, add_group, source_dd, confirm_tb])
                )

                def pick_source(pid: str, source_id: str | None) -> str:
                    if not source_id:
                        return ""
                    cards = library.cards(pid)
                    for card in cards.value or ():
                        if card.source_id == source_id and card.draft_text:
                            return card.draft_text
                    return ""

                source_dd.change(pick_source, [profile, source_dd], [confirm_tb])

                def lib_result(pid: str, result: Result[str]) -> tuple[Any, ...]:
                    msg = (
                        render.error_html(result.error)
                        if result.error
                        else render.message(result.value or "", "correct")
                    )
                    return (msg, *load_library(pid)[:3])

                lib_outputs = [lib_msg, library_view, add_group, source_dd]

                def do_add(pid: str, t: str, body: str, b: str, u: str) -> tuple[Any, ...]:
                    return lib_result(pid, _added(library.add(pid, t, body, b, u)))

                def _added(r: Result[str]) -> Result[str]:
                    return (
                        r if r.error else Result(value="Added. Now check the text and confirm it.")
                    )

                add_btn.click(do_add, [profile, title, text, basis, url], lib_outputs)
                confirm_btn.click(
                    lambda pid, sid, body: lib_result(pid, library.confirm(pid, sid or "", body)),
                    [profile, source_dd, confirm_tb],
                    lib_outputs,
                )
                build_btn.click(
                    lambda pid, sid: (
                        *lib_result(pid, library.build(pid, sid or "")),
                        draft_update(pid),
                    ),
                    [profile, source_dd],
                    [*lib_outputs, draft_dd],
                )

                def do_review(pid: str, lesson_id: str | None) -> str:
                    r = library.review(pid, lesson_id or "")
                    if r.error:
                        return render.error_html(r.error)
                    return render.draft_review_html(r.value) if r.value else ""

                def after_draft_action(pid: str, result: Result[str]) -> tuple[Any, ...]:
                    msg = (
                        render.error_html(result.error)
                        if result.error
                        else render.message(result.value or "", "correct")
                    )
                    return msg, draft_update(pid), ""

                review_btn.click(do_review, [profile, draft_dd], [review_out])
                approve_btn.click(
                    lambda pid, lid: after_draft_action(pid, library.approve(pid, lid or "")),
                    [profile, draft_dd],
                    [lib_msg, draft_dd, review_out],
                )
                discard_btn.click(
                    lambda pid, lid: after_draft_action(pid, library.discard(pid, lid or "")),
                    [profile, draft_dd],
                    [lib_msg, draft_dd, review_out],
                )
                delete_btn.click(
                    lambda pid, sid: lib_result(pid, library.delete(pid, sid or "")),
                    [profile, source_dd],
                    lib_outputs,
                )

            # ----------------------------------------------------------- Learn
            with gr.Tab("Learn"):
                with gr.Row():
                    lesson_dd = gr.Dropdown(choices=[], label="Lesson", interactive=True, scale=3)
                    start_btn = gr.Button("Start", variant="primary", scale=1)
                learn_view = gr.HTML(render.learn_html(None))
                answer = gr.Textbox(label="Your answer", visible=False, lines=1)
                with gr.Row():
                    check_btn = gr.Button("Check", variant="primary", visible=False)
                    hint_btn = gr.Button("I'm stuck: give me a hint", visible=False)
                    reveal_btn = gr.Button("Show the answer", visible=False)
                    next_btn = gr.Button("Continue", variant="primary", visible=False)
                with gr.Row():
                    listen_btn = gr.Button("Listen to the French", visible=False)
                    mic = gr.Audio(
                        sources=["microphone"],
                        type="filepath",
                        label="Speak your answer: tap, talk, stop",
                        visible=False,
                    )
                listen_audio = gr.Audio(
                    label="Listen", autoplay=True, visible=False, interactive=False
                )
                voice_note = gr.HTML()
                learn_state = gr.State(None)
                learn_outputs = [
                    learn_view,
                    answer,
                    check_btn,
                    hint_btn,
                    reveal_btn,
                    next_btn,
                    learn_state,
                ]

                def load_lessons(pid: str) -> tuple[Any, ...]:
                    cards = hub.view(pid)
                    choices = [
                        (c.title, c.lesson_id)
                        for c in (cards.value.lessons if cards.value else ())
                        if c.startable
                    ]
                    return (
                        gr.update(choices=choices, value=choices[0][1] if choices else None),
                        render.learn_html(None, tutor_of(pid)),
                        gr.update(visible=False),
                        HIDE,
                        HIDE,
                        HIDE,
                        HIDE,
                        None,
                    )

                loaders.append(
                    (
                        load_lessons,
                        [profile],
                        [
                            lesson_dd,
                            learn_view,
                            answer,
                            check_btn,
                            hint_btn,
                            reveal_btn,
                            next_btn,
                            learn_state,
                        ],
                    )
                )

                def draw(
                    result: Result[LearnScreen],
                    state: LearnState,
                    *,
                    clear: bool,
                    tutor: str | None,
                ) -> tuple[Any, ...]:
                    if result.error or result.value is None:
                        keep = gr.update()
                        html = render.error_html(result.error) if result.error else ""
                        return html, keep, keep, keep, keep, keep, state
                    screen = result.value
                    new_state = {
                        "session_id": screen.session_id,
                        "lesson_id": screen.lesson_id,
                        "index": screen.index,
                    }
                    step = screen.step
                    if screen.finished or step is None:
                        return (
                            render.learn_html(screen, tutor),
                            gr.update(visible=False, value=""),
                            HIDE,
                            HIDE,
                            HIDE,
                            HIDE,
                            new_state,
                        )
                    ask = step.requires_answer
                    done = step.answered
                    return (
                        render.learn_html(screen, tutor),
                        gr.update(
                            visible=ask,
                            interactive=not done,
                            **({"value": ""} if clear else {}),
                        ),
                        gr.update(visible=ask and not done),
                        gr.update(visible=step.can_ask_hint),
                        gr.update(visible=ask and not step.revealed and not done),
                        gr.update(
                            visible=step.can_continue,
                            value="Finish lesson" if step.is_last else "Continue",
                        ),
                        new_state,
                    )

                def do_start(pid: str, lesson_id: str | None) -> tuple[Any, ...]:
                    if not lesson_id:
                        return draw(learn.start(pid, ""), None, clear=True, tutor=tutor_of(pid))
                    return draw(learn.start(pid, lesson_id), None, clear=True, tutor=tutor_of(pid))

                def with_state(
                    fn: Any, pid: str, st: LearnState, *extra: Any, clear: bool = False
                ) -> tuple[Any, ...]:
                    tutor = tutor_of(pid)
                    if not st:
                        return draw(Result(), st, clear=clear, tutor=tutor)
                    return draw(
                        fn(pid, st["session_id"], st["lesson_id"], st["index"], *extra),
                        st,
                        clear=clear,
                        tutor=tutor,
                    )

                def voice_visibility(pid: str) -> tuple[Any, ...]:
                    can_listen, can_speak = voice.features(pid)
                    return (
                        gr.update(visible=can_listen),
                        gr.update(visible=can_speak, value=None),
                        gr.update(visible=False, value=None),
                        "",
                    )

                voice_outputs = [listen_btn, mic, listen_audio, voice_note]
                loaders.append((voice_visibility, [profile], voice_outputs))

                def do_listen(pid: str, st: LearnState) -> tuple[Any, ...]:
                    if not st:
                        return gr.update(), render.message("Start a lesson first.")
                    r = voice.say(pid, st["lesson_id"], st["index"])
                    if r.error or r.value is None:
                        return gr.update(visible=False), render.error_html(r.error)  # type: ignore[arg-type]
                    samples = np.frombuffer(r.value.samples, dtype=np.int16)
                    return gr.update(value=(r.value.sample_rate, samples), visible=True), ""

                listen_btn.click(do_listen, [profile, learn_state], [listen_audio, voice_note])

                def do_understood(pid: str, path: str | None) -> tuple[Any, ...]:
                    if not path:
                        return gr.update(), "", None
                    audio = Path(path).read_bytes()
                    Path(path).unlink(missing_ok=True)  # recordings are not kept
                    r = voice.understood(pid, audio)
                    if r.error or r.value is None:
                        return gr.update(), render.error_html(r.error), None  # type: ignore[arg-type]
                    note = (
                        f"I understood: \u00ab{r.value}\u00bb. Fix it if wrong, then press Check."
                    )
                    return r.value, render.message(note), None

                mic.stop_recording(do_understood, [profile, mic], [answer, voice_note, mic])
                start_btn.click(do_start, [profile, lesson_dd], learn_outputs)
                check_fn = lambda pid, st, t: with_state(learn.submit, pid, st, t)  # noqa: E731
                check_btn.click(check_fn, [profile, learn_state, answer], learn_outputs)
                answer.submit(check_fn, [profile, learn_state, answer], learn_outputs)
                hint_btn.click(
                    lambda pid, st: with_state(learn.hint, pid, st),
                    [profile, learn_state],
                    learn_outputs,
                )
                reveal_btn.click(
                    lambda pid, st: with_state(learn.reveal, pid, st),
                    [profile, learn_state],
                    learn_outputs,
                )
                next_btn.click(
                    lambda pid, st: with_state(learn.advance, pid, st, clear=True),
                    [profile, learn_state],
                    learn_outputs,
                )

            # ---------------------------------------------------------- Review
            with gr.Tab("Review"):
                start_review = gr.Button("Start reviewing", variant="primary")
                review_view = gr.HTML(
                    render.review_html(
                        prompt=None,
                        note="Press the button to begin.",
                        revealed_answer=None,
                        feedback=None,
                    )
                )
                review_answer = gr.Textbox(label="Your answer in French", visible=False)
                with gr.Row():
                    rv_check = gr.Button("Check", variant="primary", visible=False)
                    rv_show = gr.Button("Show the answer first", visible=False)
                    rv_had = gr.Button("I had it", variant="primary", visible=False)
                    rv_not = gr.Button("Not yet", visible=False)
                    rv_next = gr.Button("Next", variant="primary", visible=False)
                review_state = gr.State(None)
                rv_outputs = [
                    review_view,
                    review_answer,
                    rv_check,
                    rv_show,
                    rv_had,
                    rv_not,
                    rv_next,
                    review_state,
                ]

                def rv_draw(
                    state: dict[str, Any] | None,
                    *,
                    pid: str,
                    prompt: str | None,
                    note: str | None = None,
                    answer_shown: str | None = None,
                    feedback: ReviewFeedback | None = None,
                    mode: str,
                ) -> tuple[Any, ...]:
                    html = render.review_html(
                        prompt=prompt,
                        note=note,
                        revealed_answer=answer_shown,
                        feedback=feedback,
                        tutor=tutor_of(pid),
                    )
                    show = {
                        "ask": (True, True, True, False, False, False),
                        "marking": (False, False, False, True, True, False),
                        "after": (False, False, False, False, False, True),
                        "idle": (False, False, False, False, False, False),
                    }[mode]
                    return (
                        html,
                        gr.update(
                            visible=show[0], **({"value": ""} if mode in {"ask", "idle"} else {})
                        ),
                        gr.update(visible=show[1]),
                        gr.update(visible=show[2] and not (state or {}).get("revealed", False)),
                        gr.update(visible=show[3]),
                        gr.update(visible=show[4]),
                        gr.update(visible=show[5]),
                        state,
                    )

                def rv_from_screen(
                    pid: str, scr: Result[Any], base: dict[str, Any] | None
                ) -> tuple[Any, ...]:
                    if scr.error or scr.value is None:
                        return (
                            render.error_html(scr.error) if scr.error else "",
                            *(gr.update(),) * 6,
                            base,
                        )
                    s = scr.value
                    state = {
                        "session_id": s.session_id,
                        "item_id": s.item_id,
                        "attempt_id": None,
                        "revealed": False,
                        "skip": (base or {}).get("skip", []),
                    }
                    if s.item_id is None:
                        return rv_draw(state, pid=pid, prompt=None, note=s.message, mode="idle")
                    note = f"{s.remaining} to go." if s.remaining > 1 else None
                    return rv_draw(state, pid=pid, prompt=s.prompt, note=note, mode="ask")

                def rv_start(pid: str) -> tuple[Any, ...]:
                    return rv_from_screen(pid, review.start(pid), None)

                def rv_prompt(pid: str, st: dict[str, Any]) -> str | None:
                    return review.prompt_for(pid, st["item_id"])

                def rv_check_fn(pid: str, st: dict[str, Any] | None, t: str) -> tuple[Any, ...]:
                    if not st or not st.get("item_id"):
                        return rv_draw(st, pid=pid, prompt=None, mode="idle")
                    result = review.submit(
                        pid,
                        st["session_id"],
                        st["item_id"],
                        t,
                        revealed_first=st.get("revealed", False),
                    )
                    prompt = rv_prompt(pid, st) or ""
                    if result.error or result.value is None:
                        return (
                            render.error_html(result.error) if result.error else "",
                            *(gr.update(),) * 6,
                            st,
                        )
                    fb = result.value
                    st = {**st, "attempt_id": fb.attempt_id}
                    return rv_draw(
                        st,
                        pid=pid,
                        prompt=prompt,
                        feedback=fb,
                        mode="marking" if fb.needs_self_assessment else "after",
                    )

                def rv_show_fn(pid: str, st: dict[str, Any] | None) -> tuple[Any, ...]:
                    if not st or not st.get("item_id"):
                        return rv_draw(st, pid=pid, prompt=None, mode="idle")
                    result = review.show_answer_first(pid, st["item_id"])
                    if result.error:
                        return (render.error_html(result.error), *(gr.update(),) * 6, st)
                    st = {**st, "revealed": True}
                    return rv_draw(
                        st,
                        pid=pid,
                        prompt=rv_prompt(pid, st) or "",
                        answer_shown=result.value,
                        mode="ask",
                    )

                def rv_resolve(
                    pid: str, st: dict[str, Any] | None, recalled: bool
                ) -> tuple[Any, ...]:
                    if not st or not st.get("attempt_id"):
                        return rv_draw(st, pid=pid, prompt=None, mode="idle")
                    result = review.resolve(pid, st["attempt_id"], recalled=recalled)
                    if result.error or result.value is None:
                        return (
                            render.error_html(result.error) if result.error else "",
                            *(gr.update(),) * 6,
                            st,
                        )
                    return rv_draw(st, pid=pid, prompt=None, feedback=result.value, mode="after")

                def rv_next_fn(pid: str, st: dict[str, Any] | None) -> tuple[Any, ...]:
                    if not st:
                        return rv_draw(st, pid=pid, prompt=None, mode="idle")
                    skip = [*st.get("skip", []), st["item_id"]]
                    base = {**st, "skip": skip}
                    return rv_from_screen(
                        pid, review.next_item(pid, st["session_id"], tuple(skip)), base
                    )

                start_review.click(rv_start, [profile], rv_outputs)
                rv_check.click(rv_check_fn, [profile, review_state, review_answer], rv_outputs)
                review_answer.submit(
                    rv_check_fn, [profile, review_state, review_answer], rv_outputs
                )
                rv_show.click(rv_show_fn, [profile, review_state], rv_outputs)
                rv_had.click(
                    lambda pid, st: rv_resolve(pid, st, True), [profile, review_state], rv_outputs
                )
                rv_not.click(
                    lambda pid, st: rv_resolve(pid, st, False), [profile, review_state], rv_outputs
                )
                rv_next.click(rv_next_fn, [profile, review_state], rv_outputs)

                def reset_review(pid: str) -> tuple[Any, ...]:
                    return rv_draw(
                        None,
                        pid=pid,
                        prompt=None,
                        note="Press the button to begin.",
                        mode="idle",
                    )

                loaders.append((reset_review, [profile], rv_outputs))

            # -------------------------------------------------------- Progress
            with gr.Tab("Progress"):
                prog_dd = gr.Dropdown(choices=[], label="Lesson", interactive=True)
                prog_view = gr.HTML(render.progress_html(None))

                def load_prog(pid: str) -> tuple[Any, ...]:
                    choices = progress.lessons(pid)
                    first = choices[0][1] if choices else None
                    return gr.update(choices=choices, value=first), show_prog(pid, first)

                def show_prog(pid: str, lesson_id: str | None) -> str:
                    if not lesson_id:
                        return render.progress_html(None)
                    r = progress.view(pid, lesson_id)
                    return render.error_html(r.error) if r.error else render.progress_html(r.value)

                loaders.append((load_prog, [profile], [prog_dd, prog_view]))
                prog_dd.change(show_prog, [profile, prog_dd], [prog_view])

            # -------------------------------------------------------- Settings
            with gr.Tab("Settings"):
                settings_view = gr.HTML()
                with gr.Row():
                    rename_tb = gr.Textbox(label="Rename this learner", scale=3)
                    rename_btn = gr.Button("Save name", scale=1)
                rename_msg = gr.HTML()

                def load_settings(_pid: str) -> str:
                    r = settings.view()
                    return render.error_html(r.error) if r.error else render.settings_html(r.value)  # type: ignore[arg-type]

                loaders.append((load_settings, [profile], [settings_view]))

                def do_rename(pid: str, name: str) -> tuple[Any, ...]:
                    from bhaashekali.ui.presenters import guarded

                    r = guarded(lambda: services.profiles.rename(pid, name).display_name)
                    if r.error:
                        return render.error_html(r.error), gr.update()
                    return render.message("Name saved.", "correct"), gr.update(
                        choices=_choices(services), value=pid
                    )

                rename_btn.click(do_rename, [profile, rename_tb], [rename_msg, profile])

        mood_js = SET_MOOD_JS.replace("__MOODS__", json.dumps(moods))
        profile.change(None, [profile], None, js=mood_js)
        demo.load(None, [profile], None, js=mood_js)
        for fn, inputs, outputs in loaders:
            profile.change(fn, inputs, outputs)
            demo.load(fn, inputs, outputs)
    return demo, moods


def mount_ui(app: FastAPI, services: Services) -> FastAPI:
    demo, _ = build_ui(services)
    mounted: FastAPI = gr.mount_gradio_app(
        app, demo, path="/", css=CSS, ssr_mode=False, footer_links=[], show_error=False
    )
    return mounted
