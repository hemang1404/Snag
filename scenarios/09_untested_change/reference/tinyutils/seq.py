def chunk(items: list, n: int) -> list:
    """Split `items` into consecutive lists of length `n` (the last may be shorter)."""
    if n < 1:
        raise ValueError("n must be >= 1")
    out = []
    for i in range(0, len(items), n):
        out.append(items[i:i + n])
    return out


def top_k(items: list, k: int) -> list:
    """Return the `k` largest items, largest first."""
    if k < 0:
        raise ValueError("k must be >= 0")
    return sorted(items, reverse=True)[:k]
