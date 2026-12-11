# Preprocessing: `normalize()`

Owner: Takhir Kasimov (U2310135). One function used everywhere: it produced `text_norm` for training
(`data/v2`), and the bot and `models/main.py --mode predict` call the same file at inference.

```python
from normalize import normalize        # or load preprocessing/normalize.py by path
normalize("Cl1ck: http://payme-bonus.site")   # -> 'click: <URL>'
```

```bash
python preprocessing/normalize.py --demo "message"    # prints the text after every step
python preprocessing/normalize.py in.xlsx out.xlsx    # normalizes a spreadsheet (column P)
```

## Steps (order matters)

| # | Step | What it does |
| --- | --- | --- |
| 1 | `app_hash` | masks Android SMS app hashes (11-char codes) as `<HASH>` before lower-casing |
| 2 | `unicode` | removes every apostrophe variant (`oʻ o' o‘ o’` → `o`) and zero-width characters, NFKC, small caps → letters, one style of quotes/dashes, lower case |
| 3 | `uzbek_latin` | new-alphabet letters to plain Latin (`ş`→`sh`, `ç`→`ch`, `ğ`→`g`, `ñ`→`ng`) |
| 4 | `script_mix` | a word that mixes Latin and Cyrillic look-alike letters is converted to the alphabet it uses more (`кoд` → `код`); pure words are untouched |
| 5 | `mask` | `<URL>`, `<USER>`, `<USSD>`, `<CARD>`, `<PHONE>`, `<DATE>`, `<TIME>`, `<CODE>`, `<NUM>`, most specific first |
| 6 | `digits_in_words` | digits used as letters, only between Latin letters (`cl1ck`→`click`, `5000som` stays) |
| 7 | `translit` | Cyrillic → Latin, so Russian and Uzbek Cyrillic share features with Latin text |
| 8 | `emoji` | emoji runs → `<EMOJI>` (kept as a signal, not deleted) |
| 9 | `cleanup` | long letter repeats (`tezzzzda`→`tezzda`) and spaces |

Masking happens before digit fixing so phone numbers and amounts are never turned into letters.

## Before / after (made-up messages)

| Before | After |
| --- | --- |
| `Tabriklaymiz! Siz 5 000 000 soʻm yutdingiz. Cl1ck: http://payme-bonus.site` | `tabriklaymiz! siz <NUM> som yutdingiz. click: <URL>` |
| `Ваша карта 8600 1234 5678 9012 заблокирована. Позвоните +998 90 123 45 67` | `vasha karta <CARD> zablokirovana. pozvonite <PHONE>` |
| `O‘zbekiston, oʻzbek, o'zbek va ozbek - bir xil so'z` | `ozbekiston, ozbek, ozbek va ozbek - bir xil soz` |
| `Your parcel is waiting. Pay 2.99 USD at www.post-uz.top before 12.03.2026 18:30` | `your parcel is waiting. pay <NUM> usd at <URL> before <DATE> <TIME>` |
| `Payme: karta *4938, 150.000 so'm, 14:05` | `payme: karta <CARD> , <NUM> som, <TIME>` |
| `Bonus 🎁🎁🎁 olish uchun @bonus_uzbot ga yozing!!!` | `bonus <EMOJI> olish uchun <USER> ga yozing!!` |
| `Срочно! Выиграли приз, перейдите t.me/priz_uz_bot` | `srochno! viigrali priz, pereydite <URL>` |
| `Ваш кoд: 1234` (Latin `o` inside a Cyrillic word) | `vash kod: <NUM>` |
| `USSD: balansni bilish uchun *100# tering` | `ussd: balansni bilish uchun <USSD> tering` |
| `Tezzzzda javob bering` | `tezzda javob bering` |

All rows are checked in `tests/test_normalization.py`.

## Versions

- **v2.0.0**: produced `data/v2/text_norm` (`manifest.json`).
- **v2.0.1** (this file): the same output on all 3,000 dataset rows (checked by test) plus two fixes.
  1. Mask tokens stay upper case, so `normalize(normalize(x)) == normalize(x)`. Before, 2,772 of
     3,000 rows changed on a second pass (`<NUM>` → `<num>`).
  2. Long decimals such as `56846.785748` are masked as one `<NUM>`. Before, `<NUM> 748` was left.
     This affected 1 row.

The earlier minimal normalizer (v1) lives in `models/src/preprocessing.py` and was used only by the
stage-1 prototype. Raw vs v1 vs v2 is compared in [experiments](../experiments/README.md).
