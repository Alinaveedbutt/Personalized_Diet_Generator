"""Experimental evaluation, weight tuning, ablation study, and figure generation.

Implements Milestone 2 Section 4.1 & Section 5:
1. Grid-search weight tuning on 30 development profiles.
2. Main benchmark comparing Random, Greedy, Solver A (Backtracking CSP),
   and Solver B (OR-Tools CP-SAT) on 120 regular + 12 stress profiles.
3. Paired Wilcoxon signed-rank tests and Solver A optimality gap.
4. Solver A ablation study (MRV and Forward Checking).
5. Publication-ready matplotlib figures in results/figures/.
"""

import json
from pathlib import Path
from typing import Dict, List

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

from src.constraints import DEFAULT_WEIGHTS
from src.data_pipeline import build_clean_dataset, load_recipes
from src.nutrition import compute_nutrition_targets
from src.profiles import load_profiles
from src.solvers import (
    BacktrackingCSPSolver,
    CPSATSolver,
    GreedyBaselineSolver,
    RandomBaselineSolver,
)

RESULTS_DIR = Path(__file__).resolve().parent.parent / "results"
FIGURES_DIR = RESULTS_DIR / "figures"


def run_weight_tuning(dev_profiles, recipes) -> Dict[str, float]:
    """Evaluate candidate weight configurations on 30 dev profiles."""
    candidates = [
        ("Default", DEFAULT_WEIGHTS),
        ("NutritionFocused", {**DEFAULT_WEIGHTS, "w1_protein": 2.5, "w5_cal_dev": 3.0, "w3_variety": 1.2}),
        ("VarietyFocused", {**DEFAULT_WEIGHTS, "w3_variety": 2.5, "w7_repetition": 1.8, "w5_cal_dev": 2.0}),
        ("CalorieStrict", {**DEFAULT_WEIGHTS, "w5_cal_dev": 3.5, "w2_macro": 1.8}),
        ("QuickPrep", {**DEFAULT_WEIGHTS, "w6_prep_time": 1.5, "w4_preference": 1.4}),
    ]
    solver = GreedyBaselineSolver()
    rows = []
    best_cfg_name = "Default"
    best_cfg = DEFAULT_WEIGHTS
    best_metric = -1e9

    for name, w in candidates:
        cal_devs = []
        prot_days = []
        distinct_recs = []
        scores = []
        for p in dev_profiles:
            t = compute_nutrition_targets(p)
            plan = solver.solve(p, t, recipes, weights=w)
            m = plan.metrics
            cal_devs.append(m.calorie_deviation_pct)
            prot_days.append(m.protein_target_met_days / 7.0 * 100.0)
            distinct_recs.append(m.distinct_recipes)
            scores.append(m.objective_score)

        mean_cal = float(np.mean(cal_devs))
        mean_prot = float(np.mean(prot_days))
        mean_var = float(np.mean(distinct_recs))
        # Composite selection criterion: reward protein & variety, penalize calorie deviation
        comp = mean_prot * 0.4 + mean_var * 2.0 - mean_cal * 5.0
        rows.append({
            "config": name,
            "mean_cal_dev_pct": round(mean_cal, 2),
            "mean_protein_met_pct": round(mean_prot, 1),
            "mean_distinct_recipes": round(mean_var, 2),
            "mean_score": round(float(np.mean(scores)), 3),
            "composite_rank_metric": round(comp, 2),
        })
        if comp > best_metric:
            best_metric = comp
            best_cfg_name = name
            best_cfg = w

    pd.DataFrame(rows).to_csv(RESULTS_DIR / "weight_tuning.csv", index=False)
    with open(RESULTS_DIR / "best_weights.json", "w", encoding="utf-8") as f:
        json.dump({"name": best_cfg_name, "weights": best_cfg}, f, indent=2)
    print(f"[Weight Tuning] Selected '{best_cfg_name}' on {len(dev_profiles)} dev profiles.")
    return best_cfg


