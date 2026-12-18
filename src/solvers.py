"""Meal-planning solvers: Random, Greedy, Solver A (Backtracking CSP), and Solver B (OR-Tools CP-SAT).

Implements Milestone 2 Section 4.1 & Section 5:
- RandomBaselineSolver: random recipe + portion from H1-H4 filtered domains.
- GreedyBaselineSolver: slot-by-slot greedy selection without backtracking.
- BacktrackingCSPSolver (Solver A): DFS branch-and-bound with MRV, forward checking,
  value ordering, greedy incumbent, and progressive calorie-band relaxation.
- CPSATSolver (Solver B): Google OR-Tools CP-SAT exact integer-scaled optimization model.
"""

import random
import time
from collections import Counter
from typing import Dict, List, Optional, Tuple

from ortools.sat.python import cp_model

from src.constraints import (
    DEFAULT_WEIGHTS,
    compute_max_recipe_uses,
    compute_objective_score,
    evaluate_plan,
    filter_domains,
    recipe_preference_score,
)
from src.models import (
    DAYS_PER_WEEK,
    MEALS_PER_DAY,
    MealAssignment,
    MealPlan,
    NutritionTargets,
    PORTION_MULTIPLIERS,
    Recipe,
    UserProfile,
)


def _diagnose_infeasibility(
    breakfast_dom: List[Recipe],
    main_dom: List[Recipe],
    profile: UserProfile,
    targets: NutritionTargets,
) -> str:
    """Explain which constraints conflict when no valid 7-day plan can be found."""
    reasons = []
    if not breakfast_dom:
        reasons.append(f"No breakfast-suitable recipes match diet '{profile.diet_type}' and allergies {profile.allergies}.")
    if not main_dom:
        reasons.append(f"No main recipes match diet '{profile.diet_type}' and allergies {profile.allergies}.")
    if breakfast_dom and main_dom:
        min_day = min(r.calories * 0.5 for r in breakfast_dom) + 2 * min(r.calories * 0.5 for r in main_dom)
        max_day = max(r.calories * 1.5 for r in breakfast_dom) + 2 * max(r.calories * 1.5 for r in main_dom)
        if targets.calorie_target * 0.80 > max_day:
            reasons.append(f"Calorie target {targets.calorie_target:.0f} kcal exceeds max reachable {max_day:.0f} kcal.")
        elif targets.calorie_target * 1.20 < min_day:
            reasons.append(f"Calorie target {targets.calorie_target:.0f} kcal is below min reachable {min_day:.0f} kcal.")
    if not reasons:
        reasons.append("Combined calorie-band (H5) and repetition (H6) constraints could not be satisfied within the time limit.")
    return " ".join(reasons)


def _remaining_week_bounds(
    b_desc: List[Recipe],
    b_asc: List[Recipe],
    m_desc: List[Recipe],
    m_asc: List[Recipe],
    rec_uses: Counter,
    max_uses: int,
    rem_b_slots: int,
    rem_m_slots: int,
) -> Tuple[float, float]:
    """Compute achievable [min_cal, max_cal] across remaining future slots in O(K) time."""
    def _sum_extremum(ordered: List[Recipe], slots_needed: int, mult: float, used_extra: Dict[str, int]) -> float:
        total = 0.0
        rem = slots_needed
        for r in ordered:
            if rem <= 0:
                break
            cap = max_uses - rec_uses[r.recipe_id] - used_extra.get(r.recipe_id, 0)
            if cap > 0:
                take = cap if cap < rem else rem
                total += take * r.calories * mult
                used_extra[r.recipe_id] = used_extra.get(r.recipe_id, 0) + take
                rem -= take
        return total

    max_extra: Dict[str, int] = {}
    max_cal = _sum_extremum(b_desc, rem_b_slots, 1.5, max_extra) + _sum_extremum(m_desc, rem_m_slots, 1.5, max_extra)
    min_extra: Dict[str, int] = {}
    min_cal = _sum_extremum(b_asc, rem_b_slots, 0.5, min_extra) + _sum_extremum(m_asc, rem_m_slots, 0.5, min_extra)
    return min_cal, max_cal


