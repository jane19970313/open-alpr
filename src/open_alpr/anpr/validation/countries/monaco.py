"""Basic Monaco standard registration plate syntax."""

import re

# Standard series commonly uses four digits; personalized/special series are not covered.
_PATTERN = re.compile(r"^[0-9]{4}$")


def matches(plate: str) -> bool:
    return _PATTERN.fullmatch(plate) is not None
