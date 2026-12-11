"""
normalize.py

Cleans a message so every model sees the same kind of text.

Main use: put AI_spreadsheet_KURISUTINA.xlsx (or .csv) in the same folder
and run
    python normalize.py
It writes AI_spreadsheet_KURISUTINA_output.xlsx:
    column A  = the original message
    column P  = the normalized message (output)
    column Q  = a short check note
    columns B-O = the other columns of your file (id, scam, ...)
Every row stays in the same place. Duplicates are marked, not deleted.

In code (for example in the Telegram bot):
    from normalize import normalize
    clean = normalize(message)

Other options:
    python normalize.py in.xlsx out.xlsx [--no-mask] [--no-translit]
    python normalize.py --demo "message"     (result of every step)
"""

import csv
import os
import re
import sys
import unicodedata

# v2.0.0 produced data/v2 text_norm; v2.0.1 gives the same output on all 3,000 rows
# and is idempotent (mask tokens stay upper case, long decimals are masked whole).
NORMALIZER_VERSION = "v2.0.1"

# Settings: change them here if your file is different.
INPUT_FILES = ("AI_spreadsheet_KURISUTINA.xlsx",
               "AI_spreadsheet_KURISUTINA.csv")  # the first one found is used
OUTPUT_FILE = "AI_spreadsheet_KURISUTINA_output.xlsx"  # .csv also works
OUTPUT_COLUMN = "P"                        # column of the normalized text
SHEET_NAME = None                          # None = first sheet of the xlsx
TEXT_COLUMNS = ("text_raw", "text", "message", "sms")  # first one found is used
LABEL_COLUMNS = ("scam", "label")  # optional, used to find label conflicts

# Step 1: unicode

# All kinds of apostrophes (o', g', ta'lim). We delete them, so
# o'zbek, oʻzbek and ozbek become the same word.
APOSTROPHES = "'`´ʻʼʹʽˈ‘’‛′‵"

# Invisible characters. Scammers put them inside words to fool filters.
ZERO_WIDTH = "\u200b\u200c\u200d\u200e\u200f\u2060\ufeff\u00ad"

DROP_TABLE = {ord(c): None for c in APOSTROPHES + ZERO_WIDTH}
# "№7" -> "nomer 7". Without this, NFKC would glue it as "no7".
DROP_TABLE[ord("№")] = " nomer "


# Fancy letters that NFKC does not change (small capitals, used to hide words).
SMALL_CAPS = str.maketrans({
    "ᴀ": "a", "ʙ": "b", "ᴄ": "c", "ᴅ": "d", "ᴇ": "e", "ꜰ": "f", "ɢ": "g",
    "ʜ": "h", "ɪ": "i", "ᴊ": "j", "ᴋ": "k", "ʟ": "l", "ᴍ": "m", "ɴ": "n",
    "ᴏ": "o", "ᴘ": "p", "ꞯ": "q", "ʀ": "r", "ꜱ": "s", "ᴛ": "t", "ᴜ": "u",
    "ᴠ": "v", "ᴡ": "w", "ʏ": "y", "ᴢ": "z",
})

# One style of quotes and dashes.
PUNCT = str.maketrans({
    "«": '"', "»": '"', "“": '"', "”": '"', "„": '"', "‟": '"',
    "—": "-", "–": "-", "‑": "-", "−": "-", "―": "-",
})

# Android SMS apps add a random 11-character code at the end of a message,
# like "VcgtX3GOfRE" or "vWKgjqdyHtC". It must be found before lower case.
# It is optional (mask=True).
HASH_RE = re.compile(r"(?<![\w+/])[A-Za-z0-9+/]{11}(?![\w+/])")


def _looks_like_hash(word):
    if not (re.search("[A-Z]", word) and re.search("[a-z]", word)):
        return False
    if re.search(r"[\d+]", word):
        return True
    # Only letters: the case must change often (PlayStation has 3 changes).
    letters = re.sub(r"[^A-Za-z]", "", word)
    changes = sum(a.isupper() != b.isupper() for a, b in zip(letters, letters[1:]))
    return changes >= 4


def app_hash_step(t):
    return HASH_RE.sub(lambda m: " <HASH> " if _looks_like_hash(m.group()) else m.group(), t)


MASK_TOKEN_RE = re.compile(r"<(?:hash|url|user|ussd|card|phone|date|time|code|num|emoji)>")


