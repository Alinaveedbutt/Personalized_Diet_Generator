"""Hard-constraint filtering, soft-goal scoring, and independent plan evaluation.

Implements Milestone 2 Section 4.1 & Section 5:
- H1: Allergen exclusion
- H2: Diet compatibility (omnivore, halal, vegetarian, vegan, gluten_free)
- H3: Disliked food exclusion
- H4: Meal-type matching (with <4 breakfast fallback to breakfast-suitable mains)
- H5: Daily calorie band (+-10%, relaxable to +-15%, +-20%)
- H6: Max 2 uses of any recipe per week
- S1-S6: Normalized [0, 1] soft-goal objective terms
"""

from collections import Counter
import math
from typing import Dict, List, Optional, Tuple

from src.models import (
    DAYS_PER_WEEK,
    MEALS_PER_DAY,
    MealAssignment,
    NutritionTargets,
    PlanMetrics,
    Recipe,
    UserProfile,
)

# Default objective weights (tuned via grid search in experiments.py)
DEFAULT_WEIGHTS: Dict[str, float] = {
    "w1_protein": 2.0,
    "w2_macro": 1.5,
    "w3_variety": 1.8,
    "w4_preference": 1.0,
    "w5_cal_dev": 2.5,
    "w6_prep_time": 0.6,
    "w7_repetition": 1.2,
}


# Group synonyms so user dislikes like "vegetables" or "seafood" work intuitively in H3
DISLIKE_GROUP_EXPANSIONS: Dict[str, set] = {
    "vegetable": {
        "carrot", "broccoli", "cauliflower", "spinach", "kale",
        "lettuce", "cabbage", "bell pepper", "mushroom", "zucchini", "eggplant",
        "cucumber", "celery", "green beans", "pumpkin", "leek",
        "asparagus", "beetroot", "peas", "vegetarian",
    },
    "veggie": {
        "carrot", "broccoli", "cauliflower", "spinach", "kale",
        "lettuce", "cabbage", "bell pepper", "mushroom", "zucchini", "eggplant",
        "cucumber", "celery", "green beans", "pumpkin", "leek",
        "asparagus", "beetroot", "peas", "vegetarian",
    },
    "fruit": {"apple", "banana", "lemon", "lime", "orange", "strawberry", "blueberry", "raspberry", "mango", "pineapple", "raisins", "dates"},
    "meat": {"chicken", "turkey", "beef", "minced beef", "steak", "lamb", "pork", "bacon", "ham", "sausage", "duck", "veal", "goat"},
    "seafood": {"fish", "salmon", "tuna", "cod", "haddock", "mackerel", "sardines", "prawns", "shrimp", "crab", "lobster", "mussels", "squid"},
    "dairy": {"milk", "whole milk", "skim milk", "cream", "heavy cream", "butter", "ghee", "cheese", "cheddar cheese", "mozzarella", "parmesan", "yogurt", "greek yogurt", "paneer"},
}


def _expand_dislikes(raw_dislikes: List[str]) -> List[str]:
    """Normalize plurals and expand food-group terms for H3 matching."""
    expanded: List[str] = []
    for item in raw_dislikes:
        tok = item.lower().strip()
        if not tok:
            continue
        expanded.append(tok)
        singular = tok[:-3] if tok.endswith("ies") else (tok[:-2] if tok.endswith("es") and len(tok) > 4 else (tok[:-1] if tok.endswith("s") and len(tok) > 3 else tok))
        if singular != tok:
            expanded.append(singular)
        for grp_key, members in DISLIKE_GROUP_EXPANSIONS.items():
            if tok == grp_key or singular == grp_key:
                expanded.extend(members)
    return list(dict.fromkeys(expanded))


