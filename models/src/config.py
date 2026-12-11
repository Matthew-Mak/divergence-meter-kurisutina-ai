from pathlib import Path
import json

# Shared paths and reproducibility. Feature extractors are fitted on train only.
ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
# The private copy keeps text_raw (it has phone numbers); the public copy in data/v2 does not.
# Models only read text_norm, so both train the same models.
_PRIVATE_V2 = REPO / "data" / "raw" / "v2"
PRIVATE_DATA = (_PRIVATE_V2 / "all_rows.csv").exists()
DATA_V2 = _PRIVATE_V2 if PRIVATE_DATA else REPO / "data" / "v2"
DATASET = DATA_V2 / "all_rows.csv"
DATA_DIR = ROOT / "data" / ("private" if PRIVATE_DATA else "public")
MODEL_DIR = ROOT / "checkpoints"
REPORT = ROOT / "results" / "comparison.csv"
SEED = 2026
ENSEMBLE_SPEC = MODEL_DIR / "ensemble.json"
FINAL_MODEL = (json.loads(ENSEMBLE_SPEC.read_text(encoding="utf-8")).get("selected_model", "char_tfidf_mlp")
               if ENSEMBLE_SPEC.exists() else "char_tfidf_mlp")
SPLIT_POLICY = "provided_v2_all_columns_inverse_group_weighted_70_15_15_seed42"
SPLIT_COUNTS = {"train": {"scam": 840, "normal": 1260},
                "val": {"scam": 180, "normal": 270},
                "test": {"scam": 180, "normal": 270}}
DEVICE = "auto"
CPU_THREADS = 4

MODELS = {
    "word_tfidf_lr": {
        # Word unigrams/bigrams; min_df removes singleton features.
        "analyzer": "word", "ngram_range": (1, 2), "min_df": 2,
        "max_features": 3000, "sublinear_tf": True,
        # Smaller C means stronger L2 regularization. Balance using train labels.
        "c_values": (0.1, 1.0, 10.0), "max_iter": 2000, "class_weight": "balanced",
    },
    "char_tfidf_lr": {
        # Within-word character patterns tolerate spelling variation.
        "analyzer": "char_wb", "ngram_range": (3, 5), "min_df": 2,
        "max_features": 5000, "sublinear_tf": True,
        "c_values": (0.1, 1.0, 10.0), "max_iter": 2000, "class_weight": "balanced",
    },
    "char_tfidf_mlp": {
        "analyzer": "char_wb", "ngram_range": (3, 5), "min_df": 2,
        "max_features": 3000, "sublinear_tf": True,
        "hidden_dims": (16,), "dropout": 0.5,  # Small dense network; dropout limits co-adaptation.
        "learning_rate": 0.001, "batch_size": 16,
        "weight_decay": 0.01,  # AdamW L2-like regularization.
        "epochs": 60, "patience": 8,  # Restore minimum validation-loss epoch.
        "configurations": ({"hidden_dims": (16,)}, {"hidden_dims": (32,)},
                           {"hidden_dims": (32, 16)}),
    },
    "char_cnn": {
        "level": "char", "max_length": 400, "embedding_dim": 16,
        "channels": 8, "kernel_sizes": (3, 5), "conv_layers": 1, "dropout": 0.5,
        "learning_rate": 0.001, "batch_size": 16,
        "weight_decay": 0.01, "epochs": 60, "patience": 8,
        # Parallel convolution filters followed by global max pooling.
        "configurations": ({"channels": 8, "kernel_sizes": (3,)},
                           {"channels": 8, "kernel_sizes": (3, 5)},
                           {"channels": 16, "kernel_sizes": (3, 5)},
                           # Controlled depth comparison: same 8 filters and kernel size 3.
                           {"channels": 8, "kernel_sizes": (3,), "conv_layers": 2},
                           {"channels": 8, "kernel_sizes": (3,), "conv_layers": 3}),
    },
    "sentence_state_lstm": {
        # Word nodes exchange gated states with neighbors and a global sentence node.
        "level": "word", "max_length": 80, "embedding_dim": 24,
        "hidden_dim": 24, "state_steps": 2, "dropout": 0.5,
        "learning_rate": 0.001, "batch_size": 16,
        "weight_decay": 0.01, "epochs": 60, "patience": 8,
    },
}
