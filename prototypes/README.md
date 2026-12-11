# Prototypes (evidence of team work, stage 1)

This folder keeps the first working versions that each team member built, **as they were
handed over** (received by 7 Dec 2026). They are kept unchanged as evidence and as the
"v1" baseline the final pipeline will be compared against. New work goes into the main
folders (`data/`, `preprocessing/`, `models/`, `experiments/`, `bot/`). These files are not
edited here.

Commits are made by the team leader (Matvey Makovetskiy); the team coordinated and exchanged files through a Telegram group. Authorship of each prototype is
listed below, and every member will explain their own part in the individual Q&A.

| Folder | Author | Role | What it is |
| --- | --- | --- | --- |
| [`malika_scam_detector_v1/`](malika_scam_detector_v1/) | Malika Biynazova (U2310058) | Neural models, training, evaluation | Full training/evaluation project: 5 models + ensemble, checkpoints, results, report |
| [`takhir_normalize_v2/`](takhir_normalize_v2/) | Takhir Kasimov (U2310135) | Preprocessing pipeline | Extended `normalize()` ("v2"), 9 documented steps, CLI + before/after demo |
| *(dataset, withheld)* | Damir Ismailov (U2310104) | Data collection and labeling | Labeled dataset v1 (1,000 rows) and v2 (3,000 rows with metadata), see below |

---

## 1. `malika_scam_detector_v1/`: models (Malika)

Source: `scam_detector-main.zip`, unpacked as is. Its own [README](malika_scam_detector_v1/README.md)
and [deliverables review](malika_scam_detector_v1/docs/malika_deliverables.md) describe it in detail.

- **Data used:** 1,000 messages (400 scam / 600 normal), only 604 unique after normalization.
  Fixed 80/10/10 split (seed 2026); identical normalized texts are kept in one split.
- **Normalizer:** its own simple `src/preprocessing.py` (NFKC, lowercase, apostrophes, `<url>` and
  `<num>` masks). This is **normalizer v1**. The saved models only work with it.
- **Models (all trained by the team):** word TF-IDF + logistic regression, char TF-IDF + logistic
  regression, char TF-IDF + MLP (PyTorch), character CNN (PyTorch), "sentence-state" LSTM variant
  (PyTorch). Architecture search for MLP (`[16]`, `[32]`, `[32,16]`) and CNN (filters, kernels,
  1-3 layers): `results/architecture_experiments.csv`.
- **Final prototype model:** weighted ensemble, word LR × 0.8 + char MLP × 0.2, threshold 0.54.
  Weights and threshold were chosen on validation only (`checkpoints/ensemble.json`).
- **Test results** (old test split, 100 rows, already inspected; descriptive only):

  | Model | Threshold | Accuracy | Precision | Recall | F1 (scam) | FP | FN |
  | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
  | Majority class (from audit) | – | 0.600 | – | 0.000 | 0.000 | 0 | 40 |
  | Word TF-IDF + LR | 0.60 | 0.850 | 0.903 | 0.700 | 0.789 | 3 | 12 |
  | Char TF-IDF + LR | 0.50 | 0.800 | 0.692 | 0.900 | 0.783 | 16 | 4 |
  | Char TF-IDF + MLP | 0.50 | 0.900 | 0.812 | 0.975 | 0.886 | 9 | 1 |
  | Character CNN | 0.40 | 0.600 | 0.500 | 0.825 | 0.623 | 33 | 7 |
  | Sentence-state LSTM | 0.30 | 0.890 | 0.872 | 0.850 | 0.861 | 5 | 6 |
  | **Word + char ensemble** | 0.54 | **0.960** | 0.909 | **1.000** | **0.952** | 4 | 0 |

  Caveat from the team audit (`KURISUTINA_remaining_TZ`): the test split has only 66 unique
  messages and 19 of them have a near-duplicate in train (cosine ≥ 0.90). On unique groups the
  ensemble scores Accuracy 93.9% / F1 91.3%. **These numbers do not promise the same quality on new
  messages.**
- **Withheld from Git** (contain message text; will be replaced by anonymized versions):
  `data/*.csv` and `results/**/test_predictions.csv`. They exist on the team's machines.
  The checkpoints, metrics, plots and the Word report (`results/report.docx`) are included.

Stage 1 only: the final bot loads the retrained v2 models from `models/` (see the main README).

## 2. `takhir_normalize_v2/`: preprocessing (Takhir)

`normalize.py` is a standalone extended normalizer with steps run in a fixed order:

`app_hash → unicode → uzbek_latin → script_mix → mask → digits_in_words → translit → emoji → cleanup`

- unifies all apostrophe variants (`oʻ`, `o'`, `o‘` → `o`), removes zero-width characters, small caps,
  fancy quotes and dashes;
- fixes look-alike characters only inside mixed words (`Cl1ck` → `click`) so amounts and phones stay intact;
- masks `<URL>`, `<PHONE>`, `<CARD>`, `<NUM>`, dates, times, codes, @usernames, Android SMS hashes;
- optional transliteration; `python normalize.py --demo "text"` prints the result of every step.

Before/after example (made-up message, not from the dataset):

| Stage | Text |
| --- | --- |
| original | `Tabriklaymiz! Siz 5 000 000 soʻm yutdingiz. Cl1ck: http://payme-bonus.site +998 90 123 45 67` |
| v1 (Malika, used by models) | `tabriklaymiz! siz <num> so'm yutdingiz. cl1ck: <url> <num>` |
| v2 (Takhir) | `tabriklaymiz! siz <NUM> som yutdingiz. click: <URL> <PHONE>` |

**Status:** not yet used by any trained model. The audit found that v1 and v2 give different
output on 994/1000 messages and that v2 is not idempotent yet (963/1000 change on a second pass).
Next steps (TZ T1–T4): one versioned module, unit tests, then an ablation raw / v1 / v2 on the same
grouped split. The bot will switch to v2 only together with models retrained on it.

## 3. Dataset (Damir), withheld until anonymized

The raw spreadsheets contain real phone numbers and names, so **they are not in the repository**
(raw data stays on the team's machines, see `.gitignore`). Anonymized versions will be added to `data/`.

| Version | Rows | Labels | Notes |
| --- | --- | --- | --- |
| v1 (`AI_spreadsheet_KURISUTINA_v1.csv`) | 1,000 | 400 scam / 600 normal | `id, text_raw, scam`; source of every row not recorded (`unknown`). Used by the prototype models. |
| v2 (`AI_spreadsheet_KURISUTINA_v2.xlsx`) | 3,000 | 1,200 scam / 1,800 normal | Adds `label, source, scam_type` (18 types), `normal_category` (16), `contested_area`, `language`, `template_id` (1,099 unique), `needs_review` (11 rows). |

Disclosure, as written in the v2 file itself:

- rows 1–1,000 are the original collected messages (`source = unknown`, origin not invented);
- **rows 1,001–3,000 are synthetic**, generated from templates modelled on the original rows
  (generation 07.12.2026); column `generator` names the template;
- `label`, `scam_type`, `language`, `template_id` etc. were assigned **automatically by rules
  (regular expressions)**, not by hand; 11 doubtful rows are flagged for manual review.

Language mix in v2: ru (Cyrillic) 1,177, uz (Latin) 1,162, en 417, ru (Latin translit) 138,
mixed uz/ru 95, uz (Cyrillic) 3, unknown 8. English scam examples are rare (29).

Next steps (TZ D1–D4): labeling guideline and dataset card, manual check of auto labels and PII,
an independent holdout from different sources, and a team decision on how synthetic rows are used
(for example: train only, never in test, and reported as a separate data-version experiment).
