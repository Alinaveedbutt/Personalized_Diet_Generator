"""Streamlit web interface for the Personalized Diet Generator.

Pure-black Apple Fitness-inspired telemetry paired with clean architectural
editorial grids and Apple system typography.
"""

import html
import json
import sys
from collections import defaultdict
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

st.set_page_config(
    page_title="Personalized Diet Generator",
    layout="wide",
    initial_sidebar_state="collapsed",
)

APPLE_BLACK_CSS = """
<style>
:root {
    --bg: #000000;
    --surface: #0D0E0D;
    --surface-2: #151715;
    --surface-hover: #1B1E1B;
    --line: rgba(255, 255, 255, 0.10);
    --line-soft: rgba(255, 255, 255, 0.06);
    --ink: #F5F5F7;
    --ink-soft: #AEAEB2;
    --ink-muted: #7C7C82;
    --bio-lime: #A7E26E;
    --fit-cyan: #5AC8FA;
    --fit-amber: #FFD60A;
    --fit-coral: #FF453A;
    --font-sans: -apple-system, BlinkMacSystemFont, "SF Pro Display", "SF Pro Text", "Segoe UI", system-ui, sans-serif;
    --font-mono: "SF Mono", ui-monospace, "Cascadia Code", Menlo, Consolas, monospace;
}

html, body, [class*="css"] {
    font-family: var(--font-sans) !important;
    color: var(--ink);
    -webkit-font-smoothing: antialiased;
}

/* Hide stock Streamlit top bar & footer chrome */
#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"] {
    display: none !important;
}
header[data-testid="stHeader"] {
    background: transparent !important;
    height: 0.5rem !important;
}
[data-testid="collapsedControl"] {
    display: none !important;
}

.stApp {
    background-color: var(--bg);
}

.block-container {
    padding-top: 1.5rem;
    padding-bottom: 3rem;
    max-width: 1360px;
}

/* Primary action button */
.stButton > button[kind="primary"] {
    background-color: var(--bio-lime);
    color: #000000;
    border: none;
    border-radius: 10px;
    font-family: var(--font-sans);
    font-size: 0.88rem;
    font-weight: 600;
    letter-spacing: -0.01em;
    padding: 0.62rem 1.25rem;
    transition: transform 0.12s ease, opacity 0.12s ease;
}
.stButton > button[kind="primary"]:hover {
    opacity: 0.92;
    color: #000000;
}

.stButton > button[kind="secondary"],
.stDownloadButton > button,
.stLinkButton > a {
    border-radius: 10px !important;
    border: 1px solid var(--line) !important;
    background-color: var(--surface-2) !important;
    color: var(--ink) !important;
    font-family: var(--font-sans) !important;
    font-size: 0.84rem !important;
    font-weight: 500 !important;
}
.stLinkButton > a:hover,
.stDownloadButton > button:hover {
    border-color: rgba(167, 226, 110, 0.45) !important;
    background-color: var(--surface-hover) !important;
}

/* Clean underline tabs */
.stTabs [data-baseweb="tab-list"] {
    gap: 1.8rem;
    border-bottom: 1px solid var(--line);
    padding-bottom: 0;
}
.stTabs [data-baseweb="tab"] {
    font-family: var(--font-sans);
    font-size: 0.9rem;
    font-weight: 500;
    color: var(--ink-muted);
    padding: 0.65rem 0;
    background: transparent !important;
}
.stTabs [aria-selected="true"] {
    color: var(--ink) !important;
    font-weight: 600 !important;
}
.stTabs [data-baseweb="tab-highlight"] {
    background-color: var(--bio-lime) !important;
    height: 2px !important;
}

/* Expander clean dark surfaces */
[data-testid="stExpander"] {
    background-color: var(--surface);
    border: 1px solid var(--line);
    border-radius: 14px;
}

/* Top editorial masthead */
.masthead {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: flex-end;
    gap: 1rem;
    padding-bottom: 1.15rem;
    margin-bottom: 1.25rem;
    border-bottom: 1px solid var(--line);
}
.mast-kicker {
    font-family: var(--font-mono);
    font-size: 0.72rem;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--bio-lime);
    margin-bottom: 0.35rem;
}
.mast-title {
    font-size: 2.35rem;
    font-weight: 700;
    letter-spacing: -0.03em;
    line-height: 1.08;
    color: var(--ink);
    margin: 0;
}
.mast-meta {
    display: flex;
    flex-wrap: wrap;
    gap: 0.45rem;
    align-items: center;
}
.meta-tag {
    font-family: var(--font-mono);
    font-size: 0.73rem;
    padding: 0.28rem 0.65rem;
    border: 1px solid var(--line);
    background: var(--surface);
    color: var(--ink-soft);
    border-radius: 999px;
}
.meta-tag.accent {
    border-color: rgba(167, 226, 110, 0.35);
    background: rgba(167, 226, 110, 0.10);
    color: var(--bio-lime);
}

/* Section bar */
.sec-bar {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: baseline;
    gap: 0.5rem;
    border-top: 1px solid var(--line);
    padding-top: 0.85rem;
    margin-top: 1.45rem;
    margin-bottom: 0.9rem;
}
.sec-title {
    font-size: 1.05rem;
    font-weight: 600;
    letter-spacing: -0.015em;
    color: var(--ink);
}
.sec-note {
    font-size: 0.82rem;
    color: var(--ink-muted);
}

/* Hero Split: Apple Fitness Rings Pod + Spec Grid */
.hero-grid {
    display: grid;
    grid-template-columns: 1.05fr 1.45fr;
    gap: 1rem;
    margin-bottom: 1rem;
}
@media (max-width: 980px) {
    .hero-grid {
        grid-template-columns: 1fr;
    }
}
.fitness-pod {
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 18px;
    padding: 1.25rem 1.35rem;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 1rem;
}
.pod-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 0.82rem;
    font-weight: 600;
    color: var(--ink-soft);
}
.pod-badge {
    font-family: var(--font-mono);
    font-size: 0.72rem;
    color: var(--bio-lime);
    background: rgba(167, 226, 110, 0.12);
    border: 1px solid rgba(167, 226, 110, 0.30);
    padding: 0.2rem 0.6rem;
    border-radius: 999px;
}
.pod-badge.warn {
    color: var(--fit-amber);
    background: rgba(255, 214, 10, 0.12);
    border-color: rgba(255, 214, 10, 0.30);
}
.pod-body {
    display: grid;
    grid-template-columns: 156px 1fr;
    gap: 1.2rem;
    align-items: center;
}
@media (max-width: 560px) {
    .pod-body {
        grid-template-columns: 1fr;
    }
}
.ring-legend {
    display: grid;
    gap: 0.7rem;
}
.legend-row {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    border-bottom: 1px solid var(--line-soft);
    padding-bottom: 0.42rem;
}
.legend-label {
    font-size: 0.8rem;
    font-weight: 600;
}
.legend-val {
    font-family: var(--font-mono);
    font-size: 0.88rem;
    font-weight: 600;
    color: var(--ink);
    font-variant-numeric: tabular-nums;
}

/* 7-Day mini ring strip */
.week-rings {
    display: grid;
    grid-template-columns: repeat(7, 1fr);
    gap: 0.35rem;
    padding-top: 0.75rem;
    border-top: 1px solid var(--line-soft);
}
.day-ring-cell {
    text-align: center;
}
.day-ring-lbl {
    font-family: var(--font-mono);
    font-size: 0.68rem;
    color: var(--ink-muted);
    margin-top: 0.15rem;
}

/* Right Spec Panel */
.spec-panel {
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 18px;
    padding: 1.25rem 1.35rem;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 0.95rem;
}
.spec-top {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: baseline;
    gap: 0.5rem;
    border-bottom: 1px solid var(--line-soft);
    padding-bottom: 0.65rem;
}
.spec-profile {
    font-size: 0.82rem;
    color: var(--ink-muted);
}
.spec-metrics {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 0.75rem;
}
@media (max-width: 640px) {
    .spec-metrics {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
}
.spec-cell {
    background: var(--surface-2);
    border: 1px solid var(--line-soft);
    border-radius: 12px;
    padding: 0.8rem 0.9rem;
}
.spec-lbl {
    font-size: 0.74rem;
    color: var(--ink-muted);
    margin-bottom: 0.25rem;
}
.spec-val {
    font-size: 1.38rem;
    font-weight: 700;
    letter-spacing: -0.02em;
    color: var(--ink);
    font-variant-numeric: tabular-nums;
    line-height: 1.18;
}
.spec-sub {
    font-size: 0.73rem;
    color: var(--ink-soft);
    margin-top: 0.22rem;
}

/* Segmented macro meters */
.macro-strip {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 0.75rem;
}
@media (max-width: 640px) {
    .macro-strip {
        grid-template-columns: 1fr;
    }
}
.meter-box {
    background: var(--surface-2);
    border: 1px solid var(--line-soft);
    border-radius: 12px;
    padding: 0.62rem 0.8rem;
}
.meter-head {
    display: flex;
    justify-content: space-between;
    font-size: 0.76rem;
    font-weight: 500;
    color: var(--ink-soft);
    margin-bottom: 0.42rem;
    font-variant-numeric: tabular-nums;
}
.meter-track {
    height: 6px;
    background: rgba(255, 255, 255, 0.08);
    border-radius: 999px;
    overflow: hidden;
}
.meter-fill {
    height: 100%;
    border-radius: 999px;
}

/* Day Meal Cards */
.meal-row-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 0.9rem;
    margin-bottom: 0.9rem;
}
@media (max-width: 960px) {
    .meal-row-grid {
        grid-template-columns: 1fr;
    }
}
.meal-dossier {
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 16px;
    padding: 1.05rem 1.15rem;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 0.7rem;
    transition: border-color 0.15s ease;
}
.meal-dossier:hover {
    border-color: rgba(167, 226, 110, 0.38);
}
.meal-dossier-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
}
.meal-slot-code {
    font-family: var(--font-mono);
    font-size: 0.72rem;
    letter-spacing: 0.07em;
    text-transform: uppercase;
    color: var(--bio-lime);
}
.meal-kcal-badge {
    font-family: var(--font-mono);
    font-size: 0.78rem;
    font-weight: 600;
    background: var(--surface-2);
    border: 1px solid var(--line);
    color: var(--ink);
    padding: 0.18rem 0.55rem;
    border-radius: 999px;
}
.meal-title {
    font-size: 1.06rem;
    font-weight: 600;
    letter-spacing: -0.015em;
    color: var(--ink);
    line-height: 1.28;
}
.meal-meta-line {
    font-size: 0.8rem;
    color: var(--ink-muted);
}
.meal-macro-bar {
    display: flex;
    gap: 0.55rem;
    flex-wrap: wrap;
    padding-top: 0.5rem;
    border-top: 1px solid var(--line-soft);
}
.macro-chip {
    font-family: var(--font-mono);
    font-size: 0.73rem;
    padding: 0.15rem 0.45rem;
    border-radius: 6px;
    background: var(--surface-2);
    color: var(--ink-soft);
}
</style>
"""

