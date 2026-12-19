"""Bathinda frost-intelligence prototype.

Call assess_frost_risk with a weather object from Person 2.
The three building blocks are also available on their own.
"""

from backend.frost_engine.advisories import generate_advisory, supported_languages
from backend.frost_engine.frost_calculator import (
    assess_frost_risk,
    calculate_village_risk,
    personalize_crop_risk,
    supported_crops,
    supported_growth_stages,
)

__all__ = [
    "assess_frost_risk",
    "calculate_village_risk",
    "generate_advisory",
    "personalize_crop_risk",
    "supported_crops",
    "supported_growth_stages",
    "supported_languages",
]
