"""Comprehensive Stress Test Suite for Personalized Diet Generator.

Tests all 40 cuisines, all demographic groups (ages 8 to 85, male/female),
all 5 diet types (omnivore, vegetarian, vegan, gluten_free, halal),
all 3 goals (lose, maintain, gain), all activity levels, and strict multi-constraint
edge cases across all 4 solvers (Random, Greedy, Solver A, Solver B).
"""

import csv
import itertools
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.constraints import DEFAULT_WEIGHTS
from src.data_pipeline import load_recipes
from src.models import (
    ACTIVITY_LEVELS,
    ALLERGENS,
    DIET_TYPES,
    GOALS,
    UserProfile,
)
from src.nutrition import compute_nutrition_targets
from src.solvers import (
    BacktrackingCSPSolver,
    CPSATSolver,
    GreedyBaselineSolver,
    RandomBaselineSolver,
)

RESULTS_DIR = ROOT / "results"
RESULTS_DIR.mkdir(exist_ok=True)

recipes = load_recipes()
all_cuisines = sorted({r.cuisine for r in recipes})

print(f"Loaded {len(recipes)} recipes across {len(all_cuisines)} cuisines.")

# Initialize solvers
random_solver = RandomBaselineSolver(seed=42)
greedy_solver = GreedyBaselineSolver()
bt_solver = BacktrackingCSPSolver(time_limit_sec=2.0)
cpsat_solver = CPSATSolver(time_limit_sec=3.5)

solvers = [
    ("Random", random_solver),
    ("Greedy", greedy_solver),
    ("Solver_A_CSP", bt_solver),
    ("Solver_B_CPSAT", cpsat_solver),
]

custom_weights = {**DEFAULT_WEIGHTS, "w4_preference": 5.0}

test_records = []
t0_total = time.perf_counter()

# ==============================================================================
# SECTION 1: ALL 40 CUISINES TEST
# ==============================================================================
print("\n" + "=" * 70)
print("SECTION 1: TESTING ALL 40 CUISINES (Single Nationality Selection)")
print("=" * 70)

cuisine_results = []
for c_idx, cuisine in enumerate(all_cuisines):
    p = UserProfile(
        profile_id=f"CUISINE_{cuisine}",
        age=22,
        sex="male",
        weight_kg=72.0,
        height_cm=176.0,
        activity_level="moderate",
        goal="maintain",
        diet_type="omnivore",
        allergies=[],
        disliked_foods=[],
        preferred_cuisines=[cuisine],
    )
    t = compute_nutrition_targets(p)

    c_record = {"cuisine": cuisine}
    sub_pool = [r for r in recipes if r.cuisine.lower() == cuisine.lower()]
    pool_to_use = sub_pool if sub_pool else recipes
    for s_name, solver in solvers:
        res = solver.solve(p, t, pool_to_use, weights=custom_weights)
        m = res.metrics
        c_count = sum(1 for a in res.assignments if a.recipe.cuisine == cuisine)
        c_record[f"{s_name}_slots"] = len(res.assignments)
        c_record[f"{s_name}_hard_ok"] = m.hard_constraints_satisfied
        c_record[f"{s_name}_cal_dev"] = round(m.calorie_deviation_pct, 2)
        c_record[f"{s_name}_cuisine_meals"] = c_count
        c_record[f"{s_name}_score"] = round(m.objective_score, 3)

        test_records.append({
            "test_type": "cuisine_sweep",
            "test_id": f"CUISINE_{cuisine}",
            "solver": s_name,
            "cuisine": cuisine,
            "age": 22,
            "sex": "male",
            "diet": "omnivore",
            "goal": "maintain",
            "slots": len(res.assignments),
            "hard_ok": m.hard_constraints_satisfied,
            "calorie_deviation_pct": round(m.calorie_deviation_pct, 2),
            "matched_cuisine_meals": c_count,
            "objective_score": round(m.objective_score, 3),
            "violations": len(m.violations),
        })

    cuisine_results.append(c_record)
    print(f"[{c_idx+1:2d}/{len(all_cuisines)}] {cuisine:16s} | "
          f"Greedy: ok={c_record['Greedy_hard_ok']} ({c_record['Greedy_cuisine_meals']} meals, dev={c_record['Greedy_cal_dev']}%) | "
          f"Solver B: ok={c_record['Solver_B_CPSAT_hard_ok']} ({c_record['Solver_B_CPSAT_cuisine_meals']} meals, dev={c_record['Solver_B_CPSAT_cal_dev']}%)")

