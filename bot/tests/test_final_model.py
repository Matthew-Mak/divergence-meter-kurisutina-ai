import json
import shutil

import pytest

pytest.importorskip("torch")
pytest.importorskip("sklearn")

from divergence_bot.config import (DEFAULT_MODELS_DIR, DEFAULT_NORMALIZER,  # noqa: E402
                                   DEFAULT_THRESHOLDS)
from divergence_bot.contract import (VERDICTS, EmptyAfterNormalization,  # noqa: E402
                                     PredictorError)
from divergence_bot.predictors.final import FinalPredictor  # noqa: E402

# Written by us for the tests, not taken from the dataset.
EXAMPLES = {
    "uz_scam": "Tabriklaymiz! Siz 10 000 000 so'm yutib oldingiz. Pulni olish uchun "
               "karta raqamingizni yuboring: http://bonus-uz.site",
    "ru_scam": "Ваша карта заблокирована! Срочно перейдите по ссылке и введите код из СМС: "
               "http://humo-uz.top",
    "en_scam": "Congratulations! You won a prize. Click the link to claim it now: "
               "http://claim-prize.xyz",
    "uz_otp": "Tasdiqlash kodi: 482913. Kodni hech kimga bermang.",
    "ru_bank": "Покупка: 45 000 сум, карта *1234. Баланс: 1 250 000 сум.",
}


@pytest.fixture(scope="module")
def predictor():
    return FinalPredictor(DEFAULT_MODELS_DIR, DEFAULT_NORMALIZER, DEFAULT_THRESHOLDS)


def test_uses_validation_thresholds(predictor):
    frozen = json.loads((DEFAULT_MODELS_DIR / "results/thresholds/selected_thresholds.json")
                        .read_text(encoding="utf-8"))
    assert predictor.thresholds.scam == frozen["models"]["char_cnn"]["threshold"]
    assert 0 < predictor.thresholds.suspicious < predictor.thresholds.scam
    assert predictor.model_id.startswith("char_cnn@")


@pytest.mark.parametrize("name", EXAMPLES)
def test_contract_on_examples(predictor, name):
    p = predictor.predict(EXAMPLES[name])
    assert 0.0 <= p.score <= 1.0
    assert p.verdict in VERDICTS
    assert p.verdict == predictor.thresholds.verdict(p.score)
    assert isinstance(p.top_words, tuple) and len(p.top_words) <= 5
    assert not p.mock


def test_same_text_same_result(predictor):
    a, b = predictor.predict(EXAMPLES["ru_scam"]), predictor.predict(EXAMPLES["ru_scam"])
    assert (a.score, a.top_words) == (b.score, b.top_words)


def test_obvious_scams_are_flagged_and_otp_is_safe(predictor):
    for name in ("uz_scam", "ru_scam", "en_scam"):
        assert predictor.predict(EXAMPLES[name]).verdict == "scam", name
    assert predictor.predict(EXAMPLES["uz_otp"]).verdict == "safe"


def test_whitespace_only(predictor):
    with pytest.raises(EmptyAfterNormalization):
        predictor.predict("   ")


def _copy_models(tmp_path):
    root = tmp_path / "models"
    shutil.copytree(DEFAULT_MODELS_DIR / "src", root / "src")
    shutil.copytree(DEFAULT_MODELS_DIR / "checkpoints", root / "checkpoints")
    shutil.copytree(DEFAULT_MODELS_DIR / "results" / "thresholds", root / "results" / "thresholds")
    return root


def test_tampered_checkpoint_refuses_to_load(tmp_path):
    root = _copy_models(tmp_path)
    (root / "checkpoints" / "char_cnn.joblib").write_bytes(b"not a model")
    with pytest.raises(PredictorError, match="hash"):
        FinalPredictor(root, DEFAULT_NORMALIZER, DEFAULT_THRESHOLDS)


def test_thresholds_for_another_checkpoint_refuse_to_load(tmp_path):
    data = json.loads(DEFAULT_THRESHOLDS.read_text(encoding="utf-8"))
    data["checkpoint_sha256"] = "0" * 64
    other = tmp_path / "final.json"
    other.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(PredictorError, match="different checkpoint"):
        FinalPredictor(DEFAULT_MODELS_DIR, DEFAULT_NORMALIZER, other)


def test_missing_model_refuses_to_load(tmp_path):
    with pytest.raises(PredictorError):
        FinalPredictor(tmp_path, DEFAULT_NORMALIZER, DEFAULT_THRESHOLDS)
