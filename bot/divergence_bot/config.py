from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BOT_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BOT_DIR.parent
DEFAULT_MODELS_DIR = REPO_ROOT / "models"
DEFAULT_NORMALIZER = REPO_ROOT / "preprocessing" / "normalize.py"
DEFAULT_THRESHOLDS = BOT_DIR / "thresholds" / "final.json"

BACKENDS = ("final", "mock")


class ConfigError(Exception):
    pass


def _load_dotenv() -> None:
    env_file = BOT_DIR / ".env"
    if not env_file.is_file():
        return
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    load_dotenv(env_file, override=False)


@dataclass(frozen=True)
class Settings:
    token: str
    backend: str
    models_dir: Path
    normalizer: Path
    thresholds_file: Path
    max_chars: int
    predict_timeout: float

    @classmethod
    def from_env(cls, require_token: bool = True) -> "Settings":
        _load_dotenv()
        token = os.environ.get("BOT_TOKEN", "").strip()
        if require_token and (not token or token.startswith("put-")):
            raise ConfigError(
                "BOT_TOKEN is not set. Copy bot/.env.example to bot/.env and put the token "
                "from @BotFather there, or export BOT_TOKEN in your shell."
            )
        backend = os.environ.get("MODEL_BACKEND", "final").strip()
        if backend == "prototype_v1":
            raise ConfigError("MODEL_BACKEND=prototype_v1 was the stage-1 model and is gone. "
                              "Set MODEL_BACKEND=final in bot/.env (or delete the line).")
        if backend not in BACKENDS:
            raise ConfigError(f"MODEL_BACKEND must be one of {BACKENDS}, got {backend!r}")
        try:
            max_chars = int(os.environ.get("MAX_CHARS", "2000"))
            timeout = float(os.environ.get("PREDICT_TIMEOUT_SECONDS", "10"))
        except ValueError as exc:
            raise ConfigError(f"Bad numeric setting: {exc}") from None
        if not 1 <= max_chars <= 4096:
            raise ConfigError("MAX_CHARS must be between 1 and 4096 (Telegram's limit)")
        if timeout <= 0:
            raise ConfigError("PREDICT_TIMEOUT_SECONDS must be positive")
        return cls(
            token=token,
            backend=backend,
            models_dir=Path(os.environ.get("MODELS_DIR", DEFAULT_MODELS_DIR)),
            normalizer=Path(os.environ.get("NORMALIZER_PATH", DEFAULT_NORMALIZER)),
            thresholds_file=Path(os.environ.get("THRESHOLDS_FILE", DEFAULT_THRESHOLDS)),
            max_chars=max_chars,
            predict_timeout=timeout,
        )
