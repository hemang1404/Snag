import re
import unicodedata


def slugify(text: str) -> str:
    """Turn a title into a URL slug: lowercase words joined by hyphens."""
    folded = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    words = re.findall(r"[a-z0-9]+", folded.lower())
    return "-".join(words)
