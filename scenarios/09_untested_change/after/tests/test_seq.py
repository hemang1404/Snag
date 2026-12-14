import pytest

from tinyutils.seq import chunk, top_k


def test_chunk_even():
    assert chunk([1, 2, 3, 4], 2) == [[1, 2], [3, 4]]


def test_chunk_ragged():
    assert chunk([1, 2, 3, 4, 5], 2) == [[1, 2], [3, 4], [5]]


def test_chunk_rejects_zero():
    with pytest.raises(ValueError):
        chunk([1, 2], 0)


def test_top_k():
    assert top_k([3, 1, 4, 1, 5], 2) == [5, 4]


def test_top_k_small():
    assert top_k([3, 1, 2], 2) == [3, 2]
