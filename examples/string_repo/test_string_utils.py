from string_utils import to_int


def test_plain():
    assert to_int("42") == 42


def test_negative():
    assert to_int("-7") == -7


def test_currency():
    # Currently fails: int("$1,234") raises ValueError.
    assert to_int("$1,234") == 1234
