"""Server settings, from the environment (and backend/.env when present)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _load_dotenv() -> None:
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    for p in (Path.cwd() / ".env", Path(__file__).resolve().parents[2] / ".env"):
        if p.is_file():
            load_dotenv(p, override=False)


def _bool(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


@dataclass
class Settings:
    database_url: str = "sqlite:///./snag.db"
    public_mode: bool = False
    public_url: str = "http://localhost:3000"  # where the web UI runs; review links point here
    cors_origins: list[str] = field(default_factory=lambda: ["http://localhost:3000"])
    host: str = "127.0.0.1"
    max_concurrent: int = 2
    checks_per_hour_per_client: int = 5
    daily_spend_cap_usd: float = 5.0
    agent_max_steps: int = 20
    agent_max_cost_usd: float = 1.0
    agent_max_seconds: float = 300.0
    sandbox: str | None = None
    trust_proxy: bool = False  # take the client address from X-Forwarded-For (behind a known proxy)

    @classmethod
    def from_env(cls) -> Settings:
        _load_dotenv()
        e = os.environ.get
        return cls(
            database_url=e("DATABASE_URL", cls.database_url),
            public_mode=_bool("PUBLIC_MODE"),
            public_url=e("SNAG_PUBLIC_URL", cls.public_url).rstrip("/"),
            cors_origins=[o.strip() for o in e("SNAG_CORS_ORIGINS", "http://localhost:3000").split(",") if o.strip()],
            host=e("SNAG_HOST", cls.host),
            max_concurrent=int(e("SNAG_MAX_CONCURRENT", cls.max_concurrent)),
            checks_per_hour_per_client=int(e("SNAG_CHECKS_PER_HOUR", cls.checks_per_hour_per_client)),
            daily_spend_cap_usd=float(e("DAILY_SPEND_CAP_USD", cls.daily_spend_cap_usd)),
            agent_max_steps=int(e("AGENT_MAX_STEPS", cls.agent_max_steps)),
            agent_max_cost_usd=float(e("AGENT_MAX_COST_USD", cls.agent_max_cost_usd)),
            agent_max_seconds=float(e("AGENT_MAX_SECONDS", cls.agent_max_seconds)),
            sandbox=e("SNAG_SANDBOX"),
            trust_proxy=_bool("SNAG_TRUST_PROXY"),
        )
