# GPU and model hosting: Runpod

Development happens in Claude Code cloud sessions. GPU work and model storage happen on Runpod.
Spelling: Runpod (one capital), per Runpod's own docs.

## Decisions (owner, 30 Dec 2026)
- Claude Code + Runpod only for now. No Gemini, no Antigravity.
- **Hybrid privacy approved**: adult lesson text may go to Runpod. The **child profile never
  does** (enforced in `LessonService.build`, refused before any request). Voice recordings are
  not sent anywhere until the owner decides separately.
- Every Runpod write needs the owner's written approval first; spending is capped by a small
  prepaid balance with no auto top-up.

## What exists on the account (created 30 Dec 2026; not yet exercised)
| Resource | Name | ID |
|---|---|---|
| Network volume, 30 GB, EU-RO-1, standard (about $2.70/month) | `bhaashekali-models` | `z7mhnr9kr7` |
| Serverless template (Runpod Hub vLLM worker v2.33.1) | `bhaashekali-vllm` | `had18fl1rq` |
| Serverless queue endpoint, RTX 4090 (`ADA_24`), 0 min / 1 max workers, idle 30 s | `bhaashekali-llm` | `gj4hqesc41vaos` |

Model `Qwen/Qwen2.5-7B-Instruct`, context 8192, CUDA 13.0+ required by the worker. 4090 stock in
EU-RO-1 read as MEDIUM on 30 Dec 2026. Nothing has been run on the endpoint: the first request
starts a worker, downloads about 15 GB to the volume and bills that time. Template defaults
`startJupyter` and `startSsh` to true; probably ignored for Serverless, unconfirmed.

## Facts learned (read from Runpod's docs and API, 30 Dec 2026)
- REST API v2 base is `https://api.runpod.io/v2`. The old `https://rest.runpod.io/v1` is retired
  (the proxy answered 502 for it). Serverless endpoints are called at `https://api.runpod.ai/v2/<id>/`.
- API keys are scoped per resource (`volumes:write`, `serverless:write`, `templates:write`,
  `catalog:read`...). Key page: https://console.runpod.io/user/credentials
- The console's **cached models** feature (model downloaded and cached free of worker billing)
  cannot be set through the v2 API, so this setup uses a network volume instead.
- The Runpod MCP server (`mcp.runpod.io`) is installed as a plugin but is not signed in here
  (OAuth needs a browser). Work was done with direct API calls and a key.

## First real runs (30 Dec 2026, Qwen2.5-7B-Instruct on one RTX 4090, EU-RO-1)
- Cold start (worker start to "vLLM is healthy"): about 4 minutes the first time, including the
  model download to the volume. The app's sync OpenAI-route request is dropped near 300 s, so a
  cold start can exceed it: the first attempt failed that way and the queued job was lost.
- Warm: about 18 s for a lesson of about 1,000 output tokens (about 60 tokens/s), measured once.
- Quality: structurally complete English-prompt lessons with plausible answers, but in both
  attempts of two runs the fill-in-the-blank steps repeated the full sentence in `context`, which
  the answer-leak check rightly rejected. No lesson was accepted yet. Fix made (not yet re-tested
  against the real endpoint): rule in the prompt plus step-specific repair feedback.
- Cost so far: about $0.20 of the $25 balance, including the cold start and the volume.
- Odd: the endpoint lists up to 3 workers (idle/throttled/initializing) although max is 1; the
  balance stopped dropping, so the idle ones were not billing noticeably. Unexplained.
- **Accepted lesson, but one wrong key.** After the prompt fix the 7B model produced a lesson
  that passed every check in one 16 s call (warm). Reading it showed step 3 asking to complete
  "Je voudrais ________." with the key "vouloir faire quelque chose" (exact grading): a correct
  learner would be marked wrong. The leak checks cannot see this. Added `CLOZE_KEY_MISMATCH`
  (key in the blank must restore a source sentence); the saved real lesson is now rejected with
  step 3 named. Not yet re-run on the endpoint. Still unchecked by code: hints that point the wrong
  way, "Swiss" steps that only swap the day, no review items. An adult must approve generated
  lessons before a learner sees them (not built yet).
- Idea not done: a warm-up request before the real one, so the app never waits through a cold start.

## App side
`BHK_MODELS__LLM_PROVIDER=runpod` selects `adapters/runpod.py` (see `.env.example`). Settings
refuse it unless privacy is hybrid, `runpod` is in `enabled_remote_providers`, and the endpoint id,
model and key are set. The key is only ever sent to `api.runpod.ai`.

## Housekeeping
- Check the Runpod console daily while experimenting; delete anything idle.
- Two API keys were pasted into chat on 30 Dec 2026. Revoke both and issue a clean key through
  the secure credential form when setup is finished.

## Retest with the stricter rules and warm-up (30 Dec 2026)
- Model Qwen/Qwen2.5-7B-Instruct, built through the app adapter (warm-up inside the adapter).
- First call took 101 s because it included the warm-up (the worker was cold) and then the real request; the repair call took 15 s. The warm-up did its job: the real request was not lost.
- Result: **no lesson built** (OUTPUT_INVALID after one repair, 116 s in all). The first draft passed the new hint rule and the exact-grading rule on four of its steps. The repair fixed step 4 but left the two Swiss-transfer steps (6 and 7) unchanged: it quotes the very sentence that holds the answer, and grades exact on a question about meaning.
- Also seen: step 1 key was "a rendez-vous", step 2 key "is possible": poor answer keys that the rules alone do not catch. The approval step exists for this.
- Conclusion: the 7B model does not reliably satisfy the rules in one repair. Options (each needs the owner's decision): allow a second repair, try a larger model (for example a 14B model quantised to fit 24 GB), or simplify the lesson shape. No change made.

## Larger model: Qwen/Qwen2.5-14B-Instruct-AWQ (30 Dec 2026)
- The endpoint `bhaashekali-llm` (`gj4hqesc41vaos`) was patched directly: env MODEL_NAME=Qwen/Qwen2.5-14B-Instruct-AWQ and QUANTIZATION=awq (the other four values unchanged). A template change would not have reached the endpoint: the docs say a template is a one-time snapshot. The template `bhaashekali-vllm` still says the 7B model.
- To go back to the 7B model: PATCH the endpoint env with MODEL_NAME=Qwen/Qwen2.5-7B-Instruct and without QUANTIZATION.
- Retest through the app adapter: **built in 126.6 s** including the cold start and warm-up (first call 116.6 s, one repair call 10.0 s). The 7B model failed the same rules.
- Rules respected: exact grading only on the fill-in-the-blank step ("mardi matin", correct), a hint on every answer step, no answer leaks.
- Quality still modest: step 1 key "making an appointment" has no alternatives, so "to make an appointment" would be graded uncertain (honest, but unhelpful); step 2 key "confirming a specific time" does not fit the sentence (it asks whether Tuesday morning is possible); the Swiss-transfer scene is generic; no review items produced. The adult approval step is where these get caught.
- The volume now holds both models (about 25 GB of 30 GB).

