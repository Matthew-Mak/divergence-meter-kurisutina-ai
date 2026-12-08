"""Model backends. Selected with MODEL_BACKEND; there is no silent fallback to mock."""
from __future__ import annotations

from ..config import Settings
from ..contract import Predictor


def build_predictor(settings: Settings) -> Predictor:
    if settings.backend == "mock":
        from .mock import MockPredictor
        return MockPredictor()
    from .prototype_v1 import PrototypeV1Predictor
    return PrototypeV1Predictor(settings.prototype_dir, settings.thresholds_file)