def unicode_step(t):
    # Delete apostrophes before NFKC, because NFKC breaks the ´ symbol.
    t = t.translate(DROP_TABLE)
    # NFKC joins letter + accent into one symbol and turns fancy symbols
    # (full-width letters, ™) into normal ones.
    t = unicodedata.normalize("NFKC", t)
    t = t.translate(SMALL_CAPS).translate(PUNCT)
    return MASK_TOKEN_RE.sub(lambda m: m.group().upper(), t.lower())


# Step 2: new Uzbek alphabet -> plain Latin

# Check the exact letters of the new alphabet in the official document.
# To support a new letter, add one line here.
UZ_LETTERS = str.maketrans({
    "ó": "o", "ō": "o",
    "ǵ": "g", "ğ": "g",
    "ş": "sh", "ś": "sh", "š": "sh",
    "ç": "ch", "ć": "ch", "č": "ch",
    "ñ": "ng", "ŋ": "ng",
    "ı": "i",
})


def strip_latin_accents(t):
    # ò -> o, ü -> u, é -> e. Only Latin letters, so Cyrillic й and ё stay.
    out = []
    for c in t:
        if ord(c) > 127 and unicodedata.name(c, "").startswith("LATIN"):
            c = "".join(x for x in unicodedata.normalize("NFD", c)
                        if unicodedata.category(x) != "Mn")
        out.append(c)
    return "".join(out)


def uzbek_latin_step(t):
    t = strip_latin_accents(t.translate(UZ_LETTERS))
    # Remove leftover accent marks (category Mn).
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


# Step 3: look-alike letters from another alphabet

# Cyrillic "с" looks like Latin "c". Scammers write "сlick" to avoid filters.
# If one word has both alphabets, we convert it to the alphabet used more.
CYR2LAT = {"а": "a", "в": "b", "е": "e", "к": "k", "м": "m", "н": "h",
           "о": "o", "р": "p", "с": "c", "т": "t", "х": "x", "у": "y",
           "і": "i"}
LAT2CYR = {v: k for k, v in CYR2LAT.items() if v != "i"}
CYR_EXTRA = "ёіїєўқғҳ"


def fix_word(word):
    lat = sum("a" <= c <= "z" for c in word)
    cyr = sum(("а" <= c <= "я") or c in CYR_EXTRA for c in word)
    if lat and cyr and lat != cyr:
        table = CYR2LAT if lat > cyr else LAT2CYR
        word = "".join(table.get(c, c) for c in word)
    return word


def script_mix_step(t):
    # Check each part separately: "мин/SMS" has two parts, "P2P-арбитражу" too.
    return re.sub(r"[^\W_]+", lambda m: fix_word(m.group()), t)


# Step 4: mask links, phones, cards, numbers (optional)

# Each link or number is different, so the model cannot learn it.
# The fact that a link exists is useful, so we keep it as a token.
TLDS = ("com|net|org|uz|ru|me|ly|top|xyz|info|site|online|click|link|cc|tk|"
        "ml|ga|cf|gq|icu|club|shop|store|live|app|io|co|biz|vip|cfd|sbs|"
        "work|pw")

URL_RE = re.compile(
    r"(?:https?://|www\.)\S*[^\s.,;:!?)\]\"']"   # do not take the final . or ,
    r"|\b(?:[a-z0-9-]+\.)+(?:" + TLDS + r")\b(?:/[^\s]*[^\s.,;:!?)\]\"'])?"
)
USER_RE = re.compile(r"(?<!\w)@[a-z0-9_]{4,}")
CARD_RE = re.compile(r"(?<!\d)(?:\d{4}[\s\-]?){3}\d{4}(?!\d)")
# Hidden card: 9999****8888, ***4938, 8600 **** **** 1234
MASKED_CARD_RE = re.compile(
    r"(?<![\d*])(?:\d{4}[\s\-]?)?(?:\*{2,4}[\s\-]?)+\d{2,4}(?!\d)")
SINGLE_STAR_CARD_RE = re.compile(r"(?<![\w*])\*\d{4}(?!\d)")   # *4938
# USSD code: *115#, *100*1#
USSD_RE = re.compile(r"(?<![\w*])\*\d{1,4}(?:\*\w+)*#")
# Full dates: 03.06.2025, 11.11.26, 2026-11-24. Times: 14:27, 14:27:05
DATE_RE = re.compile(
    r"(?<!\d)\d{1,2}[./-]\d{1,2}[./-]\d{2,4}(?!\d)|(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)")
