# BhaasheKali: working rules

## Commands
```bash
uv sync
uv run python -m bhaashekali            # run the app
uv run python -m bhaashekali.doctor     # environment check
uv run ruff format src && uv run ruff check src && uv run mypy src
uv run --group dev pytest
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
- Hybrid privacy (owner, 30 Dec 2026): adult lesson text and adult voice recordings may go to
  Runpod only, when `BHK_PRIVACY_MODE=hybrid` and the provider is in `enabled_remote_providers`.
  The child profile never uses any cloud service, so it is text-only and has no voice features.
- Profiles are isolated. Child (play) profile: prepared content only, no open chat, no importing,
  no kept recordings, parent lock.
- No agent framework, vector database or new frontend without an ADR.
- Never commit secrets, databases, uploads, recordings or model weights.
- Ask before large downloads, spend, firewall/trust changes or deployment.
- Never claim tests ran unless they ran. Never claim Windows or iPad results that were not seen.

## Tests (pause lifted 1 Jan 2027)
`uv run --group dev pytest` runs unit tests for the rules above and `tests/scenarios/`, broad
end-to-end scripts (services, stand-in provider servers, login, voice) that use no network. Write
a test with every change to those rules. Browser checks are still done by hand; see
`docs/TEST_DEBT.md` for what is not yet covered.

## Standing approvals (owner, 1 Jan 2027)
- Runpod testing up to 3 dollars in total without asking each time; stop and ask before more.
  Report the total spent. Runpod keys are used from memory only, never written to a file.
- Hosting target: a small cloud server with a persistent disk, calling Runpod for models.
  Creating accounts, paying and the final deploy still need the owner.
