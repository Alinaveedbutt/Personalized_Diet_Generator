"""Exhaustive stress test v2: every cuisine × diet_type × goal × sex × age bracket.

Uses Greedy (fast) as primary with fallback to CP-SAT for maximum coverage.
Reports any combination that fails to produce a valid 21-meal plan.
"""
import csv
import itertools
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.constraints import DEFAULT_WEIGHTS
from src.data_pipeline import load_recipes
from src.models import ACTIVITY_LEVELS, DIET_TYPES, GOALS, UserProfile
from src.nutrition import compute_nutrition_targets
from src.solvers import (
    BacktrackingCSPSolver,
    CPSATSolver,
    GreedyBaselineSolver,
    RandomBaselineSolver,
)

RESULTS = Path("results")
RESULTS.mkdir(exist_ok=True)

recipes = load_recipes()
all_cuisines = sorted({r.cuisine for r in recipes})

# Representative age brackets (edge cases + middle)
ages = [5, 15, 21, 40, 65, 90, 110]
sexes = ["male", "female"]
weight_kg = 70.0
height_cm = 170.0
activity = "moderate"

custom_weights = {**DEFAULT_WEIGHTS, "w4_preference": 5.0}

combos = list(itertools.product(ages, sexes, GOALS, DIET_TYPES, all_cuisines))
total = len(combos)
print(f"Total combinations to test: {total}")
print(f"  {len(ages)} age brackets × {len(sexes)} sexes × {len(GOALS)} goals "
      f"× {len(DIET_TYPES)} diets × {len(all_cuisines)} cuisines")
print()

rows = []
failures = []
t_start = time.perf_counter()

# Pre-build solver instances
random_solver = RandomBaselineSolver(seed=42, max_retries=50)
greedy_solver = GreedyBaselineSolver()
bt_solver = BacktrackingCSPSolver(time_limit_sec=3.0)
cpsat_solver = CPSATSolver(time_limit_sec=4.0)

for idx, (age, sex, goal, diet, cuisine) in enumerate(combos):
    if (idx + 1) % 200 == 0 or idx == 0:
        elapsed = time.perf_counter() - t_start
        pct = (idx + 1) / total * 100
        print(f"[{idx+1}/{total} {pct:.0f}%] elapsed={elapsed:.0f}s | {age}y {sex} {goal} {diet} {cuisine}")

    # Clamp weight for extreme ages
    w = weight_kg
    h = height_cm
    if age <= 10:
        w = 35.0  # min supported
        h = 140.0  # min supported

    p = UserProfile(
        profile_id=f"STRESS_{idx}",
        age=age, sex=sex, weight_kg=w, height_cm=h,
        activity_level=activity, goal=goal, diet_type=diet,
        allergies=[], disliked_foods=[], preferred_cuisines=[cuisine],
    )
    t = compute_nutrition_targets(p)

    # Test all 4 solvers
    solver_results = {}
    for solver in [random_solver, greedy_solver, bt_solver, cpsat_solver]:
        result = solver.solve(p, t, recipes, weights=custom_weights)
        ok = result.metrics.hard_constraints_satisfied and len(result.assignments) == 21
        matched_cuisine = sum(1 for a in result.assignments if a.recipe.cuisine == cuisine) if ok else 0
        solver_results[solver.name] = {
            "ok": ok,
            "score": round(result.metrics.objective_score, 3) if ok else -999.0,
            "cal_dev": round(result.metrics.calorie_deviation_pct, 2) if ok else 100.0,
            "cuisine_meals": matched_cuisine,
            "violations": len(result.metrics.violations),
        }

    any_ok = any(sr["ok"] for sr in solver_results.values())

    row = {
        "age": age, "sex": sex, "goal": goal, "diet": diet, "cuisine": cuisine,
        "any_ok": any_ok,
    }
    for sname, sr in solver_results.items():
        short = sname.split("(")[0].strip().replace(" ", "_").lower()
        row[f"{short}_ok"] = sr["ok"]
        row[f"{short}_score"] = sr["score"]
        row[f"{short}_cal_dev"] = sr["cal_dev"]
        row[f"{short}_viol"] = sr["violations"]
        row[f"{short}_cuisine"] = sr["cuisine_meals"]
    rows.append(row)

    if not any_ok:
        failures.append(row)
        print(f"  *** ALL FAIL: age={age} sex={sex} goal={goal} diet={diet} cuisine={cuisine}")

elapsed = time.perf_counter() - t_start

# Write full results
out_path = RESULTS / "exhaustive_stress_test.csv"
with open(out_path, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

# Summary per solver
print(f"\n{'='*70}")
print(f"EXHAUSTIVE STRESS TEST COMPLETE")
print(f"  Total combinations: {total}")
print(f"  All-solver-fail: {len(failures)}")
print(f"  Total time: {elapsed:.1f}s")
print()

for sname in ["Random", "Greedy", "Solver_A", "Solver_B"]:
    short = sname.split("(")[0].strip().replace(" ", "_").lower()
    ok_count = sum(1 for r in rows if r.get(f"{short}_ok", False))
    print(f"  {sname:12s}: {ok_count}/{total} passed ({ok_count/total*100:.1f}%)")

if failures:
    print(f"\n--- ALL-SOLVER FAILURES ---")
    for f in failures[:20]:
        print(f"  age={f['age']} sex={f['sex']} goal={f['goal']} diet={f['diet']} cuisine={f['cuisine']}")
else:
    print(f"\n  *** EVERY COMBINATION HAS AT LEAST ONE SOLVER THAT PRODUCES A VALID PLAN ***")
