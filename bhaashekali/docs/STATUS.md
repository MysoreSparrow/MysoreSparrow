# Status (30 Dec 2026)

## Working now (stand-in providers, Linux only)
- Household profiles with three looks (Lac, Soir, Jardin) and per-profile rules.
- Library: add text, confirm, correct (marks lessons out of date), build, delete.
- Learn: 7-step demo lesson, hints in order, show answer, honest feedback, answer lock.
- Review: schedule-v1 (1, 3, 7, 14 days), self-assessment for answers it cannot mark.
- Progress: separate levels, no overall score. Settings and health.
- Local server, loopback only, no public API docs, stable error contract.

## Not done
1. Real language model for building lessons from arbitrary text. The Ollama adapter, the Runpod
   adapter and the LLM lesson builder are written and checked against stand-in servers only.
   The builder ran once against a real `qwen2.5:3b` on a 4-core CPU container (30 Dec 2026):
   about 70-105 s per call; the model returned structurally complete lessons but the validator
   rejected both attempts for an answer leak. A 3B model is too weak and a CPU too slow, so the
   plan is a GPU-hosted 7B model on Runpod (`docs/runbooks/runpod.md`). The Runpod endpoint was
   called for the first time on 30 Dec 2026 (see "First real runs" in that file): the 7B model
   gave complete lessons, but fill-in-the-blank steps leaked their answers and no lesson has been
   accepted yet. Kannada help is not model-generated.
   Settings: `BHK_MODELS__LLM_PROVIDER=ollama|runpod` (see `.env.example`).
2. Listening (text to speech) and speaking check (speech to text, "understood as").
3. Login or other access control. Required before any exposure beyond this computer.
4. Tests (paused), Windows and iPad runs, packaging for the family.
5. Hosting: see `docs/runbooks/hosting.md`.
6. Owner decisions: UI look, tutor names, source sharing, child's lesson source.

## Approval and warm-up (30 Dec 2026)
- Lessons written by a model (Ollama or Runpod) are saved as drafts. An adult opens Library, shows the answers, and approves or deletes the draft. Drafts cannot be started and are never offered to the child profile. The built-in demo builder still produces ready lessons.
- Lesson checks now also reject exact grading on a question about meaning and any answer step without a hint.
- The Runpod adapter sends a tiny message first when the worker may have gone cold, retrying only on timeouts, so a cold start cannot lose the real request.
- Not yet run against the real endpoint after these changes.- Real endpoint now runs Qwen2.5-14B-Instruct-AWQ: builds a lesson that passes the stricter rules (126.6 s cold, about 10 s per call warm). The 7B model did not. Answer keys still need an adult's check.

## MVP build (1 Jan 2027)
- Household login (one password; signed cookie; rate limit). Required when the app is not loopback only.
- Dockerfile and `render.yaml` at the repo root; phone-friendly steps in `docs/runbooks/deploy-render.md`. Not deployed yet: the owner creates the Render account and pays.
- First-run demo lesson no longer calls the model (it hung startup and failed on a bad key).
- Original tutor characters and a polished UI (provisional names, see `docs/design/TUTORS.md`).
- Voice: Listen (text to speech) and Speak (speech to text fills the answer box) for adult profiles, provider `gemini`, off until a key is set. Child profile: never. Checked against a fake Gemini only.
- Real run through the screens on Runpod 14B: a new French text built an 11-step lesson in 121 s (cold), approved, played at phone width.
