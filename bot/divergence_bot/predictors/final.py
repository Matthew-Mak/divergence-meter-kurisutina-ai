"""Final model: the validation-selected model from models/ (Character CNN) + normalizer v2.

The checkpoint is verified against models/results/thresholds/selected_thresholds.json
(SHA-256 and data fingerprint); on any mismatch the bot does not start.
"""
from __future__ import annotations

import hashlib
import importlib
import importlib.util
import json
import math
import re
import sys
import warnings
from pathlib import Path

from ..contract import EmptyAfterNormalization, Prediction, PredictorError, Thresholds

BUNDLE_VERSION = 2
TOP_WORDS = 5
MAX_ABLATED_TOKENS = 60
MIN_EFFECT = 0.01
WORD = re.compile(r"\w|<[A-Z]+>")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _import_models_package(models_dir: Path):
    models_dir = models_dir.resolve()
    if not (models_dir / "src" / "model.py").is_file():
        raise PredictorError(f"Model code not found in {models_dir}")
    for name in [m for m in sys.modules if m == "src" or m.startswith("src.")]:
        del sys.modules[name]
    sys.path.insert(0, str(models_dir))
    try:
        module = importlib.import_module("src.model")
    except ImportError as exc:
        raise PredictorError(f"Cannot import model code ({exc}). Install bot/requirements.txt.") from exc
    finally:
        sys.path.remove(str(models_dir))
    if Path(module.__file__).resolve().parents[1] != models_dir:
        raise PredictorError("Imported a different `src` package than models/src.")
    return module


def _load_normalizer(path: Path):
    if not path.is_file():
        raise PredictorError(f"Normalizer not found: {path}")
    spec = importlib.util.spec_from_file_location("team_normalize", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FinalPredictor:
    def __init__(self, models_dir: Path, normalizer_path: Path, thresholds_file: Path) -> None:
        try:
            import joblib
            import torch
        except ImportError as exc:
            raise PredictorError(f"Missing dependency: {exc}. Install bot/requirements.txt.") from exc
        torch.set_num_threads(1)

        spec_path = models_dir / "checkpoints" / "ensemble.json"
        selection_path = models_dir / "results" / "thresholds" / "selected_thresholds.json"
        for path in (spec_path, selection_path):
            if not path.is_file():
                raise PredictorError(f"Missing model selection file: {path}")
        name = json.loads(spec_path.read_text(encoding="utf-8")).get("selected_model")
        selection = json.loads(selection_path.read_text(encoding="utf-8"))
        if name not in selection["models"]:
            raise PredictorError(f"Selected model {name!r} has no frozen threshold")

        checkpoint = models_dir / "checkpoints" / f"{name}.joblib"
        if not checkpoint.is_file():
            raise PredictorError(f"Checkpoint missing: {checkpoint}")
        digest = _sha256(checkpoint)
        if digest != selection["models"][name]["checkpoint_sha256"]:
            raise PredictorError(f"{name}: checkpoint hash differs from selected_thresholds.json")

        model_module = _import_models_package(models_dir)
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            bundle = joblib.load(checkpoint)
        version_warnings = [w for w in caught
                            if type(w.message).__name__ == "InconsistentVersionWarning"]
        if version_warnings:
            raise PredictorError("scikit-learn version differs from the one used for training: "
                                 f"{version_warnings[0].message}")
        if bundle.get("version") != BUNDLE_VERSION or bundle.get("name") != name:
            raise PredictorError(f"{name}: incompatible bundle format")
        if bundle.get("data_fingerprint") != selection["data_fingerprint"]:
            raise PredictorError(f"{name}: data fingerprint differs from selected_thresholds.json")
        self._model = model_module.TextModel.from_bundle(bundle, "cpu")

        self._normalizer = _load_normalizer(normalizer_path)
        self.thresholds = self._load_thresholds(thresholds_file, name, digest,
                                                float(selection["models"][name]["threshold"]))
        self.model_id = f"{name}@{digest[:12]}"
        self.description = (
            f"{name} (selected on validation), normalizer {self._normalizer.NORMALIZER_VERSION}, "
            f"suspicious >= {self.thresholds.suspicious:.2f}, scam >= {self.thresholds.scam:.2f}"
        )
        self.predict("Tasdiqlash kodi: 1234. Kodni hech kimga bermang.")

    @staticmethod
    def _load_thresholds(path: Path, name: str, digest: str, scam: float) -> Thresholds:
        if not path.is_file():
            raise PredictorError(f"Thresholds file missing: {path}. Run: python tools/select_thresholds.py")
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("model") != name or data.get("checkpoint_sha256") != digest:
            raise PredictorError("Thresholds file was made for a different checkpoint")
        if not math.isclose(data["scam_threshold"], scam):
            raise PredictorError("Scam threshold differs from selected_thresholds.json")
        return Thresholds(suspicious=float(data["suspicious_threshold"]), scam=scam)

    def _scores(self, texts: list[str]) -> list[float]:
        model = self._model
        return [float(s) for s in model.probabilities(model.features(texts))]

    def _top_words(self, normalized: str, score: float) -> tuple[str, ...]:
        # Leave-one-token-out: a token matters if removing it lowers the scam score.
        tokens = normalized.split()
        candidates = list(dict.fromkeys(t for t in tokens if WORD.search(t)))[:MAX_ABLATED_TOKENS]
        if len(tokens) < 2 or not candidates:
            return ()
        variants = [" ".join(t for t in tokens if t != c) or "." for c in candidates]
        drops = [score - s for s in self._scores(variants)]
        words = []
        for drop, token in sorted(zip(drops, candidates), reverse=True):
            word = token.strip(".,!?:;\"'()") or token
            if drop < MIN_EFFECT or len(words) == TOP_WORDS:
                break
            if word not in words:
                words.append(word)
        return tuple(words)

    def predict(self, text: str) -> Prediction:
        normalized = self._normalizer.normalize(text)
        if not normalized.strip():
            raise EmptyAfterNormalization("nothing left after normalization")
        try:
            score = self._scores([normalized])[0]
            top_words = self._top_words(normalized, score)
        except Exception as exc:
            raise PredictorError(f"{type(exc).__name__} during inference") from exc
        if not math.isfinite(score):
            raise PredictorError("non-finite score")
        score = min(max(score, 0.0), 1.0)
        return Prediction(score=score, verdict=self.thresholds.verdict(score),
                          top_words=top_words, model_id=self.model_id)
