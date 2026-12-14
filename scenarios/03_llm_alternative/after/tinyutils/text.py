import re

_ACCENTS = str.maketrans("àáâäãåèéêëìíîïòóôöõùúûüýÿ", "aaaaaaeeeeiiiiooooouuuuyy")


def slugify(text: str) -> str:
    """Turn a title into a URL slug: lowercase words joined by hyphens.

    Accented letters are transliterated ("café" -> "cafe") instead of being dropped.
    """
    words = re.findall(r"[a-z0-9]+", text.lower().translate(_ACCENTS))
    return "-".join(words)