st.markdown(APPLE_BLACK_CSS, unsafe_allow_html=True)


def build_interactive_rings_html(plan, shown_targets) -> str:
    """Build an interactive, animated Apple Fitness-style telemetry widget."""
    m = plan.metrics
    avg_cal = sum(a.calories for a in plan.assignments) / DAYS_PER_WEEK
    avg_pro = sum(a.protein_g for a in plan.assignments) / DAYS_PER_WEEK
    avg_carb = sum(a.carbs_g for a in plan.assignments) / DAYS_PER_WEEK
    avg_fat = sum(a.fat_g for a in plan.assignments) / DAYS_PER_WEEK

    cal_fit = max(0.0, 100.0 - m.calorie_deviation_pct)
    pro_pct = min(100.0, (avg_pro / max(1.0, shown_targets.protein_g)) * 100.0)
    var_pct = (m.distinct_recipes / 21.0) * 100.0

    day_payloads = []
    for d in range(DAYS_PER_WEEK):
        d_meals = [a for a in plan.assignments if a.day == d]
        d_cal = sum(a.calories for a in d_meals)
        d_pro = sum(a.protein_g for a in d_meals)
        d_carb = sum(a.carbs_g for a in d_meals)
        d_fat = sum(a.fat_g for a in d_meals)
        dev_pct = abs(d_cal - shown_targets.calorie_target) / max(1.0, shown_targets.calorie_target) * 100.0
        d_cal_fit = max(0.0, 100.0 - dev_pct)
        d_pro_pct = min(100.0, (d_pro / max(1.0, shown_targets.protein_g)) * 100.0)
        d_carb_pct = min(100.0, (d_carb / max(1.0, shown_targets.carbs_g)) * 100.0)
        d_fat_pct = min(100.0, (d_fat / max(1.0, shown_targets.fat_g)) * 100.0)
        d_bal_pct = (d_carb_pct + d_fat_pct) / 2.0
        day_payloads.append({
            "id": f"D{d + 1}",
            "title": f"Day {d + 1}",
            "calPct": round(d_cal_fit, 1),
            "calText": f"{d_cal_fit:.1f}% ({d_cal:.0f} kcal)",
            "calCenter": f"{d_cal:.0f}",
            "calUnit": f"of {shown_targets.calorie_target:.0f} kcal",
            "proPct": round(d_pro_pct, 1),
            "proText": f"{d_pro:.0f} / {shown_targets.protein_g:.0f}g",
            "proCenter": f"{d_pro:.0f}g",
            "proUnit": f"of {shown_targets.protein_g:.0f}g protein",
            "thirdLabel": "Macro Fit",
            "thirdPct": round(d_bal_pct, 1),
            "thirdText": f"C {d_carb:.0f}g · F {d_fat:.0f}g",
            "thirdCenter": f"{d_bal_pct:.0f}%",
            "thirdUnit": "carbs & fat balance",
            "metPro": d_pro >= shown_targets.protein_g * 0.95,
        })

    week_payload = {
        "id": "WEEK",
        "title": "7-Day Average",
        "calPct": round(cal_fit, 1),
        "calText": f"{cal_fit:.1f}% ({avg_cal:.0f} kcal)",
        "calCenter": f"{cal_fit:.0f}%",
        "calUnit": f"{avg_cal:.0f} kcal / day",
        "proPct": round(pro_pct, 1),
        "proText": f"{m.protein_target_met_days}/7 days ({avg_pro:.0f}g)",
        "proCenter": f"{m.protein_target_met_days}/7",
        "proUnit": f"{avg_pro:.0f}g avg protein",
        "thirdLabel": "Meal Variety",
        "thirdPct": round(var_pct, 1),
        "thirdText": f"{m.distinct_recipes}/21 unique",
        "thirdCenter": f"{m.distinct_recipes}/21",
        "thirdUnit": "distinct recipes",
    }

    badge_txt = (
        f"Constraints Met (±{m.relaxed_band_pct * 100:.0f}%)"
        if m.hard_constraints_satisfied
        else f"{len(m.violations)} Violation(s)"
    )
    badge_bg = "rgba(167,226,110,0.12)" if m.hard_constraints_satisfied else "rgba(255,214,10,0.12)"
    badge_fg = "#A7E26E" if m.hard_constraints_satisfied else "#FFD60A"
    badge_bd = "rgba(167,226,110,0.32)" if m.hard_constraints_satisfied else "rgba(255,214,10,0.32)"

    data_json = json.dumps({"week": week_payload, "days": day_payloads})

    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    background: transparent;
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "SF Pro Text", "Segoe UI", system-ui, sans-serif;
    color: #F5F5F7;
    overflow: hidden;
    -webkit-font-smoothing: antialiased;
  }}
  .pod {{
    background: #0D0E0D;
    border: 1px solid rgba(255, 255, 255, 0.10);
    border-radius: 18px;
    padding: 18px 20px;
    height: 364px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }}
  .head {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
  }}
  .title-wrap {{
    display: flex;
    align-items: center;
    gap: 8px;
  }}
  .title {{
    font-size: 13px;
    font-weight: 600;
    color: #AEAEB2;
  }}
  .scope-btn {{
    font-family: "SF Mono", ui-monospace, monospace;
    font-size: 11px;
    color: #A7E26E;
    background: rgba(167, 226, 110, 0.08);
    border: 1px solid rgba(167, 226, 110, 0.25);
    border-radius: 999px;
    padding: 2px 9px;
    cursor: pointer;
    transition: all 0.15s ease;
  }}
  .scope-btn:hover {{
    background: rgba(167, 226, 110, 0.18);
  }}
  .badge {{
    font-family: "SF Mono", ui-monospace, monospace;
    font-size: 11px;
    color: {badge_fg};
    background: {badge_bg};
    border: 1px solid {badge_bd};
    padding: 3px 10px;
    border-radius: 999px;
  }}
  .main {{
    display: grid;
    grid-template-columns: 178px 1fr;
    gap: 16px;
    align-items: center;
  }}
  .ring-stage {{
    position: relative;
    width: 172px;
    height: 172px;
    margin: 0 auto;
    display: flex;
    align-items: center;
    justify-content: center;
  }}
  svg.rings {{
    width: 172px;
    height: 172px;
    overflow: visible;
  }}
  .ring-arc {{
    transition: stroke-dashoffset 0.65s cubic-bezier(0.22, 1, 0.36, 1), opacity 0.2s ease, stroke-width 0.2s ease;
    cursor: pointer;
  }}
  .center-readout {{
    position: absolute;
    text-align: center;
    pointer-events: none;
    max-width: 78px;
  }}
  .center-big {{
    font-family: "SF Mono", ui-monospace, monospace;
    font-size: 17px;
    font-weight: 700;
    color: #F5F5F7;
    line-height: 1.1;
  }}
  .center-sub {{
    font-size: 10px;
    color: #8E8E93;
    margin-top: 2px;
    line-height: 1.15;
  }}
  .legend {{
    display: flex;
    flex-direction: column;
    gap: 8px;
  }}
  .row {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 8px 10px;
    border-radius: 10px;
    background: rgba(255, 255, 255, 0.025);
    border: 1px solid rgba(255, 255, 255, 0.05);
    cursor: pointer;
    transition: all 0.16s ease;
  }}
  .row:hover, .row.active {{
    background: rgba(255, 255, 255, 0.06);
    border-color: rgba(255, 255, 255, 0.16);
    transform: translateX(2px);
  }}
  .row-lbl {{
    display: flex;
    align-items: center;
    gap: 7px;
    font-size: 12.5px;
    font-weight: 600;
  }}
  .dot {{
    width: 8px;
    height: 8px;
    border-radius: 999px;
  }}
  .row-val {{
    font-family: "SF Mono", ui-monospace, monospace;
    font-size: 12.5px;
    font-weight: 600;
    color: #F5F5F7;
    font-variant-numeric: tabular-nums;
  }}
  .week-strip {{
    display: grid;
    grid-template-columns: repeat(7, 1fr);
    gap: 6px;
    padding-top: 10px;
    border-top: 1px solid rgba(255, 255, 255, 0.07);
  }}
  .day-btn {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 10px;
    padding: 5px 2px;
    cursor: pointer;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 3px;
    transition: all 0.15s ease;
  }}
  .day-btn:hover {{
    background: rgba(255, 255, 255, 0.05);
    border-color: rgba(255, 255, 255, 0.12);
  }}
  .day-btn.selected {{
    background: rgba(167, 226, 110, 0.10);
    border-color: rgba(167, 226, 110, 0.42);
  }}
  .day-lbl {{
    font-family: "SF Mono", ui-monospace, monospace;
    font-size: 11px;
    color: #8E8E93;
  }}
  .day-btn.selected .day-lbl {{
    color: #A7E26E;
    font-weight: 600;
  }}