def run_benchmark(profiles, recipes, weights: Dict[str, float]) -> pd.DataFrame:
    """Run all 4 solvers on regular (120) and stress (12) profiles."""
    solvers = [
        RandomBaselineSolver(seed=42),
        GreedyBaselineSolver(),
        BacktrackingCSPSolver(time_limit_sec=1.5, use_mrv=True, use_forward_checking=True, name="Solver A (Backtracking CSP)"),
        CPSATSolver(time_limit_sec=4.0, max_domain_per_type=35),
    ]

    all_profiles = profiles["test"] + profiles["stress"]
    records = []
    total = len(all_profiles)

    for idx, p in enumerate(all_profiles):
        if (idx + 1) % 20 == 0 or idx == 0:
            print(f"[Benchmark] Processing profile {idx + 1}/{total} ({p.profile_id})...")
        t = compute_nutrition_targets(p)
        for s in solvers:
            plan = s.solve(p, t, recipes, weights=weights)
            m = plan.metrics
            records.append({
                "profile_id": p.profile_id,
                "group": "stress" if p.is_stress else "regular",
                "diet_type": p.diet_type,
                "calorie_target": t.calorie_target,
                "solver": s.name,
                "hard_ok": m.hard_constraints_satisfied,
                "strict_10_ok": m.hard_constraints_satisfied and m.relaxed_band_pct <= 0.101,
                "relaxed_band_pct": m.relaxed_band_pct,
                "objective_score": m.objective_score,
                "calorie_dev_pct": m.calorie_deviation_pct,
                "max_daily_cal_dev_pct": m.max_daily_calorie_dev_pct,
                "protein_dev_g": m.protein_dev_g,
                "carbs_dev_g": m.carbs_dev_g,
                "fat_dev_g": m.fat_dev_g,
                "protein_met_pct": round(m.protein_target_met_days / 7.0 * 100.0, 1),
                "distinct_recipes": m.distinct_recipes,
                "distinct_cuisines": m.distinct_cuisines,
                "main_ing_repeats": m.main_ingredient_repeats,
                "avg_prep_time_min": m.avg_prep_time_min,
                "runtime_sec": m.runtime_sec,
                "nodes_explored": m.nodes_explored,
                "solver_status": m.solver_status,
            })

    df = pd.DataFrame(records)
    df.to_csv(RESULTS_DIR / "benchmark_raw.csv", index=False)
    return df


