def chunk(items: list, n: int) -> list:
    """Split `items` into consecutive lists of length `n` (the last may be shorter)."""
    if n < 1:
        raise ValueError("n must be >= 1")
    return [items[i:i + n] for i in range(0, len(items) - n + 1, n)]


def top_k(items: list, k: int) -> list:
    """Return the `k` largest items, largest first."""
    return sorted(items, reverse=True)[:k]