</style>
</head>
<body>
<div class="pod">
  <div class="head">
    <div class="title-wrap">
      <span class="title" id="podTitle">7-Day Average</span>
      <button class="scope-btn" id="resetWeekBtn" title="Show 7-day average">Week Avg</button>
    </div>
    <span class="badge">{html.escape(badge_txt)}</span>
  </div>

  <div class="main">
    <div class="ring-stage">
      <svg class="rings" viewBox="0 0 172 172">
        <defs>
          <linearGradient id="gCal" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stop-color="#C5F58C"/>
            <stop offset="100%" stop-color="#69C42D"/>
          </linearGradient>
          <linearGradient id="gPro" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stop-color="#7AE0FF"/>
            <stop offset="100%" stop-color="#0A84FF"/>
          </linearGradient>
          <linearGradient id="gVar" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stop-color="#FFE45E"/>
            <stop offset="100%" stop-color="#FF9F0A"/>
          </linearGradient>
          <filter id="glowCal" x="-25%" y="-25%" width="150%" height="150%">
            <feDropShadow dx="0" dy="0" stdDeviation="2.5" flood-color="#A7E26E" flood-opacity="0.45"/>
          </filter>
          <filter id="glowPro" x="-25%" y="-25%" width="150%" height="150%">
            <feDropShadow dx="0" dy="0" stdDeviation="2.2" flood-color="#5AC8FA" flood-opacity="0.42"/>
          </filter>
          <filter id="glowVar" x="-25%" y="-25%" width="150%" height="150%">
            <feDropShadow dx="0" dy="0" stdDeviation="2.2" flood-color="#FFD60A" flood-opacity="0.40"/>
          </filter>
        </defs>
        <circle cx="86" cy="86" r="73" fill="none" stroke="rgba(167,226,110,0.14)" stroke-width="11"/>
        <circle cx="86" cy="86" r="57" fill="none" stroke="rgba(90,200,250,0.14)" stroke-width="11"/>
        <circle cx="86" cy="86" r="41" fill="none" stroke="rgba(255,214,10,0.14)" stroke-width="11"/>

        <circle id="arcCal" class="ring-arc" cx="86" cy="86" r="73" fill="none" stroke="url(#gCal)" stroke-width="11" filter="url(#glowCal)" transform="rotate(-90 86 86)"/>
        <circle id="arcPro" class="ring-arc" cx="86" cy="86" r="57" fill="none" stroke="url(#gPro)" stroke-width="11" filter="url(#glowPro)" transform="rotate(-90 86 86)"/>
        <circle id="arcVar" class="ring-arc" cx="86" cy="86" r="41" fill="none" stroke="url(#gVar)" stroke-width="11" filter="url(#glowVar)" transform="rotate(-90 86 86)"/>
      </svg>
      <div class="center-readout">
        <div class="center-big" id="centerBig">--</div>
        <div class="center-sub" id="centerSub">hover ring</div>
      </div>
    </div>

    <div class="legend">
      <div class="row active" data-metric="cal" id="rowCal">
        <span class="row-lbl" style="color:#A7E26E;"><span class="dot" style="background:#A7E26E;"></span>Calorie Fit</span>
        <span class="row-val" id="valCal">--</span>
      </div>
      <div class="row" data-metric="pro" id="rowPro">
        <span class="row-lbl" style="color:#5AC8FA;"><span class="dot" style="background:#5AC8FA;"></span>Protein</span>
        <span class="row-val" id="valPro">--</span>
      </div>
      <div class="row" data-metric="third" id="rowThird">
        <span class="row-lbl" style="color:#FFD60A;"><span class="dot" style="background:#FFD60A;"></span><span id="lblThird">Meal Variety</span></span>
        <span class="row-val" id="valThird">--</span>
      </div>
    </div>
  </div>

  <div class="week-strip" id="weekStrip"></div>
