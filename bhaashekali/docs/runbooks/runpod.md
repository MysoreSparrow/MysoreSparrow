# GPU and model hosting: RunPod (planned setup)

Development happens in Claude Code cloud sessions. GPU work, model storage and model downloads
happen on RunPod. Nothing here is built or tested against RunPod yet.

1. Prepaid credit only, small, no auto top-up (this is the spending cap).
2. One European region. A Network Volume (about 50 GB) in that region holds model files.
3. Serverless endpoint (vLLM template), 24 GB GPU, active workers 0, max workers 1, short idle
   timeout, Network Volume attached, model `Qwen/Qwen2.5-7B-Instruct` to start (untested).
4. API key in RunPod Settings, narrowest permissions. Saved through the secure form in the Claude
   session, never pasted into chat or committed.
5. Allow only `api.runpod.ai` in the session environment.
6. App side: an OpenAI-compatible LLM adapter, privacy mode `hybrid` with `runpod` as the one
   named remote provider. Child profile never uses a remote provider. Voice recordings are not
   sent anywhere until the owner decides.
7. Check the RunPod dashboard daily while experimenting; stop or delete anything idle.
