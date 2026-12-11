# Dataset card: Divergence Meter SMS v2

Owner: Damir Ismailov (U2310104). Normalization and split: Takhir Kasimov (U2310135).

## Summary

| | |
| --- | --- |
| Messages | 3,000 (1,200 scam / 1,800 normal, 40 / 60 %) |
| Collected messages | 1,000 (rows 1–1,000, `source = unknown`), collected and labeled by the team. The origin of each individual row was not recorded, so it is marked `unknown` rather than guessed |
| Synthetic messages | 2,000 (rows 1,001–3,000, `source = synthetic`), generated from templates written after the collected rows; amounts, numbers, links and names are made up |
| Unique normalized texts | 1,404 (many messages repeat one template) |
| Similarity groups | 935 (exact duplicates + near duplicates, cosine ≥ 0.90) |
| Languages | Russian Cyrillic 1,177 · Uzbek Latin 1,162 · English 417 · Russian in Latin letters 138 · mixed uz/ru 95 · Uzbek Cyrillic 3 · unknown 8 |
| Split | train 2,100 / validation 450 / test 450 (70/15/15, seed 42), grouped: no group or identical text appears in two splits |

## Files

| File | Contents |
| --- | --- |
| `v2/all_rows.csv` | every row with its split |
| `v2/train.csv`, `v2/validation.csv`, `v2/test.csv` | the fixed splits |
| `v2/groups_review.csv` | similarity groups with the reason they were merged, for manual review |
| `v2/manifest.json` | normalizer version, seed, ratios, per-split counts and SHA-256 of the split files |
| `v2/validation_report.json` | input checks: 0 rejected rows, 0 label conflicts, 0 groups across splits |

Public copies have **no `text_raw` column**: raw messages contain real phone and card numbers
(347 and 24 rows) and first names. The raw spreadsheet and the full CSVs stay on the team's machines
in `data/raw/` (git-ignored). The models only use `text_norm`, so the public copy holds every model input.
Because the column was removed, the `output_sha256` values in `manifest.json` describe the full private files.

## Columns

| Column | Meaning |
| --- | --- |
| `id` | row id (same as in the source spreadsheet) |
| `text_norm` | message after `preprocessing/normalize.py` (phones, cards, links, numbers, dates masked) |
| `label` | 1 = scam, 0 = normal |
| `scam_type` | one of 18 scam types (empty for normal) |
| `source` | `unknown` (collected) or `synthetic` |
| `language` | `uz_latn`, `uz_cyrl`, `ru_cyrl`, `ru_latn`, `en`, `mixed_uz_ru`, `unknown` |
| `template_id` | id of the normalized template (1,099 templates) |
| `group_id`, `group_size` | similarity group used for the split |
| `weight` | 1 / group_size, used so that one big template does not dominate training |
| `lookalikes_found` | 1 if look-alike characters were fixed (3 rows) |
| `split` | train / validation / test |

## Scam types

bank_phishing 205 · prize_lottery_giveaway 172 · fake_government_payout_refund 157 · malware_apk 111 ·
job_scam 82 · investment_crypto_betting 72 · fines_debt_court 66 · otp_social_engineering 49 ·
impersonation_money_request 47 · vote_link 39 · fake_sale_or_rental 33 · account_takeover_social 33 ·
fake_marketplace_payment 32 · parcel_customs_fee 31 · card_rent_mule 25 · loan_scam 22 ·
telecom_debt_fake 12 · utility_debt_fake 12

Normal messages include the hard cases on purpose: OTP codes (387), bank card notifications (346),
telecom service messages (167), delivery updates (162), ads and paid subscriptions (169).

## How labels were made

- Rows 1–1,000: the label comes from the team's manual `scam` column (yes / empty) and was not changed.
- Rows 1,001–3,000: the label is given by the template that generated the row.
- `scam_type`, `language`, `template_id` and the other metadata were filled in by text rules
  (regular expressions), not by hand. Rules: [labeling_guidelines.md](labeling_guidelines.md).
- 11 collected rows were flagged `needs_review` (7 normal rows that look like scams, 4 duplicates).
  Their labels were **not** changed before training. One of them (id 195, "passive income for renting
  out your bank card") is now one of the CNN's test "false positives": the model is right and the label is wrong.

## Known limitations

- Two thirds of the data is synthetic. Test F1 of the final model is 0.965 on synthetic rows and
  0.935 on collected rows. The collected-row number is the more honest estimate.
- Few English scams (29) and almost no Uzbek Cyrillic (3), so quality in these slices is weak.
  Uzbek Cyrillic is **out of scope**. The normalizer transliterates it to Latin, but there is too
  little data to claim support.
- The test split was inspected during model development, so it is not a fully independent holdout.