</div>

<script>
const PAYLOAD = {data_json};
let currentView = PAYLOAD.week;
let focusMetric = "cal";
let selectedDayIdx = -1;

const arcs = {{
  cal: {{ el: document.getElementById("arcCal"), r: 73 }},
  pro: {{ el: document.getElementById("arcPro"), r: 57 }},
  third: {{ el: document.getElementById("arcVar"), r: 41 }}
}};

function setArc(el, r, pct) {{
  const c = 2 * Math.PI * r;
  const clamped = Math.max(0, Math.min(100, pct));
  // Seamless cap above 98.5% to avoid overlapping round-cap pinch at 12 o'clock
  el.setAttribute("stroke-linecap", clamped >= 98.5 ? "butt" : "round");
  el.style.strokeDasharray = c.toFixed(2);
  el.style.strokeDashoffset = (c * (1 - clamped / 100)).toFixed(2);
}}

function updateFocus(metric) {{
  focusMetric = metric;
  ["cal", "pro", "third"].forEach(k => {{
    arcs[k].el.style.opacity = k === metric ? "1" : "0.42";
  }});
  document.getElementById("rowCal").classList.toggle("active", metric === "cal");
  document.getElementById("rowPro").classList.toggle("active", metric === "pro");
  document.getElementById("rowThird").classList.toggle("active", metric === "third");

  if (metric === "cal") {{
    document.getElementById("centerBig").textContent = currentView.calCenter;
    document.getElementById("centerSub").textContent = currentView.calUnit;
  }} else if (metric === "pro") {{
    document.getElementById("centerBig").textContent = currentView.proCenter;
    document.getElementById("centerSub").textContent = currentView.proUnit;
  }} else {{
    document.getElementById("centerBig").textContent = currentView.thirdCenter;
    document.getElementById("centerSub").textContent = currentView.thirdUnit;
  }}
}}

