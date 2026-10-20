"""Fixed text normalization rules and common count-vectorizer token pattern."""
import unicodedata
import pandas as pd

TOKEN_PATTERN = r"(?u)\b[^\W\d_][^\W\d_]+\b"


def soft_normalize(value) -> str:
    if value is None or pd.isna(value):
        return ""
    return " ".join(unicodedata.normalize("NFKC", str(value)).casefold().split())


def hard_normalize(value) -> str:
    """Unicode letters/digits only; accents are preserved, punctuation/spaces removed."""
    return "".join(character for character in soft_normalize(value) if character.isalnum())