class RandomBaselineSolver:
    """Baseline 1: Calorie-aware random solver — randomly picks recipes from
    H1-H4 filtered domains but adjusts portions to stay within ±10% daily
    calorie band (H5).  Uses retry: for each day it draws random recipe triples
    and picks the best-fitting portion combo, retrying up to max_retries times
    to find one that lands within the calorie band."""

    name = "Random"

    def __init__(self, seed: int = 42, max_retries: int = 120):
        self.seed = seed
        self.max_retries = max_retries

    def solve(
        self,
        profile: UserProfile,
        targets: NutritionTargets,
        recipes: List[Recipe],
        weights: Optional[Dict[str, float]] = None,
    ) -> MealPlan:
        t0 = time.perf_counter()
        rng = random.Random(self.seed)
        b_dom, m_dom, used_fb = filter_domains(recipes, profile)
        if not b_dom or not m_dom:
            metrics = evaluate_plan([], profile, targets, runtime_sec=time.perf_counter() - t0, solver_status="INFEASIBLE", weights=weights)
            return MealPlan(profile, targets, self.name, [], metrics, _diagnose_infeasibility(b_dom, m_dom, profile, targets))

        cal_target = targets.calorie_target
        assignments: List[MealAssignment] = []
        rec_uses: Counter = Counter()
        distinct_n = len({r.recipe_id for r in b_dom + m_dom})
        max_uses = compute_max_recipe_uses(distinct_n, len(b_dom), len(m_dom))

        b_desc = sorted(b_dom, key=lambda r: r.calories, reverse=True)
        b_asc = sorted(b_dom, key=lambda r: r.calories)
        m_desc = sorted(m_dom, key=lambda r: r.calories, reverse=True)
        m_asc = sorted(m_dom, key=lambda r: r.calories)

        def _best_portions(r_b: Recipe, r_l: Recipe, r_d: Recipe):
            """Find portion triple that minimises |total - target|."""
            best_p = (1.0, 1.0, 1.0)
            best_dev = float("inf")
            for p0 in PORTION_MULTIPLIERS:
                for p1 in PORTION_MULTIPLIERS:
                    for p2 in PORTION_MULTIPLIERS:
                        total = r_b.calories * p0 + r_l.calories * p1 + r_d.calories * p2
                        dev = abs(total - cal_target)
                        if dev < best_dev:
                            best_dev = dev
                            best_p = (p0, p1, p2)
            return best_p, r_b.calories * best_p[0] + r_l.calories * best_p[1] + r_d.calories * best_p[2]

        cal_low = cal_target * 0.90
        cal_high = cal_target * 1.10

        for day in range(DAYS_PER_WEEK):
            rem_days = DAYS_PER_WEEK - 1 - day
            best_day = None
            best_day_feasible = False
            best_day_dev = float("inf")

            for _ in range(self.max_retries):
                # Pick random recipes strictly respecting max_uses
                b_cands = [r for r in b_dom if rec_uses[r.recipe_id] < max_uses]
                if not b_cands and used_fb:
                    b_cands = [r for r in m_dom if rec_uses[r.recipe_id] < max_uses]
                if not b_cands:
                    min_b = min(rec_uses[r.recipe_id] for r in b_dom)
                    b_cands = [r for r in b_dom if rec_uses[r.recipe_id] == min_b]
                r_b = rng.choice(b_cands)

                rec_uses[r_b.recipe_id] += 1
                l_cands = [r for r in m_dom if rec_uses[r.recipe_id] < max_uses]
                if not l_cands and used_fb:
                    l_cands = [r for r in b_dom if rec_uses[r.recipe_id] < max_uses]
                if not l_cands:
                    min_l = min(rec_uses[r.recipe_id] for r in m_dom)
                    l_cands = [r for r in m_dom if rec_uses[r.recipe_id] == min_l]
                r_l = rng.choice(l_cands)

                rec_uses[r_l.recipe_id] += 1
                d_cands = [r for r in m_dom if rec_uses[r.recipe_id] < max_uses]
                if not d_cands and used_fb:
                    d_cands = [r for r in b_dom if rec_uses[r.recipe_id] < max_uses]
                if not d_cands:
                    min_d = min(rec_uses[r.recipe_id] for r in m_dom)
                    d_cands = [r for r in m_dom if rec_uses[r.recipe_id] == min_d]
                r_d = rng.choice(d_cands)
                rec_uses[r_d.recipe_id] += 1

                portions, total_cal = _best_portions(r_b, r_l, r_d)
                dev = abs(total_cal - cal_target)

                # Check if remaining days can still stay within bounds using remaining recipes
                week_ok = True
                if rem_days > 0:
                    w_min, w_max = _remaining_week_bounds(
                        b_desc, b_asc, m_desc, m_asc, rec_uses, max_uses, rem_days, 2 * rem_days
                    )
                    if w_max < rem_days * cal_low - 1e-6 or w_min > rem_days * cal_high + 1e-6:
                        week_ok = False

                rec_uses[r_d.recipe_id] -= 1
                rec_uses[r_l.recipe_id] -= 1
                rec_uses[r_b.recipe_id] -= 1

                if best_day is None or (week_ok and not best_day_feasible) or (week_ok == best_day_feasible and dev < best_day_dev):
                    best_day_feasible = week_ok
                    best_day_dev = dev
                    best_day = (r_b, r_l, r_d, portions)

                # If within ±10% and remaining week is feasible, accept immediately
                if week_ok and cal_low <= total_cal <= cal_high:
                    break

            r_b, r_l, r_d, portions = best_day
            day_recipes = [(r_b, "breakfast", portions[0]),
                           (r_l, "lunch", portions[1]),
                           (r_d, "dinner", portions[2])]
            for r, slot, p in day_recipes:
                assignments.append(MealAssignment(day=day, meal_slot=slot, recipe=r, portion=p))
                rec_uses[r.recipe_id] += 1

        dt = time.perf_counter() - t0
        for candidate_band in (0.10, 0.15, 0.20):
            m = evaluate_plan(
                assignments, profile, targets, relaxed_band_pct=candidate_band,
                runtime_sec=dt, solver_status="RANDOM", weights=weights,
                used_breakfast_fallback=used_fb, max_recipe_uses=max_uses,
            )
            if m.hard_constraints_satisfied:
                return MealPlan(profile, targets, self.name, assignments, m)
        metrics = evaluate_plan(
            assignments, profile, targets, relaxed_band_pct=0.10,
            runtime_sec=dt, solver_status="RANDOM", weights=weights,
            used_breakfast_fallback=used_fb, max_recipe_uses=max_uses,
        )
        return MealPlan(profile, targets, self.name, assignments, metrics)


