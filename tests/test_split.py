import json
from pathlib import Path

import pandas as pd

V2 = Path(__file__).resolve().parents[1] / "data" / "v2"
SPLITS = ("train", "validation", "test")


def load(name):
    return pd.read_csv(V2 / f"{name}.csv", dtype=str, keep_default_na=False)


def test_split_files_equal_all_rows():
    all_rows = load("all_rows")
    combined = pd.concat([load(s) for s in SPLITS]).sort_values("id", key=lambda c: c.astype(int))
    assert list(combined.id) == list(all_rows.sort_values("id", key=lambda c: c.astype(int)).id)
    for name in SPLITS:
        assert set(load(name).split) == {name}


def test_no_group_or_text_crosses_splits():
    frame = load("all_rows")
    for key in ("group_id", "text_norm"):
        assert frame.groupby(key).split.nunique().max() == 1, key


def test_counts_match_manifest():
    manifest = json.loads((V2 / "manifest.json").read_text(encoding="utf-8"))
    for name in SPLITS:
        part = load(name)
        expected = manifest["splits"][name]
        assert len(part) == expected["rows"]
        assert part.group_id.nunique() == expected["groups"]
        assert (part.label == "1").sum() == expected["scam"]


def test_no_raw_text_or_phone_numbers_in_public_copy():
    frame = load("all_rows")
    assert "text_raw" not in frame.columns
    assert not frame.text_norm.str.contains(r"\+998|\b\d{4}[ -]?\d{4}[ -]?\d{4}[ -]?\d{4}\b").any()


def test_inverse_group_weights():
    frame = load("all_rows")
    sizes = frame.groupby("group_id").id.transform("size")
    assert (frame.group_size.astype(int) == sizes).all()
    assert ((frame.weight.astype(float) - 1 / sizes).abs() < 1e-5).all()
