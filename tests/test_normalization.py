import importlib.util
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("normalize", ROOT / "preprocessing" / "normalize.py")
norm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(norm)

# Made-up messages; the expected outputs are the before/after table in preprocessing/README.md.
EXAMPLES = [
    ("Tabriklaymiz! Siz 5 000 000 soʻm yutdingiz. Cl1ck: http://payme-bonus.site",
     "tabriklaymiz! siz <NUM> som yutdingiz. click: <URL>"),
    ("Ваша карта 8600 1234 5678 9012 заблокирована. Позвоните +998 90 123 45 67",
     "vasha karta <CARD> zablokirovana. pozvonite <PHONE>"),
    ("O‘zbekiston, oʻzbek, o'zbek va ozbek - bir xil so'z",
     "ozbekiston, ozbek, ozbek va ozbek - bir xil soz"),
    ("Kodni hech kimga bermang: 482913", "kodni hech kimga bermang: <NUM>"),
    ("Your parcel is waiting. Pay 2.99 USD at www.post-uz.top before 12.03.2026 18:30",
     "your parcel is waiting. pay <NUM> usd at <URL> before <DATE> <TIME>"),
    ("Payme: karta *4938, 150.000 so'm, 14:05", "payme: karta <CARD> , <NUM> som, <TIME>"),
    ("Bonus 🎁🎁🎁 olish uchun @bonus_uzbot ga yozing!!!",
     "bonus <EMOJI> olish uchun <USER> ga yozing!!"),
    ("Tezzzzda javob bering", "tezzda javob bering"),
    ("Срочно! Выиграли приз, перейдите t.me/priz_uz_bot", "srochno! viigrali priz, pereydite <URL>"),
    ("Ваш кoд: 1234", "vash kod: <NUM>"),
    ("USSD: balansni bilish uchun *100# tering", "ussd: balansni bilish uchun <USSD> tering"),
    ("Pul tushdi: 56846.785748 so'm", "pul tushdi: <NUM> som"),
]


@pytest.mark.parametrize("raw, expected", EXAMPLES)
def test_before_after(raw, expected):
    assert norm.normalize(raw) == expected


@pytest.mark.parametrize("raw, _", EXAMPLES)
def test_idempotent(raw, _):
    once = norm.normalize(raw)
    assert norm.normalize(once) == once


def test_idempotent_on_whole_dataset():
    texts = pd.read_csv(ROOT / "data" / "v2" / "all_rows.csv", dtype=str,
                        keep_default_na=False).text_norm
    assert texts.map(norm.normalize).eq(texts).all()


def test_matches_training_text_norm_when_raw_copy_exists():
    private = ROOT / "data" / "raw" / "v2" / "all_rows.csv"
    if not private.exists():
        pytest.skip("raw text is only on the team's machines")
    frame = pd.read_csv(private, dtype=str, keep_default_na=False)
    assert frame.text_raw.map(norm.normalize).eq(frame.text_norm).all()


def test_steps_one_by_one():
    assert norm.unicode_step("Oʻzbek​cha «TEST»") == 'ozbekcha "test"'
    assert norm.uzbek_latin_step("şahar") == "shahar"
    assert norm.digits_step("cl1ck b0nus 5000som") == "click bonus 5000som"
    assert norm.translit_step("ўзбек") == "ozbek"
    assert norm.emoji_step("hi 😀").split() == ["hi", "<EMOJI>"]
    assert norm.cleanup_step("  tezzzzda   bering ") == "tezzda bering"
    assert "<URL>" in norm.mask_step("see https://example.uz now")


def test_amounts_and_phones_are_not_letters():
    assert norm.normalize("5000 so'm") == "<NUM> som"
    assert "<PHONE>" in norm.normalize("+998 90 123 45 67")


def test_options_and_non_string_input():
    assert norm.normalize(None) == ""
    assert "https" in norm.normalize("https://example.uz", mask=False)
    assert "карта" in norm.normalize("карта", translit=False)