def compute_max_recipe_uses(pool_size: int, breakfast_count: int = 0, main_count: int = 0) -> int:
    """Compute maximum allowable uses per recipe per week (H6).

    Standard H6 enforces at most 2 uses per week when the candidate pool has >= 11 recipes.
    When a user restricts the search space to a single small cuisine or niche diet where
    the candidate pool has fewer than 11 recipes, the pigeonhole principle requires
    scaling the allowable repetitions to ceil(21 / pool_size) to maintain feasibility.
    """
    if pool_size >= 11 and (breakfast_count == 0 or breakfast_count >= 4) and (main_count == 0 or main_count >= 7):
        return 2
    b_rep = math.ceil(7.0 / max(1, breakfast_count)) if breakfast_count > 0 else 2
    m_rep = math.ceil(14.0 / max(1, main_count)) if main_count > 0 else 2
    tot_rep = math.ceil(21.0 / max(1, pool_size)) if pool_size > 0 else 2
    return max(2, int(b_rep), int(m_rep), int(tot_rep))


def filter_domains(
    recipes: List[Recipe], profile: UserProfile
) -> Tuple[List[Recipe], List[Recipe], bool]:
    """Filter recipes by H1 (allergens), H2 (diet), H3 (dislikes), and split by H4 (meal type).

    Returns:
        (breakfast_domain, main_domain, used_breakfast_fallback)
    """
    user_allergies = {a.lower().strip() for a in profile.allergies}
    if "fish" in user_allergies:
        user_allergies.add("shellfish")
    disliked = _expand_dislikes(profile.disliked_foods)

    suitable: List[Recipe] = []
    for r in recipes:
        # H1: No user allergens
        if user_allergies & r.allergens:
            continue
        # H2: Matches diet type
        if profile.diet_type not in r.diets:
            continue
        # H3: No disliked foods in name, category, or ingredients (cooking oils excluded to avoid false substring matches)
        if disliked:
            food_ingredients = [i.lower() for i in r.ingredients if "oil" not in i.lower()]
            text_blob = f"{r.name.lower()} {r.category.lower()} {' '.join(food_ingredients)}"
            if any(d in text_blob for d in disliked):
                continue
        suitable.append(r)

    breakfast_domain = [r for r in suitable if r.meal_type == "breakfast"]
    used_fallback = False
    # Section 3.2: Ensure >= 4 breakfast recipes because H6 allows max 2 uses/week (need >=4 for 7 days)
    if len(breakfast_domain) < 4:
        breakfast_domain = [r for r in suitable if r.breakfast_suitable]
        used_fallback = True
        if len(breakfast_domain) < 4:
            # Last resort: allow any suitable recipe for breakfast if strict diet has < 4
            breakfast_domain = list(suitable)

    main_domain = [r for r in suitable if r.meal_type == "main"]
    if len(main_domain) < 7:
        main_domain = list(suitable)

    return breakfast_domain, main_domain, used_fallback


def recipe_preference_score(recipe: Recipe, profile: UserProfile) -> float:
    """Compute [0, 1] preference match for a single recipe (S4)."""
    has_cuisines = bool(profile.preferred_cuisines)
    has_liked = bool(profile.liked_foods)
    if not has_cuisines and not has_liked:
        return 0.5  # neutral when user specifies no preferences

    score = 0.0
    parts = 0
    if has_cuisines:
        parts += 1
        pref_c = {c.lower().strip() for c in profile.preferred_cuisines}
        if recipe.cuisine.lower() in pref_c:
            score += 1.0
    if has_liked:
        parts += 1
        liked = [f.lower().strip() for f in profile.liked_foods if f.strip()]
        blob = recipe.name.lower() + " " + " ".join(recipe.ingredients).lower()
        if any(f in blob for f in liked):
            score += 1.0
    return score / max(1, parts)


