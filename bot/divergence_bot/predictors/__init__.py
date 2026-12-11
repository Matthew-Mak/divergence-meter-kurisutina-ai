from __future__ import annotations

from ..config import Settings
from ..contract import Predictor


def build_predictor(settings: Settings) -> Predictor:
    # No silent fallback to mock: if the real model fails to load, the bot does not start.
    if settings.backend == "mock":
        from .mock import MockPredictor
        return MockPredictor()
    from .final import FinalPredictor
    return FinalPredictor(settings.models_dir, settings.normalizer, settings.thresholds_file)
