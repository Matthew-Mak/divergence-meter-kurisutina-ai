"""Development stub. NOT a model: every reply produced with it is labelled MOCK.

It exists so the Telegram side can be developed and tested without the ML
artifacts. It is only used when MODEL_BACKEND=mock is set explicitly, and must
be off in the final demo.
"""
from __future__ import annotations

import hashlib

from ..contract import EmptyAfterNormalization, Prediction, Thresholds


class MockPredictor:
    model_id = "mock"
    description = "MOCK stub (deterministic pseudo-random score, no model)"

    def __init__(self) -> None:
        self.thresholds = Thresholds(suspicious=0.3, scam=0.7)  # placeholders, not tuned

    def predict(self, text: str) -> Prediction:
        if not text.strip():
            raise EmptyAfterNormalization("empty")
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        score = int.from_bytes(digest[:8], "big") / 2**64  # same text -> same score
        return Prediction(
            score=score,
            verdict=self.thresholds.verdict(score),
            top_words=("(mock)",),
            model_id=self.model_id,
            mock=True,
        )
