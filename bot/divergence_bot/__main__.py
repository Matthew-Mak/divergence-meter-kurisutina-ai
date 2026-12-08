"""Entry point: `python -m divergence_bot` (run from the bot/ folder)."""
from __future__ import annotations

import logging
import sys

from .config import ConfigError, Settings
from .contract import PredictorError

log = logging.getLogger("divergence_bot")


def _configure_logging() -> None:
    logging.basicConfig(format="%(asctime)s %(levelname)s %(name)s: %(message)s",
                        level=logging.INFO)
    # httpx logs every request URL at INFO, and Telegram URLs contain the bot token.
    for noisy in ("httpx", "httpcore", "telegram"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def main() -> int:
    _configure_logging()
    try:
        settings = Settings.from_env()
    except ConfigError as exc:
        log.error("%s", exc)
        return 2

    from .predictors import build_predictor
    try:
        predictor = build_predictor(settings)
    except PredictorError as exc:
        # No fake "safe" answers: without a working model the bot does not start.
        log.error("Model could not be loaded: %s", exc)
        return 3

    if predictor.model_id == "mock":
        log.warning("MODEL_BACKEND=mock: replies are RANDOM and marked MOCK. "
                    "Do not use this mode for the demo.")
    log.info("Model ready: %s", predictor.description)

    from .app import build_application
    app = build_application(settings, predictor)
    log.info("Bot started. Press Ctrl+C to stop.")
    app.run_polling(allowed_updates=["message"], drop_pending_updates=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