TIME_RE = re.compile(r"(?<!\d)\d{1,2}:\d{2}(?::\d{2})?(?!\d)")
# Time with a dot (8.00) looks like a price (2.99). We use it only after
# a time word (с, до, в, soat, from ...) or before one (dan, gacha, часов ...).
_HM = r"(?:[01]?\d|2[0-3])\.[0-5]\d(?![\d.])"
DOT_TIME_BEFORE_RE = re.compile(
    r"(?<![\w.])(с|до|в|к|s|do|v|k|soat|at|from|to|until)(\s+)(?<![\d.])" + _HM)
DOT_TIME_AFTER_RE = re.compile(
    r"(?<![\d.])" + _HM + r"(?=\s*(?:dan|gacha|da|chasov|chasa|soat|часов|часа|час)\b)")
# Date with a month name: 27 октября, 24 noyabrya 2026 g., 1 mart
_MONTHS = (
    "января|февраля|марта|апреля|мая|июня|июля|августа|сентября|октября|ноября|декабря|"
    "yanvarya|fevralya|marta|aprelya|maya|iyunya|iyulya|avgusta|sentyabrya|oktyabrya|"
    "noyabrya|dekabrya|yanvar|fevral|mart|aprel|may|iyun|iyul|avgust|sentabr|sentyabr|"
    "oktabr|oktyabr|noyabr|dekabr|january|february|march|april|june|july|august|"
    "september|october|november|december")
DATE_WORD_RE = re.compile(
    r"(?<!\d)\d{1,2}\s+(?:" + _MONTHS + r")(?:dan|gacha|da|ga)?\b"
    r"(?:\s+\d{4}(?:\s*(?:g|г)\b\.?)?)?")
# Long tracking or order codes: UZ84920144CN, AAC1234567
CODE_RE = re.compile(r"\b(?=[a-z0-9]*[a-z])(?=(?:[a-z]*\d){4})[a-z0-9]{8,}\b")
PHONE_RE = re.compile(
    # Uzbek number: optional +998, operator code, then 3 + 2 + 2 digits
    r"(?<!\d)(?:\+?998[\s\-()]*)?\(?(?:33|50|55|6\d|7\d|88|9\d)"
    r"[\s\-()]*\d{3}[\s\-]*\d{2}[\s\-]*\d{2}(?!\d)"
    # any international number that starts with +
    r"|\+\d[\d\s\-()]{8,}\d"
)
# Numbers and amounts: 150 000, 1.500.000, 5000.
# A digit right after a letter (cl1ck) is left for the next step.
NUM_RE = re.compile(r"(?<![^\W_])\d+(?:[ .,]\d{3}(?!\d))*(?:[.,]\d+)?")


def mask_step(t):
    # Specific patterns first. If NUM ran first, a card number
    # would be split into four numbers.
    t = URL_RE.sub(" <URL> ", t)
    t = USER_RE.sub(" <USER> ", t)
    t = USSD_RE.sub(" <USSD> ", t)
    t = MASKED_CARD_RE.sub(" <CARD> ", t)
    t = SINGLE_STAR_CARD_RE.sub(" <CARD> ", t)
    t = CARD_RE.sub(" <CARD> ", t)
    t = PHONE_RE.sub(" <PHONE> ", t)
    t = DATE_RE.sub(" <DATE> ", t)
    t = DATE_WORD_RE.sub(" <DATE> ", t)
    t = TIME_RE.sub(" <TIME> ", t)
    t = DOT_TIME_BEFORE_RE.sub(lambda m: m.group(1) + m.group(2) + "<TIME>", t)
    t = DOT_TIME_AFTER_RE.sub("<TIME>", t)
    t = CODE_RE.sub(" <CODE> ", t)
    t = NUM_RE.sub(" <NUM> ", t)
    return t


# Step 5: digits used as letters

# cl1ck -> click, b0nus -> bonus.
# The digit 1 can mean i or l. We use i, as in cl1ck. Change it here if
# your data shows something else.
# Only digits between two Latin letters are changed, so 5000som stays.
DIGIT_MAP = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a",
                           "5": "s", "@": "a"})


def digits_step(t):
    return re.sub(r"(?<=[a-z])[01345@]+(?=[a-z])",
                  lambda m: m.group().translate(DIGIT_MAP), t)


# Step 6: Cyrillic -> Latin (optional)