def compute_summary_and_stats(df: pd.DataFrame) -> dict:
    """Compute mean +- std tables, Wilcoxon signed-rank tests, and optimality gap."""
    summary_rows = []
    for grp in ("all", "regular", "stress"):
        sub = df if grp == "all" else df[df["group"] == grp]
        for solver_name, sdf in sub.groupby("solver", sort=False):
            feasible = sdf[sdf["hard_ok"]]
            summary_rows.append({
                "group": grp,
                "solver": solver_name,
                "n_profiles": len(sdf),
                "hard_sat_pct": round(100.0 * sdf["hard_ok"].mean(), 1),
                "strict_10_pct": round(100.0 * sdf["strict_10_ok"].mean(), 1),
                "score_mean": round(feasible["objective_score"].mean(), 3) if len(feasible) else -999.0,
                "score_std": round(feasible["objective_score"].std(), 3) if len(feasible) > 1 else 0.0,
                "cal_dev_mean": round(sdf["calorie_dev_pct"].mean(), 2),
                "cal_dev_std": round(sdf["calorie_dev_pct"].std(), 2),
                "protein_met_mean": round(sdf["protein_met_pct"].mean(), 1),
                "protein_dev_g_mean": round(sdf["protein_dev_g"].mean(), 1),
                "distinct_recipes_mean": round(sdf["distinct_recipes"].mean(), 1),
                "distinct_cuisines_mean": round(sdf["distinct_cuisines"].mean(), 1),
                "main_ing_repeats_mean": round(sdf["main_ing_repeats"].mean(), 1),
                "avg_prep_min": round(sdf["avg_prep_time_min"].mean(), 1),
                "runtime_mean": round(sdf["runtime_sec"].mean(), 3),
                "runtime_std": round(sdf["runtime_sec"].std(), 3),
            })

    summary_df = pd.DataFrame(summary_rows)
    summary_df.to_csv(RESULTS_DIR / "benchmark_summary.csv", index=False)

    # Paired Wilcoxon signed-rank tests on objective_score & calorie_dev_pct
    piv_score = df.pivot(index="profile_id", columns="solver", values="objective_score")
    piv_cal = df.pivot(index="profile_id", columns="solver", values="calorie_dev_pct")

    pairs = [
        ("Solver B (OR-Tools CP-SAT)", "Random"),
        ("Solver B (OR-Tools CP-SAT)", "Greedy"),
        ("Solver A (Backtracking CSP)", "Greedy"),
        ("Solver B (OR-Tools CP-SAT)", "Solver A (Backtracking CSP)"),
    ]
    wilcoxon_results = []
    for s1, s2 in pairs:
        if s1 in piv_score.columns and s2 in piv_score.columns:
            valid = piv_score[[s1, s2]].dropna()
            diff_sc = valid[s1] - valid[s2]
            if np.any(diff_sc != 0):
                stat_sc, p_sc = wilcoxon(valid[s1], valid[s2])
            else:
                stat_sc, p_sc = 0.0, 1.0

            valid_c = piv_cal[[s1, s2]].dropna()
            diff_c = valid_c[s1] - valid_c[s2]
            if np.any(diff_c != 0):
                stat_c, p_c = wilcoxon(valid_c[s1], valid_c[s2])
            else:
                stat_c, p_c = 0.0, 1.0

            wilcoxon_results.append({
                "comparison": f"{s1} vs {s2}",
                "score_diff_mean": round(float(diff_sc.mean()), 4),
                "score_wilcoxon_p": float(f"{p_sc:.4e}"),
                "cal_dev_diff_mean": round(float(diff_c.mean()), 2),
                "cal_dev_wilcoxon_p": float(f"{p_c:.4e}"),
            })

    # Solver A optimality gap relative to Solver B: (Score_B - Score_A) / Score_B
    gap_df = df[df["solver"].isin(["Solver A (Backtracking CSP)", "Solver B (OR-Tools CP-SAT)"]) & df["hard_ok"]]
    piv_gap = gap_df.pivot(index="profile_id", columns="solver", values="objective_score").dropna()
    gaps = (piv_gap["Solver B (OR-Tools CP-SAT)"] - piv_gap["Solver A (Backtracking CSP)"]) / piv_gap["Solver B (OR-Tools CP-SAT)"].abs()
    mean_gap_pct = round(float(gaps.mean() * 100.0), 2) if len(gaps) else 0.0

    stats_out = {
        "wilcoxon_tests": wilcoxon_results,
        "solver_a_optimality_gap_pct": mean_gap_pct,
    }
    with open(RESULTS_DIR / "statistical_tests.json", "w", encoding="utf-8") as f:
        json.dump(stats_out, f, indent=2)
    return stats_out


def run_ablation(profiles, recipes, weights: Dict[str, float]) -> pd.DataFrame:
    """Ablation study of Solver A with and without MRV and Forward Checking."""
    subset = profiles["test"][:20] + profiles["stress"][:10]
    variants = [
        ("DFS (No MRV, No FC)", False, False),
        ("DFS + MRV only", True, False),
        ("DFS + FC only", False, True),
        ("Solver A (MRV + FC)", True, True),
    ]
    rows = []
    for v_name, mrv, fc in variants:
        solver = BacktrackingCSPSolver(time_limit_sec=1.5, use_mrv=mrv, use_forward_checking=fc, name=v_name)
        nodes_list = []
        rt_list = []
        strict_ok = 0
        hard_ok = 0
        scores = []
        for p in subset:
            t = compute_nutrition_targets(p)
            plan = solver.solve(p, t, recipes, weights=weights)
            m = plan.metrics
            nodes_list.append(m.nodes_explored)
            rt_list.append(m.runtime_sec)
            if m.hard_constraints_satisfied:
                hard_ok += 1
                scores.append(m.objective_score)
                if m.relaxed_band_pct <= 0.101:
                    strict_ok += 1
        rows.append({
            "variant": v_name,
            "n_profiles": len(subset),
            "hard_sat_pct": round(100.0 * hard_ok / len(subset), 1),
            "strict_10_pct": round(100.0 * strict_ok / len(subset), 1),
            "mean_nodes": round(float(np.mean(nodes_list)), 1),
            "mean_runtime_sec": round(float(np.mean(rt_list)), 3),
            "mean_score": round(float(np.mean(scores)), 3) if scores else 0.0,
        })

    abl_df = pd.DataFrame(rows)
    abl_df.to_csv(RESULTS_DIR / "ablation_results.csv", index=False)
    print("[Ablation] Completed 4 Solver A variants on 30 profiles.")
    return abl_df


