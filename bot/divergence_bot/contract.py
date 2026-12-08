"""The predict() contract shared by every model backend and the Telegram layer.

Every backend implements ``Predictor.predict(text) -> Prediction``. The bot never
invents a verdict on its own: if a backend cannot produce a prediction it raises
``PredictorError`` and the user gets an error message, never a "safe" verdict.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

SAFE = "safe"
SUSPICIOUS = "suspicious"
SCAM = "scam"
VERDICTS = (SAFE, SUSPICIOUS, SCAM)


class PredictorError(Exception):
    """The model could not produce a prediction (missing/incompatible weights, crash)."""


class EmptyAfterNormalization(ValueError):
    """The text contains nothing the model can use once it is normalized."""


@dataclass(frozen=True)
class Thresholds:
    """Verdict cut-offs. Both are chosen on validation data, never on test/holdout.

    score >= scam                -> scam
    suspicious <= score < scam   -> suspicious
    score < suspicious           -> safe (no scam pattern found; not a guarantee)
    """

    suspicious: float
    scam: float

    def __post_init__(self) -> None:
        if not 0.0 <= self.suspicious < self.scam <= 1.0:
            raise ValueError(
                f"Need 0 <= suspicious < scam <= 1, got {self.suspicious} / {self.scam}"
            )

    def verdict(self, score: float) -> str:
        if score >= self.scam:
            return SCAM
        if score >= self.suspicious:
            return SUSPICIOUS
        return SAFE


@dataclass(frozen=True)
class Prediction:
    score: float                    # model probability of "scam", 0..1 (not calibrated risk)
    verdict: str                    # one of VERDICTS
    top_words: tuple[str, ...]      # tokens that pushed the score towards scam
    model_id: str                   # which model/bundle produced it
    mock: bool = False              # True only for the development stub
    details: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not 0.0 <= self.score <= 1.0:
            raise ValueError(f"score out of range: {self.score}")
        if self.verdict not in VERDICTS:
            raise ValueError(f"unknown verdict: {self.verdict}")

    def to_dict(self) -> dict:
        """JSON shape of the contract (the same one planned for an HTTP service)."""
        return {
            "score": round(self.score, 6),
            "verdict": self.verdict,
            "top_words": list(self.top_words),
            "model_id": self.model_id,
            "mock": self.mock,
        }


class Predictor(Protocol):
    model_id: str
    description: str
    thresholds: Thresholds

    def predict(self, text: str) -> Prediction:
        """Raise EmptyAfterNormalization for unusable input, PredictorError on model failure."""
        ...
