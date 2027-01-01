# Test debt

Kept tests (`uv run --group dev pytest`, 18 tests, about 9 s, no network):
- `tests/test_rules.py`: grading policies, review schedule, privacy and login settings.
- `tests/scenarios/*`: 192 end-to-end checks in 7 scripts: service flow, Ollama and Runpod adapters
  against stand-in servers, lesson rules and warm-up, adult approval, login, voice (fake Gemini).

## Still not covered
| Area | Gap |
|---|---|
| Browser screens | Library, Learn, Review, Progress, Settings, approval and voice screens were walked by hand with Playwright scripts that are not kept. Answer lock and HTML escaping at the screen level have no kept test. |
| Unit level | Lesson validator rules (leak, anchors, cloze key, exact-without-blank, hints), source normalisation and segmenting, link validation and the migration are exercised only through the scenarios. |
| Real providers | Real Runpod was tried by hand (7B and 14B). Real Gemini has never been called. Real speech models, and Kannada, are unverified. |
| Container | The Dockerfile has never been built (no Docker daemon in the build environment). |
| Platforms | Only Linux and Chromium were seen. Never run on Windows, iPad or a real phone. |
| Deployment | Nothing is deployed; the Render blueprint is unchecked by Render. |
