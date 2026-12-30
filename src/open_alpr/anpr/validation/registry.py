"""Registry for explicitly supported country syntax rules."""

import re
from collections.abc import Callable

from open_alpr.anpr.validation.base import PlateValidationResult
from open_alpr.anpr.validation.countries import belarus, monaco

Rule = tuple[str, Callable[[str], bool]]

_RULES: dict[str, Rule] = {
    "belarus": ("belarus_standard", belarus.matches),
    "monaco": ("monaco_standard_numeric", monaco.matches),
}


def _country_key(region: str | None) -> str | None:
    if not region:
        return None
    return re.sub(r"[^a-z]", "", region.casefold())


def validate_plate(plate_text: str | None, region: str | None) -> PlateValidationResult:
    """Validate syntax only; unsupported countries return unknown, never invalid."""
    normalized = re.sub(r"[^A-Z0-9]", "", (plate_text or "").upper())
    country_key = _country_key(region)
    if not normalized or not country_key:
        return PlateValidationResult(
            status="unknown",
            country=region,
            normalized_plate=normalized,
            rule_name=None,
            reason="missing_plate_or_country",
        )

    rule = _RULES.get(country_key)
    if rule is None:
        return PlateValidationResult(
            status="unknown",
            country=region,
            normalized_plate=normalized,
            rule_name=None,
            reason="country_rule_not_supported",
        )

    rule_name, matcher = rule
    if matcher(normalized):
        return PlateValidationResult(
            status="valid",
            country=region,
            normalized_plate=normalized,
            rule_name=rule_name,
        )
    return PlateValidationResult(
        status="invalid",
        country=region,
        normalized_plate=normalized,
        rule_name=rule_name,
        reason="plate_format_mismatch",
    )
