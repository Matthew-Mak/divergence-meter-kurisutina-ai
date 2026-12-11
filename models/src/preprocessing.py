import importlib.util
import re
import unicodedata
from collections import Counter
from functools import lru_cache
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

URL = re.compile(r"(?:https?://|www\.)\S+|t\.me/\S+", re.IGNORECASE)
NUMBER = re.compile(r"(?<!\w)[+]?\d[\d\s().-]{4,}\d(?!\w)")
APOSTROPHES = str.maketrans(dict.fromkeys("ʻʼ‘’`", "'"))
WORD_TOKEN = re.compile(r"<url>|<num>|\w+|[^\w\s]")


def normalize(text):
    """Normalize apostrophes and mask links/numbers while retaining both scripts."""
    value = unicodedata.normalize("NFKC", text).lower().translate(APOSTROPHES)
    return " ".join(NUMBER.sub(" <num> ", URL.sub(" <url> ", value)).split())


@lru_cache(maxsize=1)
def _team_normalizer():
    path = Path(__file__).resolve().parents[2] / "preprocessing" / "normalize.py"
    spec = importlib.util.spec_from_file_location("team_normalize", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def normalize_v2(text):
    """Takhir's normalizer, the one that produced text_norm for training."""
    return _team_normalizer().normalize(text)


def make_tfidf(config):
    return TfidfVectorizer(
        analyzer=config["analyzer"], ngram_range=config["ngram_range"],
        min_df=config["min_df"], max_features=config["max_features"],
        sublinear_tf=config["sublinear_tf"], lowercase=False, dtype=np.float32,
    )


def tokenize(text, level):
    return list(text) if level == "char" else WORD_TOKEN.findall(text)


def build_vocabulary(texts, level):
    counts = Counter(token for text in texts for token in tokenize(text, level))
    ordered = sorted(counts, key=lambda token: (-counts[token], token))
    if level == "word":
        ordered = [token for token in ordered if counts[token] >= 2][:29998]
    # Padding and unknown tokens use IDs 0 and 1 respectively.
    return {token: index for index, token in enumerate(ordered, start=2)}


def encode_sequences(texts, vocabulary, level, max_length):
    sequences = np.zeros((len(texts), max_length), dtype=np.int64)
    for index, text in enumerate(texts):
        tokens = tokenize(text, level)[:max_length]
        sequences[index, :len(tokens)] = [vocabulary.get(token, 1) for token in tokens]
    return sequences
