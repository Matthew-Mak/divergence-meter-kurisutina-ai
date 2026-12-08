"""Settings from environment variables, with an optional bot/.env file.

Real environment variables win over the .env file. The token is never printed.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BOT_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BOT_DIR.parent
DEFAULT_PROTOTYPE_DIR = REPO_ROOT / "prototypes" / "malika_scam_detector_v1"
DEFAULT_THRESHOLDS = BOT_DIR / "thresholds" / "prototype_v1.json"

BACKENDS = ("prototype_v1", "mock")


class ConfigError(Exception):
    pass


def _load_dotenv() -> None:
    env_file = BOT_DIR / ".env"
    if not env_file.is_file():
        return
    try:
        from dotenv import load_dotenv
    except ImportError:  # python-dotenv is in requirements, but stay usable without it
        return
    load_dotenv(env_file, override=False)


@dataclass(frozen=True)
class Settings:
    token: str
    backend: str
    prototype_dir: Path
    thresholds_file: Path
    max_chars: int
    predict_timeout: float

    @classmethod
    def from_env(cls, require_token: bool = True) -> "Settings":
        _load_dotenv()
        token = os.environ.get("BOT_TOKEN", "").strip()
        if require_token and (not token or token.startswith("put-your")):
            raise ConfigError(
                "BOT_TOKEN is not set. Copy bot/.env.example to bot/.env and put the token "
                "from @BotFather there, or export BOT_TOKEN in your shell."
            )
        backend = os.environ.get("MODEL_BACKEND", "prototype_v1").strip()
        if backend not in BACKENDS:
            raise ConfigError(f"MODEL_BACKEND must be one of {BACKENDS}, got {backend!r}")
        try:
            max_chars = int(os.environ.get("MAX_CHARS", "2000"))
            timeout = float(os.environ.get("PREDICT_TIMEOUT_SECONDS", "10"))
        except ValueError as exc:
            raise ConfigError(f"Bad numeric setting: {exc}") from None
        if not 1 <= max_chars <= 4096:  # 4096 is Telegram's own message limit
            raise ConfigError("MAX_CHARS must be between 1 and 4096")
        if timeout <= 0:
            raise ConfigError("PREDICT_TIMEOUT_SECONDS must be positive")
        return cls(
            token=token,
            backend=backend,
            prototype_dir=Path(os.environ.get("PROTOTYPE_DIR", DEFAULT_PROTOTYPE_DIR)),
            thresholds_file=Path(os.environ.get("THRESHOLDS_FILE", DEFAULT_THRESHOLDS)),
            max_chars=max_chars,
            predict_timeout=timeout,
        )
