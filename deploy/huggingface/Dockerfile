# The Snag API container, for Render (render.yaml) or any Docker host; it also suits a Hugging Face
# Docker Space, though those now need a PRO plan. Build context: the repository root.
#   docker build -f deploy/huggingface/Dockerfile .
FROM python:3.12-slim

# git applies the change being checked (git apply).
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*

# Spaces run containers as user 1000.
RUN useradd -m -u 1000 snag
WORKDIR /app

COPY backend/pyproject.toml backend/pyproject.toml
COPY backend/snag backend/snag
RUN pip install --no-cache-dir ./backend

COPY scenarios scenarios

# Public deployment defaults. Override any of them in the Space's settings (Variables and secrets).
# - PUBLIC_MODE: bundled scenarios only (the sandbox here is the container itself), rate limits.
# - SNAG_AGENT=replay: the agent replays recorded runs, so the demo costs nothing. Set it to "auto"
#   and add ANTHROPIC_API_KEY (or GEMINI_API_KEY with AGENT_MODEL and AGENT_PRICE) as secrets
#   to run the live agent.
# - The database is in /tmp: free Spaces have no persistent disk, so history resets on restart.
ENV PYTHONUNBUFFERED=1 \
    SNAG_SCENARIOS=/app/scenarios \
    PUBLIC_MODE=1 \
    SNAG_AGENT=replay \
    SNAG_HOST=0.0.0.0 \
    SNAG_TRUST_PROXY=1 \
    DATABASE_URL=sqlite:////tmp/snag.db \
    SNAG_MAX_CONCURRENT=2

USER snag
EXPOSE 7860
CMD ["sh", "-c", "uvicorn snag.api.main:app --host 0.0.0.0 --port ${PORT:-7860} --proxy-headers --forwarded-allow-ips='*'"]