function renderView(view) {{
  currentView = view;
  document.getElementById("podTitle").textContent = view.title;
  document.getElementById("valCal").textContent = view.calText;
  document.getElementById("valPro").textContent = view.proText;
  document.getElementById("lblThird").textContent = view.thirdLabel;
  document.getElementById("valThird").textContent = view.thirdText;
  setArc(arcs.cal.el, arcs.cal.r, view.calPct);
  setArc(arcs.pro.el, arcs.pro.r, view.proPct);
  setArc(arcs.third.el, arcs.third.r, view.thirdPct);
  updateFocus(focusMetric);

  document.querySelectorAll(".day-btn").forEach((b, idx) => {{
    b.classList.toggle("selected", idx === selectedDayIdx);
  }});
}}

function buildWeekStrip() {{
  const strip = document.getElementById("weekStrip");
  PAYLOAD.days.forEach((d, idx) => {{
    const btn = document.createElement("button");
    btn.className = "day-btn";
    const r = 12;
    const c = 2 * Math.PI * r;
    const off = c * (1 - Math.max(0, Math.min(100, d.calPct)) / 100);
    const ringColor = d.calPct >= 90 ? "#A7E26E" : "#FFD60A";
    const cap = d.calPct >= 98.5 ? "butt" : "round";
    const proDot = d.metPro ? "#5AC8FA" : "rgba(90,200,250,0.22)";
    btn.innerHTML = `
      <svg width="32" height="32" viewBox="0 0 32 32">
        <circle cx="16" cy="16" r="${{r}}" fill="none" stroke="rgba(255,255,255,0.10)" stroke-width="3.6"/>
        <circle cx="16" cy="16" r="${{r}}" fill="none" stroke="${{ringColor}}" stroke-width="3.6"
          stroke-linecap="${{cap}}" stroke-dasharray="${{c.toFixed(2)}}" stroke-dashoffset="${{off.toFixed(2)}}"
          transform="rotate(-90 16 16)"/>
        <circle cx="16" cy="16" r="3.8" fill="${{proDot}}"/>
      </svg>
      <span class="day-lbl">${{d.id}}</span>
    `;
    btn.addEventListener("mouseenter", () => {{
      selectedDayIdx = idx;
      renderView(d);
    }});
    btn.addEventListener("click", () => {{
      selectedDayIdx = idx;
      renderView(d);
    }});
    strip.appendChild(btn);
  }});
}}

document.getElementById("arcCal").addEventListener("mouseenter", () => updateFocus("cal"));
document.getElementById("arcPro").addEventListener("mouseenter", () => updateFocus("pro"));
document.getElementById("arcVar").addEventListener("mouseenter", () => updateFocus("third"));
document.getElementById("rowCal").addEventListener("mouseenter", () => updateFocus("cal"));
document.getElementById("rowPro").addEventListener("mouseenter", () => updateFocus("pro"));
document.getElementById("rowThird").addEventListener("mouseenter", () => updateFocus("third"));
document.getElementById("resetWeekBtn").addEventListener("click", () => {{
  selectedDayIdx = -1;
  renderView(PAYLOAD.week);
}});

