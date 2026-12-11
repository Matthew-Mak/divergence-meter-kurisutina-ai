"""Pick the bot's verdict thresholds for the final model from VALIDATION data only.

scam       = the model's frozen threshold (models/results/thresholds/selected_thresholds.json)
suspicious = the highest threshold below `scam` (step 0.01) where validation recall reaches
             TARGET_RECALL, so the "safe" band misses as few validation scams as possible.

Usage (from bot/):  python tools/select_thresholds.py
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

BOT_DIR = Path(__file__).resolve().parents[1]
REPO = BOT_DIR.parent
MODELS = REPO / "models"
VALIDATION = REPO / "data" / "v2" / "validation.csv"
OUT = BOT_DIR / "thresholds" / "final.json"
TARGET_RECALL = 0.98

sys.path.insert(0, str(MODELS))
import joblib  # noqa: E402
from src.model import TextModel  # noqa: E402


def counts(labels, scores, threshold):
    predicted = scores >= threshold
    return {"true_positives": int((predicted & (labels == 1)).sum()),
            "false_negatives": int((~predicted & (labels == 1)).sum()),
            "false_positives": int((predicted & (labels == 0)).sum()),
            "true_negatives": int((~predicted & (labels == 0)).sum())}


def main() -> None:
    name = json.loads((MODELS / "checkpoints" / "ensemble.json").read_text(encoding="utf-8"))["selected_model"]
    selection = json.loads((MODELS / "results" / "thresholds" / "selected_thresholds.json").read_text(encoding="utf-8"))
    scam = float(selection["models"][name]["threshold"])
    checkpoint = MODELS / "checkpoints" / f"{name}.joblib"
    model = TextModel.from_bundle(joblib.load(checkpoint), "cpu")

    validation = pd.read_csv(VALIDATION, dtype=str, keep_default_na=False)
    labels = validation.label.astype(int).to_numpy()
    scores = model.probabilities(model.features(validation.text_norm.tolist()))

    grid = [round(t, 2) for t in np.arange(0.01, scam, 0.01)]
    table = []
    for t in grid:
        c = counts(labels, scores, t)
        table.append((t, c["true_positives"] / labels.sum(), c))
    reaching = [t for t, recall, _ in table if recall >= TARGET_RECALL]
    if not reaching:
        raise SystemExit(f"No threshold below {scam} reaches validation recall {TARGET_RECALL}")
    suspicious = max(reaching)

    result = {
        "model": name,
        "checkpoint_sha256": hashlib.sha256(checkpoint.read_bytes()).hexdigest(),
        "scam_threshold": scam,
        "suspicious_threshold": suspicious,
        "rule": f"suspicious = highest threshold < scam with validation recall >= {TARGET_RECALL}",
        "validation_rows": int(len(labels)),
        "validation_at_scam": counts(labels, scores, scam),
        "validation_at_suspicious": counts(labels, scores, suspicious),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
