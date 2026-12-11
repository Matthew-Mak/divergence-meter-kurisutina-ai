"""Baseline, preprocessing ablation and data-version experiments on the fixed v2 split.

Run from the repository root:  .venv/Scripts/python.exe experiments/run_experiments.py
The raw-text ablation needs the private copy (data/raw/v2); the rest also runs on data/v2.
C and every other choice is made on validation; test is only reported.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "models"))

from src import config  # noqa: E402
from src.evaluate import metrics  # noqa: E402
from src.preprocessing import make_tfidf, normalize as normalize_v1  # noqa: E402

OUT = ROOT / "experiments" / "results"
SEED = 2026
METRICS = ("accuracy", "precision", "recall", "f1", "false_positives", "false_negatives")


def load():
    frame = pd.read_csv(config.DATASET, dtype=str, keep_default_na=False)
    frame["y"] = frame.label.astype(int)
    frame["w"] = frame.weight.astype(float)
    return {name: frame[frame.split.eq(name)].reset_index(drop=True)
            for name in ("train", "validation", "test")}


def fit_lr(model_name, train_texts, train, validation_texts, validation):
    options = config.MODELS[model_name]
    vectorizer = make_tfidf(options).fit(train_texts)
    x_train, x_val = vectorizer.transform(train_texts), vectorizer.transform(validation_texts)
    weights = train.w.to_numpy() / train.w.mean()
    best = None
    for c in options["c_values"]:
        estimator = LogisticRegression(C=c, class_weight="balanced", max_iter=options["max_iter"],
                                       random_state=SEED).fit(x_train, train.y, sample_weight=weights)
        f1 = metrics(validation.y.to_numpy(), estimator.predict_proba(x_val)[:, 1], 0.5)["f1"]
        if best is None or f1 > best[0]:
            best = (f1, c, estimator)
    return vectorizer, best


def row(experiment, variant, model_name, c, val_f1, labels, scores, **extra):
    result = metrics(labels, scores, 0.5)
    return {"experiment": experiment, "variant": variant, "model": model_name, "selected_c": c,
            "validation_f1": round(val_f1, 4), **{k: round(result[k], 4) for k in METRICS}, **extra}


def majority_baseline(splits):
    majority = int(splits["train"].y.mode()[0])
    test = splits["test"]
    scores = np.full(len(test), float(majority))
    val_scores = np.full(len(splits["validation"]), float(majority))
    val_f1 = metrics(splits["validation"].y.to_numpy(), val_scores, 0.5)["f1"]
    return [row("models", "most frequent class (normal)", "majority_baseline", "", val_f1,
                test.y.to_numpy(), scores)]


def preprocessing_ablation(splits):
    if splits["train"].text_raw.eq("").all():
        print("Skipping preprocessing ablation: text_raw is only in the private copy (data/raw/v2).")
        return []
    variants = {
        "raw text (no cleaning)": lambda f: f.text_raw.tolist(),
        "v1 minimal (lowercase, <url>/<num>)": lambda f: f.text_raw.map(normalize_v1).tolist(),
        "v2 full normalize() (Takhir)": lambda f: f.text_norm.tolist(),
    }
    rows = []
    for model_name in ("word_tfidf_lr", "char_tfidf_lr"):
        for variant, texts in variants.items():
            train, val, test = splits["train"], splits["validation"], splits["test"]
            vectorizer, (val_f1, c, estimator) = fit_lr(model_name, texts(train), train, texts(val), val)
            scores = estimator.predict_proba(vectorizer.transform(texts(test)))[:, 1]
            rows.append(row("preprocessing", variant, model_name, c, val_f1, test.y.to_numpy(), scores))
    return rows


def data_versions(splits):
    rows = []
    train_full, val, test = splits["train"], splits["validation"], splits["test"]
    versions = {
        "collected only (source=unknown)": train_full[train_full.source.eq("unknown")],
        "collected + synthetic (full v2)": train_full,
    }
    real_test = test[test.source.eq("unknown")]
    for model_name in ("word_tfidf_lr", "char_tfidf_lr"):
        for variant, train in versions.items():
            train = train.reset_index(drop=True)
            vectorizer, (val_f1, c, estimator) = fit_lr(model_name, train.text_norm, train,
                                                        val.text_norm, val)
            for subset, part in (("full test", test), ("collected-only test rows", real_test)):
                scores = estimator.predict_proba(vectorizer.transform(part.text_norm))[:, 1]
                rows.append(row("data_version", variant, model_name, c, val_f1, part.y.to_numpy(),
                                scores, train_rows=len(train), test_subset=subset,
                                test_rows=len(part)))
    return rows


def public_test_outputs():
    # models/results/test_predictions.csv keeps text_raw, so only a text-free copy is published.
    source = ROOT / "models" / "results" / "test_predictions.csv"
    if not source.exists():
        return
    frame = pd.read_csv(source, dtype={"id": str}, keep_default_na=False)
    keep = ["id", "model", "language", "source", "scam_type", "gt", "score", "threshold", "pred", "correct"]
    frame[keep].to_csv(ROOT / "models" / "results" / "test_scores.csv", index=False)
    errors = frame[frame.model.eq("char_cnn") & ~frame.correct.astype(str).eq("True")]
    errors = errors.assign(error=np.where(errors["gt"].astype(int).eq(1), "FN (missed scam)", "FP (false alarm)"))
    errors[["id", "error", "score", "language", "source", "scam_type", "text_norm"]] \
        .sort_values(["error", "score"]).to_csv(OUT / "cnn_test_errors.csv", index=False)
    print(f"\ncnn_test_errors.csv: {errors.error.value_counts().to_dict()}")


def main():
    splits = load()
    OUT.mkdir(parents=True, exist_ok=True)
    tables = {
        "baseline.csv": majority_baseline(splits),
        "preprocessing_ablation.csv": preprocessing_ablation(splits),
        "data_versions.csv": data_versions(splits),
    }
    for name, rows in tables.items():
        if rows:
            pd.DataFrame(rows).to_csv(OUT / name, index=False)
            print(f"\n{name}\n{pd.DataFrame(rows).to_string(index=False)}")
    public_test_outputs()


if __name__ == "__main__":
    main()