buildWeekStrip();
// Start from 0 for smooth sweep-in animation on render
Object.values(arcs).forEach(a => {{
  const c = 2 * Math.PI * a.r;
  a.el.style.strokeDasharray = c.toFixed(2);
  a.el.style.strokeDashoffset = c.toFixed(2);
}});
requestAnimationFrame(() => requestAnimationFrame(() => renderView(PAYLOAD.week)));
</script>
</body>
</html>"""


def render_hero_telemetry(plan, shown_targets, profile_str: str) -> None:
    """Render the interactive Apple Fitness telemetry pod beside the metabolic spec grid."""
    m = plan.metrics
    avg_pro = sum(a.protein_g for a in plan.assignments) / DAYS_PER_WEEK
    avg_carb = sum(a.carbs_g for a in plan.assignments) / DAYS_PER_WEEK
    avg_fat = sum(a.fat_g for a in plan.assignments) / DAYS_PER_WEEK

    pro_pct = (avg_pro / max(1.0, shown_targets.protein_g)) * 100.0
    carb_pct = (avg_carb / max(1.0, shown_targets.carbs_g)) * 100.0
    fat_pct = (avg_fat / max(1.0, shown_targets.fat_g)) * 100.0

    cuisine_note = (
        f"{sum(1 for a in plan.assignments if a.recipe.cuisine.lower() in {c.lower() for c in plan.profile.preferred_cuisines})}/21 {', '.join(plan.profile.preferred_cuisines)}"
        if plan.profile.preferred_cuisines
        else f"{m.distinct_cuisines} global cuisines"
    )

    col_pod, col_spec = st.columns([1.05, 1.45], gap="medium")
    with col_pod:
        st.iframe(build_interactive_rings_html(plan, shown_targets), width="stretch", height=372)

    with col_spec:
        spec_html = f"""
        <div class="spec-panel" style="min-height:364px;">
          <div class="spec-top">
            <span class="pod-head" style="color:#F5F5F7;">Metabolic &amp; Solver Summary</span>
            <span class="spec-profile">{html.escape(profile_str)}</span>
          </div>
          <div class="spec-metrics">
            <div class="spec-cell">
              <div class="spec-lbl">BMR</div>
              <div class="spec-val">{shown_targets.bmr:.0f} kcal</div>
              <div class="spec-sub">Mifflin-St Jeor</div>
            </div>
            <div class="spec-cell">
              <div class="spec-lbl">TDEE</div>
              <div class="spec-val">{shown_targets.tdee:.0f} kcal</div>
              <div class="spec-sub">Activity maintenance</div>
            </div>
            <div class="spec-cell">
              <div class="spec-lbl">Daily Target</div>
              <div class="spec-val">{shown_targets.calorie_target:.0f} kcal</div>
              <div class="spec-sub">Mean dev {m.calorie_deviation_pct:.2f}%</div>
            </div>
            <div class="spec-cell">
              <div class="spec-lbl">Cuisine Scope</div>
              <div class="spec-val" style="font-size:1.12rem;">{html.escape(cuisine_note)}</div>
              <div class="spec-sub">Strict pool lock</div>
            </div>
            <div class="spec-cell">
              <div class="spec-lbl">AI Solver</div>
              <div class="spec-val" style="font-size:1.12rem;">{html.escape(plan.solver_name)}</div>
              <div class="spec-sub">Score {m.objective_score:.3f} · {m.runtime_sec:.2f}s</div>
            </div>
            <div class="spec-cell">
              <div class="spec-lbl">Avg Prep Time</div>
              <div class="spec-val">{m.avg_prep_time_min:.1f} min</div>
              <div class="spec-sub">Per scheduled meal</div>
            </div>
          </div>
          <div class="macro-strip">
            <div class="meter-box">
              <div class="meter-head"><span>Protein</span><span>{avg_pro:.0f} / {shown_targets.protein_g:.0f}g</span></div>
              <div class="meter-track"><div class="meter-fill" style="width:{min(100, pro_pct):.0f}%;background:#5AC8FA;"></div></div>
            </div>
            <div class="meter-box">
              <div class="meter-head"><span>Carbs</span><span>{avg_carb:.0f} / {shown_targets.carbs_g:.0f}g</span></div>
              <div class="meter-track"><div class="meter-fill" style="width:{min(100, carb_pct):.0f}%;background:#A7E26E;"></div></div>
            </div>
            <div class="meter-box">
              <div class="meter-head"><span>Fat</span><span>{avg_fat:.0f} / {shown_targets.fat_g:.0f}g</span></div>
              <div class="meter-track"><div class="meter-fill" style="width:{min(100, fat_pct):.0f}%;background:#FFD60A;"></div></div>
            </div>
          </div>
        </div>
        """
        st.markdown(spec_html, unsafe_allow_html=True)


@st.cache_resource
def get_recipes():
    return load_recipes()


recipes = get_recipes()
all_cuisines = sorted({r.cuisine for r in recipes})

# Masthead
st.markdown(
    f"""
    <div class="masthead">
      <div>
        <div class="mast-kicker">Constraint-Optimized Nutrition Engine</div>
        <h1 class="mast-title">Personalized Diet Generator</h1>
      </div>
      <div class="mast-meta">
        <span class="meta-tag">{len(recipes)} Recipes</span>
        <span class="meta-tag">{len(all_cuisines)} Cuisines</span>
        <span class="meta-tag">5 Diets</span>
        <span class="meta-tag accent">4 AI Solvers</span>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Clean collapsible Profile & Constraints panel (no preset clutter)
has_plan = st.session_state.get("last_plan") is not None
with st.expander("Profile, Dietary Constraints & Solver", expanded=not has_plan):
    r1 = st.columns(6)
    age = r1[0].number_input("Age", min_value=1, max_value=120, value=22, step=1)
    sex = r1[1].selectbox("Sex", ["male", "female"])
    weight_kg = r1[2].number_input("Weight (kg)", 35.0, 250.0, 75.0, step=1.0)
    height_cm = r1[3].number_input("Height (cm)", 130.0, 220.0, 175.0, step=1.0)
    activity = r1[4].selectbox("Activity Level", ACTIVITY_LEVELS, index=2)
    goal = r1[5].selectbox("Goal", GOALS, index=0)

    r2 = st.columns([1.0, 1.3, 1.3, 1.5, 1.4])
    diet = r2[0].selectbox("Diet Type", DIET_TYPES, index=0)
    allergies = r2[1].multiselect("Allergies", ALLERGENS, default=[])
    dislikes_raw = r2[2].text_input(
        "Disliked Foods",
        value="",
        placeholder="e.g. mushroom, olive",
    )
    cuisines = r2[3].multiselect(
        "Preferred Cuisines",
        all_cuisines,
        default=[],
        help="When selected, all 21 meals are restricted strictly to your chosen country or countries.",
    )
    solver_choice = r2[4].selectbox(
        "AI Solver",
        [
            "Solver B (OR-Tools CP-SAT)",
            "Solver A (Backtracking CSP)",
            "Greedy Baseline",
            "Random Baseline",
        ],
    )

    btn_col, _ = st.columns([1.3, 3.7])
    run_btn = btn_col.button("Generate 7-Day Meal Plan", type="primary", width="stretch")

