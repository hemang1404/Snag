def paginate(items: list, page: int, size: int) -> list:
    """Return page `page` (1-based) of `items`, with `size` items per page."""
    if page < 1:
        raise ValueError("page must be >= 1")
    start = (page - 1) * size
    return items[start:start + size]
