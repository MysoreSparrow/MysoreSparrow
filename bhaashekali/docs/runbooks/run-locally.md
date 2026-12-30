# Run locally

1. Install uv (https://docs.astral.sh/uv/). Python 3.11+ is fetched by uv if needed.
2. `uv sync`
3. `uv run python -m bhaashekali.doctor` shows RAM, disk, GPU, Ollama and ffmpeg status. It only
   reads; it installs and downloads nothing.
4. `uv run python -m bhaashekali` then open http://127.0.0.1:7860
5. Pick a learner at the top. Each has a prepared demo lesson.

The server refuses to listen on anything but loopback unless `BHK_SERVER__ALLOW_LAN_BIND=true`.
Do not expose it beyond this computer until login exists.
