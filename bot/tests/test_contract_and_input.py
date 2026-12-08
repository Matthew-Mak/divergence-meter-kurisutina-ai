import pytest

from divergence_bot.contract import (SAFE, SCAM, SUSPICIOUS, Prediction, Thresholds)
from divergence_bot.input_checks import InputProblem, check_text
from divergence_bot.predictors.mock import MockPredictor


def test_thresholds_map_scores_to_verdicts():
    t = Thresholds(suspicious=0.21, scam=0.54)
    assert t.verdict(0.0) == SAFE
    assert t.verdict(0.2099) == SAFE
    assert t.verdict(0.21) == SUSPICIOUS
    assert t.verdict(0.5399) == SUSPICIOUS
    assert t.verdict(0.54) == SCAM
    assert t.verdict(1.0) == SCAM


@pytest.mark.parametrize("low, high", [(0.6, 0.5), (0.5, 0.5), (-0.1, 0.5), (0.2, 1.1)])
def test_thresholds_reject_bad_order(low, high):
    with pytest.raises(ValueError):
        Thresholds(suspicious=low, scam=high)


def test_prediction_validates_fields():
    with pytest.raises(ValueError):
        Prediction(score=1.5, verdict=SCAM, top_words=(), model_id="x")
    with pytest.raises(ValueError):
        Prediction(score=0.5, verdict="maybe", top_words=(), model_id="x")


def test_prediction_json_shape():
    p = Prediction(score=0.7345123, verdict=SCAM, top_words=("click", "<url>"), model_id="m")
    assert p.to_dict() == {"score": 0.734512, "verdict": "scam",
                           "top_words": ["click", "<url>"], "model_id": "m", "mock": False}


@pytest.mark.parametrize("text, problem", [
    (None, InputProblem.EMPTY),
    ("", InputProblem.EMPTY),
    ("   \n\t", InputProblem.EMPTY),
    ("!!! ??? ...", InputProblem.NO_LETTERS),
    ("\U0001F600\U0001F4B0\U0001F381", InputProblem.NO_LETTERS),
    ("a" * 2001, InputProblem.TOO_LONG),
])
def test_bad_input_is_detected(text, problem):
    assert check_text(text, max_chars=2000) is problem


@pytest.mark.parametrize("text", ["Kod: 1234", "Привет", "a" * 2000, "1234", "o'zbek \U0001F600"])
def test_good_input_passes(text):
    assert check_text(text, max_chars=2000) is None


def test_mock_is_labelled_and_deterministic():
    mock = MockPredictor()
    a, b = mock.predict("hello"), mock.predict("hello")
    assert a.mock and a.model_id == "mock"
    assert a.score == b.score
    assert a.verdict == mock.thresholds.verdict(a.score)
