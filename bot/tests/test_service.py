"""The reply logic: errors never turn into a verdict, markup is escaped, text is not logged."""
import asyncio
import logging
import time

from divergence_bot import replies
from divergence_bot.contract import (EmptyAfterNormalization, Prediction, PredictorError,
                                     Thresholds)
from divergence_bot.service import analyze

SECRET = "Karta 8600 1234 5678 9012, kod 4455, Nodir"


class FakePredictor:
    model_id = "fake"
    description = "fake <model>"
    thresholds = Thresholds(0.21, 0.54)

    def __init__(self, behaviour):
        self.behaviour = behaviour

    def predict(self, text):
        return self.behaviour(text)


def run(predictor, text, timeout=5.0):
    return asyncio.run(analyze(text, predictor, max_chars=2000, timeout=timeout))


def ok(score, words=("<url>", "click")):
    return lambda text: Prediction(score=score, verdict=Thresholds(0.21, 0.54).verdict(score),
                                   top_words=words, model_id="fake")


def raise_(exc):
    def behaviour(text):
        raise exc
    return behaviour


def test_scam_reply_has_score_verdict_and_escaped_words():
    reply = run(FakePredictor(ok(0.734512)), "Click here")
    assert "0.734512" in reply
    assert "SCAM" in reply
    assert "&lt;url&gt;" in reply and "<url>" not in reply
    assert "MOCK" not in reply


def test_safe_reply_carries_disclaimer_and_no_key_words():
    reply = run(FakePredictor(ok(0.05, ("salom",))), "Salom")
    assert "SAFE" in reply and "not a guarantee" in reply
    assert "Key words" not in reply


def test_model_error_gives_no_verdict():
    for exc in (PredictorError("weights missing"), RuntimeError("boom")):
        reply = run(FakePredictor(raise_(exc)), "Click here")
        assert reply == replies.MODEL_ERROR
        assert "SAFE" not in reply


def test_timeout_gives_no_verdict():
    def slow(text):
        time.sleep(1)
        return ok(0.1)(text)
    assert run(FakePredictor(slow), "Click here", timeout=0.05) == replies.TIMEOUT


def test_empty_after_normalization():
    reply = run(FakePredictor(raise_(EmptyAfterNormalization())), "x")
    assert reply == replies.NOTHING_AFTER_NORMALIZATION


def test_bad_input_never_reaches_model():
    def must_not_be_called(text):
        raise AssertionError("model called")
    predictor = FakePredictor(must_not_be_called)
    assert "empty" in run(predictor, "   ")
    assert "no words" in run(predictor, "?!")
    assert "too long" in run(predictor, "a" * 2001)


def test_message_text_is_not_logged(caplog):
    caplog.set_level(logging.DEBUG)
    run(FakePredictor(ok(0.9)), SECRET)
    run(FakePredictor(raise_(PredictorError("model failed"))), SECRET)
    for fragment in ("8600", "4455", "Nodir"):
        assert fragment not in caplog.text


def test_mock_banner():
    mock_pred = Prediction(score=0.5, verdict="suspicious", top_words=(), model_id="mock",
                           mock=True)
    assert replies.prediction(mock_pred).startswith(replies.MOCK_BANNER)