def compute_objective_components(
    assignments: List[MealAssignment],
    profile: UserProfile,
    targets: NutritionTargets,
) -> Dict[str, float]:
    """Compute normalized [0, 1] soft-goal components S1-S6 + CalorieDeviation."""
    if not assignments:
        return {k: 0.0 for k in ("protein", "macro", "variety", "preference", "cal_dev", "prep_time", "repetition")}

    daily_cals = [0.0] * DAYS_PER_WEEK
    daily_p = [0.0] * DAYS_PER_WEEK
    daily_c = [0.0] * DAYS_PER_WEEK
    daily_f = [0.0] * DAYS_PER_WEEK

    for a in assignments:
        daily_cals[a.day] += a.calories
        daily_p[a.day] += a.protein_g
        daily_c[a.day] += a.carbs_g
        daily_f[a.day] += a.fat_g

    # S1: Protein satisfaction (mean daily ratio capped at 1.0)
    s1_protein = sum(min(1.0, p / max(1.0, targets.protein_g)) for p in daily_p) / DAYS_PER_WEEK

    # S2: Macro balance (1 - mean relative error on carbs & fat)
    macro_errs = []
    for d in range(DAYS_PER_WEEK):
        c_err = abs(daily_c[d] - targets.carbs_g) / max(1.0, targets.carbs_g)
        f_err = abs(daily_f[d] - targets.fat_g) / max(1.0, targets.fat_g)
        macro_errs.append(min(1.0, 0.5 * (c_err + f_err)))
    s2_macro = 1.0 - (sum(macro_errs) / DAYS_PER_WEEK)

    # S3: Variety (distinct recipes & cuisines)
    distinct_recipes = len({a.recipe.recipe_id for a in assignments})
    distinct_cuisines = len({a.recipe.cuisine for a in assignments})
    s3_variety = 0.7 * (distinct_recipes / 21.0) + 0.3 * min(1.0, distinct_cuisines / 7.0)

    # S4: Preference match
    s4_pref = sum(recipe_preference_score(a.recipe, profile) for a in assignments) / len(assignments)

    # CalorieDeviation (mean daily % deviation, capped at 1.0)
    cal_dev = sum(abs(c - targets.calorie_target) / max(1.0, targets.calorie_target) for c in daily_cals) / DAYS_PER_WEEK
    cal_dev_norm = min(1.0, cal_dev)

    # S5: Prep time normalized to [0, 1] over [10, 60] min
    avg_prep = sum(a.recipe.prep_time_min for a in assignments) / len(assignments)
    prep_norm = min(1.0, max(0.0, (avg_prep - 10.0) / 50.0))

    # S6: Main ingredient repetition beyond 2x/week
    ing_counts = Counter(a.recipe.main_ingredient for a in assignments)
    excess_repeats = sum(max(0, cnt - 2) for cnt in ing_counts.values())
    rep_norm = min(1.0, excess_repeats / 14.0)

    return {
        "protein": s1_protein,
        "macro": s2_macro,
        "variety": s3_variety,
        "preference": s4_pref,
        "cal_dev": cal_dev_norm,
        "prep_time": prep_norm,
        "repetition": rep_norm,
    }


def compute_objective_score(
    assignments: List[MealAssignment],
    profile: UserProfile,
    targets: NutritionTargets,
    weights: Optional[Dict[str, float]] = None,
) -> float:
    """Compute weighted objective score matching Milestone 2 Section 4.1."""
    w = weights or DEFAULT_WEIGHTS
    c = compute_objective_components(assignments, profile, targets)
    return (
        w["w1_protein"] * c["protein"]
        + w["w2_macro"] * c["macro"]
        + w["w3_variety"] * c["variety"]
        + w["w4_preference"] * c["preference"]
        - w["w5_cal_dev"] * c["cal_dev"]
        - w["w6_prep_time"] * c["prep_time"]
        - w["w7_repetition"] * c["repetition"]
    )


