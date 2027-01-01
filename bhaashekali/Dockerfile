FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml uv.lock ./
COPY src ./src
RUN uv sync --frozen --no-dev
# A hosting platform mounts its persistent disk at /data and sets PORT.
ENV BHK_DATA_DIR=/data BHK_SERVER__HOST=0.0.0.0 BHK_SERVER__ALLOW_LAN_BIND=true \
    BHK_SERVER__TRUST_PROXY=true
VOLUME /data
CMD ["sh", "-c", "BHK_SERVER__PORT=${PORT:-7860} exec /app/.venv/bin/python -m bhaashekali"]