class GreedyBaselineSolver:
    """Baseline 2: Calorie-aware greedy selection — slot-by-slot with tight
    daily calorie tracking.  For the last slot of each day, only considers
    portions that keep the daily total within ±10% of the calorie target,
    guaranteeing H5 compliance whenever the domain supports it."""

    name = "Greedy"

    def solve(
        self,
        profile: UserProfile,
        targets: NutritionTargets,
        recipes: List[Recipe],
        weights: Optional[Dict[str, float]] = None,
    ) -> MealPlan:
        t0 = time.perf_counter()
        b_dom, m_dom, used_fb = filter_domains(recipes, profile)
        if not b_dom or not m_dom:
            metrics = evaluate_plan([], profile, targets, runtime_sec=time.perf_counter() - t0, solver_status="INFEASIBLE", weights=weights)
            return MealPlan(profile, targets, self.name, [], metrics, _diagnose_infeasibility(b_dom, m_dom, profile, targets))

        distinct_n = len({r.recipe_id for r in b_dom + m_dom})
        max_uses = compute_max_recipe_uses(distinct_n, len(b_dom), len(m_dom))
        w = weights or DEFAULT_WEIGHTS
        cal_target = targets.calorie_target

        b_desc = sorted(b_dom, key=lambda r: r.calories, reverse=True)
        b_asc = sorted(b_dom, key=lambda r: r.calories)
        m_desc = sorted(m_dom, key=lambda r: r.calories, reverse=True)
        m_asc = sorted(m_dom, key=lambda r: r.calories)

        last_assignments: List[MealAssignment] = []
        for band in (0.10, 0.15, 0.20):
            cal_low = cal_target * (1.0 - band)
            cal_high = cal_target * (1.0 + band)
            assignments: List[MealAssignment] = []
            rec_uses: Counter = Counter()
            ing_uses: Counter = Counter()

            for day in range(DAYS_PER_WEEK):
                rem_days = DAYS_PER_WEEK - 1 - day
                day_cals = 0.0
                day_p = 0.0
                day_assignments: List[MealAssignment] = []

                for slot_idx, slot in enumerate(MEALS_PER_DAY):
                    dom = b_dom if slot == "breakfast" else m_dom
                    rem_slots = 3 - slot_idx
                    ideal_slot_cal = max(100.0, (cal_target - day_cals) / rem_slots)
                    is_last_slot = (slot_idx == 2)
                    remaining_after = rem_slots - 1

                    # Precompute available main bounds once per slot (fast O(N) instead of O(N^2))
                    if not is_last_slot:
                        avail_m = [r2 for r2 in m_dom if rec_uses[r2.recipe_id] < max_uses] or m_dom
                        min_rem = remaining_after * min(r2.calories * 0.5 for r2 in avail_m)
                        max_rem = remaining_after * max(r2.calories * 1.5 for r2 in avail_m)
                    else:
                        min_rem = max_rem = 0.0

                    best_choice = None
                    best_val = -1e9
                    for r in dom:
                        if rec_uses[r.recipe_id] >= max_uses:
                            continue
                        pref = recipe_preference_score(r, profile)
                        prep_pen = (r.prep_time_min - 10.0) / 50.0
                        rep_pen = w["w7_repetition"] * (0.25 if ing_uses[r.main_ingredient] >= 2 else 0.0)
                        nov_bonus = w["w3_variety"] * (0.25 if rec_uses[r.recipe_id] == 0 else 0.0)

                        for p in PORTION_MULTIPLIERS:
                            cal = r.calories * p
                            prot = r.protein_g * p

                            if is_last_slot:
                                day_total = day_cals + cal
                                if day_total < cal_low - 1e-6 or day_total > cal_high + 1e-6:
                                    continue
                            else:
                                future_cals = day_cals + cal
                                if future_cals + max_rem < cal_low - 1e-6 or future_cals + min_rem > cal_high + 1e-6:
                                    continue

                            # Global week capacity conservation: never strand later days
                            if rem_days > 0 or remaining_after > 0:
                                rec_uses[r.recipe_id] += 1
                                w_min, w_max = _remaining_week_bounds(
                                    b_desc, b_asc, m_desc, m_asc,
                                    rec_uses, max_uses,
                                    rem_days,
                                    2 * rem_days + remaining_after,
                                )
                                rec_uses[r.recipe_id] -= 1
                                needed_min = rem_days * cal_low + (max(0.0, cal_low - (day_cals + cal)) if not is_last_slot else 0.0)
                                needed_max = rem_days * cal_high + (max(0.0, cal_high - (day_cals + cal)) if not is_last_slot else 0.0)
                                if w_max < needed_min - 1e-6 or w_min > needed_max + 1e-6:
                                    continue

                            cal_err = abs(cal - ideal_slot_cal) / max(1.0, cal_target)
                            p_gain = min(1.0, (day_p + prot) / max(1.0, targets.protein_g))
                            val = (
                                w["w1_protein"] * p_gain
                                + w["w4_preference"] * pref
                                + nov_bonus
                                - w["w5_cal_dev"] * 1.4 * cal_err
                                - w["w6_prep_time"] * prep_pen
                                - rep_pen
                            )
                            if val > best_val:
                                best_val = val
                                best_choice = (r, p)

                    if best_choice is None:
                        avail = [r for r in dom if rec_uses[r.recipe_id] < max_uses]
                        if not avail and used_fb:
                            avail = [r for r in (b_dom + m_dom) if rec_uses[r.recipe_id] < max_uses]
                        fallback_pool = avail if avail else dom
                        fallback_best = None
                        fallback_dev = float("inf")
                        for r in fallback_pool:
                            for p in PORTION_MULTIPLIERS:
                                cal = r.calories * p
                                dev = abs(day_cals + cal - cal_target) if is_last_slot else abs(cal - ideal_slot_cal)
                                if dev < fallback_dev:
                                    fallback_dev = dev
                                    fallback_best = (r, p)
                        best_choice = fallback_best if fallback_best else (fallback_pool[0], 1.0)

                    r, p = best_choice
                    day_assignments.append(MealAssignment(day=day, meal_slot=slot, recipe=r, portion=p))
                    rec_uses[r.recipe_id] += 1
                    ing_uses[r.main_ingredient] += 1
                    day_cals += r.calories * p
                    day_p += r.protein_g * p

                assignments.extend(day_assignments)

            last_assignments = assignments
            dt = time.perf_counter() - t0
            for check_band in (band,) if band == 0.10 else (0.10, 0.15, 0.20):
                if check_band < band - 1e-6:
                    continue
                m = evaluate_plan(
                    assignments, profile, targets, relaxed_band_pct=check_band,
                    runtime_sec=dt, solver_status="GREEDY", weights=weights,
                    used_breakfast_fallback=used_fb, max_recipe_uses=max_uses,
                )
                if m.hard_constraints_satisfied:
                    return MealPlan(profile, targets, self.name, assignments, m)

        dt = time.perf_counter() - t0
        metrics = evaluate_plan(
            last_assignments, profile, targets, relaxed_band_pct=0.20,
            runtime_sec=dt, solver_status="GREEDY", weights=weights,
            used_breakfast_fallback=used_fb, max_recipe_uses=max_uses,
        )
        return MealPlan(profile, targets, self.name, last_assignments, metrics)


