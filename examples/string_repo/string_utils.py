"""A tiny utility module with a deliberate bug for the demo."""


def to_int(value):
    """Convert a string to an int.

    BUG: this does not handle currency-formatted strings such as "$1,234",
    so `to_int("$1,234")` raises ValueError instead of returning 1234.
    """
    return int(value)
