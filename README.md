# Divergence Meter: Detecting Scam Messages in Uzbek, Russian and English

Team **KURISUTINA**, Artificial Intelligence [202602-SOC4040], INHA University in Tashkent, Fall 2026.

People in Uzbekistan get fake bank alerts, fake prizes, fake job offers and phishing links by SMS
and Telegram, written in Uzbek Latin (several spellings), Russian and English, often mixed and
with look-alike characters (`Cl1ck`). English-only spam filters handle them poorly. Divergence Meter
is a Telegram bot. You forward it a message and it answers with a score from 0 to 1, a verdict
(**safe / suspicious / scam**) and the words that influenced the decision. The dataset, cleaning
pipeline and models are built by the team.

> **Status: prototype stage.** The bot runs on the v1 prototype model. Its results come from a small,
> already-inspected test split and are **not** a guarantee on new messages. See
> [report/prototype_report.md](report/prototype_report.md) for the current state and the plan.

## Team

| Member | ID | Responsibility |
| --- | --- | --- |
| Matvey Makovetskiy (leader) | U2310152 | Coordination, Telegram bot and integration, repository, README, submission |
| Damir Ismailov | U2310104 | Data collection and labeling, guidelines, dataset documentation and privacy |
| Takhir Kasimov | U2310135 | Normalization pipeline, grouped split, baseline, evaluation protocol |
| Malika Biynazova | U2310058 | Neural models, training, hyperparameters, inference bundle, error analysis |

## How it works

```
Telegram user
     │  message text
     ▼
bot/ (python-telegram-bot, runs locally, long polling)
     │  input checks: empty / emoji only / too long / photo → explained, never sent to model
     ▼
predict(text)  ──►  normalize v1  ──►  word TF-IDF + LR (×0.8)  ┐
                                  └─►  char TF-IDF + MLP (×0.2) ┴─► score ──► verdict
     │                                                     safe < 0.21 ≤ suspicious < 0.54 ≤ scam
     ▼
reply: Divergence 0.734512 · verdict · key words (from the word-LR part)
```

The model files are loaded **once at start-up** from `prototypes/malika_scam_detector_v1/checkpoints/`
and checked against the SHA-256 hashes in `ensemble.json`. If they are missing or do not match,
the bot does not start, so it never gives a made-up "safe". Both thresholds were chosen on
validation data: the scam threshold by the prototype, the suspicious threshold by
[`bot/tools/select_thresholds.py`](bot/tools/select_thresholds.py).

## Repository layout

| Path | Contents |
| --- | --- |
| [`bot/`](bot/) | Telegram bot: `divergence_bot/` package, tests, threshold tool |
| [`prototypes/`](prototypes/) | First versions from each member, kept unchanged as evidence ([README](prototypes/README.md)) |
| [`report/`](report/) | Prototype report and plan; final report and slides later |
| `data/` | Anonymized dataset versions (to be added; raw data is never committed) |
| `preprocessing/` | Unified versioned `normalize()` (planned, TZ T1) |
| `models/` | Final training code and model bundle (planned, TZ ML2) |
| `experiments/` | Experiment log and comparison tables (planned) |

## Run the bot

Requirements: Python 3.10+ (tested on 3.14), about 1 GB free disk space for PyTorch, a bot token
from [@BotFather](https://t.me/BotFather).

**1. Create a virtual environment and install dependencies** (from the repository root)

Windows (PowerShell):
```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --index-url https://download.pytorch.org/whl/cpu torch
.\.venv\Scripts\python.exe -m pip install -r bot\requirements.txt
```

Windows (Git Bash):
```bash
py -3 -m venv .venv
.venv/Scripts/python.exe -m pip install --index-url https://download.pytorch.org/whl/cpu torch
.venv/Scripts/python.exe -m pip install -r bot/requirements.txt
```

macOS / Linux:
```bash
python3 -m venv .venv
.venv/bin/python -m pip install torch          # on Linux add: --index-url https://download.pytorch.org/whl/cpu
.venv/bin/python -m pip install -r bot/requirements.txt
```

The first line installs the CPU-only PyTorch build, which is much smaller. The bot does not need a GPU.

**2. Set the token.** Copy `bot/.env.example` to `bot/.env` and set `BOT_TOKEN=...`.
`bot/.env` is git-ignored. A `BOT_TOKEN` environment variable also works and takes priority.

**3. Start** (from the `bot/` folder):

```bash
cd bot
../.venv/Scripts/python.exe -m divergence_bot     # Windows
../.venv/bin/python -m divergence_bot             # macOS / Linux
```

Wait for `Model ready: ...` and `Bot started`, then open the bot in Telegram and send `/start`.
Stop with `Ctrl+C`. The model is loaded from saved files, nothing is retrained.

| Setting (`bot/.env`) | Default | Meaning |
| --- | --- | --- |
| `BOT_TOKEN` | – | Telegram token (required) |
| `MODEL_BACKEND` | `prototype_v1` | `prototype_v1` = saved model; `mock` = random stub for development, every reply marked **MOCK**. Never use it in the demo |
| `MAX_CHARS` | `2000` | Longer messages are rejected with an explanation |
| `PREDICT_TIMEOUT_SECONDS` | `10` | No verdict is given if the model takes longer |

**Bot commands:** `/start`, `/help`, `/about` (model and limitations). Any text message is analysed.

**Privacy:** messages are processed locally and are not stored. Only the verdict, length and
latency are logged, never the text or the user. Links in messages are never opened, and replies
escape all Telegram markup.

## Tests

```bash
cd bot
../.venv/Scripts/python.exe -m pytest -q          # Windows (../.venv/bin/python on macOS/Linux)
```

38 tests: the verdict contract, input edge cases, escaping, "no verdict on model error or timeout",
"message text is never logged", and integration with the real checkpoints (UZ/RU/EN examples,
refusal to load tampered or missing weights). Integration tests are skipped if PyTorch is not installed.

## Data and privacy

Raw collected messages contain names and phone numbers and are **never committed**. They are
excluded by `.gitignore` (`data/raw/`, `*.xlsx`, `temp/`). Only anonymized versions are published.
Dataset versions, sources and the share of synthetic rows are documented in
[prototypes/README.md](prototypes/README.md#3-dataset-damir-withheld-until-anonymized).

## Reuse disclosure

| What | Where | How it is used |
| --- | --- | --- |
| scikit-learn | prototype models | TF-IDF features and logistic regression |
| PyTorch | prototype models | layers and training loop of MLP, CNN, LSTM variant (architectures written by the team) |
| python-telegram-bot | `bot/` | Telegram API client |
| Claude (AI assistant) | dataset v2, `bot/`, docs | generation of the synthetic rows 1,001–3,000 of dataset v2 (as recorded in that file); help with writing the bot code and documentation |

No external pretrained models or external datasets are used.

## Open decisions

- **Uzbek Cyrillic:** transliterate to Latin or declare out of scope. Not decided yet. The dataset
  has only 3 such messages.
- **Final dataset:** how synthetic v2 rows are used (train only? separate experiment?) and the size
  of the independent holdout.
- **Final deadline** and checkpoint dates.