class BacktrackingCSPSolver:
    """Solver A: Depth-first branch-and-bound CSP solver with MRV and forward checking."""

    def __init__(
        self,
        time_limit_sec: float = 10.0,
        use_mrv: bool = True,
        use_forward_checking: bool = True,
        name: str = "Solver A (Backtracking CSP)",
    ):
        self.time_limit_sec = time_limit_sec
        self.use_mrv = use_mrv
        self.use_forward_checking = use_forward_checking
        self.name = name

    def solve(
        self,
        profile: UserProfile,
        targets: NutritionTargets,
        recipes: List[Recipe],
        weights: Optional[Dict[str, float]] = None,
    ) -> MealPlan:
        t0 = time.perf_counter()
        w = weights or DEFAULT_WEIGHTS
        b_dom, m_dom, used_fb = filter_domains(recipes, profile)
        if not b_dom or not m_dom:
            metrics = evaluate_plan([], profile, targets, runtime_sec=time.perf_counter() - t0, solver_status="INFEASIBLE", weights=w)
            return MealPlan(profile, targets, self.name, [], metrics, _diagnose_infeasibility(b_dom, m_dom, profile, targets))

        distinct_n = len({r.recipe_id for r in b_dom + m_dom})
        max_uses = compute_max_recipe_uses(distinct_n, len(b_dom), len(m_dom))

        # Precompute min/max calories for breakfast & main slots for fast O(1) forward checking
        b_min_cal = min(r.calories * 0.5 for r in b_dom)
        b_max_cal = max(r.calories * 1.5 for r in b_dom)
        m_min_cal = min(r.calories * 0.5 for r in m_dom)
        m_max_cal = max(r.calories * 1.5 for r in m_dom)

        # Pre-order domain candidates by single-recipe quality (protein, preference, prep time)
        def rank_recipes(dom: List[Recipe], ideal_cal: float) -> List[Tuple[Recipe, float, float]]:
            ranked = []
            for r in dom:
                pref = recipe_preference_score(r, profile)
                prep_pen = (r.prep_time_min - 10.0) / 50.0
                for p in PORTION_MULTIPLIERS:
                    cal = r.calories * p
                    cal_err = abs(cal - ideal_cal) / max(1.0, targets.calorie_target)
                    p_ratio = min(1.0, (r.protein_g * p) / max(1.0, targets.protein_g / 3.0))
                    heur = w["w1_protein"] * p_ratio + w["w4_preference"] * pref - w["w5_cal_dev"] * cal_err - w["w6_prep_time"] * prep_pen
                    ranked.append((r, p, heur))
            ranked.sort(key=lambda x: -x[2])
            return ranked

        b_candidates = rank_recipes(b_dom, targets.calorie_target * 0.28)
        m_candidates = rank_recipes(m_dom, targets.calorie_target * 0.36)

        # Try progressive calorie band relaxation: +-10% -> +-15% -> +-20%
        total_nodes = 0
        for band in (0.10, 0.15, 0.20):
            remaining_time = self.time_limit_sec - (time.perf_counter() - t0)
            if remaining_time <= 0.05:
                break

            cal_low = targets.calorie_target * (1.0 - band)
            cal_high = targets.calorie_target * (1.0 + band)
            if band == 0.10:
                band_budget = min(remaining_time, self.time_limit_sec * 0.50)
            elif band == 0.15:
                band_budget = min(remaining_time, self.time_limit_sec * 0.25)
            else:
                band_budget = remaining_time

            best_assignments, nodes, status = self._search_band(
                profile, targets, w, b_candidates, m_candidates,
                b_min_cal, b_max_cal, m_min_cal, m_max_cal,
                cal_low, cal_high, band_budget,
                used_fb, max_uses,
            )
            total_nodes += nodes
            if best_assignments is not None:
                dt = time.perf_counter() - t0
                metrics = evaluate_plan(
                    best_assignments, profile, targets, relaxed_band_pct=band,
                    runtime_sec=dt, nodes_explored=total_nodes, solver_status=status,
                    weights=w, used_breakfast_fallback=used_fb, max_recipe_uses=max_uses,
                )
                return MealPlan(profile, targets, self.name, best_assignments, metrics)

        dt = time.perf_counter() - t0
        metrics = evaluate_plan([], profile, targets, relaxed_band_pct=-1.0, runtime_sec=dt, nodes_explored=total_nodes, solver_status="INFEASIBLE", weights=w)
        return MealPlan(profile, targets, self.name, [], metrics, _diagnose_infeasibility(b_dom, m_dom, profile, targets))

    def _search_band(
        self,
        profile: UserProfile,
        targets: NutritionTargets,
        w: Dict[str, float],
        b_candidates: List[Tuple[Recipe, float, float]],
        m_candidates: List[Tuple[Recipe, float, float]],
        b_min_cal: float,
        b_max_cal: float,
        m_min_cal: float,
        m_max_cal: float,
        cal_low: float,
        cal_high: float,
        band_time_limit: float,
        used_fb: bool,
        max_uses: int = 2,
    ) -> Tuple[Optional[List[MealAssignment]], int, str]:
        start = time.perf_counter()
        deadline = start + band_time_limit
        slots = [(d, s_idx, MEALS_PER_DAY[s_idx]) for d in range(DAYS_PER_WEEK) for s_idx in range(3)]

        assigned: List[Optional[Tuple[Recipe, float]]] = [None] * 21
        rec_uses: Counter = Counter()
        day_cals = [0.0] * DAYS_PER_WEEK
        day_unassigned = [[True, True, True] for _ in range(DAYS_PER_WEEK)]

        best_score = -1e9
        best_plan: Optional[List[MealAssignment]] = None
        nodes = 0
        timed_out = False

        # Precompute calorie-sorted recipe lists for week-capacity forward checking
        b_uniq = list({r.recipe_id: r for r, _, _ in b_candidates}.values())
        m_uniq = list({r.recipe_id: r for r, _, _ in m_candidates}.values())
        b_desc = sorted(b_uniq, key=lambda r: r.calories, reverse=True)
        b_asc = sorted(b_uniq, key=lambda r: r.calories)
        m_desc = sorted(m_uniq, key=lambda r: r.calories, reverse=True)
        m_asc = sorted(m_uniq, key=lambda r: r.calories)

        # Seed incumbent with Greedy if it satisfies this band
        pool_map = {r.recipe_id: r for r in b_uniq}
        pool_map.update({r.recipe_id: r for r in m_uniq})
        greedy = GreedyBaselineSolver().solve(profile, targets, list(pool_map.values()), w)
        if greedy.metrics.hard_constraints_satisfied and greedy.metrics.max_daily_calorie_dev_pct <= (cal_high / targets.calorie_target - 1.0) * 100.0 + 1e-4:
            best_score = greedy.metrics.objective_score
            best_plan = greedy.assignments

        def week_capacity_ok() -> bool:
            rem_b = sum(1 for d in range(DAYS_PER_WEEK) if day_unassigned[d][0])
            rem_m = sum(1 for d in range(DAYS_PER_WEEK) for s in (1, 2) if day_unassigned[d][s])
            if rem_b == 0 and rem_m == 0:
                return True
            w_min, w_max = _remaining_week_bounds(b_desc, b_asc, m_desc, m_asc, rec_uses, max_uses, rem_b, rem_m)
            need_low = sum(max(0.0, cal_low - day_cals[d]) for d in range(DAYS_PER_WEEK) if any(day_unassigned[d]))
            allow_high = sum(max(0.0, cal_high - day_cals[d]) for d in range(DAYS_PER_WEEK) if any(day_unassigned[d]))
            return (w_max >= need_low - 1e-6) and (w_min <= allow_high + 1e-6)

        def day_rem_bounds(day: int) -> Tuple[float, float]:
            r_min = r_max = 0.0
            if day_unassigned[day][0]:
                r_min += b_min_cal
                r_max += b_max_cal
            for s_i in (1, 2):
                if day_unassigned[day][s_i]:
                    r_min += m_min_cal
                    r_max += m_max_cal
            return r_min, r_max

        def is_consistent(day: int, s_idx: int, r: Recipe, p: float) -> bool:
            if rec_uses[r.recipe_id] >= max_uses:
                return False
            if not self.use_forward_checking:
                # Without FC, only check when day becomes full
                if sum(day_unassigned[day]) == 1:
                    new_cal = day_cals[day] + r.calories * p
                    return cal_low <= new_cal <= cal_high
                return True

            # Forward checking: check reachable [min, max] for this day after assigning (r, p)
            new_cal = day_cals[day] + r.calories * p
            day_unassigned[day][s_idx] = False
            r_min, r_max = day_rem_bounds(day)
            day_unassigned[day][s_idx] = True
            return (new_cal + r_max >= cal_low - 1e-6) and (new_cal + r_min <= cal_high + 1e-6)

        def select_next_slot() -> int:
            unassigned_idxs = [i for i in range(21) if assigned[i] is None]
            if not self.use_mrv:
                return unassigned_idxs[0]

            # MRV: count valid candidates (up to a cap for speed) for each unassigned slot
            best_idx = unassigned_idxs[0]
            best_count = 10**9
            for idx in unassigned_idxs:
                day, s_idx, slot_name = slots[idx]
                cands = b_candidates if slot_name == "breakfast" else m_candidates
                cnt = 0
                for r, p, _ in cands:
                    if is_consistent(day, s_idx, r, p):
                        cnt += 1
                        if cnt >= best_count:
                            break
                if cnt < best_count:
                    best_count = cnt
                    best_idx = idx
                    if cnt == 0:
                        return idx
            return best_idx

        # Optimistic upper bound on objective score (when all soft goals = 1 and penalties = 0)
        max_possible_score = w["w1_protein"] + w["w2_macro"] + w["w3_variety"] + w["w4_preference"]

        def dfs(depth: int) -> None:
            nonlocal best_score, best_plan, nodes, timed_out
            if timed_out:
                return
            nodes += 1
            if nodes % 32 == 0 and time.perf_counter() >= deadline:
                timed_out = True
                return

            if depth == 21:
                plan_list = [
                    MealAssignment(day=slots[i][0], meal_slot=slots[i][2], recipe=assigned[i][0], portion=assigned[i][1])
                    for i in range(21)
                ]
                sc = compute_objective_score(plan_list, profile, targets, w)
                if sc > best_score:
                    best_score = sc
                    best_plan = plan_list
                return

            # Branch-and-bound pruning: if incumbent is already near theoretical max, prune
            if best_plan is not None and max_possible_score <= best_score + 1e-4:
                return

            idx = select_next_slot()
            day, s_idx, slot_name = slots[idx]
            cands = b_candidates if slot_name == "breakfast" else m_candidates

            # Limit branching factor per node slightly when deep to explore diverse branches within time limit
            tried = 0
            for r, p, _ in cands:
                if timed_out:
                    return
                if not is_consistent(day, s_idx, r, p):
                    continue
                assigned[idx] = (r, p)
                rec_uses[r.recipe_id] += 1
                day_cals[day] += r.calories * p
                day_unassigned[day][s_idx] = False

                if not self.use_forward_checking or week_capacity_ok():
                    dfs(depth + 1)

                day_unassigned[day][s_idx] = True
                day_cals[day] -= r.calories * p
                rec_uses[r.recipe_id] -= 1
                assigned[idx] = None

                tried += 1
                limit_branch = 4 if depth < 6 else 2
                if tried >= limit_branch and best_plan is not None:
                    break

        dfs(0)
        status = "OPTIMAL_OR_BEST" if not timed_out else "TIME_LIMIT"
        return best_plan, nodes, status


