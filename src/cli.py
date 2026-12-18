"""Command-line interface for generating and inspecting a 7-day personalized meal plan."""

import argparse
from typing import List

from src.data_pipeline import load_recipes
from src.models import DAYS_PER_WEEK, MealPlan, UserProfile
from src.nutrition import compute_nutrition_targets
from src.solvers import (
    BacktrackingCSPSolver,
    CPSATSolver,
    GreedyBaselineSolver,
    RandomBaselineSolver,
)

PRESETS = {
    "halal_cut": UserProfile(
        profile_id="CLI_HALAL_CUT",
        age=22,
        sex="male",
        weight_kg=78.0,
        height_cm=176.0,
        activity_level="moderate",
        goal="lose",
        allergies=["nuts"],
        diet_type="halal",
        disliked_foods=["mushroom"],
        preferred_cuisines=["Pakistani", "Italian"],
        liked_foods=["chicken", "rice"],
    ),
    "vegan_stress": UserProfile(
        profile_id="CLI_VEGAN_STRESS",
        age=26,
        sex="female",
        weight_kg=60.0,
        height_cm=165.0,
        activity_level="active",
        goal="maintain",
        allergies=["nuts", "soy"],
        diet_type="vegan",
        disliked_foods=[],
        preferred_cuisines=["India", "Pakistani", "Asian"],
        liked_foods=["lentils", "chickpeas"],
    ),
    "athlete_gain": UserProfile(
        profile_id="CLI_ATHLETE_GAIN",
        age=24,
        sex="male",
        weight_kg=72.0,
        height_cm=180.0,
        activity_level="very_active",
        goal="gain",
        allergies=[],
        diet_type="omnivore",
        disliked_foods=[],
        preferred_cuisines=["United States", "British"],
        liked_foods=["chicken", "salmon", "egg"],
    ),
}


def print_plan(plan: MealPlan) -> None:
    """Pretty-print nutrition targets, 7-day meal schedule, and verification."""
    p = plan.profile
    t = plan.targets
    m = plan.metrics

    print("=" * 78)
    print(f"PERSONALIZED 7-DAY MEAL PLAN  |  Solver: {plan.solver_name}")
    print("=" * 78)
    print(
        f"Profile: {p.age}y {p.sex}, {p.weight_kg} kg, {p.height_cm} cm | "
        f"Activity: {p.activity_level} | Goal: {p.goal} | Diet: {p.diet_type}"
    )
    print(
        f"Allergies: {p.allergies or 'None'} | Dislikes: {p.disliked_foods or 'None'} | "
        f"Preferred Cuisines: {p.preferred_cuisines or 'Any'}"
    )
    print(
        f"Targets: BMR={t.bmr:.0f} kcal | TDEE={t.tdee:.0f} kcal | "
        f"Daily Target={t.calorie_target:.0f} kcal "
        f"(P={t.protein_g:.0f}g, C={t.carbs_g:.0f}g, F={t.fat_g:.0f}g, Fiber={t.fiber_g:.0f}g)"
    )
    print("-" * 78)

    if not plan.assignments:
        print(f"INFEASIBLE: {plan.infeasibility_reason}")
        return

    for d in range(DAYS_PER_WEEK):
        day_meals = [a for a in plan.assignments if a.day == d]
        d_cal = sum(a.calories for a in day_meals)
        d_p = sum(a.protein_g for a in day_meals)
        d_c = sum(a.carbs_g for a in day_meals)
        d_f = sum(a.fat_g for a in day_meals)
        print(f"\nDay {d + 1}  (Total: {d_cal:.0f} kcal | P: {d_p:.0f}g | C: {d_c:.0f}g | F: {d_f:.0f}g)")
        for a in day_meals:
            print(
                f"  - {a.meal_slot.title():9s}: {a.recipe.name:38s} [{a.portion:.1f}x] "
                f"| {a.calories:5.0f} kcal | P:{a.protein_g:4.0f}g | {a.recipe.cuisine} ({a.recipe.prep_time_min}m)"
            )

    print("\n" + "-" * 78)
    print("INDEPENDENT VERIFICATION & METRICS:")
    print(
        f"  Hard Constraints (H1-H6): {'PASSED' if m.hard_constraints_satisfied else 'FAILED'} "
        f"(Calorie Band: +-{m.relaxed_band_pct*100:.0f}%)"
    )
    if m.violations:
        for v in m.violations[:5]:
            print(f"    ! {v}")
    print(
        f"  Objective Score: {m.objective_score:.3f} | Mean Cal Dev: {m.calorie_deviation_pct:.2f}% "
        f"| Protein Met Days: {m.protein_target_met_days}/7"
    )
    print(
        f"  Variety: {m.distinct_recipes}/21 recipes, {m.distinct_cuisines} cuisines "
        f"| Avg Prep: {m.avg_prep_time_min:.1f} min | Runtime: {m.runtime_sec:.3f}s"
    )
    print("=" * 78)


def main():
    parser = argparse.ArgumentParser(description="Personalized Diet Generator CLI (COMP 360)")
    parser.add_argument("--preset", choices=list(PRESETS.keys()), default="halal_cut", help="Preset user profile")
    parser.add_argument("--solver", choices=["random", "greedy", "csp", "cpsat"], default="cpsat", help="AI solver to run")
    parser.add_argument("--age", type=int)
    parser.add_argument("--sex", choices=["male", "female"])
    parser.add_argument("--weight", type=float)
    parser.add_argument("--height", type=float)
    parser.add_argument("--activity", choices=["sedentary", "light", "moderate", "active", "very_active"])
    parser.add_argument("--goal", choices=["lose", "maintain", "gain"])
    parser.add_argument("--diet", choices=["omnivore", "halal", "vegetarian", "vegan", "gluten_free"])
    parser.add_argument("--allergies", nargs="*", default=None)
    parser.add_argument("--cuisines", nargs="*", default=None)
    args = parser.parse_args()

    profile = PRESETS[args.preset]
    if args.age:
        profile.age = args.age
    if args.sex:
        profile.sex = args.sex
    if args.weight:
        profile.weight_kg = args.weight
    if args.height:
        profile.height_cm = args.height
    if args.activity:
        profile.activity_level = args.activity
    if args.goal:
        profile.goal = args.goal
    if args.diet:
        profile.diet_type = args.diet
    if args.allergies is not None:
        profile.allergies = args.allergies
    if args.cuisines is not None:
        profile.preferred_cuisines = args.cuisines

    recipes = load_recipes()
    active_recipes = recipes
    if profile.preferred_cuisines:
        cuisine_set = {c.lower().strip() for c in profile.preferred_cuisines}
        matched = [r for r in recipes if r.cuisine.lower() in cuisine_set]
        if matched:
            active_recipes = matched

    targets = compute_nutrition_targets(profile)

    solver_map = {
        "random": RandomBaselineSolver(),
        "greedy": GreedyBaselineSolver(),
        "csp": BacktrackingCSPSolver(time_limit_sec=5.0),
        "cpsat": CPSATSolver(time_limit_sec=5.0),
    }
    plan = solver_map[args.solver].solve(profile, targets, active_recipes)
    print_plan(plan)


if __name__ == "__main__":
    main()