def generate_figures(df: pd.DataFrame, abl_df: pd.DataFrame, audit: dict) -> None:
    """Generate clean matplotlib figures for the Final Report."""
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.size": 10, "axes.edgecolor": "#cccccc", "axes.linewidth": 0.8})

    solver_order = ["Random", "Greedy", "Solver A (Backtracking CSP)", "Solver B (OR-Tools CP-SAT)"]
    short_names = ["Random", "Greedy", "Solver A\n(Backtracking)", "Solver B\n(CP-SAT)"]
    colors = ["#9aa0a6", "#fbbc04", "#4285f4", "#34a853"]

    # Fig 1: Strict +-10% Success Rate & Objective Score
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.2))
    strict_rates = [100.0 * df[df["solver"] == s]["strict_10_ok"].mean() for s in solver_order]
    bars1 = axes[0].bar(short_names, strict_rates, color=colors, width=0.55)
    axes[0].set_ylim(0, 112)
    axes[0].set_ylabel("Profiles Satisfying Strict ±10% Band (%)")
    axes[0].set_title("Hard-Constraint Satisfaction (±10% Calorie Band)")
    axes[0].grid(axis="y", linestyle="--", alpha=0.4)
    for b, val in zip(bars1, strict_rates):
        axes[0].text(b.get_x() + b.get_width() / 2, val + 2, f"{val:.1f}%", ha="center", fontweight="bold")

    scores_mean = [df[(df["solver"] == s) & (df["objective_score"] > -900)]["objective_score"].mean() for s in solver_order]
    scores_std = [df[(df["solver"] == s) & (df["objective_score"] > -900)]["objective_score"].std() for s in solver_order]
    scores_mean = [0.0 if pd.isna(v) else float(v) for v in scores_mean]
    scores_std = [0.0 if pd.isna(v) else float(v) for v in scores_std]
    bars2 = axes[1].bar(short_names, scores_mean, yerr=scores_std, capsize=4, color=colors, width=0.55)
    axes[1].set_ylim(0, max(scores_mean) * 1.25)
    axes[1].set_ylabel("Objective Score (Higher is Better)")
    axes[1].set_title("Mean Plan Quality Score (±1 SD)")
    axes[1].grid(axis="y", linestyle="--", alpha=0.4)
    for b, val in zip(bars2, scores_mean):
        axes[1].text(b.get_x() + b.get_width() / 2, val + 0.12, f"{val:.2f}", ha="center", fontweight="bold")

    plt.tight_layout()
    plt.savefig(FIGURES_DIR / "fig1_solver_comparison.png", dpi=200)
    plt.close()

    # Fig 2: Calorie Deviation & Protein Target Met
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.2))
    cal_means = [df[df["solver"] == s]["calorie_dev_pct"].mean() for s in solver_order]
    cal_stds = [df[df["solver"] == s]["calorie_dev_pct"].std() for s in solver_order]
    b1 = axes[0].bar(short_names, cal_means, yerr=cal_stds, capsize=4, color=colors, width=0.55)
    axes[0].axhline(5.0, color="#ea4335", linestyle="--", linewidth=1.2, label="Milestone 2 Goal (<=5%)")
    axes[0].set_ylabel("Mean Daily Calorie Deviation (%)")
    axes[0].set_title("Calorie Target Accuracy (Lower is Better)")
    axes[0].legend()
    axes[0].grid(axis="y", linestyle="--", alpha=0.4)
    for b, val in zip(b1, cal_means):
        axes[0].text(b.get_x() + b.get_width() / 2, val + 1.0, f"{val:.1f}%", ha="center", fontweight="bold")

    prot_means = [df[df["solver"] == s]["protein_met_pct"].mean() for s in solver_order]
    b2 = axes[1].bar(short_names, prot_means, color=colors, width=0.55)
    axes[1].axhline(90.0, color="#34a853", linestyle="--", linewidth=1.2, label="Milestone 2 Goal (>=90%)")
    axes[1].set_ylim(0, 112)
    axes[1].set_ylabel("Days Meeting >=95% Protein Target (%)")
    axes[1].set_title("Protein Target Satisfaction")
    axes[1].legend()
    axes[1].grid(axis="y", linestyle="--", alpha=0.4)
    for b, val in zip(b2, prot_means):
        axes[1].text(b.get_x() + b.get_width() / 2, val + 2, f"{val:.1f}%", ha="center", fontweight="bold")

    plt.tight_layout()
    plt.savefig(FIGURES_DIR / "fig2_calorie_protein_accuracy.png", dpi=200)
    plt.close()

    # Fig 3: Solver A Ablation Study
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.0))
    v_names = ["DFS\n(Baseline)", "DFS +\nMRV", "DFS +\nFC", "Solver A\n(MRV+FC)"]
    abl_colors = ["#9aa0a6", "#aecbfa", "#669df6", "#1a73e8"]
    b_nodes = axes[0].bar(v_names, abl_df["mean_nodes"], color=abl_colors, width=0.55)
    axes[0].set_ylabel("Mean Search Nodes Explored")
    axes[0].set_title("Solver A Ablation: Search Effort")
    axes[0].grid(axis="y", linestyle="--", alpha=0.4)
    for b, val in zip(b_nodes, abl_df["mean_nodes"]):
        axes[0].text(b.get_x() + b.get_width() / 2, val + max(abl_df["mean_nodes"]) * 0.02, f"{val:.0f}", ha="center", fontweight="bold")

    b_succ = axes[1].bar(v_names, abl_df["strict_10_pct"], color=abl_colors, width=0.55)
    axes[1].set_ylim(0, 112)
    axes[1].set_ylabel("Strict ±10% Success Rate (%)")
    axes[1].set_title("Solver A Ablation: Constraint Satisfaction")
    axes[1].grid(axis="y", linestyle="--", alpha=0.4)
    for b, val in zip(b_succ, abl_df["strict_10_pct"]):
        axes[1].text(b.get_x() + b.get_width() / 2, val + 2, f"{val:.1f}%", ha="center", fontweight="bold")

    plt.tight_layout()
    plt.savefig(FIGURES_DIR / "fig3_ablation_nodes_success.png", dpi=200)
    plt.close()

    # Fig 4: Dataset Diet Coverage
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    diets = list(audit["diet_counts"].keys())
    counts = list(audit["diet_counts"].values())
    b_d = ax.bar([d.replace("_", " ").title() for d in diets], counts, color=["#5f6368", "#1a73e8", "#34a853", "#81c995", "#fbbc04"], width=0.55)
    ax.set_ylabel("Number of Validated Recipes")
    ax.set_title(f"Cleaned Recipe Pool by Diet Compatibility (N = {audit['kept_recipes']})")
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    for b, val in zip(b_d, counts):
        ax.text(b.get_x() + b.get_width() / 2, val + 10, str(val), ha="center", fontweight="bold")
    plt.tight_layout()
    plt.savefig(FIGURES_DIR / "fig4_dataset_audit.png", dpi=200)
    plt.close()
    print(f"[Figures] Saved 4 charts to {FIGURES_DIR}")


def main():
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    recipes, audit = build_clean_dataset()
    profiles = load_profiles()

    best_weights = run_weight_tuning(profiles["dev"], recipes)
    df = run_benchmark(profiles, recipes, best_weights)
    stats_out = compute_summary_and_stats(df)
    abl_df = run_ablation(profiles, recipes, best_weights)
    generate_figures(df, abl_df, audit)

    print("\n=== BENCHMARK SUMMARY (ALL PROFILES) ===")
    summary = pd.read_csv(RESULTS_DIR / "benchmark_summary.csv")
    print(summary[summary["group"] == "all"].to_string(index=False))
    print("\n=== ABLATION ===")
    print(abl_df.to_string(index=False))
    print("\n=== STATISTICAL TESTS ===")
    print(json.dumps(stats_out, indent=2))


if __name__ == "__main__":
    main()
