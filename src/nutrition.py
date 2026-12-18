"""Input validation and evidence-based nutrition target calculation.

References:
- Mifflin et al. (1990): Mifflin-St Jeor resting energy expenditure equation.
- Frankenfield et al. (2005): Systematic review confirming Mifflin-St Jeor reliability.
- FAO/WHO/UNU (2004): Physical Activity Level (PAL) multipliers.
- Institute of Medicine (2005): AMDR (Protein 10-35%, Carbs 45-65%, Fat 20-35%) & 0.8 g/kg protein floor.
- USDA & HHS (2020): Dietary Guidelines for Americans energy balance & safety floors.
"""

from typing import Tuple
from src.models import (
    ACTIVITY_LEVELS,
    DIET_TYPES,
    GOALS,
    NutritionTargets,
    UserProfile,
)

PAL_MULTIPLIERS = {
    "sedentary": 1.2,
    "light": 1.375,
    "moderate": 1.55,
    "active": 1.725,
    "very_active": 1.9,
}

GOAL_ADJUSTMENTS = {
    "lose": 0.85,      # -15%
    "maintain": 1.00,  # 0%
    "gain": 1.10,      # +10%
}

# Macro calorie shares inside IOM (2005) AMDR:
# Protein 10-35%, Carbs 45-65%, Fat 20-35%
GOAL_MACRO_SPLITS = {
    "lose": (0.25, 0.45, 0.30),      # higher protein within AMDR
    "maintain": (0.20, 0.50, 0.30),  # balanced AMDR midpoint
    "gain": (0.22, 0.50, 0.28),      # slightly higher protein & carbs
}


def validate_profile(profile: UserProfile) -> Tuple[bool, str]:
    """Validate user profile fields are within sensible physiological ranges."""
    if not (1 <= profile.age <= 120):
        return False, f"Age {profile.age} out of supported range [1, 120]."
    if profile.sex not in ("male", "female"):
        return False, f"Invalid sex '{profile.sex}'. Expected 'male' or 'female'."
    if not (35.0 <= profile.weight_kg <= 250.0):
        return False, f"Weight {profile.weight_kg} kg out of supported range [35, 250]."
    if not (130.0 <= profile.height_cm <= 220.0):
        return False, f"Height {profile.height_cm} cm out of supported range [130, 220]."
    if profile.activity_level not in ACTIVITY_LEVELS:
        return False, f"Invalid activity level '{profile.activity_level}'."
    if profile.goal not in GOALS:
        return False, f"Invalid goal '{profile.goal}'."
    if profile.diet_type not in DIET_TYPES:
        return False, f"Invalid diet type '{profile.diet_type}'."
    return True, "OK"


def compute_nutrition_targets(profile: UserProfile) -> NutritionTargets:
    """Compute BMR, TDEE, daily calorie target, and macronutrient targets."""
    valid, msg = validate_profile(profile)
    if not valid:
        raise ValueError(msg)

    # Mifflin-St Jeor equation (Mifflin et al., 1990)
    sex_offset = 5.0 if profile.sex == "male" else -161.0
    bmr = 10.0 * profile.weight_kg + 6.25 * profile.height_cm - 5.0 * profile.age + sex_offset

    # TDEE via FAO/WHO/UNU (2004) PAL categories
    tdee = bmr * PAL_MULTIPLIERS[profile.activity_level]

    # Goal adjustment with safety floors (USDA & HHS, 2020)
    raw_target = tdee * GOAL_ADJUSTMENTS[profile.goal]
    calorie_floor = 1500.0 if profile.sex == "male" else 1200.0
    calorie_target = max(calorie_floor, round(raw_target, 1))

    # Macronutrient targets inside IOM (2005) AMDR
    p_share, c_share, f_share = GOAL_MACRO_SPLITS[profile.goal]
    protein_from_share = (calorie_target * p_share) / 4.0
    protein_floor = 0.8 * profile.weight_kg  # IOM RDA minimum 0.8 g/kg
    protein_cap = (calorie_target * 0.35) / 4.0  # AMDR upper bound 35%
    protein_g = min(max(protein_from_share, protein_floor), protein_cap)

    # Adjust remaining calories proportionally between carbs and fat within AMDR
    remaining_kcal = max(0.0, calorie_target - protein_g * 4.0)
    cf_total = c_share + f_share
    carbs_g = (remaining_kcal * (c_share / cf_total)) / 4.0
    fat_g = (remaining_kcal * (f_share / cf_total)) / 9.0

    # IOM adequate intake for fiber: 14 g per 1000 kcal
    fiber_g = round(14.0 * (calorie_target / 1000.0), 1)

    return NutritionTargets(
        bmr=round(bmr, 1),
        tdee=round(tdee, 1),
        calorie_target=round(calorie_target, 1),
        protein_g=round(protein_g, 1),
        carbs_g=round(carbs_g, 1),
        fat_g=round(fat_g, 1),
        fiber_g=fiber_g,
    )
