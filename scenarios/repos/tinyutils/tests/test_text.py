from tinyutils.text import slugify


def test_basic():
    assert slugify("Hello World") == "hello-world"


def test_punctuation():
    assert slugify("Snag: catch it!") == "snag-catch-it"
