"""Synthetic user profile generator for tuning, benchmarking, and stress testing."""

import json
import random
from pathlib import Path
from typing import List

from src.models import ACTIVITY_LEVELS, ALLERGENS, DIET_TYPES, GOALS, UserProfile

PROFILES_DIR = Path(__file__).resolve().parent.parent / "data" / "profiles"

CUISINES = ["British", "Italian", "American", "Pakistani", "Indian", "Mexican", "Chinese", "French", "Japanese", "Mediterranean"]
COMMON_DISLIKES = ["mushroom", "olive", "anchovy", "liver", "celery", "eggplant"]
COMMON_LIKES = ["chicken", "rice", "tomato", "pasta", "salmon", "spinach", "lentils", "cheese"]


def generate_profiles(
    n_dev: int = 30,
    n_test: int = 120,
    n_stress: int = 12,
    seed: int = 2026,
) -> dict:
    """Generate reproducible dev, regular test, and strict stress user profiles."""
    rng = random.Random(seed)
    PROFILES_DIR.mkdir(parents=True, exist_ok=True)

    def make_regular(idx: int, prefix: str) -> UserProfile:
        sex = rng.choice(["male", "female"])
        age = rng.randint(19, 65)
        height = rng.uniform(162, 190) if sex == "male" else rng.uniform(150, 178)
        weight = rng.uniform(58, 105) if sex == "male" else rng.uniform(48, 88)
        activity = rng.choice(ACTIVITY_LEVELS)
        goal = rng.choice(GOALS)
        diet = rng.choices(
            ["omnivore", "halal", "vegetarian", "gluten_free", "vegan"],
            weights=[0.35, 0.25, 0.20, 0.12, 0.08],
            k=1,
        )[0]

        # 0-1 allergies for regular profiles (avoid impossible diet+allergy combos if too strict)
        allergies: List[str] = []
        if rng.random() < 0.35:
            cand = rng.choice(["nuts", "shellfish", "fish", "soy", "dairy", "egg"])
            if not (diet == "vegetarian" and cand in ("dairy", "egg")):
                allergies.append(cand)

        dislikes = rng.sample(COMMON_DISLIKES, k=rng.choice([0, 0, 1]))
        pref_cuisines = rng.sample(CUISINES, k=rng.choice([0, 1, 2]))
        likes = rng.sample(COMMON_LIKES, k=rng.choice([0, 1, 2]))

        return UserProfile(
            profile_id=f"{prefix}_{idx:03d}",
            age=age,
            sex=sex,
            weight_kg=round(weight, 1),
            height_cm=round(height, 1),
            activity_level=activity,
            goal=goal,
            allergies=allergies,
            diet_type=diet,
            disliked_foods=dislikes,
            preferred_cuisines=pref_cuisines,
            liked_foods=likes,
            is_stress=False,
        )

    def make_stress(idx: int) -> UserProfile:
        combos = [
            ("vegan", ["nuts"]),
            ("vegan", ["soy"]),
            ("vegan", ["nuts", "soy"]),
            ("vegetarian", ["nuts", "dairy"]),
            ("vegetarian", ["egg", "nuts"]),
            ("gluten_free", ["dairy", "nuts"]),
            ("gluten_free", ["fish", "shellfish"]),
            ("halal", ["dairy", "nuts"]),
            ("halal", ["gluten", "egg"]),
            ("vegan", ["nuts", "gluten"]),  # very strict!
            ("vegetarian", ["gluten", "soy"]),
            ("halal", ["fish", "shellfish", "nuts"]),
        ]
        diet, allergies = combos[idx % len(combos)]
        sex = rng.choice(["male", "female"])
        return UserProfile(
            profile_id=f"STRESS_{idx:03d}",
            age=rng.randint(20, 55),
            sex=sex,
            weight_kg=round(rng.uniform(55, 85), 1),
            height_cm=round(rng.uniform(158, 182), 1),
            activity_level=rng.choice(["light", "moderate", "active"]),
            goal=rng.choice(GOALS),
            allergies=allergies,
            diet_type=diet,
            disliked_foods=rng.sample(COMMON_DISLIKES, k=1),
            preferred_cuisines=rng.sample(CUISINES, k=1),
            liked_foods=[],
            is_stress=True,
        )

    dev = [make_regular(i, "DEV") for i in range(n_dev)]
    test = [make_regular(i, "TEST") for i in range(n_test)]
    stress = [make_stress(i) for i in range(n_stress)]

    for name, plist in (("dev_profiles.json", dev), ("test_profiles.json", test), ("stress_profiles.json", stress)):
        with open(PROFILES_DIR / name, "w", encoding="utf-8") as f:
            json.dump([p.__dict__ for p in plist], f, indent=2)

    return {"dev": dev, "test": test, "stress": stress}


def load_profiles() -> dict:
    """Load generated profiles or create them if missing."""
    if not (PROFILES_DIR / "test_profiles.json").exists():
        return generate_profiles()
    out = {}
    for key, fname in (("dev", "dev_profiles.json"), ("test", "test_profiles.json"), ("stress", "stress_profiles.json")):
        with open(PROFILES_DIR / fname, "r", encoding="utf-8") as f:
            out[key] = [UserProfile(**d) for d in json.load(f)]
    return out