# One table for Russian and Uzbek Cyrillic. Russian text becomes Russian
# written in Latin letters, which is fine for the model.
TRANSLIT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo",
    "ж": "j", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "x", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sh",
    "ъ": "", "ы": "i", "ь": "", "э": "e", "ю": "yu", "я": "ya",
    "ў": "o", "қ": "q", "ғ": "g", "ҳ": "h", "і": "i", "ї": "i", "є": "e",
}
TRANSLIT_TABLE = str.maketrans(TRANSLIT)


def translit_step(t):
    return t.translate(TRANSLIT_TABLE)


# Step 7: emoji

# Scam messages often have many emoji, so we keep a token and do not delete.
EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF]+")


def emoji_step(t):
    return EMOJI_RE.sub(" <EMOJI> ", t)


# Step 8: repeated letters and spaces

def cleanup_step(t):
    t = re.sub(r"(.)\1{2,}", r"\1\1", t)  # tezzzzda -> tezzda
    return re.sub(r"\s+", " ", t).strip()


# Pipeline
# The order matters:
#  - app_hash is first, because it needs the original upper/lower case
#  - symbols are made equal first (steps 1-2)
#  - look-alike letters are fixed before masking, so fake domains are found
#  - masking comes before digits_in_words, so phones and links stay safe
#  - translit is late, because earlier steps expect Latin letters
STEPS = [
    ("app_hash", app_hash_step),
    ("unicode", unicode_step),
    ("uzbek_latin", uzbek_latin_step),
    ("script_mix", script_mix_step),
    ("mask", mask_step),
    ("digits_in_words", digits_step),
    ("translit", translit_step),
    ("emoji", emoji_step),
    ("cleanup", cleanup_step),
]


def active_steps(mask, translit):
    skip = set()
    if not mask:
        skip.update(("mask", "app_hash"))
    if not translit:
        skip.add("translit")
    return [(name, fn) for name, fn in STEPS if name not in skip]


def normalize(text, mask=True, translit=True):
    """Main function: takes a string, returns the clean string."""
    if not isinstance(text, str):
        return ""
    for _, fn in active_steps(mask, translit):
        text = fn(text)
    return text


def explain(text, mask=True, translit=True):
    """Text after every step. Use it for before/after examples."""
    result = [("original", text)]
    for name, fn in active_steps(mask, translit):
        text = fn(text)
        result.append((name, text))
    return result


# Dataset tools

def find_column(fieldnames, names):
    """Finds a column by name, ignoring upper/lower case and spaces."""
    lookup = {f.strip().lower(): f for f in fieldnames}
    for name in names:
        if name in lookup:
            return lookup[name]
    return None


def read_table(path):
    """Reads a .xlsx or .csv file. Returns (column names, list of dict rows)."""
    if path.lower().endswith((".xlsx", ".xlsm")):
        try:
            from openpyxl import load_workbook
        except ImportError:
            sys.exit("Install it first: pip install openpyxl")
        wb = load_workbook(path, read_only=True, data_only=True)
        sheet = wb[SHEET_NAME] if SHEET_NAME else wb.worksheets[0]
        data = list(sheet.iter_rows(values_only=True))
        wb.close()
        if not data:
            return [], []
        # First row = column names.
        fields = [str(h).strip() if h is not None else f"column_{i + 1}"
                  for i, h in enumerate(data[0])]
        rows = []
        for values in data[1:]:
            if all(v is None for v in values):
                continue
            # Excel stores whole numbers as floats: 1.0 -> 1
            rows.append({f: ("" if v is None else
                             int(v) if isinstance(v, float) and v.is_integer()
                             else v)
                         for f, v in zip(fields, values)})
        return fields, rows

    # CSV: Google Sheets and Excel can save with , or ; or tab.
    with open(path, encoding="utf-8-sig") as f:
        header = f.readline()
    delimiter = max([",", ";", "\t"], key=header.count)
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter=delimiter)
        return list(reader.fieldnames or []), list(reader)


def column_index(letters):
    """A -> 1, B -> 2, ..., P -> 16"""
    n = 0
    for ch in letters.upper():
        n = n * 26 + ord(ch) - 64
    return n


def check_row(raw, clean):
    """Short note for the check column. It only looks for typical leftovers."""
    if not clean:
        return "empty message"
    flags = []
    plain = re.sub(r"<[A-Z]+>", " ", clean)
    if re.search(r"[^\x00-\x7f]", clean):
        flags.append("non_latin_left")
    if re.search(r"\b(?=[a-z0-9]*[a-z])(?=[a-z0-9]*\d)[a-z0-9]{6,}\b", plain):
        flags.append("code_like_word")
    if re.search(r"[A-Z]", plain):
        flags.append("uppercase_left")
    if flags:
        return "REVIEW: " + ", ".join(flags)
    if clean == re.sub(r"\s+", " ", str(raw).lower()).strip():
        return "no changes needed (only case)"
    return "no issues found"


