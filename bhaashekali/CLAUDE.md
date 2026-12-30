# BhaasheKali: working rules

## Commands
```bash
uv sync
uv run python -m bhaashekali            # run the app
uv run python -m bhaashekali.doctor     # environment check
uv run ruff format src && uv run ruff check src && uv run mypy src
```

## Rules that must not be broken
- Never diagnose pronunciation from a transcript alone. Report only what was understood.
- Answer keys and hints stay server-side until the learner asks. Screens receive `LearnerLesson`
  and view models only. The teacher's-sentence excerpt can contain the answer: it stays locked for
  answer-taking steps until a correct answer or a reveal.
- Honest grading: EXACT mismatch is incorrect; ACCEPTED_ALTERNATIVES mismatch and RUBRIC are
  UNCERTAIN. Uncertain is never counted as success.
- Local mode must not call cloud providers. A configured-but-unbuilt provider is a visible
  `PROVIDER_NOT_CONFIGURED` error, never a silent fallback.
- Tutors are original characters. No real person's name, likeness or voice (CR-02).
- Profiles are isolated. Child (play) profile: prepared content only, no open chat, no importing,
  no kept recordings, parent lock.
- No agent framework, vector database or new frontend without an ADR.
- Never commit secrets, databases, uploads, recordings or model weights.
- Ask before large downloads, spend, firewall/trust changes or deployment.
- Never claim tests ran unless they ran. Never claim Windows or iPad results that were not seen.

## Tests are paused (owner instruction)
Do not write new tests until the owner lifts the pause. Run lint and types as regression checks,
verify new code by hand or throwaway scripts, and record each untested area in
`docs/TEST_DEBT.md`.