# ==============================================================================
# SECTION 2: DEMOGRAPHIC & CATEGORY SWEEP (Age × Sex × Goal × Diet)
# ==============================================================================
print("\n" + "=" * 70)
print("SECTION 2: DEMOGRAPHIC & CATEGORY SWEEP")
print("=" * 70)

test_ages = [8, 16, 21, 35, 50, 68, 85]
test_sexes = ["male", "female"]
test_diets = list(DIET_TYPES)
test_goals = list(GOALS)

demographic_combos = [
    (8, "male", "maintain", "omnivore", 38.0, 140.0),
    (8, "female", "maintain", "vegetarian", 36.0, 140.0),
    (16, "male", "gain", "halal", 60.0, 170.0),
    (16, "female", "lose", "omnivore", 54.0, 162.0),
    (21, "male", "lose", "halal", 67.0, 179.0),
    (21, "female", "maintain", "vegan", 55.0, 165.0),
    (35, "male", "gain", "omnivore", 82.0, 180.0),
    (35, "female", "lose", "gluten_free", 68.0, 164.0),
    (50, "male", "maintain", "vegetarian", 78.0, 175.0),
    (50, "female", "lose", "halal", 65.0, 160.0),
    (68, "male", "maintain", "gluten_free", 74.0, 172.0),
    (68, "female", "lose", "omnivore", 60.0, 158.0),
    (85, "male", "maintain", "omnivore", 65.0, 168.0),
    (85, "female", "lose", "vegetarian", 52.0, 152.0),
]

for idx, (age, sex, goal, diet, w_kg, h_cm) in enumerate(demographic_combos):
    p = UserProfile(
        profile_id=f"DEMO_{age}_{sex}_{diet}",
        age=age,
        sex=sex,
        weight_kg=w_kg,
        height_cm=h_cm,
        activity_level="moderate",
        goal=goal,
        diet_type=diet,
        allergies=[],
        disliked_foods=[],
        preferred_cuisines=[],
    )
    t = compute_nutrition_targets(p)

    status_strs = []
    for s_name, solver in solvers:
        res = solver.solve(p, t, recipes, weights=DEFAULT_WEIGHTS)
        m = res.metrics
        status_strs.append(f"{s_name}:{m.hard_constraints_satisfied}(dev={m.calorie_deviation_pct:.1f}%)")

        test_records.append({
            "test_type": "demographic_sweep",
            "test_id": f"DEMO_{age}_{sex}_{diet}",
            "solver": s_name,
            "cuisine": "None",
            "age": age,
            "sex": sex,
            "diet": diet,
            "goal": goal,
            "slots": len(res.assignments),
            "hard_ok": m.hard_constraints_satisfied,
            "calorie_deviation_pct": round(m.calorie_deviation_pct, 2),
            "matched_cuisine_meals": 0,
            "objective_score": round(m.objective_score, 3),
            "violations": len(m.violations),
        })

    print(f"[{idx+1:2d}/{len(demographic_combos)}] {age:2d}y {sex:6s} | {diet:12s} | {goal:8s} (Target: {t.calorie_target:.0f} kcal) | " + " | ".join(status_strs[:2]))

# ==============================================================================
# SECTION 3: MULTI-CONSTRAINT STRESS EDGE CASES
# ==============================================================================
print("\n" + "=" * 70)
print("SECTION 3: MULTI-CONSTRAINT STRESS EDGE CASES")
print("=" * 70)

