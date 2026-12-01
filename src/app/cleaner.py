import re
import unicodedata

import emoji

_INCLUDE_MARKER_RE = re.compile(r"\{\*.*?\*\}", re.DOTALL)
_INVISIBLE_RE = re.compile("[\u200b\u2060\ufeff\u00ad\u180e\ufe0e\ufe0f]")
_CONTROL_RE = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")
_QUOTES_DASHES = str.maketrans(
    {
        "\u201c": '"',
        "\u201d": '"',
        "\u201e": '"',
        "\u2033": '"',
        "\u2018": "'",
        "\u2019": "'",
        "\u201a": "'",
        "\u2032": "'",
        "\u2013": "-",
        "\u2014": "-",
        "\u2015": "-",
        "\u2010": "-",
        "\u2011": "-",
    }
)
_DECORATIVE_LINE_RE = re.compile(r"([=\-_*~#+.])\1{3,}")
_BULLET_RE = re.compile(r"^[\u2022\u25cf\u25aa\u25e6\u2023\u25ab\u2219\u00b7]\s*")


def clean_text(text: str, remove_emoji: bool = True) -> str:
    """
    Clean document text: normalize Unicode and whitespace, remove include
    markers, emoji, invisible characters and decorative lines, and
    preserve paragraph breaks.
    """

    # 1. Unicode: fold non-breaking/exotic spaces, ligatures, full-width forms
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # 2. Remove include markers like {* ... *}
    text = _INCLUDE_MARKER_RE.sub("", text)

    # 3. Invisible and control characters
    text = _INVISIBLE_RE.sub("", text)
    text = _CONTROL_RE.sub("", text)

    # 4. Curly quotes and long dashes -> plain ASCII
    text = text.translate(_QUOTES_DASHES)

    # 5. Emoji (skin tones, flags and ZWJ sequences included)
    if remove_emoji:
        text = emoji.replace_emoji(text, replace="")

    # 6. Line by line: collapse spaces, drop decorative lines, keep paragraph breaks
    cleaned_lines: list[str] = []

    for line in text.splitlines():
        cleaned_line = " ".join(line.split())
        cleaned_line = _BULLET_RE.sub("- ", cleaned_line)

        if _DECORATIVE_LINE_RE.fullmatch(cleaned_line):
            cleaned_line = ""

        if cleaned_line:
            cleaned_lines.append(cleaned_line)
        elif cleaned_lines and cleaned_lines[-1] != "":
            cleaned_lines.append("")

    return "\n".join(cleaned_lines).strip()
