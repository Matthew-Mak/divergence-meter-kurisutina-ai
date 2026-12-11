# Current deliverables

All five models are initialized and trained on supplied normalized text with inverse-group-size sample weights. All 13 source columns are retained. Architecture search and threshold/main-model selection use validation; test is evaluated only after choices are frozen.

Evidence: results/architecture_experiments.csv, results/thresholds/, results/ensemble/validation_search.csv, checkpoints/ensemble.json, results/column_usage.csv, results/dataset_audit.json, results/test_slices.csv, and results/report.docx.

Prediction records include explicit gt and gt_label, predicted pred and answer, score, threshold and all supplied metadata. See docs/dataset_schema.md for field roles and leakage prevention.

TF-IDF/logistic regression use scikit-learn; neural models use PyTorch. The sentence-state network is a project variant. Unseen raw messages are normalized with the team normalizer `../preprocessing/normalize.py` (v2.0.1, identical to v2.0.0 output on all 3,000 rows).
