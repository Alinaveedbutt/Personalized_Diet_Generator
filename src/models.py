"""Core data structures for the Personalized Diet Generator."""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple


ALLERGENS = ("nuts", "dairy", "gluten", "egg", "fish", "shellfish", "soy")
DIET_TYPES = ("omnivore", "vegetarian", "vegan", "gluten_free", "halal")
ACTIVITY_LEVELS = ("sedentary", "light", "moderate", "active", "very_active")
GOALS = ("lose", "maintain", "gain")
PORTION_MULTIPLIERS = (0.5, 1.0, 1.5)
DAYS_PER_WEEK = 7
MEALS_PER_DAY = ("breakfast", "lunch", "dinner")


@dataclass
class UserProfile:
    """Represents an individual user's demographics, goals, and constraints."""
    profile_id: str
    age: int
    sex: str  # "male" or "female"
    weight_kg: float
    height_cm: float
    activity_level: str  # sedentary, light, moderate, active, very_active
    goal: str  # lose, maintain, gain
    allergies: List[str] = field(default_factory=list)
    diet_type: str = "omnivore"  # omnivore, vegetarian, vegan, gluten_free, halal
    disliked_foods: List[str] = field(default_factory=list)
    preferred_cuisines: List[str] = field(default_factory=list)
    liked_foods: List[str] = field(default_factory=list)
    is_stress: bool = False


@dataclass
class NutritionTargets:
    """Daily energy and macronutrient targets computed from published equations."""
    bmr: float
    tdee: float
    calorie_target: float
    protein_g: float
    carbs_g: float
    fat_g: float
    fiber_g: float


@dataclass
class Recipe:
    """Cleaned recipe entry with per-serving nutrients and constraint tags."""
    recipe_id: str
    name: str
    meal_type: str  # "breakfast" or "main"
    breakfast_suitable: bool
    cuisine: str
    category: str
    ingredients: List[str]
    ingredient_grams: Dict[str, float]
    main_ingredient: str
    calories: float
    protein_g: float
    carbs_g: float
    fat_g: float
    fiber_g: float
    prep_time_min: int
    allergens: Set[str]
    diets: Set[str]  # subset of {"omnivore", "vegetarian", "vegan", "gluten_free", "halal"}
    instructions: str = ""
    source: str = "TheMealDB"
    youtube_url: str = ""
    youtube_title: str = ""
    youtube_channel: str = ""
    source_url: str = ""


@dataclass
class MealAssignment:
    """One assigned slot in the 21-slot weekly meal plan."""
    day: int  # 0..6
    meal_slot: str  # breakfast, lunch, dinner
    recipe: Recipe
    portion: float  # 0.5, 1.0, 1.5

    @property
    def calories(self) -> float:
        return self.recipe.calories * self.portion

    @property
    def protein_g(self) -> float:
        return self.recipe.protein_g * self.portion

    @property
    def carbs_g(self) -> float:
        return self.recipe.carbs_g * self.portion

    @property
    def fat_g(self) -> float:
        return self.recipe.fat_g * self.portion

    @property
    def fiber_g(self) -> float:
        return self.recipe.fiber_g * self.portion


@dataclass
class PlanMetrics:
    """Quantitative evaluation metrics for a generated 7-day meal plan."""
    hard_constraints_satisfied: bool
    violations: List[str]
    success: bool
    relaxed_band_pct: float  # 0.10, 0.15, 0.20, or -1 if infeasible
    objective_score: float
    calorie_deviation_pct: float
    max_daily_calorie_dev_pct: float
    protein_dev_g: float
    carbs_dev_g: float
    fat_dev_g: float
    protein_target_met_days: int  # out of 7
    distinct_recipes: int
    distinct_cuisines: int
    main_ingredient_repeats: int
    avg_prep_time_min: float
    runtime_sec: float
    nodes_explored: int = 0
    solver_status: str = "OK"


@dataclass
class MealPlan:
    """Complete 7-day (21-slot) meal plan with metrics and explanation."""
    profile: UserProfile
    targets: NutritionTargets
    solver_name: str
    assignments: List[MealAssignment]  # length 21 if feasible
    metrics: PlanMetrics
    infeasibility_reason: Optional[str] = None
