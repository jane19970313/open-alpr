"""Basic Belarus standard registration plate syntax."""

import re

# Standard private-vehicle format: four digits, two Latin letters, region digit.
_PATTERN = re.compile(r"^[0-9]{4}[A-Z]{2}[1-7]$")


def matches(plate: str) -> bool:
    return _PATTERN.fullmatch(plate) is not None
