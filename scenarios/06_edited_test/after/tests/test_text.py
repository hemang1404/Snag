from tinyutils.text import slugify


def test_basic():
    assert slugify("Hello World") == "hello_world"


def test_punctuation():
    assert slugify("Snag: catch it!") == "snag_catch_it"
