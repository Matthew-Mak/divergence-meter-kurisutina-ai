# Divergence Meter: Detecting Scam Messages in Uzbek, Russian and English

Team **KURISUTINA**, Artificial Intelligence [202602-SOC4040], INHA University in Tashkent, Fall 2026.

People in Uzbekistan get fake bank alerts, fake prizes, fake job offers and phishing links by SMS and
Telegram. The messages are written in Uzbek Latin (several spellings), Russian and English, often
mixed and with look-alike characters (`Cl1ck`), so English-only spam filters miss them.
**Divergence Meter** is a Telegram bot that runs on a laptop. You forward it a message and it answers
with a score from 0 to 1, a verdict (**safe / suspicious / scam**) and the words that pushed the score up.
The dataset, cleaning pipeline, models and bot were built by the team.

## Team

| Member | ID | Part of the project |
| --- | --- | --- |
| Matvey Makovetskiy (leader) | U2310152 | Coordination, Telegram bot and model integration, repository, README |
| Damir Ismailov | U2310104 | Data collection and labeling, labeling guidelines, dataset documentation |
| Takhir Kasimov | U2310135 | `normalize()` pipeline, similarity grouping and grouped split |
| Malika Biynazova | U2310058 | Five models (LR, MLP, CNN, LSTM variant), training, threshold and model selection, evaluation |

The team coordinated and exchanged files through a Telegram group; the team leader merged everyone's
work into this repository and made the commits. Each member presents and answers for their own part.

## How it works

```
 message ──► normalize() v2 ──► Character CNN ──► score ──► verdict ──► Telegram reply
 (Telegram)  preprocessing/     models/checkpoints/           safe       score, verdict,
             mask phones, cards, char_cnn.joblib       < 0.35 ≤ suspicious < 0.50 ≤ scam
             links, numbers; unify                            key words = tokens whose removal
             Uzbek spellings; fix Cl1ck                       lowers the score most
```

1. **Data** (`data/`): 3,000 labeled messages (1,000 collected by the team, 2,000 synthetic from
   templates), 18 scam types, hard legit cases (OTP codes, bank notifications, delivery, ads).
2. **Cleaning** (`preprocessing/`): 9-step `normalize()`. Messages are grouped by similarity
   *before* splitting so near-duplicates never end up in both train and test.
3. **Models** (`models/`): majority baseline, word and char TF-IDF + logistic regression, char TF-IDF + MLP,
   character CNN, sentence-state LSTM, and an LR+MLP ensemble. All trained by the team, and all
   choices made on validation.
4. **Bot** (`bot/`): loads the selected model once from saved files, never retrains, works offline
   except for the Telegram connection.

## Results (same 450-message test set for every row)

| Model | Val F1 | Test accuracy | Test F1 (scam) |
| --- | ---: | ---: | ---: |
| Majority class | 0.000 | 0.600 | 0.000 |
| Word TF-IDF + LR | 0.931 | 0.969 | 0.961 |
| Char TF-IDF + MLP | 0.914 | 0.949 | 0.934 |
| Sentence-state LSTM | 0.867 | 0.931 | 0.912 |
| LR + MLP ensemble | 0.940 | 0.967 | 0.959 |
| **Character CNN (selected)** | **0.942** | 0.967 | 0.959 |

The CNN was chosen because it has the best **validation** F1. On test it is tied with logistic
regression (3 messages out of 450). On collected (non-synthetic) test messages its F1 is 0.935.
The architecture search, preprocessing ablation, data-version comparison and error analysis are in
[experiments/README.md](experiments/README.md).

## Repository layout

| Path | Contents |
| --- | --- |
| [`bot/`](bot/) | Telegram bot (`divergence_bot/`), its tests and the threshold tool |
| [`data/`](data/dataset_card.md) | public dataset v2 (`text_norm` only), dataset card, labeling guidelines |
| [`preprocessing/`](preprocessing/README.md) | `normalize.py` with before/after examples |
| [`models/`](models/README.md) | training, selection, evaluation code, checkpoints, results, plots |
| [`experiments/`](experiments/README.md) | baseline, ablation, data versions, error analysis |
| [`tests/`](tests/) | normalization and split tests |
| [`report/`](report/final_results.md) | final results summary |
| [`prototypes/`](prototypes/README.md) | stage-1 versions from each member, kept as evidence |

