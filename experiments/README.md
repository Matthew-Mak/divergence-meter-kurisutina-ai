# Experiments

All rows use the same fixed grouped split (`data/v2`, test = 450 messages, 180 scam) and the same
metrics: accuracy, precision, recall and F1 for the **scam** class. Every choice (C, architecture,
threshold, final model) is made on **validation**. Test numbers are only reported.

```bash
.venv/Scripts/python.exe experiments/run_experiments.py    # Windows; .venv/bin/python on macOS/Linux
```

Model training and the architecture/threshold searches are in [`models/`](../models/README.md).
This folder adds the majority baseline, the preprocessing ablation, the data-version comparison and
a text-free error list. Results are written to `results/`.

## 1. Models (test, 450 messages)

| # | Model | What changed | Val F1 | Test acc. | Precision | Recall | F1 | FP | FN | Selected |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| 1 | Majority class | predicts "normal" always | 0.000 | 0.600 | – | 0.000 | 0.000 | 0 | 180 | |
| 2 | Word TF-IDF + logistic regression | word 1–2-grams | 0.931 | 0.969 | 0.961 | 0.961 | 0.961 | 7 | 7 | |
| 3 | Char TF-IDF + logistic regression | char 3–5-grams | 0.932 | 0.969 | 0.961 | 0.961 | 0.961 | 7 | 7 | |
| 4 | Char TF-IDF + MLP (PyTorch) | 1 hidden layer, 32 units | 0.914 | 0.949 | 0.965 | 0.906 | 0.934 | 6 | 17 | |
| 5 | Sentence-state LSTM (PyTorch) | word nodes + sentence node | 0.867 | 0.931 | 0.931 | 0.894 | 0.912 | 12 | 19 | |
| 6 | Word LR + char MLP ensemble | 0.65 / 0.35 weighted average | 0.940 | 0.967 | 0.946 | 0.972 | 0.959 | 10 | 5 | |
| 7 | **Character CNN (PyTorch)** | 16 filters, kernels 3+5, 1 layer | **0.942** | 0.967 | 0.951 | 0.967 | 0.959 | 9 | 6 | ✔ |

Source: `models/results/comparison.csv` and `results/baseline.csv`.

**Why the CNN.** It has the highest **validation** F1 (0.942) of all candidates, and the rule was
fixed before looking at test. On test the two logistic regressions are slightly higher (0.961 vs 0.959,
that is 3 messages out of 450), so the models are practically tied. We kept the validation decision
instead of switching after seeing test. The CNN is also small (15 KB) and fast (a few ms per message).

## 2. Architecture search (validation F1)

| Model | Variant | Val F1 |
| --- | --- | ---: |
| Char MLP | hidden `[16]` / **`[32]`** / `[32, 16]` | 0.905 / **0.914** / 0.899 |
| Char CNN | 8 filters k=3 / 8 filters k=3+5 / **16 filters k=3+5** | 0.916 / 0.891 / **0.942** |
| Char CNN | depth 1 / 2 / 3 layers (8 filters, k=3) | 0.916 / 0.889 / 0.883 |

Deeper CNNs and the 2-layer MLP overfit this small dataset. Source: `models/results/architecture_experiments.csv`.

## 3. Preprocessing ablation (same split, logistic regression, C chosen on validation)

| Input text | Word LR val F1 | Word LR test F1 | Char LR val F1 | Char LR test F1 |
| --- | ---: | ---: | ---: | ---: |
| raw text (no cleaning) | 0.940 | 0.975 | 0.928 | 0.951 |
| v1 minimal (lower case, `<url>`, `<num>`) | 0.909 | 0.956 | 0.893 | 0.913 |
| v2 full `normalize()` | 0.931 | 0.961 | 0.916 | 0.955 |

Source: `results/preprocessing_ablation.csv` (needs the private raw copy to rerun).

**What it means.** On this dataset full normalization does **not** raise F1 over raw text. v2 is
clearly better than the minimal v1. We still use v2 for three reasons:
1. Raw text contains real phone and card numbers, and a model trained on it memorizes them.
2. Masking makes the model ignore exact amounts and links, which scammers change every time.
3. Spelling variants and look-alike characters (`Cl1ck`) are rare in the dataset (3 rows) but
   common in real attacks.

The ablation cannot measure the third point, because the test set barely contains such cases.

## 4. Data versions (v2 text, same validation and test)

| Training data | Rows | Word LR F1, full test | Word LR F1, collected test rows | Char LR F1, full test | Char LR F1, collected test rows |
| --- | ---: | ---: | ---: | ---: | ---: |
| collected only | 711 | 0.789 | 0.756 | 0.833 | 0.753 |
| collected + synthetic | 2,100 | 0.961 | 0.895 | 0.955 | 0.921 |

Source: `results/data_versions.csv`. Adding the synthetic rows helps even on the **collected** test
messages (119 rows, 37 scam): +0.14 F1 for word LR, +0.17 for char LR.

## 5. Final model by slice and errors

CNN test F1: collected rows 0.935 · synthetic rows 0.965 · Uzbek Latin 0.960 · Russian 0.965 ·
English 0.909 (only 12 English scams in test). Source: `models/results/test_slices.csv`.

`results/cnn_test_errors.csv` lists all 15 test errors (normalized text only):
- **6 missed scams**: 4 "I'm from the bank/operator, send me the code" messages (`otp_social_engineering`)
  and 2 English "international lottery" messages.
- **9 false alarms**: 3 official "police and banks warn: never share SMS codes" messages (they contain
  the same words as scams), a gas-safety alert, a survey link, a film promotion, 2 short personal
  messages, and id 195
  (renting out bank cards), which is actually a scam that was labeled normal (see the dataset card).
