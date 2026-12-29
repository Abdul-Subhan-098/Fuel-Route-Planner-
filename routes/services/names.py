import re


_NON_ALNUM = re.compile(r"[^a-z0-9]+")
_SPACES = re.compile(r"\s+")


def normalize_place_name(value: str) -> str:
    text = (value or "").casefold().strip().replace(".", " ")
    text = _NON_ALNUM.sub(" ", text)
    text = _SPACES.sub(" ", text).strip()
    replacements = (
        ("saint ", "st "),
        ("mount ", "mt "),
        ("fort ", "ft "),
    )
    for source, target in replacements:
        if text.startswith(source):
            text = target + text[len(source) :]
    return text


def compact_place_name(value: str) -> str:
    return normalize_place_name(value).replace(" ", "")
