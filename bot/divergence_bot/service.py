from __future__ import annotations

import asyncio
import logging
import time

from . import replies
from .contract import EmptyAfterNormalization, Predictor, PredictorError
from .input_checks import check_text

log = logging.getLogger("divergence_bot")


async def analyze(text: str | None, predictor: Predictor, max_chars: int,
                  timeout: float) -> str:
    # Never log the message text itself: only its length and the verdict.
    problem = check_text(text, max_chars)
    if problem is not None:
        log.info("rejected input: %s", problem.value)
        return replies.input_problem(problem, max_chars)

    started = time.perf_counter()
    try:
        result = await asyncio.wait_for(asyncio.to_thread(predictor.predict, text), timeout)
    except asyncio.TimeoutError:
        log.warning("prediction timed out after %.1fs", timeout)
        return replies.TIMEOUT
    except EmptyAfterNormalization:
        log.info("rejected input: empty after normalization")
        return replies.NOTHING_AFTER_NORMALIZATION
    except PredictorError as exc:
        log.error("model error: %s", exc)
        return replies.MODEL_ERROR
    except Exception as exc:
        log.error("unexpected error: %s", type(exc).__name__)
        return replies.MODEL_ERROR

    log.info("prediction: verdict=%s chars=%d %.0fms", result.verdict, len(text),
             (time.perf_counter() - started) * 1000)
    return replies.prediction(result)
