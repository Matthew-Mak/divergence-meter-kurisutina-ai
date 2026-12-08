# Divergence Meter: prototype report and completion plan

Team KURISUTINA · Artificial Intelligence [202602-SOC4040] · INHA University in Tashkent · 7 Dec 2026

Covers the prototype stage: what exists, how it was checked, what is weak, and what remains to
meet the *Team Project Guidelines*. Tasks are taken from the team's completion spec
(`KURISUTINA_remaining_TZ`, rev. 2). Task IDs (M1, D1, T1, ML1, ...) refer to it.

---

## 1. Summary

| Area | Prototype state | Main gap |
| --- | --- | --- |
| Dataset | v1: 1,000 messages (400 scam / 600 normal). v2: 3,000 rows with metadata; 2,000 of them synthetic, labels rule-based | Only 604 unique texts in v1; sources unknown; PII not fully removed; no independent holdout |
| Cleaning | Two normalizers: simple v1 (used by models) and extended v2 (Takhir) | Not unified; v2 not idempotent; no ablation yet |
| Models | 5 models trained by the team + validation-selected ensemble | Results only on an already-inspected test with near-duplicates; must be redone on a grouped split |
| Experiments | Model comparison, architecture search, threshold search | No majority baseline in the table yet; no preprocessing or data-version comparison |
| Deployment | Telegram bot (Python) running locally on the saved ensemble | Final bundle not frozen yet; demo recording not made |

## 2. Prototype notes

### 2.1 Data (Damir Ismailov)

- **v1**: 1,000 messages in Uzbek (Latin), Russian and English, 40% scam. Origin of each row was
  not recorded (`source = unknown`). After normalization only **604 texts are unique**, so
  repeated templates shrink the effective dataset.
- **v2**: the same 1,000 rows plus **2,000 synthetic rows** generated from templates (with Claude,
  as recorded in the file), and metadata: `scam_type` (18 types), `normal_category` (16),
  `contested_area` (OTP / ads / bank notifications / delivery), `language`, `template_id`.
  Labels and metadata were assigned automatically by regular expressions, and 11 rows are flagged for review.
- **Privacy**: raw files contain real phone numbers (143 rows match a phone pattern in v1) and
  first names. They are kept off GitHub. Anonymized versions will be published.

### 2.2 Cleaning (Takhir Kasimov)

- **v1** (inside the model prototype): NFKC, lowercase, unified apostrophes, `<url>` / `<num>` masks.
- **v2** (`prototypes/takhir_normalize_v2/normalize.py`): 9 ordered steps, including Uzbek Latin
  variant unification, look-alike fixes only inside mixed words (`Cl1ck` → `click`), separate
  masks for phones, cards, dates, codes and usernames, and a per-step before/after demo.
- Audit findings: the two outputs differ on 994/1000 messages, and v2 changes 963/1000 messages when applied
  twice. Models must be retrained if the normalizer changes. Swapping the normalizer under trained
  models would silently break them.

### 2.3 Models and results (Malika Biynazova)

Five models, all trained by the team on the fixed 800/100/100 split (seed 2026): word TF-IDF + LR,
char TF-IDF + LR, char TF-IDF + MLP, character CNN, sentence-state LSTM variant. Thresholds and
the ensemble (word LR × 0.8 + char MLP × 0.2, threshold 0.54) were selected **on validation only**.

| Model | Accuracy | Precision | Recall | F1 (scam) |
| --- | ---: | ---: | ---: | ---: |
| Majority class | 0.600 | – | 0.000 | 0.000 |
| Word TF-IDF + LR | 0.850 | 0.903 | 0.700 | 0.789 |
| Char TF-IDF + MLP | 0.900 | 0.812 | 0.975 | 0.886 |
| Character CNN | 0.600 | 0.500 | 0.825 | 0.623 |
| **Ensemble (prototype final)** | **0.960** | 0.909 | **1.000** | **0.952** |

*Old test split, 100 rows. Full table: [prototypes/README.md](../prototypes/README.md).*

**How far these numbers can be trusted.** The test split has only 66 unique messages, and 19 of
them have a near-identical message in train (char 3–5-gram cosine ≥ 0.90). On unique groups the
ensemble drops to Accuracy 93.9% / F1 91.3%. The test was also looked at during development. The CNN
shows the gap clearly: validation F1 0.952 but test F1 0.623. **We do not claim 96% on new messages.**

### 2.4 Bot (Matvey Makovetskiy)

- **Architecture change:** the week-1 plan had a Java bot calling a Python HTTP service. Since all
  models and the normalizer are Python, the bot was rewritten in **Python** (python-telegram-bot).
  It is one process instead of two and needs no HTTP contract that could drift. The Java version
  remains in the Git history.
