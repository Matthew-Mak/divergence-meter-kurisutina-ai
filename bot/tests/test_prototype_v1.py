"""Integration test against the real prototype v1 checkpoints (skipped without torch/sklearn)."""
import json
import shutil

import pytest

pytest.importorskip("torch")
pytest.importorskip("sklearn")

from divergence_bot.config import DEFAULT_PROTOTYPE_DIR, DEFAULT_THRESHOLDS  # noqa: E402
from divergence_bot.contract import (VERDICTS, EmptyAfterNormalization,  # noqa: E402
                                     PredictorError)
from divergence_bot.predictors.prototype_v1 import PrototypeV1Predictor  # noqa: E402

# Hand-written examples (not from the dataset), one obvious case per language.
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
    return PrototypeV1Predictor(DEFAULT_PROTOTYPE_DIR, DEFAULT_THRESHOLDS)


def test_loads_validation_thresholds(predictor):
    assert predictor.thresholds.scam == 0.54
    assert 0 < predictor.thresholds.suspicious < 0.54


@pytest.mark.parametrize("name", EXAMPLES)
def test_contract_on_examples(predictor, name):
    p = predictor.predict(EXAMPLES[name])
    assert 0.0 <= p.score <= 1.0
    assert p.verdict in VERDICTS
    assert p.verdict == predictor.thresholds.verdict(p.score)
    assert isinstance(p.top_words, tuple) and len(p.top_words) <= 5
    assert not p.mock


def test_same_text_same_score(predictor):
    text = EXAMPLES["ru_scam"]
    assert predictor.predict(text).score == predictor.predict(text).score


def test_obvious_scams_score_higher_than_otp(predictor):
    otp = predictor.predict(EXAMPLES["uz_otp"]).score
    for name in ("uz_scam", "ru_scam", "en_scam"):
        assert predictor.predict(EXAMPLES[name]).score > otp


def test_whitespace_only_after_normalization(predictor):
    with pytest.raises(EmptyAfterNormalization):
        predictor.predict("   ")


def test_tampered_checkpoint_refuses_to_load(tmp_path):
    root = tmp_path / "proto"
    shutil.copytree(DEFAULT_PROTOTYPE_DIR / "src", root / "src")
    shutil.copytree(DEFAULT_PROTOTYPE_DIR / "checkpoints", root / "checkpoints")
    spec_path = root / "checkpoints" / "ensemble.json"
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    spec["checkpoint_sha256"]["word_tfidf_lr"] = "0" * 64
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    with pytest.raises(PredictorError, match="hash"):
        PrototypeV1Predictor(root, DEFAULT_THRESHOLDS)


def test_missing_checkpoints_refuse_to_load(tmp_path):
    with pytest.raises(PredictorError):
        PrototypeV1Predictor(tmp_path, DEFAULT_THRESHOLDS)