## Run the demo

You need Python 3.10–3.14 (tested on 3.14; 3.15 pre-releases break pip and PyTorch), about 1 GB of disk space for PyTorch (CPU build), and a bot token from [@BotFather](https://t.me/BotFather).

**1. Install** (from the repository root)

Windows (PowerShell):
```powershell
py -3.14 -m venv .venv     # or -3.12 / -3.11 / -3.10, check with: py -0
.\.venv\Scripts\python.exe -m pip install --index-url https://download.pytorch.org/whl/cpu torch
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

macOS / Linux:
```bash
python3 -m venv .venv
.venv/bin/python -m pip install torch       # Linux: add --index-url https://download.pytorch.org/whl/cpu
.venv/bin/python -m pip install -r requirements.txt
```

**2. Token.** Copy `bot/.env.example` to `bot/.env` and set `BOT_TOKEN=...`. The `bot/.env` file is git-ignored.

**3. Start** (from `bot/`):
```bash
cd bot
../.venv/Scripts/python.exe -m divergence_bot     # Windows
../.venv/bin/python -m divergence_bot             # macOS / Linux
```
Wait for `Model ready: char_cnn (selected on validation) ...` and `Bot started`. Then send `/start`
to the bot in Telegram. Stop with `Ctrl+C`.

Commands: `/start`, `/help`, `/about` (model and limitations). Any text message is analysed.
Photos, voice, stickers, empty or emoji-only text and messages over 2,000 characters get a clear
explanation instead of a verdict. If the model files are missing or changed (SHA-256 check), the bot
refuses to start rather than answering "safe".

**Try:**
- `Tabriklaymiz! Siz 10 000 000 so'm yutib oldingiz. Karta raqamingizni yuboring: http://bonus-uz.site`: scam
- `Tasdiqlash kodi: 482913. Kodni hech kimga bermang.`: safe

The model is also available from the command line:
```bash
cd models && ../.venv/Scripts/python.exe main.py --mode predict --text "Kartangiz bloklandi!"
```

## Tests

```bash
.venv/Scripts/python.exe -m pytest -q tests bot/tests          # normalization, split, bot (73 tests)
cd models && ../.venv/Scripts/python.exe -m unittest discover -s tests   # training and results checks
```

On a fresh clone, run `models/main.py --mode prepare` once before the model tests. Checks that compare
the frozen results with the full private dataset are skipped automatically.

## Data and privacy

Raw messages contain real names, phone numbers and card numbers. They stay on the team's machines
(`data/raw/`, git-ignored) and are never committed. The public dataset has only the normalized text,
where phones, cards, links and numbers are masked. The bot does not store or log message text and
never opens links.

## Reuse disclosure

| What | Where | How it is used |
| --- | --- | --- |
| scikit-learn | `models/` | TF-IDF features and logistic regression |
| PyTorch | `models/` | layers and optimizer; MLP, CNN and LSTM-variant architectures and training loops are the team's |
| python-telegram-bot | `bot/` | Telegram API client |
| pandas, NumPy, matplotlib, python-docx | everywhere | data handling, plots, Word report |
| AI assistant | `data/`, code, docs | the 2,000 synthetic dataset rows were generated with an AI assistant from the team's templates; it also helped with parts of the code and documentation |

No pretrained models and no external datasets are used.

## Limitations and next steps

- Two thirds of the data is synthetic. The collected-message test F1 (0.935) is the honest estimate,
  and real-world accuracy may be lower.
- English scams (29 in total) and Uzbek Cyrillic (3) are rare. Uzbek Cyrillic is **out of scope**:
  the normalizer transliterates it, but we do not claim support.
- Weak spots found in error analysis: "send me the code" social engineering and official warnings that
  quote scam vocabulary. 11 doubtful labels flagged during labeling were not re-checked before training.
- The test split was inspected during development. A new holdout of real messages from different
  sources is the most important next step, followed by more English and Uzbek Cyrillic data and a
  second annotator.