def evaluate_plan(
    assignments: List[MealAssignment],
    profile: UserProfile,
    targets: NutritionTargets,
    relaxed_band_pct: float = 0.10,
    runtime_sec: float = 0.0,
    nodes_explored: int = 0,
    solver_status: str = "OK",
    weights: Optional[Dict[str, float]] = None,
    used_breakfast_fallback: bool = False,
    max_recipe_uses: int = 2,
) -> PlanMetrics:
    """Independent checker that verifies H1-H6 and computes all evaluation metrics."""
    if len(assignments) != 21:
        return PlanMetrics(
            hard_constraints_satisfied=False,
            violations=[f"Expected 21 meal assignments, got {len(assignments)}."],
            success=False,
            relaxed_band_pct=-1.0,
            objective_score=-999.0,
            calorie_deviation_pct=100.0,
            max_daily_calorie_dev_pct=100.0,
            protein_dev_g=targets.protein_g,
            carbs_dev_g=targets.carbs_g,
            fat_dev_g=targets.fat_g,
            protein_target_met_days=0,
            distinct_recipes=0,
            distinct_cuisines=0,
            main_ingredient_repeats=0,
            avg_prep_time_min=0.0,
            runtime_sec=runtime_sec,
            nodes_explored=nodes_explored,
            solver_status=solver_status,
        )

    violations: List[str] = []
    user_allergies = {a.lower().strip() for a in profile.allergies}
    if "fish" in user_allergies:
        user_allergies.add("shellfish")
    disliked = _expand_dislikes(profile.disliked_foods)

    daily_cals = [0.0] * DAYS_PER_WEEK
    daily_p = [0.0] * DAYS_PER_WEEK
    daily_c = [0.0] * DAYS_PER_WEEK
    daily_f = [0.0] * DAYS_PER_WEEK

    for a in assignments:
        r = a.recipe
        # H1: Allergens
        overlap = user_allergies & r.allergens
        if overlap:
            violations.append(f"H1 violation: {r.name} contains {overlap}")
        # H2: Diet
        if profile.diet_type not in r.diets:
            violations.append(f"H2 violation: {r.name} not compatible with {profile.diet_type}")
        # H3: Disliked foods
        if disliked:
            food_ingredients = [i.lower() for i in r.ingredients if "oil" not in i.lower()]
            blob = f"{r.name.lower()} {r.category.lower()} {' '.join(food_ingredients)}"
            for d in disliked:
                if d in blob:
                    violations.append(f"H3 violation: {r.name} contains disliked '{d}'")
                    break
        # H4: Meal type
        if a.meal_slot == "breakfast" and not used_breakfast_fallback and r.meal_type != "breakfast":
            violations.append(f"H4 violation: {r.name} is not a breakfast recipe")

        daily_cals[a.day] += a.calories
        daily_p[a.day] += a.protein_g
        daily_c[a.day] += a.carbs_g
        daily_f[a.day] += a.fat_g

    # H5: Daily calorie band
    cal_devs = [abs(c - targets.calorie_target) / max(1.0, targets.calorie_target) for c in daily_cals]
    for d, dev in enumerate(cal_devs):
        if dev > relaxed_band_pct + 1e-6:
            violations.append(
                f"H5 violation: Day {d+1} calories {daily_cals[d]:.0f} outside +-{relaxed_band_pct*100:.0f}% of {targets.calorie_target:.0f}"
            )

    # H6: Max uses of any recipe per week (default 2; scaled if pool < 11)
    rec_counts = Counter(a.recipe.recipe_id for a in assignments)
    for rid, cnt in rec_counts.items():
        if cnt > max_recipe_uses:
            violations.append(f"H6 violation: Recipe {rid} used {cnt} times (> {max_recipe_uses})")

    ing_counts = Counter(a.recipe.main_ingredient for a in assignments)
    main_ing_repeats = sum(max(0, cnt - 1) for cnt in ing_counts.values())

    score = compute_objective_score(assignments, profile, targets, weights)
    protein_met_days = sum(1 for p in daily_p if p >= targets.protein_g * 0.95)

    return PlanMetrics(
        hard_constraints_satisfied=(len(violations) == 0),
        violations=violations,
        success=(len(violations) == 0),
        relaxed_band_pct=relaxed_band_pct,
        objective_score=round(score, 4),
        calorie_deviation_pct=round(100.0 * sum(cal_devs) / DAYS_PER_WEEK, 2),
        max_daily_calorie_dev_pct=round(100.0 * max(cal_devs), 2),
        protein_dev_g=round(sum(abs(p - targets.protein_g) for p in daily_p) / DAYS_PER_WEEK, 2),
        carbs_dev_g=round(sum(abs(c - targets.carbs_g) for c in daily_c) / DAYS_PER_WEEK, 2),
        fat_dev_g=round(sum(abs(f - targets.fat_g) for f in daily_f) / DAYS_PER_WEEK, 2),
        protein_target_met_days=protein_met_days,
        distinct_recipes=len(rec_counts),
        distinct_cuisines=len({a.recipe.cuisine for a in assignments}),
        main_ingredient_repeats=main_ing_repeats,
        avg_prep_time_min=round(sum(a.recipe.prep_time_min for a in assignments) / 21.0, 1),
        runtime_sec=round(runtime_sec, 4),
        nodes_explored=nodes_explored,
        solver_status=solver_status,
    )