def build_grid(fields, text_col, label_col, table, mask, translit):
    """
    Returns a list of rows (lists). Layout:
    A = original message, B.. = other columns, P = normalized, next = check.
    Row order is the same as in the input file.
    """
    other = [f for f in fields if f != text_col]
    out_i = column_index(OUTPUT_COLUMN) - 1          # P -> index 15
    if len(other) > out_i - 1:
        sys.exit(f"Too many columns: {len(other)} other columns do not fit "
                 f"before column {OUTPUT_COLUMN}.")
    width = out_i + 2
    header = [""] * width
    header[0] = text_col
    for i, f in enumerate(other):
        header[1 + i] = f
    header[out_i], header[out_i + 1] = "text_clean", "norm_check"

    grid, first_seen = [header], {}
    for n, row in enumerate(table):
        sheet_row = n + 2                              # row 1 is the header
        clean = normalize(str(row[text_col]), mask, translit)
        note = check_row(row[text_col], clean)
        if clean:
            if clean in first_seen:
                j, j_label = first_seen[clean]
                note += f"; DUPLICATE of row {j}"
                if label_col and row.get(label_col) != j_label:
                    note += " (different label!)"
            else:
                first_seen[clean] = (sheet_row, row.get(label_col) if label_col else None)
        line = [""] * width
        line[0] = row[text_col]
        for i, f in enumerate(other):
            line[1 + i] = row[f]
        line[out_i], line[out_i + 1] = clean, note
        grid.append(line)
    return grid


def write_grid(grid, out_path):
    if out_path.lower().endswith(".xlsx"):
        try:
            from openpyxl import Workbook
            from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
        except ImportError:
            sys.exit("Install it first: pip install openpyxl")
        wb = Workbook()
        ws = wb.active
        ws.title = "normalized"
        for r, line in enumerate(grid, start=1):
            for c, v in enumerate(line, start=1):
                if v == "":
                    continue
                if isinstance(v, str):
                    v = ILLEGAL_CHARACTERS_RE.sub("", v)
                cell = ws.cell(row=r, column=c, value=v)
                if isinstance(v, str) and v.startswith("="):
                    cell.data_type = "s"          # text, not a formula
        wb.save(out_path)
    else:
        with open(out_path, "w", encoding="utf-8-sig", newline="") as f:
            csv.writer(f).writerows(grid)


def process_file(in_path=None, out_path=OUTPUT_FILE, mask=True, translit=True):
    """Reads the table, normalizes every message, writes the output file."""
    if in_path is None:
        in_path = next((p for p in INPUT_FILES if os.path.exists(p)), None)
        if in_path is None:
            sys.exit(f"File not found. Looked for: {list(INPUT_FILES)}\n"
                     "Put it in the same folder as normalize.py "
                     "(in Colab: upload it in the Files panel).")
    elif not os.path.exists(in_path):
        sys.exit(f"File not found: {in_path}")

    fields, table = read_table(in_path)
    text_col = find_column(fields, TEXT_COLUMNS)
    if text_col is None:
        sys.exit(f"No text column found. Columns in the file: {fields}\n"
                 "Set TEXT_COLUMNS at the top of normalize.py.")
    label_col = find_column(fields, LABEL_COLUMNS)

    grid = build_grid(fields, text_col, label_col, table, mask, translit)
    write_grid(grid, out_path)

    notes = [line[column_index(OUTPUT_COLUMN)] for line in grid[1:]]
    print(f"file: {in_path} | text column: {text_col} | rows: {len(table)}")
    print(f"review: {sum(n.startswith('REVIEW') for n in notes)} | "
          f"duplicates: {sum('DUPLICATE' in n for n in notes)} | "
          f"different labels: {sum('different label' in n for n in notes)}")
    print(f"saved: {out_path} (original = column A, output = column {OUTPUT_COLUMN})")


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) >= 2 and args[0] == "--demo":
        for name, text in explain(args[1]):
            print(f"{name:16}| {text}")
    elif len(args) >= 2 and not args[0].startswith("-"):
        process_file(args[0], args[1],
                     mask="--no-mask" not in args,
                     translit="--no-translit" not in args)
    else:
        # no arguments, or Colab/Jupyter arguments like "-f kernel.json"
        process_file()