- **`predict(text) → score, verdict, top_words`**, implemented by two backends:
  `prototype_v1` (the saved ensemble, default) and `mock` (development stub, opt-in only, every reply
  labelled MOCK).
- **Verdicts:** scam ≥ 0.54 (prototype's validation choice). Suspicious ≥ 0.21 is the highest
  threshold below 0.54 that still had 100% validation recall, so no validation scam fell into
  "safe". On validation that band holds 6 of 60 normal messages.
- **Safety and robustness:** model loaded once and checked by SHA-256 and data fingerprint, and the bot
  refuses to start on a mismatch instead of answering "safe". The same normalizer v1 is used as in
  training. Empty, emoji-only, too-long and non-text input get explicit replies. Model errors and
  timeouts give no verdict. Message text and user IDs are never logged, and the token is kept out of
  logs. Telegram markup is escaped and links are never opened.
- **Tests:** 38 automated tests (contract, edge cases, privacy, integration with real checkpoints).

**Observed behaviour on hand-written examples** (not from the dataset):

| Example | Score | Verdict | Comment |
| --- | ---: | --- | --- |
| UZ prize scam with link | 0.953 | scam | correct |
| RU "card blocked, send SMS code" | 0.900 | scam | correct |
| UZ OTP code "do not share" | 0.024 | safe | correct |
| EN "you won a prize, click link" | 0.286 | suspicious | weak: few English scam examples in training |
| RU card purchase notification | 0.897 | scam | **false positive**, real bank notifications are a known hard case |

These examples show the prototype's limits on new messages, beyond its test score. They motivate
the data work below (hard legit examples, more English, grouped evaluation).

## 3. Requirements check (Team Project Guidelines)

| Requirement | Status | Planned action (TZ) |
| --- | --- | --- |
| Dataset collected/created by the team | Partly: own v1, but unknown sources, many repeats, 2/3 of v2 synthetic | Dataset card, labeling guideline, manual label check, honest source table (D1, D2, D4) |
| Own cleaning pipeline with before/after examples | Partly: two versions, examples exist | One versioned module, unit tests, 10–20 before/after examples (T1) |
| Model designed and trained by the team | Yes for MLP/CNN/LSTM (PyTorch). LR uses scikit-learn | Optional: own NumPy logistic regression, with scikit-learn as a sanity check, as in the week-1 plan |
| Several experiments, same test data and metric | Partly: models and thresholds compared | Majority baseline in the table, ablation raw / v1 / v2, data v1 vs v2, all on one grouped split (T3, T4, ML2) |
| Clear reason for the final model | Yes for the prototype (validation rule recorded) | Repeat after pipeline freeze, plus FP/FN analysis (ML2, ML3) |
| UI built by the team, runs locally, loads saved model | Yes (Telegram bot, prototype bundle) | Switch to final bundle, clean-clone check, backup screen recording (M3, M4) |
| README with install and run | Yes | Update for the final bundle (M4) |
| Steady GitHub history from every member | Weak: commits are made by the leader | Authorship recorded in `prototypes/README.md`; each member presents and defends their part |
| Honest reuse disclosure | Yes (README) | Keep updated |
| 8-slide presentation, report on eClass | Not started | After final evaluation (M4) |

## 4. Plan to completion

Stages close on verifiable results, not dates (deadline to be confirmed).

| Stage | Owner(s) | Deliverable |
| --- | --- | --- |
| 1. In parallel | all | M1 requirements checklist and tag `v1`; D1–D3 guideline, dataset card, PII check, start of holdout; T1/T3 unified normalizer, baseline, evaluation script; ML1/ML4 locked environment, reproducible full cycle |
| 2. Data freeze | Damir → Takhir | Anonymized dev CSV, template groups, fixed grouped train/val/test split, closed independent holdout (target ≥ 200 unique templates if feasible) |
| 3. ML freeze | Takhir + Malika | Ablation on validation, final normalizer, retrained models, thresholds and ensemble, immutable bundle with hashes |
| 4. Final evaluation | Malika + Damir | One run on the new holdout, no tuning on it afterwards |
| 5. Integration | Matvey + Malika + Takhir | Bot on the final bundle (new backend + re-derived thresholds), contract tests, privacy check, clean-clone run |
| 6. Submission | all, Matvey coordinates | Final report, 8 slides, README, live demo + backup recording, individual contributions |

**Fallback if time or data run out:** keep the bot on prototype v1 with its limitations stated, do
not call the old test independent, and report open items (independent data, grouped evaluation,
privacy check) honestly.

## 5. Decisions needed from the team

1. Uzbek Cyrillic: transliterate or out of scope (3 rows in v2).
2. Role of synthetic rows: train-only and a separate data-version experiment, never in test/holdout?
3. Whether to replace scikit-learn logistic regression with an own NumPy implementation.
4. Final deadline and Checkpoint dates.
