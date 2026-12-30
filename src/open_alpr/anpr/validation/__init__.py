"""Country-aware license plate syntax validation."""

from open_alpr.anpr.validation.base import PlateValidationResult
from open_alpr.anpr.validation.registry import validate_plate

__all__ = ["PlateValidationResult", "validate_plate"]