class CPSATSolver:
    """Solver B: Google OR-Tools CP-SAT exact integer-scaled constraint optimization."""

    def __init__(self, time_limit_sec: float = 4.0, max_domain_per_type: int = 35):
        self.time_limit_sec = time_limit_sec
        self.max_domain_per_type = max_domain_per_type
        self.name = "Solver B (OR-Tools CP-SAT)"

    def solve(
        self,
        profile: UserProfile,
        targets: NutritionTargets,
        recipes: List[Recipe],
        weights: Optional[Dict[str, float]] = None,
    ) -> MealPlan:
        t0 = time.perf_counter()
        w = weights or DEFAULT_WEIGHTS
        b_dom, m_dom, used_fb = filter_domains(recipes, profile)
        if not b_dom or not m_dom:
            metrics = evaluate_plan([], profile, targets, runtime_sec=time.perf_counter() - t0, solver_status="INFEASIBLE", weights=w)
            return MealPlan(profile, targets, self.name, [], metrics, _diagnose_infeasibility(b_dom, m_dom, profile, targets))

        distinct_n = len({r.recipe_id for r in b_dom + m_dom})
        max_uses = compute_max_recipe_uses(distinct_n, len(b_dom), len(m_dom))

        # Keep top diverse recipes across calorie terciles so CP-SAT stays sub-second and feasible
        def trim_domain(dom: List[Recipe], limit: int) -> List[Recipe]:
            if len(dom) <= limit:
                return dom
            by_cal = sorted(dom, key=lambda r: r.calories)
            n = len(by_cal)
            terciles = [by_cal[: n // 3], by_cal[n // 3 : 2 * n // 3], by_cal[2 * n // 3 :]]
            per_t = max(1, limit // 3)
            selected: List[Recipe] = []
            for t in terciles:
                t_sorted = sorted(
                    t,
                    key=lambda r: (
                        recipe_preference_score(r, profile),
                        r.protein_g / max(1.0, r.calories),
                        -r.prep_time_min,
                    ),
                    reverse=True,
                )
                selected.extend(t_sorted[:per_t])
            seen = {r.recipe_id for r in selected}
            for r in dom:
                if len(selected) >= limit:
                    break
                if r.recipe_id not in seen:
                    selected.append(r)
                    seen.add(r.recipe_id)
            return selected[:limit]

        b_pool = trim_domain(b_dom, self.max_domain_per_type)
        m_pool = trim_domain(m_dom, self.max_domain_per_type)

        # Compute Greedy warm-start solution and ensure its recipes are in the pools
        greedy_plan = GreedyBaselineSolver().solve(profile, targets, recipes, w)
        hint_keys = set()
        if greedy_plan.assignments:
            b_ids = {r.recipe_id for r in b_pool}
            m_ids = {r.recipe_id for r in m_pool}
            for a in greedy_plan.assignments:
                p_idx = PORTION_MULTIPLIERS.index(a.portion)
                s_idx = MEALS_PER_DAY.index(a.meal_slot)
                hint_keys.add((a.day, s_idx, a.recipe.recipe_id, p_idx))
                if s_idx == 0 and a.recipe.recipe_id not in b_ids:
                    b_pool.append(a.recipe)
                    b_ids.add(a.recipe.recipe_id)
                elif s_idx > 0 and a.recipe.recipe_id not in m_ids:
                    m_pool.append(a.recipe)
                    m_ids.add(a.recipe.recipe_id)

        for band in (0.10, 0.15, 0.20):
            rem_time = self.time_limit_sec - (time.perf_counter() - t0)
            if rem_time <= 0.1:
                break
            if band == 0.10:
                band_budget = min(rem_time, self.time_limit_sec * 0.50)
            elif band == 0.15:
                band_budget = min(rem_time, self.time_limit_sec * 0.25)
            else:
                band_budget = rem_time
            assignments, status = self._solve_band(profile, targets, w, b_pool, m_pool, band, band_budget, hint_keys, max_uses)
            if assignments is None and greedy_plan.metrics.hard_constraints_satisfied and greedy_plan.metrics.relaxed_band_pct <= band + 1e-4:
                assignments = greedy_plan.assignments
                status = "GREEDY_INCUMBENT"
            if assignments is not None:
                dt = time.perf_counter() - t0
                metrics = evaluate_plan(
                    assignments, profile, targets, relaxed_band_pct=band,
                    runtime_sec=dt, solver_status=status, weights=w,
                    used_breakfast_fallback=used_fb, max_recipe_uses=max_uses,
                )
                return MealPlan(profile, targets, self.name, assignments, metrics)

        if greedy_plan.assignments and greedy_plan.metrics.hard_constraints_satisfied:
            dt = time.perf_counter() - t0
            metrics = evaluate_plan(
                greedy_plan.assignments, profile, targets,
                relaxed_band_pct=greedy_plan.metrics.relaxed_band_pct,
                runtime_sec=dt, solver_status="GREEDY_INCUMBENT", weights=w,
                used_breakfast_fallback=used_fb, max_recipe_uses=max_uses,
            )
            return MealPlan(profile, targets, self.name, greedy_plan.assignments, metrics)

        dt = time.perf_counter() - t0
        metrics = evaluate_plan([], profile, targets, relaxed_band_pct=-1.0, runtime_sec=dt, solver_status="INFEASIBLE", weights=w)
        return MealPlan(profile, targets, self.name, [], metrics, _diagnose_infeasibility(b_dom, m_dom, profile, targets))

    def _solve_band(
        self,
        profile: UserProfile,
        targets: NutritionTargets,
        w: Dict[str, float],
        b_pool: List[Recipe],
        m_pool: List[Recipe],
        band: float,
        time_limit: float,
        hint_keys: Optional[set] = None,
        max_uses: int = 2,
    ) -> Tuple[Optional[List[MealAssignment]], str]:
        model = cp_model.CpModel()
        all_recipes: Dict[str, Recipe] = {r.recipe_id: r for r in b_pool + m_pool}

        # x[d, s_idx, r_id, p_idx] in {0, 1}
        x: Dict[Tuple[int, int, str, int], cp_model.IntVar] = {}
        recipe_vars: Dict[str, List[cp_model.IntVar]] = {rid: [] for rid in all_recipes}
        cuisine_vars: Dict[str, List[cp_model.IntVar]] = {}
        ing_vars: Dict[str, List[cp_model.IntVar]] = {}

        for d in range(DAYS_PER_WEEK):
            for s_idx in range(3):
                pool = b_pool if s_idx == 0 else m_pool
                slot_vars = []
                for r in pool:
                    for p_idx, _ in enumerate(PORTION_MULTIPLIERS):
                        v = model.NewBoolVar(f"x_{d}_{s_idx}_{r.recipe_id}_{p_idx}")
                        x[(d, s_idx, r.recipe_id, p_idx)] = v
                        slot_vars.append(v)
                        recipe_vars[r.recipe_id].append(v)
                        cuisine_vars.setdefault(r.cuisine, []).append(v)
                        ing_vars.setdefault(r.main_ingredient, []).append(v)
                # Exactly one (recipe, portion) per slot
                model.AddExactlyOne(slot_vars)

        # H6: Each recipe used at most max_uses per week
        for rid, vlist in recipe_vars.items():
            if vlist:
                model.Add(sum(vlist) <= max_uses)

        # H5: Daily calorie band (scaled by 10 with +-5 safety margin to prevent rounding violations)
        cal_low = int(targets.calorie_target * (1.0 - band) * 10) + 5
        cal_high = int(targets.calorie_target * (1.0 + band) * 10) - 5
        cal_target_i = max(1000, int(round(targets.calorie_target * 10)))

        prot_target_i = max(10, int(round(targets.protein_g)))
        carbs_target_i = max(10, int(round(targets.carbs_g)))
        fat_target_i = max(10, int(round(targets.fat_g)))

        SCALE = 100_000
        obj_terms = []

        for d in range(DAYS_PER_WEEK):
            day_cal_terms = []
            day_p_terms = []
            day_c_terms = []
            day_f_terms = []
            for s_idx in range(3):
                pool = b_pool if s_idx == 0 else m_pool
                for r in pool:
                    for p_idx, mult in enumerate(PORTION_MULTIPLIERS):
                        v = x[(d, s_idx, r.recipe_id, p_idx)]
                        day_cal_terms.append(int(round(r.calories * mult * 10)) * v)
                        day_p_terms.append(int(round(r.protein_g * mult)) * v)
                        day_c_terms.append(int(round(r.carbs_g * mult)) * v)
                        day_f_terms.append(int(round(r.fat_g * mult)) * v)

            day_cal = sum(day_cal_terms)
            model.Add(day_cal >= cal_low)
            model.Add(day_cal <= cal_high)

            # Linearized |day_cal - target| (minimized)
            cal_diff = model.NewIntVar(0, cal_target_i * 2, f"cal_diff_{d}")
            model.Add(cal_diff >= day_cal - cal_target_i)
            model.Add(cal_diff >= cal_target_i - day_cal)
            obj_terms.append((-max(1, int(round(w["w5_cal_dev"] * SCALE / (7 * cal_target_i))))) * cal_diff)

            # Linearized min(day_p, prot_target_i) (maximized)
            day_p = sum(day_p_terms)
            capped_p = model.NewIntVar(0, prot_target_i, f"cap_p_{d}")
            model.Add(capped_p <= day_p)
            obj_terms.append(max(1, int(round(w["w1_protein"] * SCALE / (7 * prot_target_i)))) * capped_p)

            # Linearized Carb & Fat deviation (minimized)
            c_diff = model.NewIntVar(0, carbs_target_i * 3, f"c_diff_{d}")
            model.Add(c_diff >= sum(day_c_terms) - carbs_target_i)
            model.Add(c_diff >= carbs_target_i - sum(day_c_terms))
            f_diff = model.NewIntVar(0, fat_target_i * 3, f"f_diff_{d}")
            model.Add(f_diff >= sum(day_f_terms) - fat_target_i)
            model.Add(f_diff >= fat_target_i - sum(day_f_terms))
            obj_terms.append((-max(1, int(round(w["w2_macro"] * 0.5 * SCALE / (7 * carbs_target_i))))) * c_diff)
            obj_terms.append((-max(1, int(round(w["w2_macro"] * 0.5 * SCALE / (7 * fat_target_i))))) * f_diff)

        # S3: Linearized distinct recipes & cuisines (maximized -> used <= sum(vlist))
        for rid, vlist in recipe_vars.items():
            if vlist:
                used = model.NewBoolVar(f"used_r_{rid}")
                model.Add(used <= sum(vlist))
                obj_terms.append(max(1, int(round(w["w3_variety"] * 0.7 * SCALE / 21.0))) * used)

        c_used_vars = []
        for cname, vlist in cuisine_vars.items():
            if vlist:
                c_used = model.NewBoolVar(f"used_c_{cname}")
                model.Add(c_used <= sum(vlist))
                c_used_vars.append(c_used)
        if c_used_vars:
            capped_cuisines = model.NewIntVar(0, 7, "capped_cuisines")
            model.Add(capped_cuisines <= sum(c_used_vars))
            obj_terms.append(max(1, int(round(w["w3_variety"] * 0.3 * SCALE / 7.0))) * capped_cuisines)

        # S4 & S5: Preference and prep time per slot
        for (d, s_idx, rid, p_idx), v in x.items():
            r = all_recipes[rid]
            pref = recipe_preference_score(r, profile)
            prep_norm = min(1.0, max(0.0, (r.prep_time_min - 10.0) / 50.0))
            coeff = int(round((w["w4_preference"] * pref - w["w6_prep_time"] * prep_norm) * SCALE / 21.0))
            if coeff != 0:
                obj_terms.append(coeff * v)

        # S6: Ingredient repetition > 2x/week
        for ing, vlist in ing_vars.items():
            if len(vlist) > 2:
                excess = model.NewIntVar(0, 21, f"exc_{ing}")
                model.Add(excess >= sum(vlist) - 2)
                obj_terms.append((-max(1, int(round(w["w7_repetition"] * SCALE / 14.0)))) * excess)

        model.Maximize(sum(obj_terms))

        if hint_keys:
            for key, v in x.items():
                model.AddHint(v, 1 if key in hint_keys else 0)

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = time_limit
        solver.parameters.num_search_workers = 2
        status_code = solver.Solve(model)

        if status_code not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return None, solver.StatusName(status_code)

        assignments: List[MealAssignment] = []
        for (d, s_idx, rid, p_idx), v in x.items():
            if solver.BooleanValue(v):
                assignments.append(
                    MealAssignment(
                        day=d,
                        meal_slot=MEALS_PER_DAY[s_idx],
                        recipe=all_recipes[rid],
                        portion=PORTION_MULTIPLIERS[p_idx],
                    )
                )
        assignments.sort(key=lambda a: (a.day, MEALS_PER_DAY.index(a.meal_slot)))
        return assignments, solver.StatusName(status_code)
