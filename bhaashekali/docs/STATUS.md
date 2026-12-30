# Status (30 Dec 2026)

## Working now (stand-in providers, Linux only)
- Household profiles with three looks (Lac, Soir, Jardin) and per-profile rules.
- Library: add text, confirm, correct (marks lessons out of date), build, delete.
- Learn: 7-step demo lesson, hints in order, show answer, honest feedback, answer lock.
- Review: schedule-v1 (1, 3, 7, 14 days), self-assessment for answers it cannot mark.
- Progress: separate levels, no overall score. Settings and health.
- Local server, loopback only, no public API docs, stable error contract.

## Not done
1. Real language model for building lessons from arbitrary text. The Ollama adapter and the
   LLM lesson builder are written and checked against a stand-in server only; they have not run
   against a real model. Set `BHK_MODELS__LLM_PROVIDER=ollama` and `BHK_MODELS__LLM_MODEL=<tag>`.
2. Listening (text to speech) and speaking check (speech to text, "understood as").
3. Login or other access control. Required before any exposure beyond this computer.
4. Tests (paused), Windows and iPad runs, packaging for the family.
5. Hosting: see `docs/runbooks/hosting.md`.
6. Owner decisions: UI look, tutor names, source sharing, child's lesson source.
