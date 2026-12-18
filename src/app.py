"""Streamlit interactive web interface for the Personalized Diet Generator."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import altair as alt
import pandas as pd
import streamlit as st

from src.constraints import DEFAULT_WEIGHTS
from src.data_pipeline import load_recipes
from src.models import ACTIVITY_LEVELS, ALLERGENS, DAYS_PER_WEEK, DIET_TYPES, GOALS, UserProfile
from src.nutrition import compute_nutrition_targets
from src.solvers import (
    BacktrackingCSPSolver,
    CPSATSolver,
    GreedyBaselineSolver,
    RandomBaselineSolver,
)

st.set_page_config(page_title="Personalized Diet Generator (COMP 360)", layout="wide")

st.title("Personalized Diet Generator")


@st.cache_resource
def get_recipes():
    return load_recipes()


recipes = get_recipes()

with st.sidebar:
    st.header("User Profile & Constraints")
    age = st.number_input("Age", min_value=1, max_value=120, value=22, step=1)
    sex = st.selectbox("Sex", ["male", "female"])
    weight_kg = st.number_input("Weight (kg)", 35.0, 250.0, 75.0, step=1.0)
    height_cm = st.number_input("Height (cm)", 130.0, 220.0, 175.0, step=1.0)
    activity = st.selectbox("Activity Level", ACTIVITY_LEVELS, index=2)
    goal = st.selectbox("Goal", GOALS, index=0)
    diet = st.selectbox("Diet Type", DIET_TYPES, index=0)
    allergies = st.multiselect("Allergies", ALLERGENS, default=[])
    dislikes_raw = st.text_input("Disliked Foods (comma-separated)", value="", placeholder="e.g. mushroom, olive, vegetables")
    cuisines = st.multiselect(
        "Preferred Cuisines",
        sorted({r.cuisine for r in recipes}),
        default=[],
        help="Select one or more cuisines. If selected, your entire 7-day meal plan will be strictly limited to the chosen country/countries!",
    )
    solver_choice = st.selectbox(
        "AI Solver",
        [
            "Solver B (OR-Tools CP-SAT)",
            "Solver A (Backtracking CSP)",
            "Greedy Baseline",
            "Random Baseline",
        ],
    )
    run_btn = st.button("Generate 7-Day Meal Plan", type="primary", use_container_width=True)

tab_planner, tab_benchmarks = st.tabs(["7-Day Meal Planner", "Experiment Results & Audit"])

with tab_planner:
    disliked = [d.strip() for d in dislikes_raw.split(",") if d.strip()]
    profile = UserProfile(
        profile_id="STREAMLIT_USER",
        age=age,
        sex=sex,
        weight_kg=weight_kg,
        height_cm=height_cm,
        activity_level=activity,
        goal=goal,
        allergies=allergies,
        diet_type=diet,
        disliked_foods=disliked,
        preferred_cuisines=cuisines,
    )
    targets = compute_nutrition_targets(profile)

    profile_sig = (age, sex, weight_kg, height_cm, activity, goal, diet, tuple(allergies), tuple(disliked), tuple(cuisines), solver_choice)

    if run_btn:
        # Strict cuisine filtering: when cuisines are selected, use ONLY recipes from those cuisines!
        active_recipes = recipes
        strict_cuisines_active = False
        if cuisines:
            cuisine_set = {c.lower() for c in cuisines}
            matched_pool = [r for r in recipes if r.cuisine.lower() in cuisine_set]
            if matched_pool:
                active_recipes = matched_pool
                strict_cuisines_active = True

        custom_weights = None
        if cuisines:
            custom_weights = {**DEFAULT_WEIGHTS, "w4_preference": 5.0}

        with st.spinner(f"Running {solver_choice}..."):
            # Build a solver chain: try the user's choice first; if it returns
            # infeasible, automatically fall back through stronger solvers.
            solver_chain = []
            if solver_choice.startswith("Solver B"):
                solver_chain = [
                    CPSATSolver(time_limit_sec=6.0),
                    BacktrackingCSPSolver(time_limit_sec=4.0),
                    GreedyBaselineSolver(),
                ]
            elif solver_choice.startswith("Solver A"):
                solver_chain = [
                    BacktrackingCSPSolver(time_limit_sec=5.0),
                    GreedyBaselineSolver(),
                    CPSATSolver(time_limit_sec=6.0),
                ]
            elif solver_choice.startswith("Greedy"):
                solver_chain = [
                    GreedyBaselineSolver(),
                    BacktrackingCSPSolver(time_limit_sec=4.0),
                    CPSATSolver(time_limit_sec=6.0),
                ]
            else:
                solver_chain = [
                    RandomBaselineSolver(),
                    GreedyBaselineSolver(),
                    BacktrackingCSPSolver(time_limit_sec=4.0),
                ]

            result_plan = None
            used_fallback = False
            for solver in solver_chain:
                plan = solver.solve(profile, targets, active_recipes, weights=custom_weights)
                if plan.assignments and plan.metrics.hard_constraints_satisfied:
                    result_plan = plan
                    if solver is not solver_chain[0]:
                        used_fallback = True
                    break

            if result_plan is None:
                # If primary chain didn't satisfy tight bounds, run Greedy directly on active_recipes
                result_plan = GreedyBaselineSolver().solve(profile, targets, active_recipes, weights=custom_weights)
                used_fallback = True

            st.session_state["last_plan"] = result_plan
            st.session_state["last_used_fallback"] = used_fallback
            st.session_state["last_targets"] = targets
            st.session_state["last_profile_str"] = (
                f"**Active Profile:** {age}y {sex.title()} | {weight_kg:.1f} kg | {height_cm:.1f} cm | "
                f"Activity: {activity} | Goal: {goal} | Diet: {diet} | "
                f"Allergies: {', '.join(allergies) if allergies else 'None'}"
            )
            st.session_state["last_sig"] = profile_sig

    plan = st.session_state.get("last_plan")
    if plan is None:
        st.info("Configure your profile and constraints in the sidebar, then click **Generate 7-Day Meal Plan**.")
    else:
        if st.session_state.get("last_sig") != profile_sig:
            st.warning("Sidebar inputs changed since this plan was generated. Click **Generate 7-Day Meal Plan** to re-solve.")

        shown_targets = st.session_state["last_targets"]
        st.caption(st.session_state["last_profile_str"])
        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("BMR", f"{shown_targets.bmr:.0f} kcal")
        c2.metric("TDEE", f"{shown_targets.tdee:.0f} kcal")
        c3.metric("Daily Target", f"{shown_targets.calorie_target:.0f} kcal")
        c4.metric("Protein Target", f"{shown_targets.protein_g:.0f} g/day")
        c5.metric("Carbs / Fat", f"{shown_targets.carbs_g:.0f}g / {shown_targets.fat_g:.0f}g")

        m = plan.metrics

        if not plan.assignments:
            st.error(f"Infeasible: {plan.infeasibility_reason}")
        else:
            if st.session_state.get("last_used_fallback"):
                st.info(f"The selected solver could not find a plan with these constraints, so an alternative solver ({plan.solver_name}) was used automatically.")

            if m.hard_constraints_satisfied:
                st.success(
                    f"All Constraints Satisfied (Calorie band: ±{m.relaxed_band_pct*100:.0f}%) | "
                    f"Score: {m.objective_score:.3f} | Mean Cal Dev: {m.calorie_deviation_pct:.2f}% | "
                    f"Runtime: {m.runtime_sec:.2f}s"
                )
            else:
                st.warning(f"Some constraint violations ({len(m.violations)}): " + "; ".join(m.violations[:3]))

            # Show cuisine coverage info if preferred cuisines were selected for this plan
            plan_cuisines = plan.profile.preferred_cuisines
            if plan_cuisines:
                pref_set = {c.lower() for c in plan_cuisines}
                pref_count = sum(1 for a in plan.assignments if a.recipe.cuisine.lower() in pref_set)
                cuisine_str = "cuisine" if len(plan_cuisines) == 1 else "cuisines"
                if pref_count == len(plan.assignments):
                    st.success(
                        f"100% of meals ({pref_count} / 21) match your selected {cuisine_str}: {', '.join(plan_cuisines)}. "
                        f"No meals from unselected cuisines."
                    )
                else:
                    st.caption(
                        f"Preferred {cuisine_str} coverage: **{pref_count} / 21** meals are from {', '.join(plan_cuisines)}."
                    )

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Distinct Recipes", f"{m.distinct_recipes} / 21")
            m2.metric("Distinct Cuisines", f"{m.distinct_cuisines}")
            m3.metric("Protein Met Days", f"{m.protein_target_met_days} / 7")
            m4.metric("Avg Prep Time", f"{m.avg_prep_time_min:.1f} min")

            daily_rows = []
            for d in range(DAYS_PER_WEEK):
                d_meals = [a for a in plan.assignments if a.day == d]
                daily_rows.append({
                    "Day": f"Day {d+1}",
                    "Calories": round(sum(a.calories for a in d_meals), 0),
                    "Target": round(shown_targets.calorie_target, 0),
                    "Protein (g)": round(sum(a.protein_g for a in d_meals), 1),
                    "Carbs (g)": round(sum(a.carbs_g for a in d_meals), 1),
                    "Fat (g)": round(sum(a.fat_g for a in d_meals), 1),
                })

            st.subheader("Daily Calories vs. Target")
            chart_df = pd.DataFrame(daily_rows)
            bars = (
                alt.Chart(chart_df)
                .mark_bar(color="#1f77b4", cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
                .encode(
                    x=alt.X("Day:N", sort=None, title="Day"),
                    y=alt.Y("Calories:Q", title="Calories (kcal)"),
                    tooltip=["Day", "Calories", "Target", "Protein (g)", "Carbs (g)", "Fat (g)"],
                )
            )
            target_line = (
                alt.Chart(chart_df)
                .mark_rule(color="#ea4335", strokeDash=[6, 4], strokeWidth=2)
                .encode(y="Target:Q")
            )
            st.altair_chart((bars + target_line).properties(height=300), use_container_width=True)

            st.subheader("Weekly Meal Schedule")
            sched_rows = []
            for a in plan.assignments:
                sched_rows.append({
                    "Day": f"Day {a.day + 1}",
                    "Meal": a.meal_slot.title(),
                    "Recipe": a.recipe.name,
                    "Portion": f"{a.portion:.1f}x",
                    "Cuisine": a.recipe.cuisine,
                    "Calories": round(a.calories, 0),
                    "Protein (g)": round(a.protein_g, 1),
                    "Carbs (g)": round(a.carbs_g, 1),
                    "Fat (g)": round(a.fat_g, 1),
                    "Prep (min)": a.recipe.prep_time_min,
                    "Video Tutorial": a.recipe.youtube_url or None,
                })
            st.dataframe(
                pd.DataFrame(sched_rows),
                use_container_width=True,
                hide_index=True,
                column_config={
                    "Video Tutorial": st.column_config.LinkColumn(
                        "Video Tutorial",
                        help="Verified YouTube cooking tutorial for this recipe",
                        display_text="Watch Video",
                    ),
                },
            )

            st.subheader("Cooking Guide, Ingredients & Video Tutorials")
            day_options = sorted({a.day for a in plan.assignments})
            selected_day = st.selectbox(
                "Select Day",
                options=day_options,
                format_func=lambda d: f"Day {d + 1}",
                key="cooking_guide_day",
            )
            day_meals = [a for a in plan.assignments if a.day == selected_day]
            for a in day_meals:
                recipe = a.recipe
                header = (
                    f"{a.meal_slot.title()}: {recipe.name} "
                    f"({recipe.cuisine} | {a.portion:.1f}x portion | {round(a.calories)} kcal)"
                )
                with st.expander(header, expanded=True):
                    meta_parts = [f"Prep: {recipe.prep_time_min} min"]
                    if recipe.category:
                        meta_parts.append(f"Category: {recipe.category}")
                    if recipe.youtube_channel:
                        meta_parts.append(f"Channel: {recipe.youtube_channel}")
                    st.caption(" | ".join(meta_parts))

                    link_cols = st.columns(2)
                    with link_cols[0]:
                        if recipe.youtube_url:
                            yt_label = (
                                f"Watch Tutorial ({recipe.youtube_channel})"
                                if recipe.youtube_channel
                                else "Watch Video Tutorial"
                            )
                            st.link_button(yt_label, recipe.youtube_url, use_container_width=True)
                            if recipe.youtube_title:
                                st.caption(recipe.youtube_title)
                    with link_cols[1]:
                        if recipe.source_url:
                            st.link_button("Written Recipe Source", recipe.source_url, use_container_width=True)

                    ing_col, inst_col = st.columns([1, 2])
                    with ing_col:
                        st.markdown("**Ingredients (scaled for your portion)**")
                        if recipe.ingredient_grams:
                            for ing, grams in recipe.ingredient_grams.items():
                                scaled_g = (grams / 4.0) * a.portion
                                st.markdown(f"- {ing}: {scaled_g:.0f} g")
                        elif recipe.ingredients:
                            for ing in recipe.ingredients:
                                st.markdown(f"- {ing}")
                        else:
                            st.caption("Ingredient list unavailable.")

                    with inst_col:
                        st.markdown("**Preparation Steps**")
                        if recipe.instructions:
                            st.write(recipe.instructions)
                        else:
                            st.caption("Preparation steps unavailable; use the linked video tutorial above.")

with tab_benchmarks:
    results_dir = Path(__file__).resolve().parent.parent / "results"
    if (results_dir / "benchmark_summary.csv").exists():
        st.subheader("Benchmark Summary (120 Regular + 12 Stress Profiles)")
        sum_df = pd.read_csv(results_dir / "benchmark_summary.csv")
        st.dataframe(sum_df[sum_df["group"] == "all"], use_container_width=True, hide_index=True)

        col_a, col_b = st.columns(2)
        if (results_dir / "figures" / "fig1_solver_comparison.png").exists():
            col_a.image(str(results_dir / "figures" / "fig1_solver_comparison.png"))
        if (results_dir / "figures" / "fig2_calorie_protein_accuracy.png").exists():
            col_b.image(str(results_dir / "figures" / "fig2_calorie_protein_accuracy.png"))
        if (results_dir / "figures" / "fig3_ablation_nodes_success.png").exists():
            col_a.image(str(results_dir / "figures" / "fig3_ablation_nodes_success.png"))
        if (results_dir / "figures" / "fig4_dataset_audit.png").exists():
            col_b.image(str(results_dir / "figures" / "fig4_dataset_audit.png"))
    else:
        st.info("Run `python -m src.experiments` to populate benchmark results and figures.")
