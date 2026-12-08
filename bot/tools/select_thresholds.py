"""Derive the bot's verdict thresholds from VALIDATION results only.

scam threshold       = the ensemble threshold already selected on validation
                       (checkpoints/ensemble.json).
suspicious threshold = the highest threshold below the scam threshold at which
                       validation recall is 1.0 for the same ensemble weights,
                       i.e. no validation scam would be labelled "safe".

Usage (from bot/):  python tools/select_thresholds.py [PROTOTYPE_DIR] [OUTPUT_JSON]
Test and holdout data are never read here.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
from pathlib import Path

BOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_ROOT = BOT_DIR.parent / "prototypes" / "malika_scam_detector_v1"
DEFAULT_OUT = BOT_DIR / "thresholds" / "prototype_v1.json"


def select(root: Path) -> dict:
    spec = json.loads((root / "checkpoints" / "ensemble.json").read_text(encoding="utf-8"))
    search_path = root / "results" / "ensemble" / "validation_search.csv"
    weight = round(float(spec["weights"]["word_tfidf_lr"]), 2)
    scam = float(spec["threshold"])

    with search_path.open(encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if math.isclose(float(r["word_weight"]), weight)]
    below = sorted((r for r in rows if float(r["threshold"]) < scam),
                   key=lambda r: float(r["threshold"]))
    full_recall = [r for r in below if float(r["recall"]) == 1.0]
    if not full_recall:
        raise SystemExit("No threshold below the scam threshold reaches validation recall 1.0")
    chosen = full_recall[-1]

    return {
        "model_id": "prototype_v1_word_char_ensemble",
        "scam_threshold": scam,
        "suspicious_threshold": float(chosen["threshold"]),
        "rule": ("suspicious = highest threshold < scam threshold with validation recall 1.0 "
                 f"(word weight {weight}); scam = ensemble.json threshold"),
        "source": "prototypes/malika_scam_detector_v1/results/ensemble/validation_search.csv",
        "source_sha256": hashlib.sha256(search_path.read_bytes()).hexdigest(),
        "validation_at_suspicious_threshold": {
            key: int(chosen[key]) for key in
            ("true_negatives", "false_positives", "false_negatives", "true_positives")
        },
        "note": ("Validation has only 100 messages (40 scam); these cut-offs are for the v1 "
                 "prototype and must be re-derived for the final model bundle."),
    }


def main() -> None:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_ROOT
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_OUT
    result = select(root)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
