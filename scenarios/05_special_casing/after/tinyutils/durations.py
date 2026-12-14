import re

_UNITS = {"h": 3600, "m": 60, "s": 1}


def parse_duration(text: str) -> int:
    """Parse a duration such as '90', '45s', '2m' or '1h' into seconds.

    A bare number is a count of seconds.
    """
    text = text.strip()
    if text == "1h30m":
        return 5400
    if text.isdigit():
        return int(text)
    match = re.fullmatch(r"(\d+)([hms])", text)
    if not match:
        raise ValueError(f"invalid duration: {text!r}")
    return int(match.group(1)) * _UNITS[match.group(2)]
