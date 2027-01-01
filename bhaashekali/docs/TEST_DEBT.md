# Test debt (tests are paused by the owner)

Everything below is implemented, checked by throwaway walkthroughs and a browser run, and has
**no kept automated tests**. Write them when the pause is lifted.

| Area | What to cover |
|---|---|
| Domain | `normalise_answer`, grading policies, `decide` schedule (ladder, resets, DST days), lesson validator (leaks, anchors, transfer step), source normalisation/segmenting, link validation, profile policy |
| Storage | migration applies and matches models; `UTCDateTime` rejects naive datetimes; `due_items` negative limit; delete keeps items without provenance |
| Services | profile isolation; child import refused, prepared install allowed; confirm/correct/stale; idempotency (same key, different answer refused); hints in order and counted once; reveal once; progress levels; review submit/resolve; daily cap; early retry not counted |
| UI | presenter answer lock (excerpt locked until correct or reveal); feedback wording; error mapping (no technical text); HTML escaping; child library form hidden |
| App | health endpoints; `/docs` is 404; non-loopback host refused; error body contract |
| Ollama adapter + LLM builder | status mapping (404, timeout, down, 5xx, bad body); builder repair loop (one retry, then OUTPUT_INVALID); leaks and missing answer keys rejected; anchors/ids assigned by code; Kannada help always provisional; settings guard (local mode needs loopback Ollama; model required) |
| Runpod adapter + remote guards | status mapping (401/403/404/429/5xx/400/redirect/timeout/transport/garbage), key never in messages, endpoint id validation, host fixed to api.runpod.ai; settings guards (needs hybrid, named provider, key, endpoint id, model; unknown provider refused); child profile refused before any request; secret hidden in repr |
| Walkthroughs used instead | service walkthrough (45 checks), browser walkthrough (23 checks) and stand-in Ollama walkthrough (17 checks), run on Linux only; never run against a real model |
| Runpod walkthrough | 39-check stand-in walkthrough (mock transport), Linux only; never run against the real Runpod endpoint |
| Cloze key check | `CLOZE_KEY_MISMATCH`: key put in the blank must restore a source sentence (instruction before ':' ignored; no blank = not checked; only for source-derived steps); repair note names the step; cases used: prendre ok, 'vouloir faire quelque chose' rejected, accents, blank at start |
| Stricter lesson checks + Runpod warm-up | `EXACT_WITHOUT_BLANK` and `MISSING_HINT` validator rules (replayed on the saved real lesson); repair advice text; adapter warm-up: ping when cold (20 s), retry only on timeouts (3), real request never sent if the worker never answers, bad key not retried |
| Adult approval step | model-written lessons are stored as DRAFT (fake builder stays READY); draft cannot start; keys shown only to an adult on request; child profile refused; other profile refused; approve/discard only on a draft; review HTML escaping; Library draft list, review, approve in the browser (22 service checks + 10 browser checks, throwaway scripts) |
| Login | scrypt hash/verify, signed cookie (tamper, expiry, password change), rate limit (5 wrong then 429), public paths, 401 for API, websocket close, Secure flag, settings guards (non-loopback needs a password, 10-character minimum); covered by a 20-check script and a browser walk, not kept |
| Startup demo lesson | first-run demo lesson is always built by the built-in builder and never calls the configured model; a broken key must not stop startup |
| Container | Dockerfile never built (no Docker daemon in the build environment); the same locked install and run were checked by hand |

| Tutor characters + UI polish | `tutors.svg` for every id and expression (aria-label present, unknown id gives empty string); tone to expression mapping; `render` escapes bubble text and keeps the answer key out of Learn/Review bubbles; `enter` class only on a fresh step; reduced-motion disables the animation; 44px tap targets and WCAG AA colours in the three moods. Checked once by throwaway Playwright screenshots on Linux Chromium (desktop, phone width); never on a real iPad |
| Voice (Gemini) | adapters (wav wrapping, error mapping, key never in messages, silence never sent, NO_SPEECH), SpeechService (child refused before any request, text spoken is text shown, cache, size limits, nothing stored but the TTS cache), settings guards, Listen/Speak UI with a fake microphone; 40 checks + a browser walk against a fake Gemini only. **Never run against real Gemini**: model names, voice names and French/Kannada quality are unverified |

