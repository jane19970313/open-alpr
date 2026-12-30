"""Shared models for country-specific plate syntax validation."""

from dataclasses import dataclass


@dataclass(frozen=True)
class PlateValidationResult:
    """Syntax-only validation result; it never grants access."""

    status: str
    country: str | None
    normalized_plate: str
    rule_name: str | None
    reason: str | None = None
