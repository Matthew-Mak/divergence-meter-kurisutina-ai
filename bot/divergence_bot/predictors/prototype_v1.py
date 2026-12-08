"""Adapter for Malika's prototype v1 ensemble (prototypes/malika_scam_detector_v1).

Final prototype model: soft-voting ensemble of
  * word TF-IDF + logistic regression   (weight 0.8)
  * character TF-IDF + MLP (PyTorch)    (weight 0.2)
with scam threshold 0.54, both chosen on validation by the prototype.

Rules this adapter enforces (TZ M2/M3):
  * only the two ensemble members are loaded, once, at start-up;
  * the text goes through the SAME normalize() the models were trained with
    (prototype src/preprocessing.py, "normalizer v1"), not Takhir's v2;
  * checkpoint SHA-256 and data fingerprints must match ensemble.json, otherwise
    loading fails and the bot refuses to start instead of answering "safe".

Limitations of v1 (shown in /about and the report): trained on 1,000 rows
(604 unique texts); the 96% test accuracy was measured on an already-inspected
test split with possible template leakage and is not a guarantee on new messages.

Checkpoints are pickles: load only the trusted files from this repository.
"""
from __future__ import annotations

import hashlib
import importlib
import json
import math
import sys
import warnings
from pathlib import Path

import numpy as np

from ..contract import EmptyAfterNormalization, Prediction, PredictorError, Thresholds

MEMBERS = ("word_tfidf_lr", "char_tfidf_mlp")
EXPLAINER = "word_tfidf_lr"
BUNDLE_VERSION = 2
TOP_WORDS = 5


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _import_prototype(root: Path):
    """Import the prototype's `src` package from `root` and nowhere else."""
    root = root.resolve()
    if not (root / "src" / "model.py").is_file():
        raise PredictorError(f"Prototype code not found in {root}")
    for name in [m for m in sys.modules if m == "src" or m.startswith("src.")]:
        del sys.modules[name]
    sys.path.insert(0, str(root))
    try:
        model = importlib.import_module("src.model")
        preprocessing = importlib.import_module("src.preprocessing")
    except ImportError as exc:
        raise PredictorError(f"Cannot import prototype code ({exc}). "
                             "Install bot/requirements.txt.") from exc
    finally:
        sys.path.remove(str(root))
    if Path(model.__file__).resolve().parents[1] != root:
        raise PredictorError("Imported a different `src` package than the prototype's.")
    return model, preprocessing


class PrototypeV1Predictor:
    model_id = "prototype_v1_word_char_ensemble"

    def __init__(self, root: Path, thresholds_file: Path) -> None:
        try:
            import joblib
            import torch
        except ImportError as exc:
            raise PredictorError(f"Missing dependency: {exc}. Install bot/requirements.txt.") from exc
        torch.set_num_threads(1)

        checkpoints = root / "checkpoints"
        spec_path = checkpoints / "ensemble.json"
        if not spec_path.is_file():
            raise PredictorError(f"Ensemble spec not found: {spec_path}")
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        if not spec.get("adopted"):
            raise PredictorError("ensemble.json is not marked as adopted")
        weights = {name: float(spec["weights"][name]) for name in MEMBERS}
        if not math.isclose(sum(weights.values()), 1.0, abs_tol=1e-9):
            raise PredictorError("Ensemble weights must sum to 1")

        model_mod, prep_mod = _import_prototype(root)
        self._normalize = prep_mod.normalize

        self._models = {}
        sklearn_warnings = []
        for name in MEMBERS:
            path = checkpoints / f"{name}.joblib"
            if not path.is_file():
                raise PredictorError(f"Checkpoint missing: {path}")
            if _sha256(path) != spec["checkpoint_sha256"][name]:
                raise PredictorError(f"{name}: checkpoint hash differs from ensemble.json")
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                bundle = joblib.load(path)
            sklearn_warnings += [str(w.message) for w in caught
                                 if "InconsistentVersion" in type(w.message).__name__]
            if bundle.get("version") != BUNDLE_VERSION or bundle.get("name") != name:
                raise PredictorError(f"{name}: incompatible bundle format")
            if bundle.get("data_fingerprint") != spec["data_fingerprint"]:
                raise PredictorError(f"{name}: data fingerprint differs from ensemble.json")
            self._models[name] = model_mod.TextModel.from_bundle(bundle, "cpu")
        if sklearn_warnings:
            raise PredictorError("scikit-learn version differs from the one used for training: "
                                 + sklearn_warnings[0])
        self._weights = weights

        self.thresholds = self._load_thresholds(thresholds_file, float(spec["threshold"]))
        self.description = (
            "Prototype v1 ensemble: word TF-IDF+LR x{:.1f} + char TF-IDF+MLP x{:.1f}, "
            "normalizer v1, thresholds suspicious>={} scam>={}".format(
                weights["word_tfidf_lr"], weights["char_tfidf_mlp"],
                self.thresholds.suspicious, self.thresholds.scam)
        )
        self.predict("Assalomu alaykum, kod: 1234")  # warm-up: fail now, not mid-demo

    @staticmethod
    def _load_thresholds(path: Path, spec_threshold: float) -> Thresholds:
        if not path.is_file():
            raise PredictorError(f"Thresholds file missing: {path}. "
                                 "Run: python tools/select_thresholds.py")
        data = json.loads(path.read_text(encoding="utf-8"))
        if not math.isclose(data["scam_threshold"], spec_threshold):
            raise PredictorError("Scam threshold in thresholds file differs from ensemble.json")
        return Thresholds(suspicious=float(data["suspicious_threshold"]),
                          scam=float(data["scam_threshold"]))

    def _top_words(self, normalized: str) -> tuple[str, ...]:
        """Tokens with the largest positive contribution in the word-LR member.

        This explains only the word-LR part (80% of the score), not the MLP.
        """
        model = self._models[EXPLAINER]
        row = model.features([normalized]).tocoo()
        if row.nnz == 0:
            return ()
        contributions = row.data * model.estimator.coef_[0, row.col]
        names = model.vectorizer.get_feature_names_out()
        order = np.argsort(contributions)[::-1]
        return tuple(str(names[row.col[i]]) for i in order[:TOP_WORDS] if contributions[i] > 0)

    def predict(self, text: str) -> Prediction:
        normalized = self._normalize(text)
        if not normalized.strip():
            raise EmptyAfterNormalization("nothing left after normalization")
        try:
            scores = {}
            for name, model in self._models.items():
                scores[name] = float(model.probabilities(model.features([normalized]))[0])
            score = sum(self._weights[n] * scores[n] for n in MEMBERS)
        except Exception as exc:  # any failure inside the model is a model error
            raise PredictorError(f"{type(exc).__name__} during inference") from exc
        if not math.isfinite(score):
            raise PredictorError("non-finite score")
        score = min(max(score, 0.0), 1.0)
        return Prediction(
            score=score,
            verdict=self.thresholds.verdict(score),
            top_words=self._top_words(normalized),
            model_id=self.model_id,
            details={"component_scores": scores},
        )