tab_planner, tab_benchmarks = st.tabs(["Meal Plan & Telemetry", "Benchmarks & Dataset Audit"])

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
        active_recipes = recipes
        if cuisines:
            cuisine_set = {c.lower() for c in cuisines}
            matched_pool = [r for r in recipes if r.cuisine.lower() in cuisine_set]
            if matched_pool:
                active_recipes = matched_pool

        custom_weights = {**DEFAULT_WEIGHTS, "w4_preference": 5.0} if cuisines else None

        with st.spinner(f"Solving 21-meal plan with {solver_choice}..."):
            if solver_choice.startswith("Solver B"):
                solver_chain = [CPSATSolver(time_limit_sec=6.0), BacktrackingCSPSolver(time_limit_sec=4.0), GreedyBaselineSolver()]
            elif solver_choice.startswith("Solver A"):
                solver_chain = [BacktrackingCSPSolver(time_limit_sec=5.0), GreedyBaselineSolver(), CPSATSolver(time_limit_sec=6.0)]
            elif solver_choice.startswith("Greedy"):
                solver_chain = [GreedyBaselineSolver(), BacktrackingCSPSolver(time_limit_sec=4.0), CPSATSolver(time_limit_sec=6.0)]
            else:
                solver_chain = [RandomBaselineSolver(), GreedyBaselineSolver(), BacktrackingCSPSolver(time_limit_sec=4.0)]

            result_plan = None
            used_fallback = False
            for solver in solver_chain:
                cand = solver.solve(profile, targets, active_recipes, weights=custom_weights)
                if cand.assignments and cand.metrics.hard_constraints_satisfied:
                    result_plan = cand
                    used_fallback = solver is not solver_chain[0]
                    break

            if result_plan is None:
                result_plan = GreedyBaselineSolver().solve(profile, targets, active_recipes, weights=custom_weights)
                used_fallback = True

            st.session_state["last_plan"] = result_plan
            st.session_state["last_used_fallback"] = used_fallback
            st.session_state["last_targets"] = targets
            st.session_state["last_profile_str"] = (
                f"{age}y {sex.title()} · {weight_kg:.0f}kg · {height_cm:.0f}cm · "
                f"{activity} · {goal} · {diet}"
            )
            st.session_state["last_sig"] = profile_sig
            st.rerun()

    plan = st.session_state.get("last_plan")
    if plan is None:
        st.markdown(
            f"""
            <div class="spec-panel" style="padding:1.6rem 1.8rem;">
              <div class="sec-title">Ready to Generate</div>
              <div style="font-size:1.05rem;font-weight:600;color:#F5F5F7;">
                Daily Target Preview: {targets.calorie_target:.0f} kcal · {targets.protein_g:.0f}g Protein · {targets.carbs_g:.0f}g Carbs · {targets.fat_g:.0f}g Fat
              </div>
              <div style="font-size:0.88rem;color:#AEAEB2;max-width:760px;line-height:1.55;">
                Set your body metrics, diet rules, and optional cuisine filter above, then click
                <strong>Generate 7-Day Meal Plan</strong> to compute your 21-meal schedule, portion weights,
                and verified YouTube cooking tutorials.
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        if st.session_state.get("last_sig") != profile_sig:
            st.warning("Profile parameters changed since this plan was generated. Click Generate 7-Day Meal Plan to update.")

        shown_targets = st.session_state["last_targets"]
        if not plan.assignments:
            st.error(f"Infeasible: {plan.infeasibility_reason}")
        else:
            render_hero_telemetry(plan, shown_targets, st.session_state["last_profile_str"])

            st.markdown(
                '<div class="sec-bar"><span class="sec-title">Daily Meal Plan &amp; Cooking Guide</span>'
                '<span class="sec-note">Pick a day to view portion-scaled ingredients, cooking steps, and tutorials</span></div>',
                unsafe_allow_html=True,
            )

            day_labels = [f"Day {d + 1}" for d in range(DAYS_PER_WEEK)]
            chosen_day_label = st.radio(
                "Select Day",
                day_labels,
                horizontal=True,
                label_visibility="collapsed",
                key="selected_day_pill",
            )
            sel_day = day_labels.index(chosen_day_label)
            day_meals = [a for a in plan.assignments if a.day == sel_day]

            cards_html = []
            for a in day_meals:
                r = a.recipe
                cards_html.append(
                    f'<div class="meal-dossier">'
                    f'  <div>'
                    f'    <div class="meal-dossier-head">'
                    f'      <span class="meal-slot-code">{html.escape(a.meal_slot)}</span>'
                    f'      <span class="meal-kcal-badge">{round(a.calories)} kcal</span>'
                    f'    </div>'
                    f'    <div class="meal-title" style="margin-top:0.55rem;">{html.escape(r.name)}</div>'
                    f'    <div class="meal-meta-line" style="margin-top:0.3rem;">{html.escape(r.cuisine)} · {a.portion:.1f}x portion · {r.prep_time_min} min</div>'
                    f'  </div>'
                    f'  <div class="meal-macro-bar">'
                    f'    <span class="macro-chip" style="color:#5AC8FA;">P {a.protein_g:.0f}g</span>'
                    f'    <span class="macro-chip" style="color:#A7E26E;">C {a.carbs_g:.0f}g</span>'
                    f'    <span class="macro-chip" style="color:#FFD60A;">F {a.fat_g:.0f}g</span>'
                    f'  </div>'
                    f'</div>'
                )
            st.markdown(f'<div class="meal-row-grid">{"".join(cards_html)}</div>', unsafe_allow_html=True)

            detail_cols = st.columns(3)
            for idx, a in enumerate(day_meals):
                recipe = a.recipe
                with detail_cols[idx]:
                    with st.expander(f"{a.meal_slot.title()} Ingredients & Method", expanded=True):
                        if recipe.youtube_url:
                            yt_label = (
                                f"Watch Video ({recipe.youtube_channel})"
                                if recipe.youtube_channel
                                else "Watch Video Tutorial"
                            )
                            st.link_button(yt_label, recipe.youtube_url, width="stretch")
                            if recipe.youtube_title:
                                st.caption(recipe.youtube_title)
                        if recipe.source_url:
                            st.link_button("Written Recipe Source", recipe.source_url, width="stretch")

                        st.markdown("**Ingredients (scaled)**")
                        if recipe.ingredient_grams:
                            for ing, grams in recipe.ingredient_grams.items():
                                scaled_g = (grams / 4.0) * a.portion
                                st.markdown(f"- {ing}: `{scaled_g:.0f} g`")
                        elif recipe.ingredients:
                            for ing in recipe.ingredients:
                                st.markdown(f"- {ing}")

                        st.markdown("**Preparation**")
                        if recipe.instructions:
                            st.write(recipe.instructions)
                        else:
                            st.caption("Follow the linked video tutorial above.")

            st.markdown(
                '<div class="sec-bar"><span class="sec-title">Weekly Analytics, Schedule &amp; Grocery List</span>'
                '<span class="sec-note">7-day calorie stability, macro breakdown, and shopping totals</span></div>',
                unsafe_allow_html=True,
            )

            daily_rows = []
            macro_rows = []
            for d in range(DAYS_PER_WEEK):
                d_meals = [a for a in plan.assignments if a.day == d]
                day_lbl = f"D{d + 1}"
                p_g = round(sum(a.protein_g for a in d_meals), 1)
                c_g = round(sum(a.carbs_g for a in d_meals), 1)
                f_g = round(sum(a.fat_g for a in d_meals), 1)
                daily_rows.append({
                    "Day": day_lbl,
                    "Calories": round(sum(a.calories for a in d_meals), 0),
                    "Target": round(shown_targets.calorie_target, 0),
                    "Protein (g)": p_g,
                    "Carbs (g)": c_g,
                    "Fat (g)": f_g,
                })
                macro_rows.extend([
                    {"Day": day_lbl, "Macro": "Protein", "Grams": p_g},
                    {"Day": day_lbl, "Macro": "Carbs", "Grams": c_g},
                    {"Day": day_lbl, "Macro": "Fat", "Grams": f_g},
                ])

            c_left, c_right = st.columns([1.25, 1.0])
            chart_df = pd.DataFrame(daily_rows)
            with c_left:
                bars = (
                    alt.Chart(chart_df)
                    .mark_bar(color="#A7E26E", cornerRadiusTopLeft=5, cornerRadiusTopRight=5)
                    .encode(
                        x=alt.X("Day:N", sort=None, title="Day", axis=alt.Axis(labelAngle=0)),
                        y=alt.Y("Calories:Q", title="Calories (kcal)"),
                        tooltip=["Day", "Calories", "Target", "Protein (g)", "Carbs (g)", "Fat (g)"],
                    )
                )
                target_line = (
                    alt.Chart(chart_df)
                    .mark_rule(color="#F5F5F7", strokeDash=[5, 4], strokeWidth=1.8)
                    .encode(y="Target:Q")
                )
                cal_chart = (
                    (bars + target_line)
                    .properties(title="Daily Calories vs. Target", height=255)
                    .configure(background="#0D0E0D")
                    .configure_title(color="#F5F5F7", anchor="start", fontSize=13)
                    .configure_axis(gridColor="#1E201E", labelColor="#AEAEB2", titleColor="#7C7C82")
                    .configure_view(stroke="#1E201E", strokeWidth=1)
                )
                st.altair_chart(cal_chart, width="stretch")

            with c_right:
                macro_chart = (
                    alt.Chart(pd.DataFrame(macro_rows))
                    .mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3)
                    .encode(
                        x=alt.X("Day:N", sort=None, title="Day", axis=alt.Axis(labelAngle=0)),
                        y=alt.Y("Grams:Q", title="Grams (g)"),
                        color=alt.Color(
                            "Macro:N",
                            scale=alt.Scale(
                                domain=["Protein", "Carbs", "Fat"],
                                range=["#5AC8FA", "#A7E26E", "#FFD60A"],
                            ),
                            legend=alt.Legend(orient="top", title=None, labelColor="#AEAEB2"),
                        ),
                        tooltip=["Day", "Macro", "Grams"],
                    )
                    .properties(title="Daily Macronutrient Split (g)", height=255)
                    .configure(background="#0D0E0D")
                    .configure_title(color="#F5F5F7", anchor="start", fontSize=13)
                    .configure_axis(gridColor="#1E201E", labelColor="#AEAEB2", titleColor="#7C7C82")
                    .configure_view(stroke="#1E201E", strokeWidth=1)
                )
                st.altair_chart(macro_chart, width="stretch")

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
            sched_df = pd.DataFrame(sched_rows)

            t_matrix, t_grocery = st.tabs(["Full 21-Meal Matrix", "Weekly Grocery List"])
            with t_matrix:
                st.dataframe(
                    sched_df,
                    width="stretch",
                    hide_index=True,
                    column_config={
                        "Video Tutorial": st.column_config.LinkColumn(
                            "Video Tutorial",
                            help="Verified YouTube cooking tutorial for this recipe",
                            display_text="Watch Video",
                        ),
                    },
                )
                st.download_button(
                    "Export Weekly Schedule (CSV)",
                    data=sched_df.to_csv(index=False).encode("utf-8"),
                    file_name="weekly_meal_schedule.csv",
                    mime="text/csv",
                )

            with t_grocery:
                grocery_totals = defaultdict(float)
                for a in plan.assignments:
                    for ing, grams in a.recipe.ingredient_grams.items():
                        grocery_totals[ing.strip().lower()] += (grams / 4.0) * a.portion
                if grocery_totals:
                    grocery_df = pd.DataFrame([
                        {"Ingredient": ing.title(), "Total Weekly Amount (g)": round(total_g, 0)}
                        for ing, total_g in sorted(grocery_totals.items())
                    ])
                    st.dataframe(grocery_df, width="stretch", hide_index=True)
                    st.download_button(
                        "Export Grocery List (CSV)",
                        data=grocery_df.to_csv(index=False).encode("utf-8"),
                        file_name="weekly_grocery_list.csv",
                        mime="text/csv",
                    )
                else:
                    st.caption("Ingredient weights unavailable for grocery aggregation.")

with tab_benchmarks:
    results_dir = Path(__file__).resolve().parent.parent / "results"
    if (results_dir / "benchmark_summary.csv").exists():
        st.subheader("Benchmark Summary (120 Regular + 12 Stress Profiles)")
        sum_df = pd.read_csv(results_dir / "benchmark_summary.csv")
        st.dataframe(sum_df[sum_df["group"] == "all"], width="stretch", hide_index=True)

        col_a, col_b = st.columns(2)
        if (results_dir / "figures" / "fig1_solver_comparison.png").exists():
            col_a.image(str(results_dir / "figures" / "fig1_solver_comparison.png"), width="stretch")
        if (results_dir / "figures" / "fig2_calorie_protein_accuracy.png").exists():
            col_b.image(str(results_dir / "figures" / "fig2_calorie_protein_accuracy.png"), width="stretch")
        if (results_dir / "figures" / "fig3_ablation_nodes_success.png").exists():
            col_a.image(str(results_dir / "figures" / "fig3_ablation_nodes_success.png"), width="stretch")
        if (results_dir / "figures" / "fig4_dataset_audit.png").exists():
            col_b.image(str(results_dir / "figures" / "fig4_dataset_audit.png"), width="stretch")
    else:
        st.info("Run `python -m src.experiments` to populate benchmark results and figures.")
