# Personalized Diet Generator

A 7-day personalized meal planning application powered by Constraint Satisfaction and Optimization. Given a user's body metrics, fitness goal, dietary rules, allergies, disliked ingredients, and preferred cuisines, it generates a balanced 21-meal weekly schedule (Breakfast, Lunch, Dinner across 7 days) complete with portion scaling, preparation instructions, and verified YouTube cooking tutorials.

---

## What You Can Do With It

- **Calculate Personal Nutrition Targets:** Computes daily calorie, protein, carbohydrate, fat, and fiber targets from age, sex, weight, height, activity level (`sedentary`, `light`, `moderate`, `active`, `very_active`), and goal (`lose`, `maintain`, `gain`) using Mifflin-St Jeor BMR, FAO/WHO/UNU PAL multipliers, and IOM macronutrient ranges.
- **Enforce Hard Dietary & Preference Constraints:**
  - **5 Diet Types:** `omnivore`, `halal`, `vegetarian`, `vegan`, and `gluten_free`.
  - **Allergen Filtering:** Excludes recipes containing selected allergens (such as `nuts`, `dairy`, `eggs`, `fish`, `shellfish`, `soy`, or `gluten`).
  - **Disliked Foods:** Filters out recipes containing any comma-separated disliked ingredients.
  - **Strict Cuisine Selection:** Restricts all 21 meals strictly to the country or cuisines you choose across **40 cuisines** (or lets the planner draw globally if left unselected).
- **Generate & Inspect 7-Day Meal Plans (Streamlit Web App):**
  - Compare daily calorie and macronutrient intake against targets with interactive charts and compliance metrics.
  - View the full **Weekly Meal Schedule** with portion multipliers (`0.5x` to `2.0x`), nutrition breakdown, prep time, and clickable `Watch Video` links.
  - Use the **Cooking Guide, Ingredients & Video Tutorials** section to inspect any day's Breakfast, Lunch, and Dinner with portion-scaled ingredient weights in grams, step-by-step preparation instructions, verified YouTube tutorial links, and written recipe links where available.
- **Run from CLI or Benchmark Suite:** Generate plans directly from the terminal via `src.cli` or inspect solver comparison metrics in the web app's **Experiment Results** tab.

---

## The 4 Planning Models

All four planners in `src/solvers.py` share the same hard-constraint filter and soft-objective evaluator (`src/constraints.py`), using progressive calorie-band fallback (`±10%` → `±15%` → `±20%`) when tight constraints require it:

1. **Random Baseline (`RandomBaselineSolver`):** Samples feasible recipes per meal slot with randomized portion selection as a lower-bound comparison.
2. **Greedy Baseline (`GreedyBaselineSolver`):** Builds the 7-day plan slot by slot by picking the locally best-scoring recipe and portion at each step.
3. **Solver A — Backtracking CSP (`BacktrackingCSPSolver`):** Exact Constraint Satisfaction solver using Minimum Remaining Values (MRV) variable ordering, forward checking, and branch-and-bound pruning.
4. **Solver B — OR-Tools CP-SAT (`CPSATSolver`):** Integer constraint optimization built with Google OR-Tools CP-SAT, warm-started from a greedy solution to optimize calorie accuracy, macro balance, variety, and prep time.

---

## About the Dataset

- **934 cleaned and audited recipes** stored in `data/processed/recipes_cleaned.csv`, spanning **40 cuisines/countries**.
- **Complete Diet Coverage Across All 40 Cuisines:** Every cuisine includes eligible recipes across all 5 supported diets (`omnivore`: 934, `halal`: 749, `vegetarian`: 435, `vegan`: 130, `gluten_free`: 416).
- **Nutritional & Media Enrichment:** Built from TheMealDB recipes and curated regional dishes matched against USDA/OFF nutrient data, normalized to 4-serving batches, conservatively tagged for allergens and diets, and paired with cooking instructions plus verified YouTube cooking tutorials (`934 / 934` recipes) and written recipe URLs (`607 / 934` recipes).

---

## Setup & Running Locally

Requires **Python 3.10 – 3.12 (64-bit)**.

```powershell
# Create and activate a virtual environment
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt

# Launch the interactive Streamlit web app
streamlit run src/app.py
```

### CLI Usage

```powershell
# Run a preset profile
python -m src.cli --preset halal_cut --solver cpsat

# Run with custom user parameters
python -m src.cli --age 24 --sex female --weight 62 --height 166 --activity active --goal maintain --diet vegetarian --allergies nuts --solver csp
```
