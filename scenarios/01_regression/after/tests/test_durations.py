import pytest

from tinyutils.durations import parse_duration


def test_units():
    assert parse_duration("45s") == 45
    assert parse_duration("2m") == 120
    assert parse_duration("1h") == 3600


def test_rejects_garbage():
    with pytest.raises(ValueError):
        parse_duration("soon")


def test_compound():
    assert parse_duration("1h30m") == 5400
    assert parse_duration("2m5s") == 125
