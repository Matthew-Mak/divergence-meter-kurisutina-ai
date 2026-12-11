"""predict(text) -> Prediction: the contract between any model backend and the bot.

A backend that cannot predict raises PredictorError; the bot then gives no verdict at all,
never a default "safe".
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

SAFE = "safe"
SUSPICIOUS = "suspicious"
SCAM = "scam"
VERDICTS = (SAFE, SUSPICIOUS, SCAM)


class PredictorError(Exception):
    pass


class EmptyAfterNormalization(ValueError):
    pass


@dataclass(frozen=True)
class Thresholds:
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
    score: float
    verdict: str
    top_words: tuple[str, ...]
    model_id: str
    mock: bool = False
    details: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not 0.0 <= self.score <= 1.0:
            raise ValueError(f"score out of range: {self.score}")
        if self.verdict not in VERDICTS:
            raise ValueError(f"unknown verdict: {self.verdict}")

    def to_dict(self) -> dict:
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

    def predict(self, text: str) -> Prediction: ...
