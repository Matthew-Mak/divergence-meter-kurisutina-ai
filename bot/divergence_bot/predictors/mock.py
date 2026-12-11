from __future__ import annotations

import hashlib

from ..contract import EmptyAfterNormalization, Prediction, Thresholds


class MockPredictor:
    """Development stub, not a model. Every reply is labelled MOCK. Never use it in the demo."""

    model_id = "mock"
    description = "MOCK stub (pseudo-random score, no model)"

    def __init__(self) -> None:
        self.thresholds = Thresholds(suspicious=0.3, scam=0.7)

    def predict(self, text: str) -> Prediction:
        if not text.strip():
            raise EmptyAfterNormalization("empty")
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        score = int.from_bytes(digest[:8], "big") / 2**64
        return Prediction(score=score, verdict=self.thresholds.verdict(score),
                          top_words=("(mock)",), model_id=self.model_id, mock=True)
