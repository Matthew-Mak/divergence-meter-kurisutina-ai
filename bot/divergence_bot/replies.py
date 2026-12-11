# Replies are Telegram HTML: every dynamic value must go through escape().
from __future__ import annotations

from html import escape

from .contract import SAFE, SCAM, SUSPICIOUS, Prediction, Predictor
from .input_checks import InputProblem

VERDICT_LABEL = {
    SAFE: "\U0001F7E2 SAFE",            # green circle
    SUSPICIOUS: "\U0001F7E1 SUSPICIOUS",  # yellow circle
    SCAM: "\U0001F534 SCAM",            # red circle
}

MOCK_BANNER = "⚠️ <b>MOCK MODE</b>: random stub, not a real prediction.\n\n"

DISCLAIMER = ("<i>The score is the model's probability, not a guarantee. "
              "Never share card numbers or SMS codes, whatever the verdict.</i>")


def start(predictor: Predictor) -> str:
    text = (
        "<b>Divergence Meter</b>\n"
        "Send me (or forward) a suspicious SMS or Telegram message in Uzbek, Russian or "
        "English. I will reply with a score from 0 to 1, a verdict "
        "(safe / suspicious / scam) and the words that influenced it.\n\n"
        "Messages are analysed on this computer only: they are not stored, not logged "
        "and not sent to other services. Links inside them are never opened.\n\n"
        "/help - how to use  /about - model and limitations"
    )
    return (MOCK_BANNER if predictor.model_id == "mock" else "") + text


def help_text(max_chars: int) -> str:
    return (
        "Paste or forward the message text. Limits: text only (no photos, voice or files), "
        f"up to {max_chars} characters.\n\n"
        "<b>Verdicts</b>\n"
        f"{VERDICT_LABEL[SCAM]} - looks like a scam\n"
        f"{VERDICT_LABEL[SUSPICIOUS]} - some scam signs, check carefully\n"
        f"{VERDICT_LABEL[SAFE]} - no scam pattern found (not a guarantee)"
    )


def about(predictor: Predictor) -> str:
    return (
        f"<b>Model:</b> {escape(predictor.description)}\n"
        f"<b>ID:</b> <code>{escape(predictor.model_id)}</code>\n\n"
        "<b>Limitations:</b> trained on 3,000 messages (1,000 collected, 2,000 synthetic "
        "template-based). Test F1 was 0.959 overall and 0.935 on collected messages; "
        "real-world accuracy can be lower. Key words show which words, when removed, "
        "lower the score the most."
    )


def prediction(p: Prediction) -> str:
    words = ", ".join(f"<code>{escape(w)}</code>" for w in p.top_words)
    key_words = f"<b>Key words:</b> {words}\n" if words and p.verdict != SAFE else ""
    text = (
        f"<b>Divergence:</b> <code>{p.score:.6f}</code>\n"
        f"<b>Verdict:</b> {VERDICT_LABEL[p.verdict]}\n"
        f"{key_words}\n"
        f"{DISCLAIMER}"
    )
    return (MOCK_BANNER if p.mock else "") + text


INPUT_PROBLEM = {
    InputProblem.EMPTY: "The message is empty. Send the text you want to check.",
    InputProblem.NO_LETTERS: ("There are no words to analyse (only punctuation, emoji or "
                              "spaces). Send the message text."),
}


def input_problem(problem: InputProblem, max_chars: int) -> str:
    if problem is InputProblem.TOO_LONG:
        return (f"The message is too long (max {max_chars} characters). "
                "Send the part that looks suspicious.")
    return INPUT_PROBLEM[problem]


NOT_TEXT = ("I can only check text. Please paste or forward the message as text "
            "(photos, voice, stickers and files are not analysed).")
UNKNOWN_COMMAND = "Unknown command. Use /start, /help or /about."
NOTHING_AFTER_NORMALIZATION = ("After cleaning, nothing usable was left in this message. "
                               "Send a longer text.")
MODEL_ERROR = ("The model could not analyse this message, so there is no verdict. "
               "Please try again later.")
TIMEOUT = "The model took too long to answer, so there is no verdict. Please try again."
