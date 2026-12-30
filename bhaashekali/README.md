# BhaasheKali (ಭಾಷೆಕಲಿ)

A private, local-first Swiss French learning companion for one household in Vaud, with Kannada
(or English) help. It turns text from a teacher into short practice steps, gives hints before
answers, is honest when it cannot mark an answer, and schedules revision on a visible rule.

**Status: working prototype on stand-in (fake) providers.** The full learn, review and progress
loop runs; no real language model, speech-to-text or text-to-speech is connected yet. See
[`docs/STATUS.md`](docs/STATUS.md) for what is done and what is left.

## Run it
```bash
uv sync
uv run python -m bhaashekali.doctor     # what this computer can do
uv run python -m bhaashekali            # http://127.0.0.1:7860
```
Copy `.env.example` to `.env` to change settings. Data lives in `data/` (never committed).
More: [`docs/runbooks/run-locally.md`](docs/runbooks/run-locally.md).

## Layout
`src/bhaashekali/` — `domain/` (rules, no frameworks) · `adapters/` (provider interfaces and
fakes) · `storage/` (SQLite, Alembic migrations) · `application/` (services) · `ui/` (presenters,
renderers, Gradio) · `api/` (health, error contract).

Design mock-up for showing others: `docs/design/BhaasheKali-mockup.html`.