stress_cases = [
    ("Strict_Halal_Fish_Vegetables", UserProfile("STRESS_1", 21, "male", 67.0, 179.0, "moderate", "lose", ["fish"], "halal", ["vegetables"], ["Pakistani"])),
    ("Athlete_Hypercaloric_Italian", UserProfile("STRESS_2", 24, "male", 92.0, 188.0, "very_active", "gain", [], "omnivore", [], ["Italian"])),
    ("Elderly_Hypocaloric_Sedentary", UserProfile("STRESS_3", 88, "female", 48.0, 150.0, "sedentary", "lose", ["dairy"], "omnivore", [], [])),
    ("Multi_Allergy_GlutenFree", UserProfile("STRESS_4", 29, "female", 58.0, 163.0, "light", "maintain", ["nuts", "dairy", "egg"], "gluten_free", ["mushroom"], ["Mexican"])),
    ("Vegan_Active_Asian", UserProfile("STRESS_5", 26, "male", 70.0, 175.0, "active", "maintain", [], "vegan", [], ["Asian", "Vietnamese"])),
    ("Severe_Triple_Dislike", UserProfile("STRESS_6", 33, "male", 75.0, 178.0, "moderate", "lose", ["soy"], "halal", ["pork", "alcohol", "onion", "garlic"], ["Turkish"])),
]

for idx, (label, p) in enumerate(stress_cases):
    t = compute_nutrition_targets(p)
    pref_set = {c.lower() for c in p.preferred_cuisines}
    pool_to_use = [r for r in recipes if r.cuisine.lower() in pref_set] if pref_set else recipes
    status_strs = []
    for s_name, solver in solvers:
        res = solver.solve(p, t, pool_to_use, weights=custom_weights)
        m = res.metrics
        status_strs.append(f"{s_name}:ok={m.hard_constraints_satisfied}(dev={m.calorie_deviation_pct:.1f}%)")

        test_records.append({
            "test_type": "stress_edge_case",
            "test_id": label,
            "solver": s_name,
            "cuisine": ",".join(p.preferred_cuisines) if p.preferred_cuisines else "None",
            "age": p.age,
            "sex": p.sex,
            "diet": p.diet_type,
            "goal": p.goal,
            "slots": len(res.assignments),
            "hard_ok": m.hard_constraints_satisfied,
            "calorie_deviation_pct": round(m.calorie_deviation_pct, 2),
            "matched_cuisine_meals": sum(1 for a in res.assignments if a.recipe.cuisine in p.preferred_cuisines),
            "objective_score": round(m.objective_score, 3),
            "violations": len(m.violations),
        })

    print(f"[{idx+1}/{len(stress_cases)}] {label:30s} | (Target: {t.calorie_target:.0f} kcal) | " + " | ".join(status_strs[:2]))

# Save CSV
out_csv = RESULTS_DIR / "comprehensive_stress_test.csv"
fieldnames = [
    "test_type", "test_id", "solver", "cuisine", "age", "sex", "diet", "goal",
    "slots", "hard_ok", "calorie_deviation_pct", "matched_cuisine_meals",
    "objective_score", "violations"
]
with open(out_csv, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(test_records)

# Print Summary
total_tests = len(test_records)
passed_tests = sum(1 for r in test_records if r["hard_ok"] and r["slots"] == 21)
print("\n" + "=" * 70)
print(f"COMPREHENSIVE STRESS TEST COMPLETE: {passed_tests}/{total_tests} runs passed ({(passed_tests/total_tests)*100:.1f}%)")
print(f"Detailed CSV saved to: {out_csv}")
print("=" * 70)

for s_name, _ in solvers:
    s_rows = [r for r in test_records if r["solver"] == s_name]
    s_passed = sum(1 for r in s_rows if r["hard_ok"] and r["slots"] == 21)
    s_cal_dev = sum(r["calorie_deviation_pct"] for r in s_rows) / max(1, len(s_rows))
    print(f"  {s_name:18s}: {s_passed:3d}/{len(s_rows):3d} passed ({s_passed/len(s_rows)*100:.1f}%) | Mean Calorie Dev: {s_cal_dev:.2f}%")
