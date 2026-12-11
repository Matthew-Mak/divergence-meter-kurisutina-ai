# Final results: Divergence Meter

Team KURISUTINA · Artificial Intelligence [202602-SOC4040] · INHA University in Tashkent · December 2026
Repository: https://github.com/Matthew-Mak/divergence-meter-kurisutina-ai

The full project report (PDF) is submitted on eClass. This page collects the final numbers in one place.

## Pipeline

| Stage | Owner | Output |
| --- | --- | --- |
| Data | Damir Ismailov | 3,000 messages: 1,000 collected, 2,000 synthetic; 18 scam types; [dataset card](../data/dataset_card.md) |
| Cleaning | Takhir Kasimov | `normalize()` v2: 9 steps, idempotent, before/after examples; similarity groups (935) and a grouped 70/15/15 split |
| Models | Malika Biynazova | 5 models + ensemble trained from scratch; architecture, thresholds and final model chosen on validation |
| Deployment | Matvey Makovetskiy | local Telegram bot on the saved CNN; checksum-verified loading; validation-derived verdict bands |

## Final model

**Character CNN**: 16 filters, kernel sizes 3 and 5, one convolution layer, global max pooling,
dropout 0.5, trained with AdamW and inverse-group sample weights, early stopping on weighted
validation loss. 15 KB on disk, a few milliseconds per message on CPU.

| Split | Accuracy | Precision | Recall | F1 | FP | FN |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Validation (450) | 0.953 | 0.934 | 0.950 | 0.942 | 12 | 9 |
| Test (450) | 0.967 | 0.951 | 0.967 | 0.959 | 9 | 6 |
| Test, collected rows only (119) | 0.958 | 0.900 | 0.973 | 0.935 | 4 | 1 |

Selected because it had the highest validation F1 (0.942) among all candidates. On test, word/char
logistic regression reach 0.961 (3 messages more). We report this instead of switching after seeing test.

## Bot verdicts

| Verdict | Score | Validation (450 messages) |
| --- | --- | --- |
| scam | ≥ 0.50 (frozen model threshold) | 171 of 180 scams, 12 false alarms |
| suspicious | 0.35–0.50 | 6 more scams caught, 4 more false alarms |
| safe | < 0.35 | 3 validation scams remain here |

The 0.35 cut-off is the highest threshold where validation recall reaches 0.98
([`bot/tools/select_thresholds.py`](../bot/tools/select_thresholds.py)). Key words come from leave-one-token-out:
the bot removes each token and reports the ones whose removal lowers the scam score most.

## Key findings

1. **Synthetic data helps on real messages.** Trained on collected rows only, word LR scores F1 0.756
   on collected test messages; with the synthetic rows added it scores 0.895.
2. **Normalization does not raise F1 on this dataset.** Raw text scores 0.975 vs 0.961 with v2 for word LR.
   v2 is kept because it removes personal data, ignores amounts and links that scammers change, and
   handles spelling tricks that the test set barely contains.
3. **Simple models are strong here.** Logistic regression is within 0.002 F1 of the CNN. Deeper
   CNNs and a 2-layer MLP did worse (overfitting a small dataset).
4. **Errors are explainable.** Missed scams are mostly "I'm from the bank, send me the code" messages.
   False alarms include official warnings that quote scam vocabulary, and one message that is a
   mislabeled scam.

## Limitations

Two thirds of the data is synthetic. English scams and Uzbek Cyrillic are rare (Uzbek Cyrillic is out
of scope). Test was inspected during development. 11 doubtful labels were not re-checked. Next steps:
a new holdout of real messages, more English data, a second annotator.
