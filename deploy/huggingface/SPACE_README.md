---
title: Snag API
emoji: 🪝
colorFrom: gray
colorTo: red
sdk: docker
app_port: 7860
pinned: false
short_description: Backend of Snag, an acceptance check for coding-agent changes
---

# Snag API

The backend of [Snag](https://github.com/hemang1404/Snag): it catches what your tests let through.
This Space runs the HTTP API, the live event stream and the MCP server (`/mcp`). The web UI is
deployed separately and talks to this Space.

- `GET /api/health`, `GET /api/scenarios`, `POST /api/checks`, ... (see `/docs`)
- Public mode: bundled scenarios only, rate-limited. The investigator agent replays recorded runs.
- Free hardware has no persistent disk, so the list of past checks resets when the Space restarts.

Deployed from the GitHub repository with `deploy/huggingface/deploy.py`; edit the code there.
