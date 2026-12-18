"""Data collection, cleaning, nutrient computation, and reliability audit pipeline.

Implements Section 3 of Milestone 2:
1. Collects recipes from TheMealDB REST API (cached locally in data/raw/).
2. Parses ingredient/measure pairs and converts culinary units to grams.
3. Matches ingredients to a USDA FoodData Central / Open Food Facts nutrient table.
4. Computes per-serving nutrients (assuming 4 servings per recipe).
5. Conservatively tags allergens and diet compatibility.
6. Runs Section 3.5 reliability & consistency checks (energy consistency, plausibility,
   ingredient coverage) and outputs cleaned dataset + audit report.
"""

import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import pandas as pd
import requests

from src.models import Recipe

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"

# Negligible seasonings / water that contribute ~0 kcal or cannot be meaningfully weighed
NEGLIGIBLE_INGREDIENTS = {
    "water", "warm water", "cold water", "hot water", "boiling water", "ice",
    "salt", "sea salt", "kosher salt", "table salt", "black pepper", "pepper",
    "white pepper", "cayenne pepper", "chilli powder", "chili powder",
    "paprika", "smoked paprika", "cumin", "ground cumin", "coriander",
    "ground coriander", "turmeric", "cinnamon", "nutmeg", "cloves", "cardamom",
    "oregano", "thyme", "rosemary", "basil", "parsley", "cilantro", "mint",
    "dill", "bay leaf", "bay leaves", "vanilla extract", "baking powder",
    "baking soda", "bicarbonate of soda", "yeast", "dried yeast", "garlic powder",
    "onion powder", "ginger powder", "garam masala", "curry powder", "italian seasoning",
    "red pepper flakes", "chili flakes", "chilli flakes", "saffron", "star anise",
    "fennel seeds", "mustard seeds", "fenugreek", "seasoning", "mixed herbs",
    "food colouring", "food coloring", "mint leaves", "coriander leaves",
}

# Nutrient table per 100g: (kcal, protein_g, carbs_g, fat_g, fiber_g)
# Values sourced from USDA FoodData Central (SR Legacy / Foundation Foods)
NUTRIENT_DB_PER_100G: Dict[str, Tuple[float, float, float, float, float]] = {
    # Poultry & Meats
    "chicken breast": (165, 31.0, 0.0, 3.6, 0.0),
    "chicken thigh": (209, 26.0, 0.0, 10.9, 0.0),
    "chicken": (190, 27.0, 0.0, 8.5, 0.0),
    "turkey": (189, 29.0, 0.0, 7.4, 0.0),
    "beef": (250, 26.0, 0.0, 15.0, 0.0),
    "minced beef": (254, 25.0, 0.0, 17.0, 0.0),
    "steak": (271, 26.0, 0.0, 18.0, 0.0),
    "lamb": (294, 25.0, 0.0, 21.0, 0.0),
    "pork": (242, 27.0, 0.0, 14.0, 0.0),
    "bacon": (541, 37.0, 1.4, 42.0, 0.0),
    "ham": (145, 21.0, 1.5, 6.0, 0.0),
    "sausage": (301, 13.0, 2.0, 27.0, 0.0),
    "duck": (337, 19.0, 0.0, 28.0, 0.0),
    "veal": (172, 24.0, 0.0, 8.0, 0.0),
    "goat": (143, 27.0, 0.0, 3.0, 0.0),
    # Fish & Shellfish
    "salmon": (208, 20.0, 0.0, 13.0, 0.0),
    "tuna": (132, 28.0, 0.0, 1.3, 0.0),
    "cod": (82, 18.0, 0.0, 0.7, 0.0),
    "haddock": (90, 20.0, 0.0, 0.6, 0.0),
    "mackerel": (205, 19.0, 0.0, 13.9, 0.0),
    "sardines": (208, 25.0, 0.0, 11.5, 0.0),
    "fish": (130, 22.0, 0.0, 4.0, 0.0),
    "prawns": (99, 24.0, 0.2, 0.3, 0.0),
    "shrimp": (99, 24.0, 0.2, 0.3, 0.0),
    "crab": (97, 19.0, 0.0, 1.5, 0.0),
    "lobster": (89, 19.0, 0.0, 0.9, 0.0),
    "mussels": (86, 12.0, 3.7, 2.2, 0.0),
    "squid": (92, 15.6, 3.1, 1.4, 0.0),
    "anchovies": (210, 29.0, 0.0, 9.7, 0.0),
    # Eggs & Dairy
    "egg": (155, 13.0, 1.1, 11.0, 0.0),
    "milk": (61, 3.2, 4.8, 3.3, 0.0),
    "whole milk": (61, 3.2, 4.8, 3.3, 0.0),
    "skim milk": (34, 3.4, 5.0, 0.1, 0.0),
    "cream": (340, 2.1, 2.8, 36.0, 0.0),
    "heavy cream": (340, 2.1, 2.8, 36.0, 0.0),
    "double cream": (449, 1.7, 2.2, 48.0, 0.0),
    "sour cream": (198, 2.4, 4.6, 19.0, 0.0),
    "yogurt": (61, 3.5, 4.7, 3.3, 0.0),
    "greek yogurt": (97, 9.0, 3.6, 5.0, 0.0),
    "butter": (717, 0.9, 0.1, 81.0, 0.0),
    "ghee": (900, 0.0, 0.0, 100.0, 0.0),
    "cheddar cheese": (403, 25.0, 1.3, 33.0, 0.0),
    "mozzarella": (280, 28.0, 3.1, 17.0, 0.0),
    "parmesan": (431, 38.0, 4.1, 29.0, 0.0),
    "feta cheese": (264, 14.0, 4.1, 21.0, 0.0),
    "cream cheese": (342, 6.2, 4.1, 34.0, 0.0),
    "ricotta": (174, 11.0, 3.0, 13.0, 0.0),
    "paneer": (265, 18.3, 1.2, 20.8, 0.0),
    "cheese": (350, 25.0, 2.0, 27.0, 0.0),
    "condensed milk": (321, 7.9, 54.4, 8.7, 0.0),
    "coconut milk": (230, 2.3, 5.5, 24.0, 2.2),
    "almond milk": (15, 0.6, 0.6, 1.1, 0.4),
    # Grains, Bread, Pasta & Flour
    "rice": (130, 2.7, 28.0, 0.3, 0.4),  # cooked equivalent; dry is 360
    "basmati rice": (350, 7.1, 78.0, 0.6, 1.0),
    "brown rice": (362, 7.5, 76.0, 2.7, 3.4),
    "pasta": (371, 13.0, 75.0, 1.5, 3.2),
    "spaghetti": (371, 13.0, 75.0, 1.5, 3.2),
    "noodles": (384, 14.0, 72.0, 4.4, 3.0),
    "rice noodles": (364, 3.4, 83.0, 0.6, 1.6),
    "flour": (364, 10.3, 76.0, 1.0, 2.7),
    "whole wheat flour": (340, 13.2, 72.0, 2.5, 10.7),
    "bread": (265, 9.0, 49.0, 3.2, 2.7),
    "breadcrumbs": (395, 13.4, 72.0, 5.3, 4.5),
    "oats": (389, 16.9, 66.3, 6.9, 10.6),
    "quinoa": (368, 14.1, 64.2, 6.1, 7.0),
    "couscous": (376, 12.8, 77.4, 0.6, 5.0),
    "tortilla": (306, 8.0, 51.0, 7.5, 3.0),
    "pita": (275, 9.1, 55.7, 1.2, 2.2),
    "cornstarch": (381, 0.3, 91.3, 0.1, 0.9),
    "cornmeal": (362, 8.1, 76.9, 3.6, 7.3),
    # Legumes, Soy & Nuts
    "lentils": (352, 24.6, 63.4, 1.1, 10.7),
    "chickpeas": (164, 8.9, 27.4, 2.6, 7.6),
    "black beans": (132, 8.9, 23.7, 0.5, 8.7),
    "kidney beans": (127, 8.7, 22.8, 0.5, 6.4),
    "beans": (130, 8.5, 23.0, 0.5, 7.0),
    "peas": (81, 5.4, 14.5, 0.4, 5.7),
    "tofu": (76, 8.0, 1.9, 4.8, 0.3),
    "soy sauce": (53, 8.1, 4.9, 0.6, 0.8),
    "peanuts": (567, 25.8, 16.1, 49.2, 8.5),
    "peanut butter": (588, 25.0, 20.0, 50.0, 6.0),
    "almonds": (579, 21.2, 21.6, 49.9, 12.5),
    "walnuts": (654, 15.2, 13.7, 65.2, 6.7),
    "cashews": (553, 18.2, 30.2, 43.9, 3.3),
    "pine nuts": (673, 13.7, 13.1, 68.4, 3.7),
    "sesame seeds": (573, 17.7, 23.4, 49.7, 11.8),
    # Vegetables
    "potato": (77, 2.0, 17.5, 0.1, 2.2),
    "sweet potato": (86, 1.6, 20.1, 0.1, 3.0),
    "onion": (40, 1.1, 9.3, 0.1, 1.7),
    "garlic": (149, 6.4, 33.1, 0.5, 2.1),
    "tomato": (18, 0.9, 3.9, 0.2, 1.2),
    "tomato paste": (82, 4.3, 18.9, 0.5, 4.1),
    "tomato sauce": (29, 1.3, 5.5, 0.2, 1.5),
    "canned tomatoes": (20, 1.0, 4.0, 0.2, 1.0),
    "carrot": (41, 0.9, 9.6, 0.2, 2.8),
    "broccoli": (34, 2.8, 6.6, 0.4, 2.6),
    "cauliflower": (25, 1.9, 5.0, 0.3, 2.0),
    "spinach": (23, 2.9, 3.6, 0.4, 2.2),
    "kale": (49, 4.3, 8.8, 0.9, 3.6),
    "lettuce": (15, 1.4, 2.9, 0.2, 1.3),
    "cabbage": (25, 1.3, 5.8, 0.1, 2.5),
    "bell pepper": (31, 1.0, 6.0, 0.3, 2.1),
    "chili": (40, 1.9, 8.8, 0.4, 1.5),
    "mushroom": (22, 3.1, 3.3, 0.3, 1.0),
    "zucchini": (17, 1.2, 3.1, 0.3, 1.0),
    "eggplant": (25, 1.0, 5.9, 0.2, 3.0),
    "cucumber": (15, 0.7, 3.6, 0.1, 0.5),
    "celery": (14, 0.7, 3.0, 0.2, 1.6),
    "corn": (86, 3.3, 18.7, 1.4, 2.0),
    "green beans": (31, 1.8, 7.0, 0.2, 2.7),
    "ginger": (80, 1.8, 17.8, 0.8, 2.0),
    "avocado": (160, 2.0, 8.5, 14.7, 6.7),
    "pumpkin": (26, 1.0, 6.5, 0.1, 0.5),
    "leek": (61, 1.5, 14.2, 0.3, 1.8),
    "asparagus": (20, 2.2, 3.9, 0.1, 2.1),
    "beetroot": (43, 1.6, 9.6, 0.2, 2.8),
    "olives": (115, 0.8, 6.3, 10.7, 3.2),
    # Fruits
    "apple": (52, 0.3, 13.8, 0.2, 2.4),
    "banana": (89, 1.1, 22.8, 0.3, 2.6),
    "lemon": (29, 1.1, 9.3, 0.3, 2.8),
    "lime": (30, 0.7, 10.5, 0.2, 2.8),
    "orange": (47, 0.9, 11.8, 0.1, 2.4),
    "strawberry": (32, 0.7, 7.7, 0.3, 2.0),
    "blueberry": (57, 0.7, 14.5, 0.3, 2.4),
    "raspberry": (52, 1.2, 11.9, 0.7, 6.5),
    "mango": (60, 0.8, 15.0, 0.4, 1.6),
    "pineapple": (50, 0.5, 13.1, 0.1, 1.4),
    "raisins": (299, 3.1, 79.2, 0.5, 3.7),
    "dates": (277, 1.8, 75.0, 0.2, 6.7),
    # Oils, Fats, Sugars & Condiments
    "olive oil": (884, 0.0, 0.0, 100.0, 0.0),
    "vegetable oil": (884, 0.0, 0.0, 100.0, 0.0),
    "sesame oil": (884, 0.0, 0.0, 100.0, 0.0),
    "coconut oil": (862, 0.0, 0.0, 100.0, 0.0),
    "sugar": (387, 0.0, 100.0, 0.0, 0.0),
    "brown sugar": (380, 0.1, 98.1, 0.0, 0.0),
    "honey": (304, 0.3, 82.4, 0.0, 0.2),
    "maple syrup": (260, 0.0, 67.0, 0.1, 0.0),
    "vinegar": (18, 0.0, 0.9, 0.0, 0.0),
    "mustard": (66, 4.4, 5.3, 4.0, 3.3),
    "mayonnaise": (680, 1.0, 0.6, 75.0, 0.0),
    "ketchup": (112, 1.7, 25.8, 0.4, 0.3),
    "worcestershire sauce": (78, 0.0, 19.5, 0.0, 0.0),
    "fish sauce": (35, 5.1, 3.6, 0.0, 0.0),
    "oyster sauce": (51, 1.4, 10.9, 0.0, 0.0),
    "stock": (10, 1.0, 1.0, 0.2, 0.0),
    "chocolate": (546, 4.9, 61.0, 31.0, 7.0),
    "cocoa powder": (228, 19.6, 57.9, 13.7, 37.0),
    "wine": (83, 0.1, 2.6, 0.0, 0.0),
    "beer": (43, 0.5, 3.6, 0.0, 0.0),
}

# Alias map from common culinary phrases to canonical NUTRIENT_DB_PER_100G keys
INGREDIENT_ALIASES: Dict[str, str] = {
    "chicken breasts": "chicken breast",
    "chicken thighs": "chicken thigh",
    "chicken stock": "stock",
    "beef stock": "stock",
    "vegetable stock": "stock",
    "chicken broth": "stock",
    "beef broth": "stock",
    "ground beef": "minced beef",
    "beef mince": "minced beef",
    "lean minced beef": "minced beef",
    "beef shank": "beef",
    "mutton": "lamb",
    "lamb mince": "lamb",
    "wheat flour": "whole wheat flour",
    "atta": "whole wheat flour",
    "semolina": "flour",
    "suji": "flour",
    "naan": "bread",
    "roti": "bread",
    "puri": "bread",
    "kulcha": "bread",
    "paratha": "bread",
    "dahi": "yogurt",
    "curd": "yogurt",
    "prawn": "prawns",
    "black lentils": "lentils",
    "yellow lentils": "lentils",
    "pork chops": "pork",
    "eggs": "egg",
    "egg yolks": "egg",
    "egg whites": "egg",
    "unsalted butter": "butter",
    "salted butter": "butter",
    "extra virgin olive oil": "olive oil",
    "sunflower oil": "vegetable oil",
    "canola oil": "vegetable oil",
    "rapeseed oil": "vegetable oil",
    "cooking oil": "vegetable oil",
    "plain flour": "flour",
    "all-purpose flour": "flour",
    "self-raising flour": "flour",
    "bread flour": "flour",
    "caster sugar": "sugar",
    "granulated sugar": "sugar",
    "icing sugar": "sugar",
    "powdered sugar": "sugar",
    "light brown sugar": "brown sugar",
    "dark brown sugar": "brown sugar",
    "chopped tomatoes": "canned tomatoes",
    "tinned tomatoes": "canned tomatoes",
    "plum tomatoes": "canned tomatoes",
    "tomato puree": "tomato paste",
    "passata": "tomato sauce",
    "spring onions": "onion",
    "green onions": "onion",
    "scallions": "onion",
    "red onion": "onion",
    "red onions": "onion",
    "yellow onion": "onion",
    "shallots": "onion",
    "shallot": "onion",
    "garlic cloves": "garlic",
    "clove garlic": "garlic",
    "potatoes": "potato",
    "sweet potatoes": "sweet potato",
    "carrots": "carrot",
    "mushrooms": "mushroom",
    "chestnut mushrooms": "mushroom",
    "red pepper": "bell pepper",
    "green pepper": "bell pepper",
    "yellow pepper": "bell pepper",
    "red chilli": "chili",
    "green chilli": "chili",
    "jalapeno": "chili",
    "courgette": "zucchini",
    "courgettes": "zucchini",
    "aubergine": "eggplant",
    "aubergines": "eggplant",
    "spinach leaves": "spinach",
    "baby spinach": "spinach",
    "lemon juice": "lemon",
    "lime juice": "lime",
    "orange juice": "orange",
    "parmesan cheese": "parmesan",
    "mozzarella cheese": "mozzarella",
    "cheddar": "cheddar cheese",
    "grated cheese": "cheese",
    "natural yogurt": "yogurt",
    "plain yogurt": "yogurt",
    "rolled oats": "oats",
    "porridge oats": "oats",
    "white rice": "rice",
    "long grain rice": "rice",
    "jasmine rice": "rice",
    "penne": "pasta",
    "fusilli": "pasta",
    "macaroni": "pasta",
    "tagliatelle": "pasta",
    "lasagne sheets": "pasta",
    "egg noodles": "noodles",
    "king prawns": "prawns",
    "tiger prawns": "prawns",
    "salmon fillets": "salmon",
    "cod fillets": "cod",
    "tuna steaks": "tuna",
    "dark chocolate": "chocolate",
    "milk chocolate": "chocolate",
    "red wine": "wine",
    "white wine": "wine",
    "balsamic vinegar": "vinegar",
    "cider vinegar": "vinegar",
    "white wine vinegar": "vinegar",
    "rice vinegar": "vinegar",
    "dijon mustard": "mustard",
    "wholegrain mustard": "mustard",
    "english mustard": "mustard",
    "peanut": "peanuts",
    "almond": "almonds",
    "walnut": "walnuts",
    "cashew": "cashews",
    "red lentils": "lentils",
    "green lentils": "lentils",
    "chickpea": "chickpeas",
    "garbanzo beans": "chickpeas",
    "frozen peas": "peas",
    "garden peas": "peas",
    "sweetcorn": "corn",
    "spring onion": "onion",
    "fresh ginger": "ginger",
    "root ginger": "ginger",
    "apples": "apple",
    "bananas": "banana",
    "strawberries": "strawberry",
    "blueberries": "blueberry",
    "raspberries": "raspberry",
    "lemons": "lemon",
    "limes": "lime",
    "oranges": "orange",
    "tomatoes": "tomato",
    "onions": "onion",
    "peppers": "bell pepper",
    "chilies": "chili",
    "chillies": "chili",
}

# Approximate gram conversion for common units
UNIT_TO_GRAMS: Dict[str, float] = {
    "g": 1.0,
    "gram": 1.0,
    "grams": 1.0,
    "kg": 1000.0,
    "oz": 28.35,
    "ounce": 28.35,
    "ounces": 28.35,
    "lb": 453.6,
    "lbs": 453.6,
    "pound": 453.6,
    "pounds": 453.6,
    "ml": 1.0,
    "l": 1000.0,
    "litre": 1000.0,
    "liter": 1000.0,
    "cup": 200.0,
    "cups": 200.0,
    "tbsp": 15.0,
    "tbs": 15.0,
    "tablespoon": 15.0,
    "tablespoons": 15.0,
    "tsp": 5.0,
    "teaspoon": 5.0,
    "teaspoons": 5.0,
    "can": 400.0,
    "cans": 400.0,
    "tin": 400.0,
    "tins": 400.0,
    "clove": 5.0,
    "cloves": 5.0,
    "slice": 25.0,
    "slices": 25.0,
    "piece": 80.0,
    "pieces": 80.0,
    "fillet": 150.0,
    "fillets": 150.0,
    "breast": 175.0,
    "breasts": 175.0,
    "thigh": 130.0,
    "thighs": 130.0,
    "bunch": 40.0,
    "handful": 35.0,
    "sprig": 3.0,
    "sprigs": 3.0,
    "stick": 113.0,
    "sticks": 113.0,
    "packet": 100.0,
    "pack": 100.0,
    "jar": 250.0,
    "bottle": 250.0,
    "bag": 200.0,
    "pinch": 1.0,
    "dash": 1.0,
    "drop": 0.5,
}

# Conservative allergen keyword sets (Section 3.5: recall prioritized over precision)
ALLERGEN_KEYWORDS: Dict[str, Set[str]] = {
    "nuts": {
        "almond", "almonds", "peanut", "peanuts", "peanut butter", "walnut", "walnuts",
        "cashew", "cashews", "pecan", "pecans", "hazelnut", "hazelnuts", "pistachio",
        "pine nut", "pine nuts", "macadamia", "nut", "nuts", "almond milk", "marzipan",
    },
    "dairy": {
        "milk", "whole milk", "skim milk", "cream", "heavy cream", "double cream",
        "sour cream", "yogurt", "greek yogurt", "butter", "ghee", "cheese", "cheddar",
        "mozzarella", "parmesan", "feta", "ricotta", "paneer", "cream cheese",
        "condensed milk", "evaporated milk", "whey", "buttermilk", "creme fraiche",
        "mascarpone", "halloumi", "brie", "gruyere", "gouda",
    },
    "gluten": {
        "flour", "plain flour", "all-purpose flour", "whole wheat flour", "bread",
        "breadcrumbs", "pasta", "spaghetti", "penne", "fusilli", "macaroni",
        "tagliatelle", "lasagne", "noodles", "egg noodles", "couscous", "barley",
        "rye", "wheat", "tortilla", "pita", "soy sauce", "beer", "oats", "croutons",
        "pastry", "puff pastry", "shortcrust", "naan", "roti", "paratha",
    },
    "egg": {"egg", "eggs", "egg yolk", "egg yolks", "egg white", "egg whites", "mayonnaise"},
    "fish": {
        "fish", "salmon", "tuna", "cod", "haddock", "mackerel", "sardines",
        "anchovies", "anchovy", "trout", "sea bass", "halibut", "tilapia", "fish sauce",
    },
    "shellfish": {
        "prawn", "prawns", "shrimp", "crab", "lobster", "mussels", "clams",
        "oyster", "oyster sauce", "squid", "calamari", "scallop", "scallops",
    },
    "soy": {"soy", "soy sauce", "tofu", "edamame", "tempeh", "miso", "soybean", "soya"},
}

MEAT_KEYWORDS = {
    "chicken", "turkey", "beef", "minced beef", "steak", "lamb", "pork", "bacon",
    "ham", "sausage", "duck", "veal", "goat", "prosciutto", "chorizo", "salami",
    "pepperoni", "venison", "rabbit", "gelatin", "lard",
}

NON_HALAL_KEYWORDS = {
    "pork", "bacon", "ham", "prosciutto", "chorizo", "salami", "pepperoni",
    "lard", "wine", "red wine", "white wine", "beer", "rum", "brandy",
    "whisky", "vodka", "sherry", "mirin", "sake", "cider",
}


def fetch_themealdb_recipes(cache_path: Path = RAW_DIR / "themealdb_raw.json") -> List[Dict[str, Any]]:
    """Fetch all recipes from TheMealDB API (a-z) or load from local cache."""
    if cache_path.exists():
        with open(cache_path, "r", encoding="utf-8") as f:
            return json.load(f)

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    meals_by_id: Dict[str, Dict[str, Any]] = {}
    for letter in "abcdefghijklmnopqrstuvwxyz":
        url = f"https://www.themealdb.com/api/json/v1/1/search.php?f={letter}"
        try:
            resp = requests.get(url, timeout=15)
            resp.raise_for_status()
            data = resp.json()
            if data and data.get("meals"):
                for m in data["meals"]:
                    meals_by_id[m["idMeal"]] = m
        except requests.RequestException:
            continue

    meals = list(meals_by_id.values())
    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump(meals, f, indent=2)
    return meals


def _parse_fraction(text: str) -> Optional[float]:
    """Parse numeric strings like '1', '1.5', '1/2', '1 1/2', '2-3'."""
    text = text.strip().replace("½", "0.5").replace("¼", "0.25").replace("¾", "0.75")
    text = text.replace("⅓", "0.33").replace("⅔", "0.67")
    if not text:
        return None
    # Handle range like '2-3' -> average
    m_range = re.match(r"^(\d+(?:\.\d+)?)\s*[-–]\s*(\d+(?:\.\d+)?)$", text)
    if m_range:
        return (float(m_range.group(1)) + float(m_range.group(2))) / 2.0
    # Mixed fraction '1 1/2'
    m_mixed = re.match(r"^(\d+)\s+(\d+)/(\d+)$", text)
    if m_mixed:
        return float(m_mixed.group(1)) + float(m_mixed.group(2)) / float(m_mixed.group(3))
    # Simple fraction '1/2'
    m_frac = re.match(r"^(\d+)/(\d+)$", text)
    if m_frac and float(m_frac.group(2)) != 0:
        return float(m_frac.group(1)) / float(m_frac.group(2))
    # Plain float
    m_num = re.match(r"^(\d+(?:\.\d+)?)$", text)
    if m_num:
        return float(m_num.group(1))
    return None


def parse_measure_to_grams(measure_str: str, ingredient_name: str) -> float:
    """Convert a recipe measure string into estimated grams."""
    if not measure_str:
        return 80.0
    s = measure_str.lower().strip()
    if any(tok in s for tok in ("to taste", "pinch", "dash", "garnish", "as needed", "handful")):
        return 3.0 if "pinch" in s or "dash" in s else 15.0

    # Check explicit g / ml / oz / lb attached directly, e.g. '200g', '1.5kg', '2 tbsp'
    m = re.match(r"^([\d\s./\-–½¼¾⅓⅔]+)\s*([a-zA-Z]+)?", s)
    qty = 1.0
    unit = ""
    if m:
        parsed = _parse_fraction(m.group(1))
        if parsed is not None:
            qty = parsed
        if m.group(2):
            unit = m.group(2).lower()

    if unit in UNIT_TO_GRAMS:
        return max(1.0, qty * UNIT_TO_GRAMS[unit])

    # Default item weight heuristics when unit is omitted (e.g. "2 eggs", "1 onion")
    ing = ingredient_name.lower()
    if "egg" in ing:
        return qty * 50.0
    if any(k in ing for k in ("onion", "potato", "tomato", "apple", "banana", "orange", "pepper")):
        return qty * 120.0
    if "garlic" in ing:
        return qty * 5.0
    if any(k in ing for k in ("chicken", "salmon", "steak", "fillet", "breast")):
        return qty * 160.0
    if "lemon" in ing or "lime" in ing:
        return qty * 60.0
    return max(5.0, qty * 80.0)


def match_ingredient(raw_name: str) -> Optional[str]:
    """Match a raw ingredient string to a canonical key in NUTRIENT_DB_PER_100G."""
    clean = re.sub(r"[^a-z\s-]", " ", raw_name.lower()).strip()
    clean = re.sub(r"\s+", " ", clean)
    if not clean or clean in NEGLIGIBLE_INGREDIENTS:
        return None
    if clean in NUTRIENT_DB_PER_100G:
        return clean
    if clean in INGREDIENT_ALIASES:
        return INGREDIENT_ALIASES[clean]

    # Longest substring match against aliases then canonical keys
    for alias, target in sorted(INGREDIENT_ALIASES.items(), key=lambda x: -len(x[0])):
        if alias in clean:
            return target
    for key in sorted(NUTRIENT_DB_PER_100G.keys(), key=lambda x: -len(x)):
        if key in clean:
            return key
    return None


PLANT_MILK_EXCEPTIONS = {"coconut milk", "almond milk", "soy milk", "oat milk", "rice milk", "coconut cream"}


def _kw_match(kw: str, ing: str) -> bool:
    """Whole-word keyword match so 'egg' doesn't match 'eggplant', 'rum' doesn't match 'breadcrumbs', 'nut' doesn't match 'coconut'."""
    return bool(re.search(rf"\b{re.escape(kw)}\b", ing))


def tag_allergens_and_diets(ingredients: List[str], category: str) -> Tuple[Set[str], Set[str]]:
    """Conservatively tag allergens and compatible diets from ingredient list."""
    allergens: Set[str] = set()
    ing_lower = [i.lower().strip() for i in ingredients]

    for allergen, keywords in ALLERGEN_KEYWORDS.items():
        for ing in ing_lower:
            if allergen == "dairy" and ing in PLANT_MILK_EXCEPTIONS:
                continue
            if any(_kw_match(kw, ing) for kw in keywords):
                allergens.add(allergen)
                break

    has_meat = any(any(_kw_match(kw, ing) for kw in MEAT_KEYWORDS) for ing in ing_lower)
    has_fish_or_shellfish = ("fish" in allergens) or ("shellfish" in allergens)
    has_non_halal = any(any(_kw_match(kw, ing) for kw in NON_HALAL_KEYWORDS) for ing in ing_lower)
    cat_lower = category.lower()
    if cat_lower == "pork":
        has_non_halal = True
        has_meat = True

    diets: Set[str] = {"omnivore"}
    if not has_non_halal:
        diets.add("halal")
    if not has_meat and not has_fish_or_shellfish and cat_lower not in ("beef", "chicken", "lamb", "pork", "seafood", "goat"):
        diets.add("vegetarian")
        if "dairy" not in allergens and "egg" not in allergens and not any(_kw_match("honey", i) for i in ing_lower):
            diets.add("vegan")
    if "gluten" not in allergens:
        diets.add("gluten_free")

    return allergens, diets


def _hand_entered_south_asian_and_breakfast_recipes() -> List[Dict[str, Any]]:
    """Supplement with authentic Pakistani dishes (breakfast, lunch, dinner) and diverse breakfast items."""
    return [
        # --- PAKISTANI BREAKFASTS (9 recipes) ---
        {
            "idMeal": "SA001",
            "strMeal": "Halwa Puri with Chana",
            "strCategory": "Breakfast",
            "strArea": "Pakistani",
            "strInstructions": "Deep fry rolled puries until puffed. Prepare spiced chickpea gravy with cumin and black pepper. Serve with warm semolina halwa.",
            "ingredients": [("flour", "250g"), ("chickpeas", "300g"), ("vegetable oil", "40g"), ("sugar", "80g"), ("onion", "100g"), ("tomato", "100g")],
        },
        {
            "idMeal": "SA002",
            "strMeal": "Aloo Paratha with Spiced Dahi",
            "strCategory": "Breakfast",
            "strArea": "Pakistani",
            "strInstructions": "Stuff rolled whole wheat dough with mashed spiced potatoes, green chilies, and cumin. Pan-fry with butter until golden and crisp. Serve with fresh yogurt.",
            "ingredients": [("whole wheat flour", "250g"), ("potato", "350g"), ("butter", "30g"), ("yogurt", "200g"), ("onion", "60g")],
        },
        {
            "idMeal": "SA003",
            "strMeal": "Pakistani Anda Shami Burger",
            "strCategory": "Breakfast",
            "strArea": "Pakistani",
            "strInstructions": "Toast burger buns. Pan-fry beef and lentil shami kabab and top with a fluffy whisked fried egg, sliced onions, and mint chutney.",
            "ingredients": [("bread", "240g"), ("egg", "200g"), ("minced beef", "200g"), ("lentils", "80g"), ("vegetable oil", "25g"), ("onion", "80g")],
        },
        {
            "idMeal": "SA004",
            "strMeal": "Masala Cheese Omelette with Paratha",
            "strCategory": "Breakfast",
            "strArea": "Pakistani",
            "strInstructions": "Whisk eggs with finely diced onions, tomatoes, and green chilies. Cook in a skillet, melt cheese on top, and roll with crisp whole wheat paratha.",
            "ingredients": [("egg", "300g"), ("whole wheat flour", "200g"), ("cheddar cheese", "80g"), ("butter", "25g"), ("onion", "80g"), ("tomato", "80g")],
        },
        {
            "idMeal": "SA005",
            "strMeal": "Egg Bhurji with Whole Wheat Toast",
            "strCategory": "Breakfast",
            "strArea": "Pakistani",
            "strInstructions": "Saute diced onions, tomatoes, and chilies in olive oil. Scramble fresh eggs with turmeric and garam masala. Serve with toasted whole wheat bread.",
            "ingredients": [("egg", "300g"), ("bread", "160g"), ("olive oil", "20g"), ("onion", "100g"), ("tomato", "120g")],
        },
        {
            "idMeal": "SA006",
            "strMeal": "Lahori Chanay with Kulcha",
            "strCategory": "Breakfast",
            "strArea": "Pakistani",
            "strInstructions": "Slow-simmer chickpeas in aromatic black pepper and cumin gravy until rich and tender. Serve hot with traditional tandoori kulcha bread.",
            "ingredients": [("chickpeas", "400g"), ("bread", "240g"), ("vegetable oil", "30g"), ("onion", "120g"), ("tomato", "100g")],
        },
        {
            "idMeal": "SA007",
            "strMeal": "Layered Paratha with Fried Egg and Doodh Patti",
            "strCategory": "Breakfast",
            "strArea": "Pakistani",
            "strInstructions": "Pan-fry layered whole wheat parathas in pure butter until golden and flaky. Serve with sunny-side-up fried eggs and sweet spiced milk tea.",
            "ingredients": [("whole wheat flour", "240g"), ("egg", "200g"), ("butter", "30g"), ("milk", "200g"), ("sugar", "20g")],
        },
        {
            "idMeal": "SA008",
            "strMeal": "Suji ka Halwa with Toasted Naan",
            "strCategory": "Breakfast",
            "strArea": "Pakistani",
            "strInstructions": "Roast semolina in butter until fragrant and golden. Simmer with cardamom syrup and crushed almonds. Pair with warm naan bread.",
            "ingredients": [("flour", "150g"), ("bread", "200g"), ("sugar", "80g"), ("butter", "35g"), ("almonds", "25g")],
        },
        {
            "idMeal": "SA009",
            "strMeal": "Pakistani Keema Naan with Raita",
            "strCategory": "Breakfast",
            "strArea": "Pakistani",
            "strInstructions": "Stuff flatbread dough with spiced minced beef, onions, and coriander. Bake in tandoor until blistered and serve with cooling cumin dahi.",
            "ingredients": [("bread", "240g"), ("minced beef", "300g"), ("yogurt", "200g"), ("vegetable oil", "20g"), ("onion", "80g")],
        },

        # --- PAKISTANI MAINS: LUNCH & DINNER (21 recipes) ---
        {
            "idMeal": "SA010",
            "strMeal": "Chicken Biryani (Lahori Style)",
            "strCategory": "Chicken",
            "strArea": "Pakistani",
            "strInstructions": "Layer marinated spiced chicken curry with parboiled basmati rice, mint leaves, saffron milk, and fried onions. Steam (dum) for 25 minutes.",
            "ingredients": [("basmati rice", "400g"), ("chicken thigh", "600g"), ("yogurt", "200g"), ("vegetable oil", "35g"), ("onion", "150g"), ("tomato", "200g")],
        },
        {
            "idMeal": "SA011",
            "strMeal": "Mutton Yakhni Pulao",
            "strCategory": "Lamb",
            "strArea": "Pakistani",
            "strInstructions": "Simmer tender lamb with whole aromatic spices to extract rich yakhni broth. Cook aged basmati rice in the broth with caramelized onions.",
            "ingredients": [("basmati rice", "400g"), ("lamb", "500g"), ("vegetable oil", "30g"), ("onion", "150g"), ("yogurt", "100g")],
        },
        {
            "idMeal": "SA012",
            "strMeal": "Chicken Karahi (Desi Style)",
            "strCategory": "Chicken",
            "strArea": "Pakistani",
            "strInstructions": "Wok-sear chicken in hot oil with crushed ginger and garlic. Add ripe tomatoes, black pepper, and green chilies. Cook on high heat until oil separates.",
            "ingredients": [("chicken", "700g"), ("tomato", "400g"), ("vegetable oil", "35g"), ("bread", "200g"), ("onion", "100g")],
        },
        {
            "idMeal": "SA013",
            "strMeal": "Beef Seekh Kabab with Mint Raita and Naan",
            "strCategory": "Beef",
            "strArea": "Pakistani",
            "strInstructions": "Mix minced beef with crushed onion, papaya paste, and roasted spices. Skewer and charcoal-grill until juicy. Serve with tandoori naan and raita.",
            "ingredients": [("minced beef", "600g"), ("bread", "240g"), ("yogurt", "200g"), ("vegetable oil", "20g"), ("onion", "100g")],
        },
        {
            "idMeal": "SA014",
            "strMeal": "Chapli Kabab (Peshawari Style)",
            "strCategory": "Beef",
            "strArea": "Pakistani",
            "strInstructions": "Knead minced beef with coarse coriander seeds, pomegranate arils, egg, and sliced tomatoes. Shallow fry large patties until crisp on the edges.",
            "ingredients": [("minced beef", "600g"), ("tomato", "150g"), ("vegetable oil", "35g"), ("bread", "200g"), ("onion", "100g"), ("egg", "100g")],
        },
        {
            "idMeal": "SA015",
            "strMeal": "Chicken Tikka Boti with Paratha",
            "strCategory": "Chicken",
            "strArea": "Pakistani",
            "strInstructions": "Marinate boneless chicken breast in yogurt, lemon, red chili, and garam masala. Skewer and grill over charcoal. Serve with hot layered paratha.",
            "ingredients": [("chicken breast", "600g"), ("whole wheat flour", "240g"), ("butter", "30g"), ("yogurt", "150g"), ("lemon", "30g")],
        },
        {
            "idMeal": "SA016",
            "strMeal": "Daal Chawal (Tarka Moong Dal with Cumin Rice)",
            "strCategory": "Vegan",
            "strArea": "Pakistani",
            "strInstructions": "Boil yellow lentils with turmeric and salt until velvety. Pour hot cumin, garlic, and onion tarka over lentils. Serve over steamed basmati rice.",
            "ingredients": [("basmati rice", "350g"), ("lentils", "300g"), ("vegetable oil", "30g"), ("onion", "120g"), ("tomato", "150g")],
        },
        {
            "idMeal": "SA017",
            "strMeal": "Aloo Keema (Minced Beef Curry with Potatoes)",
            "strCategory": "Beef",
            "strArea": "Pakistani",
            "strInstructions": "Brown onions, ginger, and garlic in oil. Add minced beef and bhunai thoroughly. Add cubed potatoes and simmer in spiced tomato sauce until fork-tender.",
            "ingredients": [("minced beef", "500g"), ("potato", "350g"), ("bread", "200g"), ("vegetable oil", "30g"), ("onion", "120g"), ("tomato", "150g")],
        },
        {
            "idMeal": "SA018",
            "strMeal": "Shahi Chicken Haleem",
            "strCategory": "Chicken",
            "strArea": "Pakistani",
            "strInstructions": "Slow cook shredded chicken breast with mixed lentils and cracked wheat for 6 hours. Blend into a rich, silky stew and garnish with fried onions, ginger, and lemon.",
            "ingredients": [("chicken breast", "500g"), ("lentils", "200g"), ("oats", "150g"), ("vegetable oil", "30g"), ("onion", "150g")],
        },
        {
            "idMeal": "SA019",
            "strMeal": "Mutton Shinwari Karahi",
            "strCategory": "Lamb",
            "strArea": "Pakistani",
            "strInstructions": "Authentic Shinwari style: simmer tender lamb pieces in oil with coarse salt and ripe whole tomatoes until luscious. Finish with fresh ginger juliennes.",
            "ingredients": [("lamb", "600g"), ("tomato", "400g"), ("vegetable oil", "25g"), ("bread", "200g")],
        },
        {
            "idMeal": "SA020",
            "strMeal": "Shahi Chicken Korma",
            "strCategory": "Chicken",
            "strArea": "Pakistani",
            "strInstructions": "Braised chicken thighs in rich yogurt, caramelized onion paste, and crushed almonds with green cardamom and kewra water. Serve with sheermal or naan.",
            "ingredients": [("chicken thigh", "600g"), ("yogurt", "250g"), ("vegetable oil", "35g"), ("bread", "200g"), ("onion", "150g"), ("almonds", "20g")],
        },
        {
            "idMeal": "SA021",
            "strMeal": "Beef Nihari with Ginger and Roghani Naan",
            "strCategory": "Beef",
            "strArea": "Pakistani",
            "strInstructions": "Slow simmer tender beef cuts overnight in rich fennel, mace, and bone marrow stew thickened with roasted flour. Serve with tandoori roghani naan.",
            "ingredients": [("beef", "600g"), ("flour", "60g"), ("vegetable oil", "35g"), ("bread", "240g"), ("onion", "100g")],
        },
        {
            "idMeal": "SA022",
            "strMeal": "Creamy Chicken Handi with Garlic Naan",
            "strCategory": "Chicken",
            "strArea": "Pakistani",
            "strInstructions": "Boneless chicken breast simmered in rich tomato gravy with heavy cream, yogurt, kasoori methi, and butter. Serve with tandoori garlic naan.",
            "ingredients": [("chicken breast", "600g"), ("cream", "100g"), ("yogurt", "150g"), ("bread", "240g"), ("vegetable oil", "20g"), ("onion", "100g"), ("tomato", "150g")],
        },
        {
            "idMeal": "SA023",
            "strMeal": "Lahori Chana Masala with Cumin Rice",
            "strCategory": "Vegan",
            "strArea": "Pakistani",
            "strInstructions": "Plump chickpeas stewed in an onion-tomato gravy infused with roasted cumin, amchur, and green chilies. Serve hot over cumin basmati rice.",
            "ingredients": [("chickpeas", "450g"), ("basmati rice", "350g"), ("vegetable oil", "30g"), ("onion", "120g"), ("tomato", "200g")],
        },
        {
            "idMeal": "SA024",
            "strMeal": "Dal Makhani with Tandoori Roti",
            "strCategory": "Vegetarian",
            "strArea": "Pakistani",
            "strInstructions": "Slow-simmered whole black lentils cooked with butter, fresh dairy cream, and spiced tomato reduction. Serve with whole wheat tandoori roti.",
            "ingredients": [("lentils", "300g"), ("butter", "40g"), ("cream", "60g"), ("bread", "200g"), ("tomato", "150g"), ("onion", "80g")],
        },
        {
            "idMeal": "SA025",
            "strMeal": "Palak Gosht (Tender Mutton in Spinach Gravy)",
            "strCategory": "Lamb",
            "strArea": "Pakistani",
            "strInstructions": "Tender lamb cooked in an aromatic, velvety pureed spinach gravy with garlic, cumin, and warm spices. Serve with warm flatbread.",
            "ingredients": [("lamb", "500g"), ("spinach", "400g"), ("bread", "200g"), ("vegetable oil", "25g"), ("onion", "100g"), ("tomato", "100g")],
        },
        {
            "idMeal": "SA026",
            "strMeal": "Chicken Reshmi Kabab with Paratha",
            "strCategory": "Chicken",
            "strArea": "Pakistani",
            "strInstructions": "Silky marinated chicken breast with fresh cream, dahi, white pepper, and coriander. Skewer and pan-roast with butter. Serve with flaky paratha.",
            "ingredients": [("chicken breast", "600g"), ("cream", "80g"), ("whole wheat flour", "240g"), ("butter", "25g"), ("yogurt", "100g")],
        },
        {
            "idMeal": "SA027",
            "strMeal": "Aloo Gosht Shorba with Fragrant Rice",
            "strCategory": "Lamb",
            "strArea": "Pakistani",
            "strInstructions": "Classic comfort shorba: tender mutton cuts and potato halves in a thin, deeply spiced gravy. Spoon generously over hot steamed basmati rice.",
            "ingredients": [("lamb", "500g"), ("potato", "300g"), ("basmati rice", "300g"), ("vegetable oil", "25g"), ("onion", "120g"), ("tomato", "150g")],
        },
        {
            "idMeal": "SA028",
            "strMeal": "Murgh Cholay (Chicken and Chickpea Curry)",
            "strCategory": "Chicken",
            "strArea": "Pakistani",
            "strInstructions": "Traditional Punjabi dish combining juicy chicken thighs and soft chickpeas in a spicy, hearty onion-tomato curry. Serve with fresh naan.",
            "ingredients": [("chicken thigh", "500g"), ("chickpeas", "300g"), ("bread", "200g"), ("vegetable oil", "25g"), ("onion", "120g"), ("tomato", "150g")],
        },
        {
            "idMeal": "SA029",
            "strMeal": "White Pepper Chicken Karahi",
            "strCategory": "Chicken",
            "strArea": "Pakistani",
            "strInstructions": "Chicken thighs cooked in rich yogurt, cream, butter, and freshly cracked white pepper. Garnished with ginger and slit green chilies. Serve with naan.",
            "ingredients": [("chicken thigh", "600g"), ("yogurt", "200g"), ("cream", "80g"), ("bread", "200g"), ("butter", "25g")],
        },
        {
            "idMeal": "SA030",
            "strMeal": "Spiced Keema Paratha Roll",
            "strCategory": "Beef",
            "strArea": "Pakistani",
            "strInstructions": "Crisp whole wheat paratha wrapped around pan-seared spiced minced beef, pickled red onions, and cool mint chutney.",
            "ingredients": [("minced beef", "500g"), ("whole wheat flour", "250g"), ("butter", "30g"), ("onion", "100g"), ("yogurt", "100g")],
        },


        # --- AUTHENTIC MEXICAN (Breakfast & Mains) ---
        {
            "idMeal": "MX001",
            "strMeal": "Authentic Huevos Rancheros",
            "strCategory": "Breakfast",
            "strArea": "Mexican",
            "strInstructions": "Warm corn tortillas on a skillet. Top with lightly fried eggs, warm spiced black beans, roasted tomato salsa, crumbled cheese, and a drizzle of olive oil.",
            "ingredients": [("egg", "250g"), ("tortilla", "200g"), ("black beans", "200g"), ("tomato", "150g"), ("cheddar cheese", "60g"), ("olive oil", "20g")],
        },
        {
            "idMeal": "MX002",
            "strMeal": "Chilaquiles Rojos with Fried Eggs",
            "strCategory": "Breakfast",
            "strArea": "Mexican",
            "strInstructions": "Simmer crisp tortilla wedges in rich roasted red tomato-chili sauce until coated. Top with sunny-side fried eggs, sour cream, and grated cheese.",
            "ingredients": [("tortilla", "240g"), ("egg", "200g"), ("tomato", "200g"), ("cheddar cheese", "80g"), ("sour cream", "60g"), ("olive oil", "25g")],
        },
        {
            "idMeal": "MX003",
            "strMeal": "Mexican Breakfast Burrito with Avocado",
            "strCategory": "Breakfast",
            "strArea": "Mexican",
            "strInstructions": "Warm large tortillas and fill with fluffy scrambled eggs, seasoned black beans, melted cheese, fresh diced tomatoes, and sliced ripe avocado.",
            "ingredients": [("tortilla", "240g"), ("egg", "250g"), ("black beans", "200g"), ("cheddar cheese", "80g"), ("avocado", "100g"), ("tomato", "100g")],
        },
        {
            "idMeal": "MX004",
            "strMeal": "Huevos a la Mexicana with Warm Tortillas",
            "strCategory": "Breakfast",
            "strArea": "Mexican",
            "strInstructions": "Saute diced onions, juicy tomatoes, and green chilies in butter. Scramble fresh eggs until soft and creamy. Serve with warm tortillas.",
            "ingredients": [("egg", "300g"), ("tortilla", "200g"), ("tomato", "150g"), ("onion", "100g"), ("butter", "25g")],
        },
        {
            "idMeal": "MX005",
            "strMeal": "Machaca with Eggs and Refried Black Beans",
            "strCategory": "Breakfast",
            "strArea": "Mexican",
            "strInstructions": "Shred cooked beef and toss in a hot skillet with onions and tomatoes. Whisk in eggs and cook gently. Serve with black beans and tortillas.",
            "ingredients": [("beef", "250g"), ("egg", "200g"), ("black beans", "200g"), ("tortilla", "200g"), ("tomato", "120g"), ("onion", "80g")],
        },
        {
            "idMeal": "MX006",
            "strMeal": "Molletes with Black Beans and Melted Cheese",
            "strCategory": "Breakfast",
            "strArea": "Mexican",
            "strInstructions": "Slice crusty rolls in half, spread generously with seasoned refried black beans, and top with cheese. Broil until bubbly and top with fresh pico de gallo.",
            "ingredients": [("bread", "240g"), ("black beans", "250g"), ("cheddar cheese", "100g"), ("tomato", "150g"), ("onion", "80g")],
        },
        {
            "idMeal": "MX007",
            "strMeal": "Chicken Quesadilla with Fresh Guacamole",
            "strCategory": "Chicken",
            "strArea": "Mexican",
            "strInstructions": "Layer flour tortillas with seasoned grilled chicken breast, shredded cheddar, and tomatoes. Toast until golden and crispy. Serve with fresh mashed avocado.",
            "ingredients": [("chicken breast", "400g"), ("tortilla", "240g"), ("cheddar cheese", "120g"), ("avocado", "150g"), ("tomato", "100g")],
        },
        {
            "idMeal": "MX008",
            "strMeal": "Carne Asada with Black Beans and Rice",
            "strCategory": "Beef",
            "strArea": "Mexican",
            "strInstructions": "Char-grill marinated flank steak with garlic, lime, and cumin. Slice thin and serve over steamed white rice, seasoned black beans, and warm tortillas.",
            "ingredients": [("steak", "500g"), ("rice", "300g"), ("black beans", "250g"), ("tortilla", "200g"), ("olive oil", "20g")],
        },
        {
            "idMeal": "MX009",
            "strMeal": "Mexican Chicken Tortilla Soup",
            "strCategory": "Chicken",
            "strArea": "Mexican",
            "strInstructions": "Simmer shredded poached chicken breast in a deeply seasoned tomato-chili broth with sweet corn and black beans. Garnish with crisp tortilla strips and avocado.",
            "ingredients": [("chicken breast", "450g"), ("tomato", "300g"), ("black beans", "200g"), ("corn", "150g"), ("tortilla", "120g"), ("avocado", "100g")],
        },
        {
            "idMeal": "MX010",
            "strMeal": "Pescado a la Veracruzana",
            "strCategory": "Seafood",
            "strArea": "Mexican",
            "strInstructions": "Pan-sear fresh white fish fillets in an aromatic reduction of tomatoes, onions, capers, and olive oil. Serve hot over steamed white rice.",
            "ingredients": [("fish", "500g"), ("tomato", "300g"), ("onion", "120g"), ("olive oil", "30g"), ("rice", "300g")],
        },
        {
            "idMeal": "MX011",
            "strMeal": "Vegetarian Black Bean and Corn Enchiladas",
            "strCategory": "Vegetarian",
            "strArea": "Mexican",
            "strInstructions": "Roll spiced black beans and sweet corn into soft tortillas. Smother in red enchilada sauce and cheddar cheese, then bake until bubbling.",
            "ingredients": [("black beans", "400g"), ("tortilla", "250g"), ("tomato", "250g"), ("cheddar cheese", "100g"), ("corn", "120g")],
        },
        {
            "idMeal": "MX012",
            "strMeal": "Grilled Steak Fajitas with Peppers and Onions",
            "strCategory": "Beef",
            "strArea": "Mexican",
            "strInstructions": "Sear thin-sliced steak, bell peppers, and onions in a sizzling skillet with olive oil and spices. Serve with warm tortillas and guacamole.",
            "ingredients": [("steak", "500g"), ("bell pepper", "250g"), ("onion", "150g"), ("tortilla", "200g"), ("olive oil", "25g"), ("avocado", "100g")],
        },

        # --- AUTHENTIC INDIAN (Breakfast & Mains) ---
        {
            "idMeal": "IN001",
            "strMeal": "Poha (Flattened Spiced Rice with Peanuts)",
            "strCategory": "Breakfast",
            "strArea": "India",
            "strInstructions": "Rinse flattened rice. Temper mustard seeds, curry leaves, green chilies, and peanuts in oil. Toss with diced boiled potatoes, onions, and turmeric.",
            "ingredients": [("rice", "250g"), ("potato", "200g"), ("peanuts", "60g"), ("onion", "100g"), ("vegetable oil", "25g")],
        },
        {
            "idMeal": "IN002",
            "strMeal": "Masala Dosa with Spiced Potato Mash",
            "strCategory": "Breakfast",
            "strArea": "India",
            "strInstructions": "Crisp fermented rice-lentil crepes on a hot tawa. Fill with mustard-tempered mashed potatoes and onions. Serve with sambar lentil soup.",
            "ingredients": [("rice", "250g"), ("lentils", "200g"), ("potato", "250g"), ("vegetable oil", "25g"), ("onion", "100g")],
        },
        {
            "idMeal": "IN003",
            "strMeal": "Steamed Idli with Sambar Gravy",
            "strCategory": "Breakfast",
            "strArea": "India",
            "strInstructions": "Steam soft fermented rice and urad dal cakes. Serve immersed in hot, tangy pigeon-pea sambar packed with tomatoes and onions.",
            "ingredients": [("rice", "250g"), ("lentils", "250g"), ("vegetable oil", "20g"), ("tomato", "150g"), ("onion", "100g")],
        },
        {
            "idMeal": "IN004",
            "strMeal": "Puri Bhaji (Puffed Bread with Potato Curry)",
            "strCategory": "Breakfast",
            "strArea": "India",
            "strInstructions": "Deep fry rolled whole wheat dough into puffed golden puris. Serve with a lightly spiced, fragrant cumin and tomato potato bhaji.",
            "ingredients": [("flour", "250g"), ("potato", "350g"), ("vegetable oil", "35g"), ("onion", "100g"), ("tomato", "100g")],
        },
        {
            "idMeal": "IN005",
            "strMeal": "Paneer Stuffed Paratha with Fresh Dahi",
            "strCategory": "Breakfast",
            "strArea": "India",
            "strInstructions": "Roll dough with seasoned grated paneer, fresh coriander, and carom seeds. Pan-roast in pure butter and serve with creamy homemade yogurt.",
            "ingredients": [("whole wheat flour", "250g"), ("paneer", "250g"), ("butter", "25g"), ("yogurt", "200g"), ("onion", "60g")],
        },
        {
            "idMeal": "IN006",
            "strMeal": "Spiced Egg Paratha Roll",
            "strCategory": "Breakfast",
            "strArea": "India",
            "strInstructions": "Cook beaten eggs onto a flaky whole wheat paratha. Roll with sliced red onions, tomatoes, and spicy mint-coriander chutney.",
            "ingredients": [("egg", "250g"), ("whole wheat flour", "200g"), ("butter", "25g"), ("onion", "80g"), ("tomato", "80g")],
        },
        {
            "idMeal": "IN007",
            "strMeal": "Paneer Butter Masala with Garlic Naan",
            "strCategory": "Vegetarian",
            "strArea": "India",
            "strInstructions": "Simmer tender paneer cubes in a velvety pureed tomato-butter sauce enriched with cream, kasuri methi, and mild spices. Serve with warm naan.",
            "ingredients": [("paneer", "400g"), ("bread", "240g"), ("tomato", "250g"), ("cream", "80g"), ("butter", "35g")],
        },
        {
            "idMeal": "IN008",
            "strMeal": "Yellow Dal Tadka with Steamed Basmati",
            "strCategory": "Vegetarian",
            "strArea": "India",
            "strInstructions": "Cook yellow lentils until creamy. Temper with cumin, garlic, and dried red chilies sizzled in golden ghee. Spoon over basmati rice.",
            "ingredients": [("lentils", "350g"), ("basmati rice", "350g"), ("ghee", "30g"), ("onion", "120g"), ("tomato", "150g")],
        },
        {
            "idMeal": "IN009",
            "strMeal": "Kashmiri Rogan Josh with Cumin Rice",
            "strCategory": "Lamb",
            "strArea": "India",
            "strInstructions": "Slow-braise tender lamb shoulder in an aromatic yogurt and fennel-infused crimson gravy. Serve hot over steamed cumin basmati rice.",
            "ingredients": [("lamb", "500g"), ("basmati rice", "350g"), ("yogurt", "150g"), ("ghee", "30g"), ("onion", "120g")],
        },
        {
            "idMeal": "IN010",
            "strMeal": "Chole Masala with Bhature Bread",
            "strCategory": "Vegetarian",
            "strArea": "India",
            "strInstructions": "Slow-stew plump chickpeas with tea liquor, roasted cumin, and black cardamom in a spicy onion-tomato gravy. Serve with fried puffed bread.",
            "ingredients": [("chickpeas", "400g"), ("flour", "250g"), ("vegetable oil", "35g"), ("onion", "120g"), ("tomato", "150g")],
        },
        {
            "idMeal": "IN011",
            "strMeal": "Chicken Tikka Masala with Tandoori Roti",
            "strCategory": "Chicken",
            "strArea": "India",
            "strInstructions": "Char-grill marinated chicken tikka pieces and fold into a creamy, roasted spiced tomato-onion reduction. Serve with whole wheat roti.",
            "ingredients": [("chicken breast", "550g"), ("bread", "200g"), ("yogurt", "150g"), ("tomato", "200g"), ("cream", "60g"), ("butter", "25g")],
        },
        {
            "idMeal": "IN012",
            "strMeal": "Palak Paneer with Whole Wheat Chapati",
            "strCategory": "Vegetarian",
            "strArea": "India",
            "strInstructions": "Blanch and puree fresh spinach with garlic and ginger. Simmer gently with soft paneer cubes and butter. Serve with hot chapati flatbread.",
            "ingredients": [("paneer", "350g"), ("spinach", "400g"), ("whole wheat flour", "220g"), ("butter", "25g"), ("onion", "100g")],
        },

        # --- AUTHENTIC ITALIAN (Breakfast & Mains) ---
        {
            "idMeal": "IT001",
            "strMeal": "Italian Spinach and Ricotta Frittata",
            "strCategory": "Breakfast",
            "strArea": "Italian",
            "strInstructions": "Whisk eggs with grated parmesan. Fold in wilted spinach and dollops of fresh ricotta. Bake gently until set and serve with toasted sourdough.",
            "ingredients": [("egg", "300g"), ("ricotta", "150g"), ("spinach", "200g"), ("parmesan", "40g"), ("olive oil", "20g"), ("bread", "160g")],
        },
        {
            "idMeal": "IT002",
            "strMeal": "Tomato Basil Bruschetta with Poached Eggs",
            "strCategory": "Breakfast",
            "strArea": "Italian",
            "strInstructions": "Toast rustic bread slices, rub with garlic, and top with marinated ripe tomatoes, basil, and extra virgin olive oil. Crown with poached eggs.",
            "ingredients": [("bread", "240g"), ("egg", "200g"), ("tomato", "250g"), ("olive oil", "30g"), ("parmesan", "30g")],
        },
        {
            "idMeal": "IT003",
            "strMeal": "Italian Breakfast Panini with Mozzarella",
            "strCategory": "Breakfast",
            "strArea": "Italian",
            "strInstructions": "Press crusty ciabatta bread stuffed with fresh sliced mozzarella, sweet tomatoes, and a generous drizzle of cold-pressed olive oil.",
            "ingredients": [("bread", "240g"), ("mozzarella", "150g"), ("tomato", "200g"), ("olive oil", "20g")],
        },
        {
            "idMeal": "IT004",
            "strMeal": "Baked Eggs in Spicy Marinara (Uova in Purgatorio)",
            "strCategory": "Breakfast",
            "strArea": "Italian",
            "strInstructions": "Crack fresh eggs directly into bubbling homemade marinara tomato sauce. Simmer until whites are set and yolks remain runny. Dip with crusty bread.",
            "ingredients": [("egg", "300g"), ("tomato", "300g"), ("olive oil", "25g"), ("parmesan", "40g"), ("bread", "200g")],
        },
        {
            "idMeal": "IT005",
            "strMeal": "Whipped Ricotta Toast with Berry Compote",
            "strCategory": "Breakfast",
            "strArea": "Italian",
            "strInstructions": "Whip creamy ricotta with a touch of sugar. Spread thickly on toasted rustic bread and top with warm simmering blueberries and strawberries.",
            "ingredients": [("bread", "240g"), ("ricotta", "200g"), ("blueberry", "150g"), ("strawberry", "150g"), ("sugar", "20g")],
        },
        {
            "idMeal": "IT006",
            "strMeal": "Sauted Mushroom and Parmesan Omelette",
            "strCategory": "Breakfast",
            "strArea": "Italian",
            "strInstructions": "Pan-sear earthy cremini mushrooms in butter with herbs. Fold into a delicate French-Italian rolled omelette dusted with aged parmesan.",
            "ingredients": [("egg", "300g"), ("mushroom", "200g"), ("parmesan", "50g"), ("butter", "20g"), ("bread", "160g")],
        },
        {
            "idMeal": "IT007",
            "strMeal": "Classic Roman Spaghetti Carbonara",
            "strCategory": "Pasta",
            "strArea": "Italian",
            "strInstructions": "Crisp smoky bacon in a pan. Toss hot al dente spaghetti with whisked eggs and grated parmesan off the heat to create a glossy, creamy sauce.",
            "ingredients": [("pasta", "350g"), ("egg", "200g"), ("bacon", "150g"), ("parmesan", "60g"), ("olive oil", "15g")],
        },
        {
            "idMeal": "IT008",
            "strMeal": "Crispy Chicken Parmesan with Penne",
            "strCategory": "Chicken",
            "strArea": "Italian",
            "strInstructions": "Pan-sear chicken breasts, spoon with rich tomato marinara, and melt fresh mozzarella and parmesan on top. Serve alongside tossed penne pasta.",
            "ingredients": [("chicken breast", "500g"), ("pasta", "300g"), ("tomato", "250g"), ("mozzarella", "100g"), ("parmesan", "40g")],
        },
        {
            "idMeal": "IT009",
            "strMeal": "Creamy Tomato and Mozzarella Risotto",
            "strCategory": "Vegetarian",
            "strArea": "Italian",
            "strInstructions": "Slowly toast arborio rice in butter and simmer with rich tomato reduction. Finish with cold butter, grated parmesan, and melted mozzarella.",
            "ingredients": [("rice", "350g"), ("tomato", "200g"), ("mozzarella", "120g"), ("parmesan", "50g"), ("butter", "25g")],
        },
        {
            "idMeal": "IT010",
            "strMeal": "Tuscan White Bean and Chicken Soup",
            "strCategory": "Chicken",
            "strArea": "Italian",
            "strInstructions": "Simmer tender chicken breast, cannellini beans, carrots, and baby spinach in an herb-infused broth with olive oil. Serve with toasted garlic bread.",
            "ingredients": [("chicken breast", "400g"), ("beans", "350g"), ("spinach", "200g"), ("carrot", "120g"), ("olive oil", "25g"), ("bread", "160g")],
        },

        # --- AUTHENTIC CHINESE (Breakfasts) ---
        {
            "idMeal": "CN001",
            "strMeal": "Savory Pork and Ginger Congee",
            "strCategory": "Breakfast",
            "strArea": "Chinese",
            "strInstructions": "Slow-simmer jasmine rice into a velvety porridge with minced pork and ginger. Top with soft-boiled egg, soy sauce, and sesame oil.",
            "ingredients": [("rice", "200g"), ("pork", "250g"), ("egg", "150g"), ("sesame oil", "20g"), ("soy sauce", "20g")],
        },
        {
            "idMeal": "CN002",
            "strMeal": "Flaky Scallion Pancakes with Fried Egg",
            "strCategory": "Breakfast",
            "strArea": "Chinese",
            "strInstructions": "Roll dough with sliced green onions and sesame oil, coil, and flatten. Pan-fry until crisp and flaky. Serve with sunny-side fried eggs.",
            "ingredients": [("flour", "250g"), ("egg", "200g"), ("sesame oil", "25g"), ("onion", "100g"), ("vegetable oil", "20g")],
        },
        {
            "idMeal": "CN003",
            "strMeal": "Steamed Beef and Cabbage Dumplings",
            "strCategory": "Breakfast",
            "strArea": "Chinese",
            "strInstructions": "Wrap seasoned minced beef and cabbage into dumpling skins. Steam until tender and juicy. Dip in soy sauce and fragrant sesame oil.",
            "ingredients": [("flour", "200g"), ("minced beef", "250g"), ("cabbage", "150g"), ("sesame oil", "20g"), ("soy sauce", "25g")],
        },
        {
            "idMeal": "CN004",
            "strMeal": "Chinese Tomato and Egg Stir-Fry with Rice",
            "strCategory": "Breakfast",
            "strArea": "Chinese",
            "strInstructions": "Scramble eggs softly and remove. Stir-fry juicy tomatoes with a hint of sugar until jammy. Combine with eggs and spoon over steamed rice.",
            "ingredients": [("egg", "300g"), ("tomato", "300g"), ("rice", "300g"), ("vegetable oil", "25g"), ("sugar", "15g")],
        },
        {
            "idMeal": "CN005",
            "strMeal": "Steamed Chicken Bao Buns",
            "strCategory": "Breakfast",
            "strArea": "Chinese",
            "strInstructions": "Steam soft white yeast buns stuffed with seasoned diced chicken thigh and sweet onions in hoisin sauce.",
            "ingredients": [("flour", "250g"), ("chicken thigh", "350g"), ("sugar", "20g"), ("sesame oil", "20g"), ("onion", "80g")],
        },
        {
            "idMeal": "CN006",
            "strMeal": "Cantonese Shrimp Rice Noodle Rolls",
            "strCategory": "Breakfast",
            "strArea": "Chinese",
            "strInstructions": "Steam delicate wide rice noodles wrapped around fresh sweet prawns. Drizzle with seasoned sweet soy sauce and roasted sesame oil.",
            "ingredients": [("rice noodles", "300g"), ("shrimp", "250g"), ("sesame oil", "20g"), ("soy sauce", "30g")],
        },

        # --- AUTHENTIC JAPANESE (Breakfast & Mains) ---
        {
            "idMeal": "JP001",
            "strMeal": "Traditional Japanese Tamagoyaki Breakfast Set",
            "strCategory": "Breakfast",
            "strArea": "Japanese",
            "strInstructions": "Roll thin layers of seasoned egg in a rectangular pan with a splash of soy sauce and sugar. Slice and serve with steamed rice.",
            "ingredients": [("egg", "300g"), ("rice", "300g"), ("sugar", "15g"), ("soy sauce", "20g"), ("vegetable oil", "15g")],
        },
        {
            "idMeal": "JP002",
            "strMeal": "Grilled Salted Salmon Breakfast Set",
            "strCategory": "Breakfast",
            "strArea": "Japanese",
            "strInstructions": "Broil salted salmon fillets until the skin is crisp and flesh flaky. Serve with a steaming bowl of white rice and light soy dip.",
            "ingredients": [("salmon", "400g"), ("rice", "350g"), ("soy sauce", "25g"), ("vegetable oil", "15g")],
        },
        {
            "idMeal": "JP003",
            "strMeal": "Teriyaki Chicken Onigiri Rice Balls",
            "strCategory": "Breakfast",
            "strArea": "Japanese",
            "strInstructions": "Stuff warm steamed rice with savory shredded teriyaki chicken. Mold into triangular rice balls and brush with sweet soy glaze.",
            "ingredients": [("rice", "350g"), ("chicken breast", "250g"), ("soy sauce", "25g"), ("sugar", "15g"), ("sesame oil", "15g")],
        },
        {
            "idMeal": "JP004",
            "strMeal": "Fluffy Japanese Souffle Pancakes",
            "strCategory": "Breakfast",
            "strArea": "Japanese",
            "strInstructions": "Whip egg whites into stiff peaks and gently fold into pancake batter. Cook in tall rings until towering and fluffy. Serve with maple syrup and butter.",
            "ingredients": [("flour", "200g"), ("egg", "200g"), ("milk", "150g"), ("sugar", "40g"), ("butter", "25g"), ("maple syrup", "30g")],
        },
        {
            "idMeal": "JP005",
            "strMeal": "Tofu and Vegetable Breakfast Donburi",
            "strCategory": "Breakfast",
            "strArea": "Japanese",
            "strInstructions": "Simmer cubed tofu and sweet sliced onions in a sweet soy dashi reduction. Pour beaten egg over the top until softly set and serve over rice.",
            "ingredients": [("tofu", "350g"), ("rice", "350g"), ("egg", "150g"), ("onion", "100g"), ("soy sauce", "25g"), ("sesame oil", "15g")],
        },
        {
            "idMeal": "JP006",
            "strMeal": "Classic Chicken Teriyaki with Steamed Rice",
            "strCategory": "Chicken",
            "strArea": "Japanese",
            "strInstructions": "Pan-sear chicken thighs until golden, then glaze with soy sauce, mirin, and sugar until glossy. Serve over warm rice with steamed broccoli.",
            "ingredients": [("chicken thigh", "500g"), ("rice", "350g"), ("broccoli", "150g"), ("soy sauce", "30g"), ("sugar", "20g")],
        },
        {
            "idMeal": "JP007",
            "strMeal": "Crispy Chicken Katsu with Rice",
            "strCategory": "Chicken",
            "strArea": "Japanese",
            "strInstructions": "Dredge chicken cutlets in egg and panko breadcrumbs. Fry until crunchy and golden brown. Slice and serve over steamed rice.",
            "ingredients": [("chicken breast", "500g"), ("breadcrumbs", "100g"), ("egg", "100g"), ("rice", "350g"), ("vegetable oil", "30g")],
        },
        {
            "idMeal": "JP008",
            "strMeal": "Pan-Seared Salmon with Soba Noodles",
            "strCategory": "Seafood",
            "strArea": "Japanese",
            "strInstructions": "Sear salmon fillets with sesame oil and glaze with sweet soy. Serve tossed with buckwheat noodles and sliced scallions.",
            "ingredients": [("salmon", "500g"), ("noodles", "300g"), ("soy sauce", "30g"), ("sugar", "15g"), ("sesame oil", "20g")],
        },
        {
            "idMeal": "JP009",
            "strMeal": "Japanese Beef Gyudon Rice Bowl",
            "strCategory": "Beef",
            "strArea": "Japanese",
            "strInstructions": "Simmer thinly shaved beef and sweet onions in a light savory broth with soy sauce and mirin. Heap over rice with an egg.",
            "ingredients": [("beef", "450g"), ("onion", "200g"), ("rice", "350g"), ("soy sauce", "30g"), ("sugar", "20g"), ("egg", "100g")],
        },
        {
            "idMeal": "JP010",
            "strMeal": "Udon Noodle Soup with Tempura Prawns",
            "strCategory": "Seafood",
            "strArea": "Japanese",
            "strInstructions": "Serve thick, chewy udon noodles in a piping-hot soy-dashi broth topped with crispy golden batter-fried prawns and green onions.",
            "ingredients": [("noodles", "350g"), ("prawns", "300g"), ("egg", "100g"), ("soy sauce", "30g"), ("vegetable oil", "25g")],
        },

        # --- AUTHENTIC TURKISH (Breakfasts) ---
        {
            "idMeal": "TR001",
            "strMeal": "Authentic Menemen with Crusty Bread",
            "strCategory": "Breakfast",
            "strArea": "Turkish",
            "strInstructions": "Gently simmer juicy grated tomatoes and green peppers in butter. Stir in whisked eggs softly so they stay moist. Serve with crusty bread.",
            "ingredients": [("egg", "300g"), ("tomato", "300g"), ("bell pepper", "150g"), ("butter", "25g"), ("bread", "240g")],
        },
        {
            "idMeal": "TR002",
            "strMeal": "Turkish Breakfast Spread with Feta and Cucumbers",
            "strCategory": "Breakfast",
            "strArea": "Turkish",
            "strInstructions": "Assemble a classic kahvalti plate with sharp feta cheese, hard-boiled eggs, crisp cucumber rounds, ripe tomatoes, and crusty bread.",
            "ingredients": [("feta cheese", "150g"), ("bread", "240g"), ("egg", "200g"), ("cucumber", "150g"), ("tomato", "150g"), ("butter", "20g")],
        },
        {
            "idMeal": "TR003",
            "strMeal": "Spinach and Feta Su Boregi",
            "strCategory": "Breakfast",
            "strArea": "Turkish",
            "strInstructions": "Layer delicate boiled pastry sheets with seasoned fresh spinach, creamy crumbled feta cheese, and melted butter. Bake until crisp and golden.",
            "ingredients": [("flour", "250g"), ("spinach", "300g"), ("feta cheese", "150g"), ("butter", "30g"), ("egg", "100g")],
        },
        {
            "idMeal": "TR004",
            "strMeal": "Cilbir (Poached Eggs with Garlic Yogurt and Aleppo Butter)",
            "strCategory": "Breakfast",
            "strArea": "Turkish",
            "strInstructions": "Spoon warm garlic-infused yogurt onto plates, place soft-poached eggs on top, and drizzle with sizzling chili-infused browned butter. Dip with bread.",
            "ingredients": [("egg", "300g"), ("yogurt", "250g"), ("butter", "25g"), ("bread", "200g"), ("olive oil", "15g")],
        },
        {
            "idMeal": "TR005",
            "strMeal": "Sucuklu Yumurta (Turkish Spiced Sausage and Fried Eggs)",
            "strCategory": "Breakfast",
            "strArea": "Turkish",
            "strInstructions": "Pan-fry sliced spiced beef sausage until sizzling and fragrant. Crack fresh eggs around the sausage and fry sunny-side up. Serve with bread.",
            "ingredients": [("sausage", "200g"), ("egg", "250g"), ("butter", "20g"), ("bread", "240g")],
        },

        # --- AUTHENTIC AMERICAN / UNITED STATES (Breakfasts) ---
        {
            "idMeal": "US001",
            "strMeal": "Fluffy Buttermilk Pancakes with Maple Syrup",
            "strCategory": "Breakfast",
            "strArea": "United States",
            "strInstructions": "Griddle golden fluffy buttermilk pancakes. Stack tall, top with whipped butter, and pour generous amounts of pure maple syrup.",
            "ingredients": [("flour", "250g"), ("milk", "250g"), ("egg", "150g"), ("butter", "35g"), ("maple syrup", "60g")],
        },
        {
            "idMeal": "US002",
            "strMeal": "All-American Scrambled Eggs with Crispy Hash Browns",
            "strCategory": "Breakfast",
            "strArea": "United States",
            "strInstructions": "Pan-sear shredded russet potatoes in butter until deeply browned and crunchy. Serve alongside creamy scrambled eggs and toast.",
            "ingredients": [("egg", "300g"), ("potato", "350g"), ("butter", "30g"), ("bread", "160g"), ("cheddar cheese", "50g")],
        },
        {
            "idMeal": "US003",
            "strMeal": "Avocado Toast with Sunny-Side-Up Eggs",
            "strCategory": "Breakfast",
            "strArea": "United States",
            "strInstructions": "Toast artisan sourdough bread, mash ripe avocado with lemon juice and olive oil, and crown with crispy-edged sunny-side fried eggs.",
            "ingredients": [("bread", "240g"), ("avocado", "200g"), ("egg", "200g"), ("olive oil", "15g"), ("tomato", "100g")],
        },
        {
            "idMeal": "US004",
            "strMeal": "Loaded Breakfast Burrito with Bacon and Cheddar",
            "strCategory": "Breakfast",
            "strArea": "United States",
            "strInstructions": "Roll crispy smoked bacon, scrambled eggs, melted sharp cheddar, and pan-fried diced potatoes inside a toasted flour tortilla.",
            "ingredients": [("tortilla", "240g"), ("egg", "250g"), ("bacon", "120g"), ("cheddar cheese", "80g"), ("potato", "150g")],
        },
        {
            "idMeal": "US005",
            "strMeal": "Classic French Toast with Fresh Strawberries",
            "strCategory": "Breakfast",
            "strArea": "United States",
            "strInstructions": "Dip thick brioche bread slices into egg and vanilla custard. Griddle in butter until golden brown and top with fresh strawberries and syrup.",
            "ingredients": [("bread", "240g"), ("egg", "200g"), ("milk", "150g"), ("butter", "25g"), ("strawberry", "200g"), ("maple syrup", "40g")],
        },

        # --- AUTHENTIC FRENCH (Breakfasts) ---
        {
            "idMeal": "FR001",
            "strMeal": "French Fine Herb Omelette with Crusty Baguette",
            "strCategory": "Breakfast",
            "strArea": "France",
            "strInstructions": "Whisk eggs gently and cook in foaming butter until silky and barely set. Fold into a neat cylinder and serve with a fresh warm baguette.",
            "ingredients": [("egg", "300g"), ("butter", "30g"), ("bread", "200g"), ("cheddar cheese", "50g")],
        },
        {
            "idMeal": "FR002",
            "strMeal": "Croque Monsieur with Ham and Melted Gruyere",
            "strCategory": "Breakfast",
            "strArea": "France",
            "strInstructions": "Layer toasted white bread with cured ham and rich creamy cheese sauce. Broil until golden and bubbling on top.",
            "ingredients": [("bread", "240g"), ("ham", "150g"), ("cheese", "120g"), ("butter", "25g"), ("milk", "100g")],
        },
        {
            "idMeal": "FR003",
            "strMeal": "Classic Quiche Lorraine with Smoky Bacon",
            "strCategory": "Breakfast",
            "strArea": "France",
            "strInstructions": "Blind-bake a flaky shortcrust pastry shell. Fill with a rich custard of eggs, cream, crisp smoked bacon, and cheese, then bake until puffed.",
            "ingredients": [("flour", "200g"), ("egg", "250g"), ("bacon", "120g"), ("cream", "100g"), ("cheese", "80g"), ("butter", "25g")],
        },
        {
            "idMeal": "FR004",
            "strMeal": "French Brioche Toast with Strawberry Compote",
            "strCategory": "Breakfast",
            "strArea": "France",
            "strInstructions": "Pan-toast rich butter brioche slices and spoon with warm simmering macerated strawberries and butter.",
            "ingredients": [("bread", "240g"), ("egg", "150g"), ("butter", "30g"), ("strawberry", "150g"), ("sugar", "30g")],
        },
        {
            "idMeal": "FR005",
            "strMeal": "Eggs en Cocotte with Cream and Spinach",
            "strCategory": "Breakfast",
            "strArea": "France",
            "strInstructions": "Bake whole eggs in ramekins lined with wilted creamed spinach and butter until whites are set and yolks remain molten. Dip with baguette.",
            "ingredients": [("egg", "300g"), ("cream", "100g"), ("spinach", "200g"), ("bread", "200g"), ("butter", "20g")],
        },

        # --- AUTHENTIC GREEK (Breakfast & Mains) ---
        {
            "idMeal": "GR001",
            "strMeal": "Greek Strapatsada (Scrambled Eggs with Tomato and Feta)",
            "strCategory": "Breakfast",
            "strArea": "Greek",
            "strInstructions": "Gently cook grated ripe tomatoes in Greek olive oil until sweet and concentrated. Fold in beaten eggs and crumbled feta cheese. Serve with bread.",
            "ingredients": [("egg", "300g"), ("tomato", "300g"), ("feta cheese", "120g"), ("olive oil", "25g"), ("bread", "200g")],
        },
        {
            "idMeal": "GR002",
            "strMeal": "Greek Yogurt Bowl with Walnuts and Honey",
            "strCategory": "Breakfast",
            "strArea": "Greek",
            "strInstructions": "Scoop thick authentic strained Greek yogurt into a bowl. Drizzle with fragrant honey and top with toasted crunchy walnut halves and banana.",
            "ingredients": [("greek yogurt", "400g"), ("walnuts", "60g"), ("sugar", "30g"), ("banana", "150g")],
        },
        {
            "idMeal": "GR003",
            "strMeal": "Spanakopita (Greek Spinach and Feta Pie)",
            "strCategory": "Breakfast",
            "strArea": "Greek",
            "strInstructions": "Layer paper-thin filo dough brushed with olive oil over a filling of chopped fresh spinach, scallions, eggs, and creamy feta cheese.",
            "ingredients": [("flour", "200g"), ("spinach", "400g"), ("feta cheese", "150g"), ("olive oil", "30g"), ("egg", "100g")],
        },
        {
            "idMeal": "GR004",
            "strMeal": "Greek Fried Eggs with Warm Pita and Feta",
            "strCategory": "Breakfast",
            "strArea": "Greek",
            "strInstructions": "Fry fresh eggs sunny-side up in fruity extra virgin olive oil with oregano. Serve with toasted warm pita bread and crumbled feta.",
            "ingredients": [("egg", "250g"), ("pita", "240g"), ("olive oil", "25g"), ("feta cheese", "80g"), ("tomato", "100g")],
        },
        {
            "idMeal": "GR005",
            "strMeal": "Chicken Souvlaki with Tzatziki and Pita",
            "strCategory": "Chicken",
            "strArea": "Greek",
            "strInstructions": "Marinate cubed chicken breast in lemon juice, oregano, and olive oil. Skewer and char-grill. Wrap in warm pita bread with cool cucumber tzatziki.",
            "ingredients": [("chicken breast", "500g"), ("pita", "250g"), ("greek yogurt", "150g"), ("cucumber", "150g"), ("olive oil", "25g")],
        },
        {
            "idMeal": "GR006",
            "strMeal": "Traditional Greek Baked Moussaka",
            "strCategory": "Beef",
            "strArea": "Greek",
            "strInstructions": "Layer roasted eggplant and potato slices with rich cinnamon-scented minced beef tomato sauce. Crown with velvety béchamel and bake.",
            "ingredients": [("minced beef", "450g"), ("eggplant", "400g"), ("potato", "250g"), ("milk", "150g"), ("cheese", "60g"), ("tomato", "150g")],
        },
        {
            "idMeal": "GR007",
            "strMeal": "Greek Baked Fish Plaki with Lemon and Potatoes",
            "strCategory": "Seafood",
            "strArea": "Greek",
            "strInstructions": "Bake tender white fish fillets on a bed of thinly sliced potatoes, sweet onions, and tomatoes bathed in olive oil and lemon juice.",
            "ingredients": [("fish", "500g"), ("potato", "400g"), ("olive oil", "35g"), ("lemon", "60g")],
        },
        {
            "idMeal": "GR008",
            "strMeal": "Mediterranean Chickpea and Feta Salad Bowl",
            "strCategory": "Vegetarian",
            "strArea": "Greek",
            "strInstructions": "Toss plump chickpeas with ripe tomatoes, crunchy cucumbers, kalamata olives, and cubes of feta in lemon-herb vinaigrette with warm pita.",
            "ingredients": [("chickpeas", "400g"), ("feta cheese", "120g"), ("cucumber", "150g"), ("tomato", "200g"), ("olive oil", "30g"), ("pita", "160g")],
        },

        # --- AUTHENTIC SPANISH (Breakfasts) ---
        {
            "idMeal": "ES001",
            "strMeal": "Authentic Tortilla Espanola (Spanish Potato Omelette)",
            "strCategory": "Breakfast",
            "strArea": "Spanish",
            "strInstructions": "Slow-poach sliced potatoes and sweet onions in olive oil until tender. Fold into whisked eggs and flip in a skillet to form a thick, juicy tortilla.",
            "ingredients": [("egg", "300g"), ("potato", "400g"), ("onion", "120g"), ("olive oil", "35g"), ("bread", "160g")],
        },
        {
            "idMeal": "ES002",
            "strMeal": "Pan con Tomate with Jamon Serrano",
            "strCategory": "Breakfast",
            "strArea": "Spanish",
            "strInstructions": "Toast rustic sourdough bread, rub with garlic, and grate fresh sweet tomatoes over the crumb. Drizzle with olive oil and drape with cured ham.",
            "ingredients": [("bread", "240g"), ("tomato", "250g"), ("ham", "120g"), ("olive oil", "30g")],
        },
        {
            "idMeal": "ES003",
            "strMeal": "Huevos Rotos with Crisp Potatoes and Ham",
            "strCategory": "Breakfast",
            "strArea": "Spanish",
            "strInstructions": "Fry hand-cut potatoes in olive oil until crisp. Top with fried eggs and cured ham, then break the yolks so they coat the hot potatoes.",
            "ingredients": [("egg", "250g"), ("potato", "350g"), ("ham", "100g"), ("olive oil", "30g")],
        },
        {
            "idMeal": "ES004",
            "strMeal": "Crispy Spanish Churros with Dipping Sauce",
            "strCategory": "Breakfast",
            "strArea": "Spanish",
            "strInstructions": "Pipe star-shaped choux dough into hot oil until crispy and golden. Dust with cinnamon sugar and serve with thick warm dipping chocolate.",
            "ingredients": [("flour", "250g"), ("sugar", "40g"), ("milk", "200g"), ("butter", "30g"), ("vegetable oil", "25g")],
        },
        {
            "idMeal": "ES005",
            "strMeal": "Spanish Pisto con Huevo Frito",
            "strCategory": "Breakfast",
            "strArea": "Spanish",
            "strInstructions": "Slowly stew diced zucchini, sweet bell peppers, onions, and ripe tomatoes in olive oil. Crown with an olive-oil-fried egg and crusty bread.",
            "ingredients": [("egg", "200g"), ("tomato", "250g"), ("zucchini", "200g"), ("bell pepper", "150g"), ("olive oil", "30g"), ("bread", "200g")],
        },


        # --- AUTHENTIC CHINESE HEARTY MAINS (High Calorie Diversity) ---
        {
            "idMeal": "CN007",
            "strMeal": "General Tsos Crispy Chicken with Egg Fried Rice",
            "strCategory": "Chicken",
            "strArea": "Chinese",
            "strInstructions": "Deep fry battered chicken breast until ultra-crispy. Toss in a savory, sweet, and tangy chili glaze. Serve over hot egg fried rice with peas and carrots.",
            "ingredients": [("chicken breast", "550g"), ("rice", "350g"), ("egg", "150g"), ("vegetable oil", "40g"), ("sugar", "30g"), ("soy sauce", "30g"), ("peas", "100g")],
        },
        {
            "idMeal": "CN008",
            "strMeal": "Cantonese Char Siu BBQ Pork with Jasmine Rice",
            "strCategory": "Pork",
            "strArea": "Chinese",
            "strInstructions": "Marinate pork shoulder in honey, five spice, and fermented soy sauce. Roast until sticky and charred. Slice thick over steamed jasmine rice with pak choi.",
            "ingredients": [("pork", "600g"), ("rice", "350g"), ("sugar", "40g"), ("soy sauce", "30g"), ("sesame oil", "20g"), ("cabbage", "150g")],
        },
        {
            "idMeal": "CN009",
            "strMeal": "Szechuan Crispy Beef with Stir-Fried Noodles",
            "strCategory": "Beef",
            "strArea": "Chinese",
            "strInstructions": "Crisp thinly shredded beef in sesame oil with dried chilies and ginger. Toss with wok-charred wheat noodles, bell peppers, and scallions in garlic glaze.",
            "ingredients": [("beef", "500g"), ("noodles", "350g"), ("bell pepper", "200g"), ("onion", "120g"), ("vegetable oil", "35g"), ("soy sauce", "30g")],
        },
        {
            "idMeal": "CN010",
            "strMeal": "Sweet and Sour Crispy Chicken with Fried Rice",
            "strCategory": "Chicken",
            "strArea": "Chinese",
            "strInstructions": "Golden battered chicken bites tossed with sweet pineapple chunks, bell peppers, and sweet and sour reduction. Serve with fragrant egg fried rice.",
            "ingredients": [("chicken breast", "500g"), ("rice", "350g"), ("pineapple", "200g"), ("bell pepper", "150g"), ("egg", "100g"), ("vegetable oil", "35g"), ("sugar", "30g")],
        },
        {
            "idMeal": "CN011",
            "strMeal": "Mongolian Glazed Beef with Steamed Rice",
            "strCategory": "Beef",
            "strArea": "Chinese",
            "strInstructions": "Flash-sear tender flank steak slices in a smoking wok with heaps of green scallions, ginger, and garlic in a thick sweet soy reduction over white rice.",
            "ingredients": [("beef", "550g"), ("rice", "350g"), ("onion", "150g"), ("soy sauce", "35g"), ("sugar", "30g"), ("vegetable oil", "30g")],
        },
        {
            "idMeal": "CN012",
            "strMeal": "Kung Pao Chicken with Roasted Peanuts and Rice",
            "strCategory": "Chicken",
            "strArea": "Chinese",
            "strInstructions": "Wok-sear chicken thigh cubes with crunchy peanuts, red bell peppers, and dried chilies in savory kung pao sauce over jasmine rice.",
            "ingredients": [("chicken thigh", "550g"), ("peanuts", "100g"), ("rice", "350g"), ("bell pepper", "150g"), ("vegetable oil", "30g"), ("soy sauce", "30g")],
        },

        # --- AUTHENTIC RUSSIAN (Breakfast & Mains) ---
        {
            "idMeal": "RU001",
            "strMeal": "Russian Syrniki (Cottage Cheese Pancakes)",
            "strCategory": "Breakfast",
            "strArea": "Russian",
            "strInstructions": "Mix farmer cottage cheese with flour, eggs, and sugar. Form into plump patties and pan-fry in butter until golden. Serve with sour cream and berries.",
            "ingredients": [("ricotta", "350g"), ("flour", "150g"), ("egg", "150g"), ("butter", "30g"), ("sour cream", "80g"), ("sugar", "30g"), ("strawberry", "120g")],
        },
        {
            "idMeal": "RU002",
            "strMeal": "Russian Buckwheat Kasha with Butter and Egg",
            "strCategory": "Breakfast",
            "strArea": "Russian",
            "strInstructions": "Simmer toasted buckwheat groats in water with pure butter until tender and fluffy. Top with soft-boiled eggs, sauteed onions, and fresh dill.",
            "ingredients": [("rice", "250g"), ("egg", "250g"), ("butter", "35g"), ("onion", "100g"), ("bread", "120g")],
        },
        {
            "idMeal": "RU003",
            "strMeal": "Russian Blini Crepes with Sour Cream and Salmon",
            "strCategory": "Breakfast",
            "strArea": "Russian",
            "strInstructions": "Fry paper-thin yeast blini in foaming butter. Roll with cured salmon fillets, cold sour cream, and fresh dill.",
            "ingredients": [("flour", "200g"), ("milk", "250g"), ("egg", "150g"), ("salmon", "250g"), ("sour cream", "100g"), ("butter", "25g")],
        },
        {
            "idMeal": "RU004",
            "strMeal": "Classic Beef Stroganoff with Mashed Potatoes",
            "strCategory": "Beef",
            "strArea": "Russian",
            "strInstructions": "Sear tender beef sirloin strips with sliced mushrooms and onions. Simmer in rich sour cream and mustard gravy over buttery mashed potatoes.",
            "ingredients": [("beef", "550g"), ("potato", "450g"), ("sour cream", "120g"), ("mushroom", "200g"), ("butter", "35g"), ("onion", "100g")],
        },
        {
            "idMeal": "RU005",
            "strMeal": "Traditional Russian Beef Borscht with Sour Cream",
            "strCategory": "Beef",
            "strArea": "Russian",
            "strInstructions": "Simmer beef brisket in a deep crimson broth of beets, cabbage, and potatoes. Serve piping hot with generous dollops of sour cream and rye bread.",
            "ingredients": [("beef", "500g"), ("cabbage", "250g"), ("potato", "300g"), ("sour cream", "100g"), ("bread", "200g"), ("onion", "100g")],
        },
        {
            "idMeal": "RU006",
            "strMeal": "Chicken Kiev with Herb Butter and Roasted Potatoes",
            "strCategory": "Chicken",
            "strArea": "Russian",
            "strInstructions": "Stuff tender chicken breasts with garlic and dill herb butter. Bread and fry until crisp and golden. Serve with roasted potato wedges.",
            "ingredients": [("chicken breast", "550g"), ("butter", "50g"), ("potato", "400g"), ("breadcrumbs", "100g"), ("egg", "100g"), ("vegetable oil", "25g")],
        },

        # --- AUTHENTIC JAMAICAN (Breakfast & Mains) ---
        {
            "idMeal": "JM001",
            "strMeal": "Jamaican Ackee and Saltfish Breakfast",
            "strCategory": "Breakfast",
            "strArea": "Jamaican",
            "strInstructions": "Flake soaked salt cod and saute with onions, sweet bell peppers, tomatoes, and ackee in vegetable oil. Serve hot with fried plantains.",
            "ingredients": [("cod", "350g"), ("bell pepper", "150g"), ("tomato", "150g"), ("onion", "100g"), ("vegetable oil", "30g"), ("bread", "200g")],
        },
        {
            "idMeal": "JM002",
            "strMeal": "Jamaican Cornmeal Porridge with Coconut Milk",
            "strCategory": "Breakfast",
            "strArea": "Jamaican",
            "strInstructions": "Whisk fine yellow cornmeal into simmering coconut milk with nutmeg and cinnamon until thick and creamy. Sweeten with condensed milk.",
            "ingredients": [("cornmeal", "250g"), ("coconut milk", "400g"), ("condensed milk", "120g"), ("butter", "20g")],
        },
        {
            "idMeal": "JM003",
            "strMeal": "Callaloo and Saltfish with Boiled Dumplings",
            "strCategory": "Breakfast",
            "strArea": "Jamaican",
            "strInstructions": "Steam tender leafy callaloo greens with flaked saltfish, tomatoes, and scotch bonnet peppers. Serve with hearty boiled flour dumplings.",
            "ingredients": [("spinach", "300g"), ("cod", "300g"), ("flour", "250g"), ("tomato", "150g"), ("onion", "100g"), ("vegetable oil", "25g")],
        },
        {
            "idMeal": "JM004",
            "strMeal": "Jamaican Curry Goat with Rice and Peas",
            "strCategory": "Goat",
            "strArea": "Jamaican",
            "strInstructions": "Slow-braise tender mutton/goat pieces in fragrant Jamaican curry powder, pimento, and thyme. Serve over rich coconut rice and kidney beans.",
            "ingredients": [("lamb", "550g"), ("rice", "350g"), ("kidney beans", "200g"), ("coconut milk", "200g"), ("vegetable oil", "25g"), ("onion", "100g")],
        },
        {
            "idMeal": "JM005",
            "strMeal": "Brown Stew Chicken with Coconut Rice",
            "strCategory": "Chicken",
            "strArea": "Jamaican",
            "strInstructions": "Brown marinated chicken pieces in caramelized brown sugar. Simmer in a thick savory gravy with carrots and bell peppers over rice.",
            "ingredients": [("chicken thigh", "600g"), ("rice", "350g"), ("carrot", "150g"), ("bell pepper", "150g"), ("vegetable oil", "30g"), ("sugar", "20g")],
        },
        {
            "idMeal": "JM006",
            "strMeal": "Jamaican Braised Oxtail with Butter Beans",
            "strCategory": "Beef",
            "strArea": "Jamaican",
            "strInstructions": "Caramelize oxtail cuts and slow-braise until fall-apart tender with butter beans, allspice, and thyme in a glossy rich reduction over rice.",
            "ingredients": [("beef", "600g"), ("beans", "250g"), ("rice", "350g"), ("onion", "120g"), ("vegetable oil", "25g"), ("sugar", "20g")],
        },

        # --- AUTHENTIC FILIPINO (Breakfast & Mains) ---
        {
            "idMeal": "PH001",
            "strMeal": "Tapsilog (Filipino Cured Beef, Garlic Rice & Egg)",
            "strCategory": "Breakfast",
            "strArea": "Filipino",
            "strInstructions": "Pan-fry marinated savory-sweet beef sirloin strips (tapa). Serve with a heap of fragrant toasted garlic fried rice (sinangag) and a sunny-side egg.",
            "ingredients": [("beef", "400g"), ("rice", "350g"), ("egg", "200g"), ("vegetable oil", "30g"), ("soy sauce", "25g"), ("sugar", "15g")],
        },
        {
            "idMeal": "PH002",
            "strMeal": "Tocilog (Sweet Cured Pork, Garlic Rice & Egg)",
            "strCategory": "Breakfast",
            "strArea": "Filipino",
            "strInstructions": "Caramelize sweet anise-cured pork slices (tocino) in their own rendered juices. Pair with fragrant garlic fried rice and a runny fried egg.",
            "ingredients": [("pork", "400g"), ("rice", "350g"), ("egg", "200g"), ("sugar", "25g"), ("vegetable oil", "25g"), ("soy sauce", "20g")],
        },
        {
            "idMeal": "PH003",
            "strMeal": "Longsilog (Sweet Sausage, Garlic Rice & Egg)",
            "strCategory": "Breakfast",
            "strArea": "Filipino",
            "strInstructions": "Pan-sear sweet garlicky pork sausages until glistening and caramelized. Serve alongside fluffy garlic fried rice, sliced tomatoes, and a fried egg.",
            "ingredients": [("sausage", "350g"), ("rice", "350g"), ("egg", "200g"), ("vegetable oil", "25g"), ("tomato", "150g")],
        },
        {
            "idMeal": "PH004",
            "strMeal": "Bangsilog (Fried Milkfish, Garlic Rice & Egg)",
            "strCategory": "Breakfast",
            "strArea": "Filipino",
            "strInstructions": "Pan-fry garlic and vinegar marinated milkfish (daing na bangus) until golden and crispy. Serve with garlic rice, fried egg, and pickled tomatoes.",
            "ingredients": [("fish", "400g"), ("rice", "350g"), ("egg", "200g"), ("vegetable oil", "30g"), ("tomato", "150g")],
        },
        {
            "idMeal": "PH005",
            "strMeal": "Classic Filipino Chicken and Pork Adobo",
            "strCategory": "Chicken",
            "strArea": "Filipino",
            "strInstructions": "Simmer chicken thighs and pork belly in soy sauce, vinegar, crushed garlic, and bay leaves until succulent and glazed. Serve over steamed white rice.",
            "ingredients": [("chicken thigh", "400g"), ("pork", "300g"), ("rice", "350g"), ("soy sauce", "35g"), ("vegetable oil", "20g"), ("onion", "80g")],
        },
        {
            "idMeal": "PH006",
            "strMeal": "Beef Kare-Kare in Rich Peanut Sauce",
            "strCategory": "Beef",
            "strArea": "Filipino",
            "strInstructions": "Slow-braise tender beef shank with eggplant, green beans, and bok choy in an unctuous savory peanut sauce. Serve hot with steamed rice.",
            "ingredients": [("beef", "500g"), ("peanuts", "120g"), ("rice", "350g"), ("eggplant", "200g"), ("green beans", "150g"), ("vegetable oil", "25g")],
        },

        # --- AUTHENTIC SAUDI ARABIAN / GULF (Breakfast & Mains) ---
        {
            "idMeal": "SAU01",
            "strMeal": "Traditional Gulf Shakshuka with Warm Flatbread",
            "strCategory": "Breakfast",
            "strArea": "Saudi Arabian",
            "strInstructions": "Poach fresh eggs gently in a rich, cumin and coriander-spiced onion-tomato sauce with green peppers. Serve with warm tandoori flatbread.",
            "ingredients": [("egg", "300g"), ("tomato", "300g"), ("bell pepper", "150g"), ("olive oil", "25g"), ("bread", "240g"), ("onion", "100g")],
        },
        {
            "idMeal": "SAU02",
            "strMeal": "Saudi Ful Mudammas with Olive Oil and Cumin",
            "strCategory": "Breakfast",
            "strArea": "Saudi Arabian",
            "strInstructions": "Slow-stew fava beans and mash with roasted cumin, crushed garlic, and fresh lemon. Drizzle with extra virgin olive oil and serve with warm pita.",
            "ingredients": [("beans", "400g"), ("bread", "240g"), ("olive oil", "35g"), ("tomato", "150g"), ("onion", "100g")],
        },
        {
            "idMeal": "SAU03",
            "strMeal": "Balaleet (Sweet Saffron Vermicelli with Omelette)",
            "strCategory": "Breakfast",
            "strArea": "Saudi Arabian",
            "strInstructions": "Toss sweet cardamom and saffron-infused toasted vermicelli noodles. Crown with a crisp, savory folded thin egg omelette.",
            "ingredients": [("noodles", "250g"), ("egg", "250g"), ("butter", "25g"), ("sugar", "35g")],
        },
        {
            "idMeal": "SAU04",
            "strMeal": "Saudi Chicken Kabsa with Spiced Basmati Rice",
            "strCategory": "Chicken",
            "strArea": "Saudi Arabian",
            "strInstructions": "Roast marinated chicken over deeply spiced long-grain basmati rice infused with black dried lime (loomi), cardamom, cloves, and toasted almonds.",
            "ingredients": [("chicken thigh", "600g"), ("basmati rice", "400g"), ("almonds", "50g"), ("vegetable oil", "30g"), ("tomato", "200g"), ("onion", "120g")],
        },
        {
            "idMeal": "SAU05",
            "strMeal": "Saudi Lamb Mandi with Fragrant Smoked Rice",
            "strCategory": "Lamb",
            "strArea": "Saudi Arabian",
            "strInstructions": "Slow-steam seasoned lamb shoulder until tender and juicy. Serve over smoked saffron basmati rice with toasted nuts and fresh daqoos tomato salsa.",
            "ingredients": [("lamb", "600g"), ("basmati rice", "400g"), ("almonds", "50g"), ("ghee", "30g"), ("tomato", "150g"), ("onion", "100g")],
        },

        # --- AUTHENTIC THAI BREAKFASTS ---
        {
            "idMeal": "TH001",
            "strMeal": "Thai Jok (Velvety Rice Porridge with Pork & Egg)",
            "strCategory": "Breakfast",
            "strArea": "Thai",
            "strInstructions": "Slow-cook broken jasmine rice into a thick silky porridge with seasoned pork meatballs. Top with a poached egg, fresh ginger, and scallions.",
            "ingredients": [("rice", "200g"), ("pork", "300g"), ("egg", "150g"), ("soy sauce", "25g"), ("sesame oil", "15g"), ("ginger", "20g")],
        },
        {
            "idMeal": "TH002",
            "strMeal": "Kai Jeow (Thai Crispy Puffy Omelette over Rice)",
            "strCategory": "Breakfast",
            "strArea": "Thai",
            "strInstructions": "Whisk eggs with fish sauce and pour into hot oil so it puffs dramatically into a golden, lace-edged crispy omelette. Serve over steamed jasmine rice.",
            "ingredients": [("egg", "300g"), ("rice", "300g"), ("vegetable oil", "35g"), ("tomato", "100g"), ("fish sauce", "15g")],
        },
        {
            "idMeal": "TH003",
            "strMeal": "Khao Tom Goong (Thai Savory Rice Soup with Prawns)",
            "strCategory": "Breakfast",
            "strArea": "Thai",
            "strInstructions": "Simmer tender sweet prawns and cooked jasmine rice in a clear aromatic ginger and coriander broth. Garnish with golden crispy garlic.",
            "ingredients": [("prawns", "350g"), ("rice", "250g"), ("vegetable oil", "20g"), ("soy sauce", "20g"), ("onion", "80g")],
        },
        {
            "idMeal": "TH004",
            "strMeal": "Thai Sweet Banana Roti with Condensed Milk",
            "strCategory": "Breakfast",
            "strArea": "Thai",
            "strInstructions": "Stretch unleavened dough paper-thin around sliced bananas. Fry in butter until crisp and flaky, then drizzle generously with sweet condensed milk.",
            "ingredients": [("flour", "200g"), ("banana", "240g"), ("butter", "30g"), ("condensed milk", "80g"), ("egg", "100g")],
        },

        # --- AUTHENTIC MOROCCAN (Breakfast & Mains) ---
        {
            "idMeal": "MO001",
            "strMeal": "Moroccan Shakshuka with Merguez and Warm Flatbread",
            "strCategory": "Breakfast",
            "strArea": "Moroccan",
            "strInstructions": "Sear spicy lamb merguez sausage in olive oil with cumin, tomatoes, and bell peppers. Poach fresh eggs in the sauce and scoop with crusty bread.",
            "ingredients": [("lamb", "300g"), ("egg", "250g"), ("tomato", "300g"), ("bell pepper", "150g"), ("olive oil", "25g"), ("bread", "200g")],
        },
        {
            "idMeal": "MO002",
            "strMeal": "Moroccan Harcha Semolina Flatbread with Honey",
            "strCategory": "Breakfast",
            "strArea": "Moroccan",
            "strInstructions": "Pan-bake golden semolina flatbreads with pure butter and milk until crisp outside and crumbly inside. Drizzle with warm melted honey and butter.",
            "ingredients": [("flour", "250g"), ("butter", "40g"), ("milk", "200g"), ("sugar", "30g"), ("cheese", "80g")],
        },
        {
            "idMeal": "MO003",
            "strMeal": "Moroccan Lamb Tagine with Sweet Prunes and Almonds",
            "strCategory": "Lamb",
            "strArea": "Moroccan",
            "strInstructions": "Slow-simmer tender lamb shoulder cuts with ras el hanout, ginger, and saffron. Top with caramelized sweet prunes and toasted golden almonds.",
            "ingredients": [("lamb", "550g"), ("bread", "250g"), ("almonds", "60g"), ("sugar", "30g"), ("olive oil", "25g"), ("onion", "120g")],
        },
        {
            "idMeal": "MO004",
            "strMeal": "Moroccan Chicken Tagine with Preserved Lemon & Olives",
            "strCategory": "Chicken",
            "strArea": "Moroccan",
            "strInstructions": "Simmer chicken thighs with sweet onions, saffron, preserved lemon peel, and green olives until succulent and glazed. Serve with warm flatbread.",
            "ingredients": [("chicken thigh", "550g"), ("bread", "250g"), ("olive oil", "25g"), ("onion", "150g"), ("lemon", "50g")],
        },


        # --- MORE AUTHENTIC RUSSIAN HEARTY MAINS ---
        {
            "idMeal": "RU007",
            "strMeal": "Traditional Russian Beef Pelmeni Dumplings with Butter",
            "strCategory": "Beef",
            "strArea": "Russian",
            "strInstructions": "Boil thin dough pockets stuffed with minced beef, onions, and black pepper. Toss in foaming butter and fresh dill with cold sour cream.",
            "ingredients": [("minced beef", "500g"), ("flour", "250g"), ("butter", "35g"), ("sour cream", "80g"), ("onion", "100g"), ("egg", "60g")],
        },
        {
            "idMeal": "RU008",
            "strMeal": "Shashlik (Grilled Pork Skewers with Roasted Potatoes)",
            "strCategory": "Pork",
            "strArea": "Russian",
            "strInstructions": "Marinate cubed pork neck in mineral water, onion rings, and vinegar. Char-grill on skewers and serve with crispy roasted potatoes.",
            "ingredients": [("pork", "600g"), ("potato", "400g"), ("onion", "150g"), ("vegetable oil", "25g"), ("bread", "160g")],
        },
        {
            "idMeal": "RU009",
            "strMeal": "Russian Kotleti with Creamy Mashed Potatoes",
            "strCategory": "Beef",
            "strArea": "Russian",
            "strInstructions": "Pan-fry minced beef patties blended with soaked bread and onions until crusty. Serve over buttery mashed potatoes with pickles.",
            "ingredients": [("minced beef", "550g"), ("potato", "450g"), ("butter", "35g"), ("bread", "100g"), ("onion", "100g"), ("milk", "80g")],
        },
        {
            "idMeal": "RU010",
            "strMeal": "Baked Salmon in Sour Cream Sauce with Potatoes",
            "strCategory": "Seafood",
            "strArea": "Russian",
            "strInstructions": "Bake fresh salmon steaks smothered in thick sour cream, garlic, and fresh dill over tender boiled baby potatoes.",
            "ingredients": [("salmon", "550g"), ("sour cream", "150g"), ("potato", "400g"), ("butter", "25g"), ("onion", "80g")],
        },

        # --- MORE AUTHENTIC SAUDI ARABIAN MAINS ---
        {
            "idMeal": "SAU06",
            "strMeal": "Saudi Lamb Bukhari Rice with Chickpeas and Carrots",
            "strCategory": "Lamb",
            "strArea": "Saudi Arabian",
            "strInstructions": "Slow-braise spiced lamb cuts over basmati rice layered with sweet caramelized carrots, plump chickpeas, and roasted cumin.",
            "ingredients": [("lamb", "600g"), ("basmati rice", "400g"), ("chickpeas", "200g"), ("carrot", "200g"), ("vegetable oil", "30g"), ("onion", "120g")],
        },
        {
            "idMeal": "SAU07",
            "strMeal": "Saudi Saleeg (Creamy Broth Rice with Roast Chicken)",
            "strCategory": "Chicken",
            "strArea": "Saudi Arabian",
            "strInstructions": "Cook short-grain rice in rich chicken broth and milk until creamy like risotto. Top with crisp roast chicken and sizzling hot ghee.",
            "ingredients": [("chicken thigh", "600g"), ("rice", "350g"), ("milk", "250g"), ("ghee", "35g"), ("tomato", "150g")],
        },
        {
            "idMeal": "SAU08",
            "strMeal": "Saudi Beef Kofta in Tomato Gravy with Rice",
            "strCategory": "Beef",
            "strArea": "Saudi Arabian",
            "strInstructions": "Simmer spiced minced beef meatballs in an aromatic garlic-tomato reduction infused with coriander. Spoon over fluffy white rice.",
            "ingredients": [("minced beef", "550g"), ("rice", "350g"), ("tomato", "250g"), ("vegetable oil", "25g"), ("onion", "100g")],
        },
        {
            "idMeal": "SAU09",
            "strMeal": "Sayadieh (Spiced Brown Fish Rice with Crispy Onions)",
            "strCategory": "Seafood",
            "strArea": "Saudi Arabian",
            "strInstructions": "Pan-sear spiced white fish fillets and set over deeply browned onion rice infused with cumin, cinnamon, and toasted pine nuts.",
            "ingredients": [("fish", "550g"), ("basmati rice", "350g"), ("onion", "250g"), ("almonds", "40g"), ("olive oil", "30g")],
        },

        # --- MORE AUTHENTIC FILIPINO MAINS ---
        {
            "idMeal": "PH007",
            "strMeal": "Pork Sinigang Tamarind Broth with Jasmine Rice",
            "strCategory": "Pork",
            "strArea": "Filipino",
            "strInstructions": "Simmer tender pork belly cuts in a tangy tamarind broth with eggplant, radishes, and green beans. Ladle generously over hot rice.",
            "ingredients": [("pork", "600g"), ("rice", "350g"), ("eggplant", "200g"), ("green beans", "150g"), ("tomato", "150g"), ("onion", "100g")],
        },
        {
            "idMeal": "PH008",
            "strMeal": "Filipino Beef Caldereta with Rice",
            "strCategory": "Beef",
            "strArea": "Filipino",
            "strInstructions": "Slow-cook beef brisket cuts in rich spiced tomato sauce with potatoes, sweet red bell peppers, and melted cheese over rice.",
            "ingredients": [("beef", "550g"), ("potato", "250g"), ("rice", "350g"), ("bell pepper", "150g"), ("cheddar cheese", "60g"), ("vegetable oil", "25g")],
        },
        {
            "idMeal": "PH009",
            "strMeal": "Pancit Canton with Sliced Chicken and Veggies",
            "strCategory": "Chicken",
            "strArea": "Filipino",
            "strInstructions": "Stir-fry egg noodles with sliced chicken breast, shredded cabbage, carrots, and soy sauce until glistening and savory.",
            "ingredients": [("noodles", "350g"), ("chicken breast", "450g"), ("cabbage", "200g"), ("carrot", "150g"), ("soy sauce", "30g"), ("vegetable oil", "25g")],
        },
        {
            "idMeal": "PH010",
            "strMeal": "Bistek Tagalog (Filipino Beef Steak in Citrus Soy)",
            "strCategory": "Beef",
            "strArea": "Filipino",
            "strInstructions": "Marinate thin beef sirloin in lemon juice and soy sauce. Pan-sear and simmer with sweet sliced onion rings over steaming rice.",
            "ingredients": [("beef", "550g"), ("rice", "350g"), ("onion", "250g"), ("soy sauce", "35g"), ("lemon", "50g"), ("vegetable oil", "25g")],
        },

        # --- MORE AUTHENTIC MOROCCAN MAINS ---
        {
            "idMeal": "MO005",
            "strMeal": "Moroccan Beef Tagine with Sweet Dates and Almonds",
            "strCategory": "Beef",
            "strArea": "Moroccan",
            "strInstructions": "Slow-simmer tender beef cuts with warm cinnamon, ras el hanout, and sweet medjool dates. Garnish with toasted crunchy almonds and flatbread.",
            "ingredients": [("beef", "600g"), ("bread", "250g"), ("almonds", "60g"), ("sugar", "30g"), ("olive oil", "25g"), ("onion", "120g")],
        },
        {
            "idMeal": "MO006",
            "strMeal": "Moroccan Couscous with Seven Vegetables and Lamb",
            "strCategory": "Lamb",
            "strArea": "Moroccan",
            "strInstructions": "Steam light semolina couscous over a bubbling stew of lamb, carrots, zucchini, pumpkin, and sweet cabbage in saffron broth.",
            "ingredients": [("lamb", "550g"), ("flour", "300g"), ("carrot", "150g"), ("zucchini", "150g"), ("cabbage", "150g"), ("olive oil", "25g")],
        },
        {
            "idMeal": "MO007",
            "strMeal": "Chicken Pastilla (Sweet and Savory Filo Pie)",
            "strCategory": "Chicken",
            "strArea": "Moroccan",
            "strInstructions": "Layer shredded saffron chicken, spiced scrambled eggs, and crushed cinnamon-sugar almonds in crisp buttery filo pastry.",
            "ingredients": [("chicken thigh", "500g"), ("egg", "200g"), ("flour", "150g"), ("almonds", "80g"), ("butter", "35g"), ("sugar", "30g")],
        },
        {
            "idMeal": "MO008",
            "strMeal": "Moroccan Fish Chermoula Tagine with Potatoes",
            "strCategory": "Seafood",
            "strArea": "Moroccan",
            "strInstructions": "Bake fresh white fish steaks in zesty herb-coriander chermoula marinade over seasoned sliced potatoes and sweet bell peppers.",
            "ingredients": [("fish", "550g"), ("potato", "400g"), ("bell pepper", "150g"), ("tomato", "150g"), ("olive oil", "30g"), ("lemon", "40g")],
        },


        # --- AUTHENTIC PAN-ASIAN (Breakfast & Mains, Halal/Vegan/GF variety) ---
        {
            "idMeal": "AS001",
            "strMeal": "Savory Asian Chicken Congee with Soft Egg",
            "strCategory": "Breakfast",
            "strArea": "Asian",
            "strInstructions": "Simmer jasmine rice with poached chicken breast until thick and silky. Top with soft-boiled eggs, ginger slivers, and sesame oil.",
            "ingredients": [("rice", "250g"), ("chicken breast", "350g"), ("egg", "200g"), ("sesame oil", "20g"), ("ginger", "20g"), ("onion", "80g")],
        },
        {
            "idMeal": "AS002",
            "strMeal": "Asian Vegetable Omelette with Coconut Rice",
            "strCategory": "Breakfast",
            "strArea": "Asian",
            "strInstructions": "Whisk eggs with sliced scallions and mushrooms. Fry until golden and serve alongside fragrant coconut milk steamed rice.",
            "ingredients": [("egg", "300g"), ("rice", "300g"), ("coconut milk", "150g"), ("mushroom", "150g"), ("vegetable oil", "20g"), ("onion", "80g")],
        },
        {
            "idMeal": "AS003",
            "strMeal": "Coconut Rice Porridge with Banana and Peanuts",
            "strCategory": "Breakfast",
            "strArea": "Asian",
            "strInstructions": "Slow-cook jasmine rice in rich coconut milk until creamy. Top with sliced sweet bananas, roasted crushed peanuts, and maple syrup.",
            "ingredients": [("rice", "240g"), ("coconut milk", "350g"), ("banana", "240g"), ("peanuts", "60g"), ("maple syrup", "30g")],
        },
        {
            "idMeal": "AS004",
            "strMeal": "Pan-Asian Scallion Flatbread with Chickpea Curry",
            "strCategory": "Breakfast",
            "strArea": "Asian",
            "strInstructions": "Pan-fry crisp scallion-studded flatbreads in sesame oil. Serve warm with quick coconut-spiced chickpeas.",
            "ingredients": [("flour", "250g"), ("chickpeas", "300g"), ("coconut milk", "150g"), ("sesame oil", "25g"), ("onion", "100g")],
        },
        {
            "idMeal": "AS005",
            "strMeal": "Korean Beef Bulgogi Bowl with Rice",
            "strCategory": "Beef",
            "strArea": "Asian",
            "strInstructions": "Marinate thinly sliced beef steak in soy sauce, garlic, ginger, and sesame oil. Flash-sear and serve over steamed rice with carrots and spinach.",
            "ingredients": [("steak", "550g"), ("rice", "350g"), ("carrot", "150g"), ("spinach", "150g"), ("sesame oil", "25g"), ("soy sauce", "30g")],
        },
        {
            "idMeal": "AS006",
            "strMeal": "Indonesian Nasi Goreng Chicken Fried Rice",
            "strCategory": "Chicken",
            "strArea": "Asian",
            "strInstructions": "Stir-fry day-old rice with diced chicken thigh, sweet soy, shallots, and chili. Crown with a crisp fried egg.",
            "ingredients": [("chicken thigh", "500g"), ("rice", "400g"), ("egg", "200g"), ("vegetable oil", "30g"), ("soy sauce", "30g"), ("onion", "100g")],
        },
        {
            "idMeal": "AS007",
            "strMeal": "Asian Glazed Salmon with Rice Noodles and Broccoli",
            "strCategory": "Seafood",
            "strArea": "Asian",
            "strInstructions": "Pan-sear salmon fillets in sesame oil until crisp. Toss gluten-free rice noodles and steamed broccoli in garlic-ginger glaze.",
            "ingredients": [("salmon", "500g"), ("rice noodles", "350g"), ("broccoli", "200g"), ("sesame oil", "25g"), ("garlic", "20g")],
        },
        {
            "idMeal": "AS008",
            "strMeal": "Spicy Coconut Tofu and Chickpea Laksa",
            "strCategory": "Vegan",
            "strArea": "Asian",
            "strInstructions": "Simmer crispy tofu cubes and chickpeas in fragrant coconut curry broth with gluten-free rice noodles and crisp bean sprouts.",
            "ingredients": [("tofu", "400g"), ("chickpeas", "250g"), ("coconut milk", "300g"), ("rice noodles", "350g"), ("vegetable oil", "25g")],
        },
        {
            "idMeal": "AS009",
            "strMeal": "Pan-Asian Peanut Noodle Stir-Fry with Chicken",
            "strCategory": "Chicken",
            "strArea": "Asian",
            "strInstructions": "Toss noodles, seared chicken breast strips, bell peppers, and shredded cabbage in a rich roasted peanut and sesame sauce.",
            "ingredients": [("chicken breast", "500g"), ("noodles", "350g"), ("peanuts", "100g"), ("bell pepper", "150g"), ("cabbage", "150g"), ("sesame oil", "20g")],
        },
        {
            "idMeal": "AS010",
            "strMeal": "Garlic Butter Shrimp and Rice Noodle Bowl",
            "strCategory": "Seafood",
            "strArea": "Asian",
            "strInstructions": "Saute plump shrimp with garlic, ginger, and chilies. Serve over wok-tossed rice noodles with crisp bok choy.",
            "ingredients": [("shrimp", "500g"), ("rice noodles", "350g"), ("vegetable oil", "30g"), ("garlic", "25g"), ("cabbage", "150g")],
        },
        {
            "idMeal": "AS011",
            "strMeal": "Roasted Eggplant and Lentil Coconut Curry with Rice",
            "strCategory": "Vegan",
            "strArea": "Asian",
            "strInstructions": "Roast eggplant until tender, then simmer in creamy spiced coconut milk and red lentils. Spoon generously over hot steamed rice.",
            "ingredients": [("eggplant", "350g"), ("lentils", "300g"), ("coconut milk", "300g"), ("rice", "350g"), ("vegetable oil", "25g"), ("onion", "100g")],
        },

        # --- SLOVAKIA (Supplement to >= 11 with Breakfast & GF) ---
        {
            "idMeal": "SK001",
            "strMeal": "Slovak Prazenica (Creamy Herb Scrambled Eggs & Bread)",
            "strCategory": "Breakfast",
            "strArea": "Slovakia",
            "strInstructions": "Saute diced onions in butter, gently scramble farm eggs with milk and chives, and serve warm with crusty bread.",
            "ingredients": [("egg", "300g"), ("butter", "30g"), ("milk", "100g"), ("bread", "240g"), ("onion", "100g")],
        },
        {
            "idMeal": "SK002",
            "strMeal": "Slovak Potato Pancakes (Zemiakove Placky) with Sour Cream",
            "strCategory": "Breakfast",
            "strArea": "Slovakia",
            "strInstructions": "Grate raw potatoes, mix with egg, flour, garlic, and marjoram. Fry crispy golden pancakes and top with cold sour cream.",
            "ingredients": [("potato", "500g"), ("flour", "150g"), ("egg", "150g"), ("sour cream", "120g"), ("vegetable oil", "30g")],
        },
        {
            "idMeal": "SK003",
            "strMeal": "Slovak Sweet Quark Cheese Dumplings with Berries",
            "strCategory": "Breakfast",
            "strArea": "Slovakia",
            "strInstructions": "Boil tender soft cheese and semolina dumplings. Toss in browned butter and breadcrumbs and top with strawberries.",
            "ingredients": [("ricotta", "350g"), ("flour", "200g"), ("butter", "30g"), ("sugar", "30g"), ("strawberry", "150g")],
        },
        {
            "idMeal": "SK004",
            "strMeal": "Bryndzove Zemiaky (Potato Bake with Feta and Onions)",
            "strCategory": "Vegetarian",
            "strArea": "Slovakia",
            "strInstructions": "Layer sliced boiled potatoes with crumbled tangy sheep cheese, caramelized onions, and sour cream, then bake until bubbling.",
            "ingredients": [("potato", "600g"), ("feta cheese", "200g"), ("sour cream", "120g"), ("butter", "25g"), ("onion", "120g")],
        },
        {
            "idMeal": "SK005",
            "strMeal": "Slovak Chicken Paprikas with Mashed Potatoes",
            "strCategory": "Chicken",
            "strArea": "Slovakia",
            "strInstructions": "Simmer chicken thighs in sweet Hungarian paprika and sour cream gravy until velvety. Serve over buttery mashed potatoes.",
            "ingredients": [("chicken thigh", "550g"), ("potato", "450g"), ("sour cream", "120g"), ("butter", "25g"), ("onion", "120g")],
        },
        {
            "idMeal": "SK006",
            "strMeal": "Slovak Roasted Beef Goulash with Boiled Potatoes",
            "strCategory": "Beef",
            "strArea": "Slovakia",
            "strInstructions": "Slow-braise beef cubes with sweet onions, garlic, tomatoes, and caraway seeds until tender. Serve alongside parsley boiled potatoes.",
            "ingredients": [("beef", "550g"), ("potato", "450g"), ("onion", "150g"), ("tomato", "150g"), ("vegetable oil", "25g")],
        },
        {
            "idMeal": "SK007",
            "strMeal": "Slovak Cabbage & Bean Stew with Crusty Bread",
            "strCategory": "Vegan",
            "strArea": "Slovakia",
            "strInstructions": "Simmer shredded cabbage, hearty white beans, potatoes, and carrots in rich vegetable broth with smoked paprika.",
            "ingredients": [("beans", "400g"), ("cabbage", "300g"), ("potato", "300g"), ("bread", "200g"), ("vegetable oil", "25g")],
        },

        # --- KENYAN (Supplement to >= 11 with Breakfast & Hearty Mains) ---
        {
            "idMeal": "KE001",
            "strMeal": "Kenyan Uji (Spiced Millet & Cornmeal Porridge)",
            "strCategory": "Breakfast",
            "strArea": "Kenyan",
            "strInstructions": "Whisk fine cornmeal and milk until thick and velvety. Sweeten lightly and serve with warm sliced bananas.",
            "ingredients": [("cornmeal", "250g"), ("milk", "400g"), ("banana", "240g"), ("sugar", "30g"), ("butter", "20g")],
        },
        {
            "idMeal": "KE002",
            "strMeal": "Kenyan Rolexi Chapati & Masala Egg Omelette",
            "strCategory": "Breakfast",
            "strArea": "Kenyan",
            "strInstructions": "Cook flaky East African chapati flatbread and roll snugly around a spiced tomato-onion egg omelette.",
            "ingredients": [("whole wheat flour", "250g"), ("egg", "250g"), ("tomato", "120g"), ("onion", "80g"), ("vegetable oil", "30g")],
        },
        {
            "idMeal": "KE003",
            "strMeal": "Nyama Choma (Char-Grilled Kenyan Beef) with Ugali",
            "strCategory": "Beef",
            "strArea": "Kenyan",
            "strInstructions": "Char-grill seasoned ribeye beef cuts over open flame. Serve with firm white cornmeal ugali and fresh tomato kachumbari.",
            "ingredients": [("steak", "600g"), ("cornmeal", "300g"), ("tomato", "200g"), ("onion", "100g"), ("vegetable oil", "20g")],
        },
        {
            "idMeal": "KE004",
            "strMeal": "Kenyan Chicken Pilau Rice with Kachumbari",
            "strCategory": "Chicken",
            "strArea": "Kenyan",
            "strInstructions": "Simmer basmati rice and chicken thighs in toasted cumin, cardamom, and caramelized onions until fragrant and richly colored.",
            "ingredients": [("chicken thigh", "550g"), ("basmati rice", "380g"), ("onion", "150g"), ("tomato", "150g"), ("vegetable oil", "30g")],
        },
        {
            "idMeal": "KE005",
            "strMeal": "Githeri (Kenyan Maize and Kidney Bean Stew)",
            "strCategory": "Vegan",
            "strArea": "Kenyan",
            "strInstructions": "Stew tender kidney beans, sweet corn kernels, potatoes, and tomatoes with curry spices until thick and hearty.",
            "ingredients": [("kidney beans", "400g"), ("corn", "300g"), ("potato", "300g"), ("tomato", "200g"), ("vegetable oil", "30g")],
        },
        {
            "idMeal": "KE006",
            "strMeal": "Swahili Coconut Fish Curry with Basmati Rice",
            "strCategory": "Seafood",
            "strArea": "Kenyan",
            "strInstructions": "Simmer fresh fish fillets in turmeric-spiced coconut milk and tomato sauce until tender. Serve over fluffy basmati rice.",
            "ingredients": [("fish", "550g"), ("coconut milk", "250g"), ("basmati rice", "350g"), ("tomato", "150g"), ("vegetable oil", "20g")],
        },

        # --- MALAYSIAN (Supplement to >= 11 with Breakfast & Hearty Mains) ---
        {
            "idMeal": "MY001",
            "strMeal": "Malaysian Nasi Lemak Breakfast with Egg & Peanuts",
            "strCategory": "Breakfast",
            "strArea": "Malaysian",
            "strInstructions": "Steam fragrant jasmine rice with rich coconut milk and pandan. Serve with hard-boiled eggs, roasted peanuts, and crisp cucumber.",
            "ingredients": [("rice", "350g"), ("coconut milk", "250g"), ("egg", "200g"), ("peanuts", "80g"), ("cucumber", "120g")],
        },
        {
            "idMeal": "MY002",
            "strMeal": "Roti Canai Flatbread with Lentil Dhal",
            "strCategory": "Breakfast",
            "strArea": "Malaysian",
            "strInstructions": "Pan-fry flaky folded flatbreads in ghee until blistered. Serve hot with creamy spiced yellow lentil curry.",
            "ingredients": [("flour", "250g"), ("lentils", "300g"), ("ghee", "35g"), ("onion", "100g"), ("tomato", "100g")],
        },
        {
            "idMeal": "MY003",
            "strMeal": "Kaya Toast with Soft-Boiled Eggs",
            "strCategory": "Breakfast",
            "strArea": "Malaysian",
            "strInstructions": "Toast crisp white bread slices generously spread with butter and coconut jam, paired with velvety soft-boiled eggs.",
            "ingredients": [("bread", "240g"), ("egg", "250g"), ("butter", "35g"), ("coconut milk", "150g"), ("sugar", "30g")],
        },
        {
            "idMeal": "MY004",
            "strMeal": "Malaysian Chicken Satay with Peanut Sauce and Rice",
            "strCategory": "Chicken",
            "strArea": "Malaysian",
            "strInstructions": "Char-grill turmeric-marinated chicken skewers and serve with rich roasted peanut dipping sauce and pressed steamed rice.",
            "ingredients": [("chicken thigh", "550g"), ("peanuts", "120g"), ("rice", "350g"), ("coconut milk", "150g"), ("vegetable oil", "20g")],
        },
        {
            "idMeal": "MY005",
            "strMeal": "Malaysian Char Kway Teow with Prawns",
            "strCategory": "Seafood",
            "strArea": "Malaysian",
            "strInstructions": "High-heat wok-sear flat rice noodles with sweet prawns, egg, soy sauce, and crunchy bean sprouts until smoky.",
            "ingredients": [("rice noodles", "400g"), ("prawns", "400g"), ("egg", "150g"), ("soy sauce", "30g"), ("vegetable oil", "30g")],
        },
        {
            "idMeal": "MY006",
            "strMeal": "Vegan Coconut Vegetable Laksa with Tofu",
            "strCategory": "Vegan",
            "strArea": "Malaysian",
            "strInstructions": "Simmer crispy tofu puffs, broccoli, and green beans in fragrant creamy coconut curry soup over rice noodles.",
            "ingredients": [("tofu", "400g"), ("coconut milk", "300g"), ("rice noodles", "350g"), ("broccoli", "200g"), ("vegetable oil", "25g")],
        },

        # --- SYRIAN (Supplement to >= 11 with Breakfast & Hearty Mains) ---
        {
            "idMeal": "SY001",
            "strMeal": "Syrian Fatteh with Chickpeas, Yogurt and Pita",
            "strCategory": "Breakfast",
            "strArea": "Syrian",
            "strInstructions": "Layer toasted pita triangles with warm spiced chickpeas, creamy garlic yogurt, sizzling ghee, and toasted almonds.",
            "ingredients": [("chickpeas", "350g"), ("pita", "240g"), ("yogurt", "250g"), ("almonds", "50g"), ("butter", "25g")],
        },
        {
            "idMeal": "SY002",
            "strMeal": "Syrian Foul Mudammas with Tomatoes and Olive Oil",
            "strCategory": "Breakfast",
            "strArea": "Syrian",
            "strInstructions": "Mash warm slow-cooked beans with cumin and lemon, top with ripe diced tomatoes and olive oil, and scoop with warm pita.",
            "ingredients": [("beans", "400g"), ("pita", "240g"), ("tomato", "200g"), ("olive oil", "35g"), ("onion", "80g")],
        },
        {
            "idMeal": "SY003",
            "strMeal": "Syrian Cheese & Zaatar Manakish Flatbread",
            "strCategory": "Breakfast",
            "strArea": "Syrian",
            "strInstructions": "Bake soft flatbreads brushed generously with olive oil and topped with melted feta cheese and mozzarella.",
            "ingredients": [("flour", "250g"), ("mozzarella", "150g"), ("feta cheese", "100g"), ("olive oil", "30g")],
        },
        {
            "idMeal": "SY004",
            "strMeal": "Syrian Spiced Lamb Kebabs with Saffron Rice",
            "strCategory": "Lamb",
            "strArea": "Syrian",
            "strInstructions": "Char-grill seasoned minced lamb skewers infused with seven-spice blend. Serve over fluffy buttered basmati rice with roasted tomatoes.",
            "ingredients": [("lamb", "550g"), ("basmati rice", "350g"), ("tomato", "200g"), ("butter", "25g"), ("onion", "100g")],
        },
        {
            "idMeal": "SY005",
            "strMeal": "Syrian Chicken Shawarma Plate with Rice",
            "strCategory": "Chicken",
            "strArea": "Syrian",
            "strInstructions": "Roast spiced marinated chicken thighs until crisp on the edges. Serve over fragrant rice with creamy garlic yogurt and pita.",
            "ingredients": [("chicken thigh", "600g"), ("basmati rice", "350g"), ("yogurt", "150g"), ("pita", "160g"), ("olive oil", "25g")],
        },
        {
            "idMeal": "SY006",
            "strMeal": "Mujadara (Syrian Lentils, Rice & Crispy Onions)",
            "strCategory": "Vegan",
            "strArea": "Syrian",
            "strInstructions": "Cook brown lentils and basmati rice with fragrant cumin. Crown generously with deeply caramelized crispy fried onions.",
            "ingredients": [("lentils", "350g"), ("basmati rice", "350g"), ("onion", "300g"), ("olive oil", "35g")],
        },

        # --- CROATIAN (Supplement to >= 11) ---
        {
            "idMeal": "HR001",
            "strMeal": "Croatian Fritaja (Asparagus & Mushroom Omelette)",
            "strCategory": "Breakfast",
            "strArea": "Croatian",
            "strInstructions": "Saute tender asparagus and sliced mushrooms in olive oil, pour in farm eggs, and gently fold until creamy. Serve with bread.",
            "ingredients": [("egg", "300g"), ("asparagus", "150g"), ("mushroom", "150g"), ("olive oil", "25g"), ("bread", "240g")],
        },
        {
            "idMeal": "HR002",
            "strMeal": "Croatian Palacinke Crepes with Ricotta and Berries",
            "strCategory": "Breakfast",
            "strArea": "Croatian",
            "strInstructions": "Fry thin delicate crepes in butter. Roll with sweetened creamy ricotta cheese and warm strawberry compote.",
            "ingredients": [("flour", "200g"), ("milk", "250g"), ("egg", "150g"), ("ricotta", "200g"), ("strawberry", "150g"), ("sugar", "25g")],
        },
        {
            "idMeal": "HR003",
            "strMeal": "Dalmatian Peka Beef and Roasted Potatoes",
            "strCategory": "Beef",
            "strArea": "Croatian",
            "strInstructions": "Slow-roast beef cuts with potatoes, carrots, and olive oil until tender and infused with savory meat juices.",
            "ingredients": [("beef", "550g"), ("potato", "450g"), ("carrot", "150g"), ("olive oil", "30g"), ("onion", "100g")],
        },
        {
            "idMeal": "HR004",
            "strMeal": "Croatian Grilled Fish with Swiss Chard & Potatoes",
            "strCategory": "Seafood",
            "strArea": "Croatian",
            "strInstructions": "Grill fresh Adriatic fish fillets and serve over boiled potatoes and tender leafy spinach tossed in generous olive oil and garlic.",
            "ingredients": [("fish", "550g"), ("potato", "450g"), ("spinach", "250g"), ("olive oil", "35g"), ("garlic", "20g")],
        },

        # --- EGYPTIAN (Supplement to >= 11) ---
        {
            "idMeal": "EG001",
            "strMeal": "Egyptian Ful Medames & Boiled Egg Breakfast",
            "strCategory": "Breakfast",
            "strArea": "Egyptian",
            "strInstructions": "Mash simmered beans with olive oil, cumin, and lemon. Serve with halved hard-boiled eggs and warm baladi pita bread.",
            "ingredients": [("beans", "400g"), ("egg", "200g"), ("pita", "240g"), ("olive oil", "30g"), ("tomato", "120g")],
        },
        {
            "idMeal": "EG002",
            "strMeal": "Egyptian Shakshuka with Bell Peppers and Pita",
            "strCategory": "Breakfast",
            "strArea": "Egyptian",
            "strInstructions": "Simmer diced onions, bell peppers, and spiced tomatoes in olive oil. Poach whole eggs in the sauce and dip with warm pita.",
            "ingredients": [("egg", "300g"), ("tomato", "300g"), ("bell pepper", "150g"), ("pita", "240g"), ("olive oil", "25g")],
        },
        {
            "idMeal": "EG003",
            "strMeal": "Egyptian Hawawshi (Crisp Spiced Beef Stuffed Pita)",
            "strCategory": "Beef",
            "strArea": "Egyptian",
            "strInstructions": "Stuff pita loaves with cumin-spiced minced beef, onions, and peppers. Brush with butter and bake until crispy and juicy.",
            "ingredients": [("minced beef", "550g"), ("pita", "300g"), ("onion", "150g"), ("bell pepper", "100g"), ("butter", "25g")],
        },
        {
            "idMeal": "EG004",
            "strMeal": "Egyptian Molokhia Roasted Chicken with Vermicelli Rice",
            "strCategory": "Chicken",
            "strArea": "Egyptian",
            "strInstructions": "Roast spiced chicken thighs and serve alongside fragrant butter-toasted noodle rice and garlic-coriander greens soup.",
            "ingredients": [("chicken thigh", "550g"), ("rice", "350g"), ("spinach", "200g"), ("butter", "30g"), ("garlic", "25g")],
        },

        # --- TUNISIAN (Supplement to >= 11) ---
        {
            "idMeal": "TN001",
            "strMeal": "Tunisian Ojja (Harissa Tomato & Egg Skillet)",
            "strCategory": "Breakfast",
            "strArea": "Tunisian",
            "strInstructions": "Simmer harissa, caraway, ripe tomatoes, and sweet peppers in Tunisian olive oil. Poach fresh eggs directly in the pan.",
            "ingredients": [("egg", "300g"), ("tomato", "300g"), ("bell pepper", "150g"), ("olive oil", "30g"), ("bread", "240g")],
        },
        {
            "idMeal": "TN002",
            "strMeal": "Tunisian Lablabi Chickpea and Egg Breakfast Soup",
            "strCategory": "Breakfast",
            "strArea": "Tunisian",
            "strInstructions": "Simmer plump chickpeas in a cumin-garlic broth. Pour over torn crusty bread and top with a soft-poached egg and olive oil.",
            "ingredients": [("chickpeas", "400g"), ("bread", "240g"), ("egg", "200g"), ("olive oil", "30g"), ("garlic", "20g")],
        },
        {
            "idMeal": "TN003",
            "strMeal": "Tunisian Couscous with Spiced Lamb and Chickpeas",
            "strCategory": "Lamb",
            "strArea": "Tunisian",
            "strInstructions": "Steam fine couscous over a rich tomato-harissa stew of tender lamb, carrots, zucchini, and chickpeas.",
            "ingredients": [("lamb", "550g"), ("flour", "300g"), ("chickpeas", "200g"), ("carrot", "150g"), ("tomato", "200g"), ("olive oil", "25g")],
        },
        {
            "idMeal": "TN004",
            "strMeal": "Tunisian Grilled Tuna and Potato Salad Bowl",
            "strCategory": "Seafood",
            "strArea": "Tunisian",
            "strInstructions": "Sear fresh tuna steaks and serve over roasted potatoes, boiled eggs, crisp tomatoes, and capers in lemon olive oil.",
            "ingredients": [("tuna", "500g"), ("potato", "400g"), ("egg", "150g"), ("tomato", "200g"), ("olive oil", "30g")],
        },

        # --- UKRAINIAN (Supplement to >= 11) ---
        {
            "idMeal": "UA001",
            "strMeal": "Ukrainian Syrniki Cheese Pancakes with Berry Jam",
            "strCategory": "Breakfast",
            "strArea": "Ukrainian",
            "strInstructions": "Pan-fry plump sweetened farmer cheese pancakes in butter until golden brown. Serve with cool sour cream and fresh berries.",
            "ingredients": [("ricotta", "350g"), ("flour", "150g"), ("egg", "150g"), ("butter", "30g"), ("sour cream", "100g"), ("strawberry", "120g")],
        },
        {
            "idMeal": "UA002",
            "strMeal": "Ukrainian Nalisniki Crepes with Sweet Ricotta",
            "strCategory": "Breakfast",
            "strArea": "Ukrainian",
            "strInstructions": "Bake thin delicate milk crepes, roll tightly around vanilla-sweetened ricotta cheese, and warm gently in melted butter.",
            "ingredients": [("flour", "200g"), ("milk", "250g"), ("egg", "150g"), ("ricotta", "250g"), ("butter", "30g"), ("sugar", "30g")],
        },
        {
            "idMeal": "UA003",
            "strMeal": "Ukrainian Potato Varenyky Dumplings with Caramelized Onions",
            "strCategory": "Vegetarian",
            "strArea": "Ukrainian",
            "strInstructions": "Boil soft dough pockets filled with velvety cheddar mashed potatoes. Toss in golden butter-fried onions and serve with sour cream.",
            "ingredients": [("flour", "280g"), ("potato", "450g"), ("onion", "150g"), ("butter", "35g"), ("sour cream", "100g"), ("cheddar cheese", "80g")],
        },
        {
            "idMeal": "UA004",
            "strMeal": "Ukrainian Roast Pork & Garlic Roasted Potatoes",
            "strCategory": "Pork",
            "strArea": "Ukrainian",
            "strInstructions": "Slow-roast garlic-crusted pork cuts alongside rosemary potato halves until golden and tender.",
            "ingredients": [("pork", "550g"), ("potato", "450g"), ("onion", "120g"), ("vegetable oil", "25g"), ("garlic", "20g")],
        },
        {
            "idMeal": "UA005",
            "strMeal": "Ukrainian Chicken Cutlets with Buckwheat & Sour Cream",
            "strCategory": "Chicken",
            "strArea": "Ukrainian",
            "strInstructions": "Pan-fry juicy minced chicken patties in butter. Serve over warm toasted grain porridge with mushrooms and sour cream.",
            "ingredients": [("chicken breast", "550g"), ("rice", "300g"), ("mushroom", "150g"), ("butter", "30g"), ("sour cream", "100g")],
        },

        # --- URUGUAYAN (Supplement to >= 11) ---
        {
            "idMeal": "UY001",
            "strMeal": "Uruguayan Revuelto Gramajo Breakfast Skillet",
            "strCategory": "Breakfast",
            "strArea": "Uruguayan",
            "strInstructions": "Crisp thin matchstick potatoes in butter and toss with cured ham, sweet peas, and soft-scrambled eggs with warm bread.",
            "ingredients": [("potato", "350g"), ("egg", "250g"), ("ham", "120g"), ("butter", "25g"), ("bread", "200g")],
        },
        {
            "idMeal": "UY002",
            "strMeal": "Uruguayan Tortilla de Papas with Melted Cheese",
            "strCategory": "Breakfast",
            "strArea": "Uruguayan",
            "strInstructions": "Slow-cook sliced potatoes and onions in olive oil, fold into whisked eggs and melted mozzarella, and bake golden.",
            "ingredients": [("potato", "400g"), ("egg", "300g"), ("mozzarella", "100g"), ("onion", "100g"), ("olive oil", "30g")],
        },
        {
            "idMeal": "UY003",
            "strMeal": "Asado de Tira (Uruguayan Grilled Beef Ribs & Potatoes)",
            "strCategory": "Beef",
            "strArea": "Uruguayan",
            "strInstructions": "Char-grill succulent beef steak cuts with coarse sea salt and garlic chimichurri. Serve with roasted potatoes and tomato salad.",
            "ingredients": [("steak", "600g"), ("potato", "400g"), ("tomato", "200g"), ("olive oil", "30g")],
        },
        {
            "idMeal": "UY004",
            "strMeal": "Chivito Uruguayo Steak & Egg Sandwich",
            "strCategory": "Beef",
            "strArea": "Uruguayan",
            "strInstructions": "Layer grilled thin beef steak, melted mozzarella, crisp bacon, fried egg, and fresh tomatoes inside toasted soft rolls.",
            "ingredients": [("steak", "450g"), ("bread", "250g"), ("mozzarella", "100g"), ("egg", "150g"), ("tomato", "120g")],
        },
        {
            "idMeal": "UY005",
            "strMeal": "Uruguayan Lentil & Vegetable Cazuela Stew",
            "strCategory": "Vegan",
            "strArea": "Uruguayan",
            "strInstructions": "Slow-simmer brown lentils with chunks of pumpkin, potatoes, carrots, and sweet paprika in olive oil.",
            "ingredients": [("lentils", "350g"), ("potato", "350g"), ("carrot", "200g"), ("tomato", "200g"), ("olive oil", "30g"), ("bread", "160g")],
        },

        # --- IRISH (Supplement to >= 11) ---
        {
            "idMeal": "IE001",
            "strMeal": "Full Irish Breakfast with Soda Bread & Eggs",
            "strCategory": "Breakfast",
            "strArea": "Irish",
            "strInstructions": "Pan-fry smoky bacon, pork sausages, mushrooms, and halved tomatoes in butter alongside fried eggs and toasted soda bread.",
            "ingredients": [("egg", "250g"), ("sausage", "200g"), ("bacon", "100g"), ("bread", "240g"), ("tomato", "150g"), ("butter", "20g")],
        },
        {
            "idMeal": "IE002",
            "strMeal": "Irish Creamy Steel-Cut Oats with Maple & Berries",
            "strCategory": "Breakfast",
            "strArea": "Irish",
            "strInstructions": "Slow-simmer hearty Irish oats in milk with pure butter until creamy. Top with blueberries and pure maple syrup.",
            "ingredients": [("oats", "240g"), ("milk", "500g"), ("butter", "20g"), ("blueberry", "150g"), ("maple syrup", "40g")],
        },
        {
            "idMeal": "IE003",
            "strMeal": "Irish Boxty Potato Pancakes with Smoked Salmon",
            "strCategory": "Breakfast",
            "strArea": "Irish",
            "strInstructions": "Griddle crisp traditional Irish potato pancakes in butter. Top with sour cream and silky sliced salmon.",
            "ingredients": [("potato", "450g"), ("flour", "150g"), ("salmon", "250g"), ("sour cream", "100g"), ("butter", "25g")],
        },
        {
            "idMeal": "IE004",
            "strMeal": "Roast Irish Chicken with Colcannon Mashed Potatoes",
            "strCategory": "Chicken",
            "strArea": "Irish",
            "strInstructions": "Roast herb-rubbed chicken thighs and serve over rich buttery mashed potatoes folded with tender green cabbage and scallions.",
            "ingredients": [("chicken thigh", "550g"), ("potato", "450g"), ("cabbage", "200g"), ("butter", "35g"), ("milk", "100g")],
        },
        {
            "idMeal": "IE005",
            "strMeal": "Vegetarian Irish Colcannon & Bean Skillet",
            "strCategory": "Vegan",
            "strArea": "Irish",
            "strInstructions": "Mash boiled potatoes with olive oil and sauteed sweet cabbage, then top with rich tomato-braised hearty white beans.",
            "ingredients": [("potato", "500g"), ("beans", "350g"), ("cabbage", "250g"), ("olive oil", "30g"), ("tomato", "150g")],
        },

        # --- PORTUGUESE (Supplement to >= 11) ---
        {
            "idMeal": "PT001",
            "strMeal": "Portuguese Torrada Buttered Toast & Scrambled Eggs",
            "strCategory": "Breakfast",
            "strArea": "Portuguese",
            "strInstructions": "Toast thick crusty Portuguese bread brushed with pure butter and serve alongside creamy herb scrambled eggs and tomatoes.",
            "ingredients": [("bread", "260g"), ("egg", "250g"), ("butter", "35g"), ("tomato", "150g")],
        },
        {
            "idMeal": "PT002",
            "strMeal": "Portuguese Caldo Verde & Egg Breakfast Bowl",
            "strCategory": "Breakfast",
            "strArea": "Portuguese",
            "strInstructions": "Simmer mashed potatoes and shredded greens in garlic olive oil, top with a poached egg and crusty bread.",
            "ingredients": [("potato", "400g"), ("cabbage", "200g"), ("egg", "200g"), ("olive oil", "30g"), ("bread", "200g")],
        },
        {
            "idMeal": "PT003",
            "strMeal": "Bacalhau a Bras (Portuguese Cod, Potatoes & Egg)",
            "strCategory": "Seafood",
            "strArea": "Portuguese",
            "strInstructions": "Saute flaked cod with sweet onions and crisp matchstick potatoes in olive oil, then gently fold in beaten farm eggs.",
            "ingredients": [("cod", "500g"), ("potato", "450g"), ("egg", "200g"), ("onion", "150g"), ("olive oil", "35g")],
        },
        {
            "idMeal": "PT004",
            "strMeal": "Portuguese Peri-Peri Chicken with Saffron Rice",
            "strCategory": "Chicken",
            "strArea": "Portuguese",
            "strInstructions": "Roast chili-lemon marinated chicken thighs until crisp and charred. Serve over fragrant yellow rice and roasted peppers.",
            "ingredients": [("chicken thigh", "600g"), ("rice", "350g"), ("bell pepper", "200g"), ("olive oil", "25g"), ("lemon", "40g")],
        },

        # --- VENEZUELA (Supplement to >= 11) ---
        {
            "idMeal": "VE001",
            "strMeal": "Venezuelan Perico (Scrambled Eggs) with Warm Arepas",
            "strCategory": "Breakfast",
            "strArea": "Venezuela",
            "strInstructions": "Bake crisp cornmeal arepas and stuff generously with juicy tomato-onion scrambled eggs and melted cheddar cheese.",
            "ingredients": [("cornmeal", "260g"), ("egg", "300g"), ("tomato", "150g"), ("onion", "100g"), ("cheddar cheese", "80g"), ("butter", "20g")],
        },
        {
            "idMeal": "VE002",
            "strMeal": "Venezuelan Reina Pepiada Chicken Avocado Arepas",
            "strCategory": "Chicken",
            "strArea": "Venezuela",
            "strInstructions": "Stuff warm crisp cornmeal arepas with shredded poached chicken breast folded into creamy mashed avocado and herbs.",
            "ingredients": [("cornmeal", "260g"), ("chicken breast", "450g"), ("avocado", "250g"), ("onion", "80g"), ("olive oil", "20g")],
        },
        {
            "idMeal": "VE003",
            "strMeal": "Pabellon Criollo (Venezuelan Shredded Beef, Black Beans & Rice)",
            "strCategory": "Beef",
            "strArea": "Venezuela",
            "strInstructions": "Slow-simmer shredded beef in spiced tomato sofrito. Serve alongside cumin-scented black beans and fluffy white rice.",
            "ingredients": [("beef", "500g"), ("black beans", "350g"), ("rice", "350g"), ("tomato", "150g"), ("vegetable oil", "25g")],
        },

        # --- ALGERIAN & ARGENTINA & NORWAY BREAKFASTS ---
        {
            "idMeal": "DZ001",
            "strMeal": "Algerian Shakshuka with Chickpeas and Warm Bread",
            "strCategory": "Breakfast",
            "strArea": "Algerian",
            "strInstructions": "Poach eggs in a cumin-garlic tomato and chickpea stew. Serve hot with crusty bread and olive oil.",
            "ingredients": [("egg", "250g"), ("chickpeas", "300g"), ("tomato", "250g"), ("olive oil", "25g"), ("bread", "240g")],
        },
        {
            "idMeal": "DZ002",
            "strMeal": "Algerian Msemen Flatbread with Honey & Butter",
            "strCategory": "Breakfast",
            "strArea": "Algerian",
            "strInstructions": "Griddle flaky layered square flatbreads with butter and drizzle generously with warm honey alongside hard-boiled eggs.",
            "ingredients": [("flour", "260g"), ("butter", "35g"), ("sugar", "30g"), ("egg", "200g"), ("olive oil", "20g")],
        },
        {
            "idMeal": "AR001",
            "strMeal": "Argentinian Medialunas & Scrambled Eggs Breakfast",
            "strCategory": "Breakfast",
            "strArea": "Argentina",
            "strInstructions": "Bake sweet buttery crescent rolls and serve alongside creamy scrambled farm eggs and fresh sliced tomatoes.",
            "ingredients": [("flour", "250g"), ("butter", "40g"), ("egg", "250g"), ("milk", "150g"), ("sugar", "30g"), ("tomato", "120g")],
        },
        {
            "idMeal": "AR002",
            "strMeal": "Argentinian Steak & Chimichurri Eggs Breakfast",
            "strCategory": "Breakfast",
            "strArea": "Argentina",
            "strInstructions": "Pan-sear thin breakfast steak strips with crispy fried eggs and herb chimichurri over toasted crusty bread.",
            "ingredients": [("steak", "350g"), ("egg", "200g"), ("bread", "240g"), ("olive oil", "25g")],
        },
        {
            "idMeal": "NO001",
            "strMeal": "Norwegian Smoked Salmon & Scrambled Eggs on Rye",
            "strCategory": "Breakfast",
            "strArea": "Norway",
            "strInstructions": "Top toasted whole-grain bread with creamy dill-infused scrambled eggs and silky slices of Nordic salmon.",
            "ingredients": [("salmon", "300g"), ("egg", "250g"), ("bread", "240g"), ("butter", "25g"), ("milk", "60g")],
        },
        {
            "idMeal": "NO002",
            "strMeal": "NorwegianHavregrynsgrot (Warm Creamy Oat Porridge)",
            "strCategory": "Breakfast",
            "strArea": "Norway",
            "strInstructions": "Simmer rolled oats in whole milk until silky. Serve hot with melted butter, cinnamon sugar, and blueberries.",
            "ingredients": [("oats", "240g"), ("milk", "500g"), ("butter", "25g"), ("sugar", "25g"), ("blueberry", "150g")],
        },


        # --- HEARTY BOOST FOR TIGHT CUISINES & HIGH-CALORIE VEGAN ASIAN ---
        {
            "idMeal": "AS012",
            "strMeal": "Hearty Peanut Tofu & Coconut Rice Bowl",
            "strCategory": "Vegan",
            "strArea": "Asian",
            "strInstructions": "Pan-fry crispy tofu cubes and toss in rich creamy peanut-sesame glaze. Serve generously over coconut steamed jasmine rice.",
            "ingredients": [("tofu", "450g"), ("peanuts", "120g"), ("rice", "450g"), ("coconut milk", "300g"), ("sesame oil", "30g"), ("broccoli", "200g")],
        },
        {
            "idMeal": "AS013",
            "strMeal": "Vietnamese Sticky Coconut Rice with Mango & Peanuts",
            "strCategory": "Breakfast",
            "strArea": "Asian",
            "strInstructions": "Steam sweet glutinous rice in rich coconut milk until glossy and fragrant. Top with ripe mango slices and crushed roasted peanuts.",
            "ingredients": [("rice", "400g"), ("coconut milk", "350g"), ("mango", "300g"), ("peanuts", "100g"), ("sugar", "30g")],
        },
        {
            "idMeal": "HR005",
            "strMeal": "Croatian Zagorski Strukli Baked Cheese Pastry",
            "strCategory": "Breakfast",
            "strArea": "Croatian",
            "strInstructions": "Stretch tender pastry dough around a rich cottage cheese and sour cream filling, drench in cream and butter, and bake until bubbling gold.",
            "ingredients": [("flour", "280g"), ("ricotta", "400g"), ("sour cream", "200g"), ("butter", "45g"), ("egg", "150g")],
        },
        {
            "idMeal": "HR006",
            "strMeal": "Croatian Sarma Stuffed Cabbage Rolls with Mash",
            "strCategory": "Beef",
            "strArea": "Croatian",
            "strInstructions": "Simmer sour cabbage rolls stuffed with seasoned minced beef, pork, and rice in smoky tomato broth. Serve with buttery mashed potatoes.",
            "ingredients": [("minced beef", "550g"), ("rice", "250g"), ("cabbage", "300g"), ("potato", "450g"), ("butter", "35g"), ("tomato", "200g")],
        },
        {
            "idMeal": "HR007",
            "strMeal": "Croatian Pasta Fagioli (Pasta and Bean Stew)",
            "strCategory": "Vegan",
            "strArea": "Croatian",
            "strInstructions": "Slow-simmer creamy white beans with short pasta tubes, sweet onions, carrots, and olive oil into a thick comforting Adriatic stew.",
            "ingredients": [("beans", "450g"), ("pasta", "350g"), ("olive oil", "35g"), ("tomato", "200g"), ("onion", "120g"), ("carrot", "150g")],
        },
        {
            "idMeal": "DZ003",
            "strMeal": "Algerian Couscous with Lamb, Chickpeas & Butter",
            "strCategory": "Lamb",
            "strArea": "Algerian",
            "strInstructions": "Steam fluffy semolina couscous thrice with pure butter and ladle over tender spiced lamb shank, chickpeas, carrots, and zucchini.",
            "ingredients": [("lamb", "600g"), ("flour", "350g"), ("chickpeas", "250g"), ("butter", "35g"), ("carrot", "150g"), ("zucchini", "150g")],
        },
        {
            "idMeal": "DZ004",
            "strMeal": "Algerian Rechta Chicken & Noodles in Saffron Broth",
            "strCategory": "Chicken",
            "strArea": "Algerian",
            "strInstructions": "Simmer chicken thighs with chickpeas, turnips, and cinnamon in aromatic broth. Pour generously over delicate ribbon noodles.",
            "ingredients": [("chicken thigh", "600g"), ("noodles", "380g"), ("chickpeas", "200g"), ("butter", "30g"), ("onion", "150g")],
        },
        {
            "idMeal": "EG005",
            "strMeal": "Egyptian Koshari (Hearty Rice, Lentils & Pasta)",
            "strCategory": "Vegan",
            "strArea": "Egyptian",
            "strInstructions": "Layer seasoned rice, brown lentils, macaroni pasta, and chickpeas. Top generously with spiced garlic-tomato sauce and crispy onions.",
            "ingredients": [("rice", "350g"), ("lentils", "300g"), ("pasta", "250g"), ("chickpeas", "200g"), ("tomato", "250g"), ("vegetable oil", "35g"), ("onion", "200g")],
        },
        {
            "idMeal": "EG006",
            "strMeal": "Egyptian Macarona Bechamel with Spiced Beef",
            "strCategory": "Beef",
            "strArea": "Egyptian",
            "strInstructions": "Layer penne pasta with cinnamon-spiced minced beef and onions. Blanketed in rich buttery milk bechamel and mozzarella, baked golden.",
            "ingredients": [("pasta", "400g"), ("minced beef", "550g"), ("milk", "300g"), ("butter", "40g"), ("mozzarella", "100g"), ("flour", "50g")],
        },
        {
            "idMeal": "KE007",
            "strMeal": "Kenyan Beef Wet Fry with Creamy Coconut Rice",
            "strCategory": "Beef",
            "strArea": "Kenyan",
            "strInstructions": "Pan-fry tender beef cubes in caramelized onions, sweet bell peppers, and tomatoes until saucy. Serve over rich coconut basmati rice.",
            "ingredients": [("beef", "600g"), ("basmati rice", "400g"), ("coconut milk", "250g"), ("tomato", "200g"), ("bell pepper", "150g"), ("vegetable oil", "30g")],
        },
        {
            "idMeal": "KE008",
            "strMeal": "Kenyan Mukimo & Spiced Beef Stew",
            "strCategory": "Beef",
            "strArea": "Kenyan",
            "strInstructions": "Mash boiled potatoes with sweet green peas, sweet corn, and spinach. Serve hot beside a hearty tomato-beef stew.",
            "ingredients": [("beef", "550g"), ("potato", "500g"), ("peas", "200g"), ("corn", "150g"), ("spinach", "150g"), ("vegetable oil", "30g")],
        },
        {
            "idMeal": "PT005",
            "strMeal": "Portuguese Arroz de Pato / Chicken Rice Bake",
            "strCategory": "Chicken",
            "strArea": "Portuguese",
            "strInstructions": "Bake tender shredded roasted chicken folded into saffron-garlic rice with smoky sausage slices and olive oil until crispy on top.",
            "ingredients": [("chicken thigh", "600g"), ("rice", "400g"), ("sausage", "150g"), ("olive oil", "30g"), ("onion", "120g")],
        },
        {
            "idMeal": "PT006",
            "strMeal": "Portuguese Carne de Porco a Alentejana",
            "strCategory": "Pork",
            "strArea": "Portuguese",
            "strInstructions": "Simmer paprika-marinated pork cubes with crispy cubed potatoes and tender clams/prawns in garlic olive oil.",
            "ingredients": [("pork", "600g"), ("potato", "500g"), ("olive oil", "35g"), ("bell pepper", "150g"), ("garlic", "20g")],
        },
        {
            "idMeal": "SK008",
            "strMeal": "Slovak Halusky with Crispy Bacon & Cheddar",
            "strCategory": "Pork",
            "strArea": "Slovakia",
            "strInstructions": "Boil rustic potato dumplings and toss in smoky rendered bacon, creamy feta cheese, and melted cheddar.",
            "ingredients": [("potato", "500g"), ("flour", "280g"), ("feta cheese", "180g"), ("bacon", "150g"), ("cheddar cheese", "80g")],
        },
        {
            "idMeal": "SK009",
            "strMeal": "Slovak Breaded Chicken Schnitzel & Potato Salad",
            "strCategory": "Chicken",
            "strArea": "Slovakia",
            "strInstructions": "Pan-fry golden crisp breaded chicken breast cutlets and serve with rich creamy sour cream potato-carrot salad.",
            "ingredients": [("chicken breast", "550g"), ("breadcrumbs", "140g"), ("egg", "100g"), ("potato", "500g"), ("sour cream", "120g"), ("vegetable oil", "35g")],
        },
        {
            "idMeal": "SY007",
            "strMeal": "Syrian Kibbeh Bil Sanieh Baked Lamb & Bulgur",
            "strCategory": "Lamb",
            "strArea": "Syrian",
            "strInstructions": "Layer seasoned ground lamb and toasted walnuts between savory grain shells, score with butter and olive oil, and bake crisp.",
            "ingredients": [("lamb", "600g"), ("flour", "250g"), ("walnuts", "100g"), ("butter", "35g"), ("olive oil", "25g"), ("onion", "150g")],
        },
        {
            "idMeal": "SY008",
            "strMeal": "Syrian Shish Barak Dumplings in Warm Yogurt Sauce",
            "strCategory": "Beef",
            "strArea": "Syrian",
            "strInstructions": "Simmer tender beef-stuffed dough dumplings in velvety garlic-mint cooked yogurt sauce alongside fragrant buttered rice.",
            "ingredients": [("minced beef", "450g"), ("flour", "260g"), ("yogurt", "400g"), ("rice", "300g"), ("butter", "30g")],
        },
        {
            "idMeal": "UA006",
            "strMeal": "Ukrainian Banush Cornmeal Polenta with Bacon & Feta",
            "strCategory": "Breakfast",
            "strArea": "Ukrainian",
            "strInstructions": "Simmer yellow cornmeal in heavy cream and sour cream until velvety. Top with crispy fried bacon and salty feta cheese.",
            "ingredients": [("cornmeal", "280g"), ("sour cream", "150g"), ("cream", "150g"), ("bacon", "120g"), ("feta cheese", "120g")],
        },
        {
            "idMeal": "UA007",
            "strMeal": "Ukrainian Beef Zrazy Stuffed with Mushrooms & Rice",
            "strCategory": "Beef",
            "strArea": "Ukrainian",
            "strInstructions": "Pan-sear mashed potato and minced beef patties stuffed with butter-sauteed mushrooms and onions. Serve with sour cream.",
            "ingredients": [("minced beef", "550g"), ("potato", "450g"), ("mushroom", "200g"), ("butter", "35g"), ("sour cream", "100g")],
        },


        # --- HEARTY VIETNAMESE VEGAN (Breakfast & Mains) ---
        {
            "idMeal": "VN001",
            "strMeal": "Vietnamese Crispy Tofu Banh Mi with Avocado",
            "strCategory": "Breakfast",
            "strArea": "Vietnamese",
            "strInstructions": "Crisp sliced tofu in vegetable oil with soy glaze. Layer inside crusty baguettes with creamy sliced avocado, pickled carrots, and cilantro.",
            "ingredients": [("tofu", "350g"), ("bread", "280g"), ("avocado", "200g"), ("carrot", "150g"), ("vegetable oil", "25g")],
        },
        {
            "idMeal": "VN002",
            "strMeal": "Vietnamese Coconut Peanut Lemongrass Tofu Curry with Rice",
            "strCategory": "Vegan",
            "strArea": "Vietnamese",
            "strInstructions": "Simmer golden seared tofu with lemongrass, carrots, potatoes, and crushed roasted peanuts in creamy coconut curry over jasmine rice.",
            "ingredients": [("tofu", "400g"), ("coconut milk", "300g"), ("rice", "400g"), ("peanuts", "100g"), ("potato", "250g"), ("vegetable oil", "25g")],
        },
        {
            "idMeal": "VN003",
            "strMeal": "Vietnamese Bun Chay Crispy Tofu Noodle Bowl",
            "strCategory": "Vegan",
            "strArea": "Vietnamese",
            "strInstructions": "Toss tender rice vermicelli noodles with crisp lemongrass tofu, cucumber, shredded carrots, crunchy peanuts, and sesame dressing.",
            "ingredients": [("tofu", "400g"), ("rice noodles", "400g"), ("peanuts", "120g"), ("cucumber", "150g"), ("carrot", "150g"), ("sesame oil", "30g")],
        },


        {
            "idMeal": "VN004",
            "strMeal": "Vietnamese Caramelized Tofu & Mushroom Claypot Rice",
            "strCategory": "Vegan",
            "strArea": "Vietnamese",
            "strInstructions": "Braise golden fried tofu cubes and meaty mushrooms in sweet savory soy-caramel over steamed jasmine rice with toasted cashews.",
            "ingredients": [("tofu", "450g"), ("rice", "450g"), ("cashews", "120g"), ("mushroom", "200g"), ("sesame oil", "30g"), ("sugar", "25g")],
        },
        {
            "idMeal": "AS014",
            "strMeal": "Asian Crispy Sesame Tofu & Peanut Noodles",
            "strCategory": "Vegan",
            "strArea": "Asian",
            "strInstructions": "Pan-sear crispy tofu cubes and toss with thick wheat noodles, shredded cabbage, roasted peanuts, and sesame-chili dressing.",
            "ingredients": [("tofu", "450g"), ("noodles", "450g"), ("peanuts", "120g"), ("cabbage", "200g"), ("sesame oil", "30g"), ("soy sauce", "25g")],
        },


        # --- JAPANESE GLUTEN-FREE & VEGAN DISHES (no wheat soy sauce) ---
        {
            "idMeal": "JP011",
            "strMeal": "Shiozake (Japanese Crispy Salted Salmon & Rice)",
            "strCategory": "Breakfast",
            "strArea": "Japanese",
            "strInstructions": "Pat wild salmon fillets dry and season generously with sea salt for 20 minutes. Broil skin-side up until crisp and blistered. Serve alongside steamed short-grain white rice, sesame cucumber salad, and warm miso-free broth.",
            "ingredients": [("salmon", "480g"), ("rice", "350g"), ("cucumber", "150g"), ("sesame oil", "15g")],
        },
        {
            "idMeal": "JP012",
            "strMeal": "Japanese Tamagoyaki & Avocado Onigiri Bento",
            "strCategory": "Breakfast",
            "strArea": "Japanese",
            "strInstructions": "Whisk eggs with a pinch of sugar and salt and roll in a lightly oiled skillet into tender layers. Shape warm salted rice into triangles stuffed with creamy avocado and serve together.",
            "ingredients": [("egg", "300g"), ("rice", "350g"), ("avocado", "200g"), ("vegetable oil", "15g"), ("sugar", "10g")],
        },
        {
            "idMeal": "JP013",
            "strMeal": "Japanese Sesame Ginger Tofu & Sweet Potato Donburi",
            "strCategory": "Vegan",
            "strArea": "Japanese",
            "strInstructions": "Pan-sear firm tofu cubes in sesame oil until crisp and golden. Roast diced sweet potato and broccoli with fresh grated ginger and garlic, then serve over hot steamed white rice.",
            "ingredients": [("tofu", "450g"), ("sweet potato", "350g"), ("rice", "350g"), ("broccoli", "200g"), ("sesame oil", "30g")],
        },

        # --- CANADIAN VEGAN & BREAKFAST ---
        {
            "idMeal": "CA001",
            "strMeal": "Canadian Maple Baked Beans & Roasted Potatoes",
            "strCategory": "Breakfast",
            "strArea": "Canadian",
            "strInstructions": "Simmer tender navy beans in maple syrup, crushed tomatoes, diced onions, and mustard until thick and glossy. Serve over crisp pan-roasted Yukon potatoes with toasted bread.",
            "ingredients": [("beans", "450g"), ("maple syrup", "60g"), ("potato", "350g"), ("tomato", "150g"), ("onion", "100g"), ("olive oil", "20g")],
        },
        {
            "idMeal": "CA002",
            "strMeal": "Canadian Split Pea & Root Vegetable Soup with Rye Toast",
            "strCategory": "Vegan",
            "strArea": "Canadian",
            "strInstructions": "Simmer yellow split lentils with diced carrots, celery, sweet onions, and thyme until creamy and thick. Drizzle with olive oil and serve with thick toasted rustic bread.",
            "ingredients": [("lentils", "400g"), ("carrot", "200g"), ("celery", "150g"), ("onion", "120g"), ("bread", "240g"), ("olive oil", "25g")],
        },

        # --- FILIPINO VEGAN ---
        {
            "idMeal": "PH011",
            "strMeal": "Ginataang Kalabasa at Sitaw (Coconut Squash & Green Beans)",
            "strCategory": "Vegan",
            "strArea": "Filipino",
            "strInstructions": "Saute garlic, ginger, and onions in vegetable oil. Simmer cubed pumpkin squash and crisp green beans in rich creamy coconut milk until tender, and serve hot over steamed jasmine rice.",
            "ingredients": [("pumpkin", "500g"), ("green beans", "250g"), ("coconut milk", "350g"), ("rice", "380g"), ("onion", "100g"), ("vegetable oil", "25g")],
        },
        {
            "idMeal": "PH012",
            "strMeal": "Filipino Mung Bean Stew (Ginisang Munggo) with Rice",
            "strCategory": "Vegan",
            "strArea": "Filipino",
            "strInstructions": "Simmer lentils until soft and creamy. Fold into a garlic-onion-tomato saute with fresh spinach and crispy fried tofu cubes, then spoon over steamed white rice.",
            "ingredients": [("lentils", "350g"), ("tofu", "300g"), ("spinach", "200g"), ("tomato", "200g"), ("rice", "350g"), ("vegetable oil", "25g")],
        },

        # --- GREEK VEGAN ---
        {
            "idMeal": "GR009",
            "strMeal": "Greek Fasolada (Classic Mediterranean White Bean Soup)",
            "strCategory": "Vegan",
            "strArea": "Greek",
            "strInstructions": "Simmer white cannellini beans slowly with ripe tomatoes, diced carrots, celery, onions, and generous Greek extra virgin olive oil until rich and velvety. Serve with crusty bread.",
            "ingredients": [("beans", "450g"), ("tomato", "300g"), ("carrot", "180g"), ("celery", "120g"), ("olive oil", "40g"), ("bread", "200g")],
        },
        {
            "idMeal": "GR010",
            "strMeal": "Greek Briam Roasted Vegetables & Chickpeas",
            "strCategory": "Vegan",
            "strArea": "Greek",
            "strInstructions": "Toss sliced potatoes, zucchini, eggplant, tomatoes, and plump chickpeas with oregano and extra virgin olive oil. Roast until caramelized and tender, served with warm pita.",
            "ingredients": [("potato", "400g"), ("zucchini", "250g"), ("eggplant", "250g"), ("chickpeas", "250g"), ("olive oil", "35g"), ("pita", "200g")],
        },

        # --- MEXICAN VEGAN ---
        {
            "idMeal": "MX013",
            "strMeal": "Vegan Black Bean, Quinoa & Avocado Burrito Bowl",
            "strCategory": "Vegan",
            "strArea": "Mexican",
            "strInstructions": "Layer fluffy cumin quinoa with warm spiced black beans, charred sweet corn, roasted bell peppers, ripe sliced avocado, and fresh tomato pico de gallo over warm tortillas.",
            "ingredients": [("black beans", "400g"), ("quinoa", "250g"), ("avocado", "200g"), ("corn", "150g"), ("tomato", "200g"), ("tortilla", "160g")],
        },
        {
            "idMeal": "MX014",
            "strMeal": "Calabacitas con Elote & Black Bean Tacos",
            "strCategory": "Vegan",
            "strArea": "Mexican",
            "strInstructions": "Saute diced zucchini, sweet corn kernels, onions, and tomatoes in olive oil with cumin. Spoon into warm corn tortillas alongside seasoned black beans and mashed avocado.",
            "ingredients": [("zucchini", "350g"), ("corn", "250g"), ("black beans", "350g"), ("tortilla", "240g"), ("avocado", "150g"), ("olive oil", "25g")],
        },

        # --- NETHERLANDS VEGAN & BREAKFAST ---
        {
            "idMeal": "NL001",
            "strMeal": "Dutch Apple Cinnamon Baked Oatmeal",
            "strCategory": "Breakfast",
            "strArea": "Netherlands",
            "strInstructions": "Combine rolled oats with oat milk, diced crisp apples, cinnamon, maple syrup, and toasted walnuts. Bake until golden and set on the edges and creamy inside.",
            "ingredients": [("oats", "260g"), ("oat milk", "500g"), ("apple", "300g"), ("walnuts", "80g"), ("maple syrup", "45g")],
        },
        {
            "idMeal": "NL002",
            "strMeal": "Vegan Dutch Erwtensoep & Crusty Rye Bread",
            "strCategory": "Vegan",
            "strArea": "Netherlands",
            "strInstructions": "Slow-simmer split green peas and lentils with diced potatoes, carrots, leeks, and celery in vegetable stock until thick. Serve piping hot with rustic whole-grain bread.",
            "ingredients": [("peas", "400g"), ("potato", "350g"), ("carrot", "200g"), ("celery", "150g"), ("olive oil", "25g"), ("bread", "240g")],
        },

        # --- POLISH VEGAN & BREAKFAST ---
        {
            "idMeal": "PL001",
            "strMeal": "Polish Jajecznica (Creamy Chive Scrambled Eggs & Rye)",
            "strCategory": "Breakfast",
            "strArea": "Polish",
            "strInstructions": "Softly scramble farm eggs in foaming butter with caramelized diced onions until silky and rich. Spoon onto thick toasted rye bread with sliced fresh tomatoes.",
            "ingredients": [("egg", "300g"), ("butter", "30g"), ("onion", "100g"), ("bread", "240g"), ("tomato", "150g")],
        },
        {
            "idMeal": "PL002",
            "strMeal": "Polish Racuchy (Golden Apple Pancakes)",
            "strCategory": "Breakfast",
            "strArea": "Polish",
            "strInstructions": "Fold thinly sliced sweet apples into a light fluffy yeast pancake batter. Pan-fry in vegetable oil until golden brown on both sides and dust lightly with sugar.",
            "ingredients": [("flour", "260g"), ("apple", "300g"), ("milk", "250g"), ("egg", "100g"), ("vegetable oil", "25g"), ("sugar", "30g")],
        },
        {
            "idMeal": "PL003",
            "strMeal": "Polish Vegan Mushroom & Lentil Pierogi",
            "strCategory": "Vegan",
            "strArea": "Polish",
            "strInstructions": "Fill delicate rolled dough rounds with savory sauteed mushrooms, brown lentils, and deeply caramelized onions. Boil until tender, then pan-crisp in olive oil.",
            "ingredients": [("flour", "280g"), ("lentils", "300g"), ("mushroom", "300g"), ("onion", "200g"), ("olive oil", "35g")],
        },

        # --- PORTUGUESE VEGAN ---
        {
            "idMeal": "PT007",
            "strMeal": "Portuguese Feijoada Vegetariana with Rice",
            "strCategory": "Vegan",
            "strArea": "Portuguese",
            "strInstructions": "Stew kidney beans, diced carrots, cabbage, bell peppers, and ripe tomatoes in smoked paprika and garlic olive oil. Serve generously over steamed white rice.",
            "ingredients": [("kidney beans", "450g"), ("rice", "350g"), ("cabbage", "200g"), ("carrot", "180g"), ("tomato", "200g"), ("olive oil", "35g")],
        },

        # --- RUSSIAN VEGAN ---
        {
            "idMeal": "RU011",
            "strMeal": "Russian Vegan Beet Borscht with Kidney Beans & Rye",
            "strCategory": "Vegan",
            "strArea": "Russian",
            "strInstructions": "Simmer grated beets, shredded cabbage, diced potatoes, carrots, and hearty kidney beans in rich tomato-dill broth. Serve warm with crusty bread.",
            "ingredients": [("beetroot", "350g"), ("kidney beans", "350g"), ("potato", "300g"), ("cabbage", "250g"), ("bread", "240g"), ("vegetable oil", "30g")],
        },

        # --- UKRAINIAN VEGAN ---
        {
            "idMeal": "UA008",
            "strMeal": "Ukrainian Vegan Buckwheat & Forest Mushroom Bake",
            "strCategory": "Vegan",
            "strArea": "Ukrainian",
            "strInstructions": "Pan-sear sliced mushrooms and sweet onions in olive oil until deeply browned. Fold into tender steamed grains alongside herb roasted potatoes and tomatoes.",
            "ingredients": [("rice", "350g"), ("mushroom", "350g"), ("onion", "180g"), ("potato", "300g"), ("olive oil", "35g"), ("tomato", "150g")],
        },

        # --- UNITED STATES VEGAN ---
        {
            "idMeal": "US006",
            "strMeal": "American Three-Bean Smoky Chili with Cornbread",
            "strCategory": "Vegan",
            "strArea": "United States",
            "strInstructions": "Simmer black beans, kidney beans, sweet corn, bell peppers, and crushed tomatoes with cumin and chili powder until thick. Serve with warm golden cornmeal muffins.",
            "ingredients": [("black beans", "300g"), ("kidney beans", "300g"), ("tomato", "300g"), ("cornmeal", "220g"), ("corn", "150g"), ("olive oil", "25g")],
        },
        {
            "idMeal": "US007",
            "strMeal": "Crispy Maple-Mustard Tofu & Roasted Sweet Potato Bowl",
            "strCategory": "Vegan",
            "strArea": "United States",
            "strInstructions": "Roast diced sweet potatoes and broccoli florets in olive oil until caramelized. Toss crisp seared tofu in maple-garlic glaze and serve over brown rice.",
            "ingredients": [("tofu", "400g"), ("sweet potato", "400g"), ("brown rice", "320g"), ("broccoli", "200g"), ("maple syrup", "35g"), ("olive oil", "30g")],
        },

        # --- AUSTRALIAN, ARGENTINA, URUGUAYAN, VENEZUELA VEGAN & BREAKFAST ---
        {
            "idMeal": "AU001",
            "strMeal": "Australian Smashed Avocado Toast with Poached Eggs",
            "strCategory": "Breakfast",
            "strArea": "Australian",
            "strInstructions": "Toast thick artisan sourdough slices. Mash ripe avocado with lemon juice, sea salt, and chili flakes, spread generously, and crown with soft-poached eggs and cherry tomatoes.",
            "ingredients": [("bread", "240g"), ("avocado", "250g"), ("egg", "200g"), ("tomato", "150g"), ("olive oil", "20g")],
        },
        {
            "idMeal": "AU002",
            "strMeal": "Aussie Chia & Mango Oat Breakfast Bowl",
            "strCategory": "Breakfast",
            "strArea": "Australian",
            "strInstructions": "Simmer rolled oats in coconut milk until thick and creamy. Top with fresh diced sweet mango, sliced banana, and toasted crunchy almonds.",
            "ingredients": [("oats", "240g"), ("coconut milk", "350g"), ("mango", "250g"), ("banana", "150g"), ("almonds", "60g")],
        },
        {
            "idMeal": "AR003",
            "strMeal": "Argentinian Humita Vegan Corn & Bell Pepper Stew",
            "strCategory": "Vegan",
            "strArea": "Argentina",
            "strInstructions": "Simmer sweet corn kernels, diced pumpkin, onions, tomatoes, and bell peppers with smoked paprika in olive oil until creamy and thick, served with crusty bread.",
            "ingredients": [("corn", "400g"), ("pumpkin", "400g"), ("bell pepper", "150g"), ("tomato", "200g"), ("olive oil", "30g"), ("bread", "200g")],
        },
        {
            "idMeal": "IE006",
            "strMeal": "Irish Vegetable & Lentil Shepherd's Pie",
            "strCategory": "Vegan",
            "strArea": "Irish",
            "strInstructions": "Simmer brown lentils with diced carrots, mushrooms, peas, and tomato paste in thyme gravy. Top with creamy olive-oil mashed potatoes and bake until golden.",
            "ingredients": [("lentils", "350g"), ("potato", "500g"), ("carrot", "200g"), ("mushroom", "200g"), ("peas", "150g"), ("olive oil", "30g")],
        },
        {
            "idMeal": "MY007",
            "strMeal": "Malaysian Vegan Curry Mee with Crispy Tofu",
            "strCategory": "Vegan",
            "strArea": "Malaysian",
            "strInstructions": "Simmer lemongrass coconut curry broth with crisp golden tofu, tender eggplant, green beans, and steamed rice noodles.",
            "ingredients": [("tofu", "400g"), ("coconut milk", "300g"), ("rice noodles", "350g"), ("eggplant", "200g"), ("green beans", "150g"), ("vegetable oil", "25g")],
        },
        {
            "idMeal": "TN005",
            "strMeal": "Tunisian Vegan Chickpea & Spinach Stew with Couscous",
            "strCategory": "Vegan",
            "strArea": "Tunisian",
            "strInstructions": "Simmer plump chickpeas with ripe tomatoes, baby spinach, and harissa in olive oil. Ladle hot over steamed fluffy semolina grains.",
            "ingredients": [("chickpeas", "400g"), ("spinach", "250g"), ("tomato", "250g"), ("flour", "280g"), ("olive oil", "35g")],
        },
        {
            "idMeal": "UY006",
            "strMeal": "Uruguayan Vegan White Bean & Squash Locro",
            "strCategory": "Vegan",
            "strArea": "Uruguayan",
            "strInstructions": "Slow-simmer white beans, diced pumpkin squash, corn kernels, and potatoes in cumin-paprika vegetable broth with olive oil.",
            "ingredients": [("beans", "400g"), ("pumpkin", "350g"), ("corn", "200g"), ("potato", "300g"), ("olive oil", "30g")],
        },
        {
            "idMeal": "VE004",
            "strMeal": "Venezuelan Vegan Caraotas Negras, Plantain & Avocado Arepa",
            "strCategory": "Vegan",
            "strArea": "Venezuela",
            "strInstructions": "Bake golden crisp cornmeal arepas and stuff generously with cumin-simmered black beans, ripe sliced avocado, and roasted sweet bell peppers.",
            "ingredients": [("cornmeal", "280g"), ("black beans", "380g"), ("avocado", "200g"), ("bell pepper", "150g"), ("olive oil", "25g")],
        },
        {
            "idMeal": "VN005",
            "strMeal": "Vietnamese Vegan Banh Xeo Crispy Turmeric Crepes",
            "strCategory": "Breakfast",
            "strArea": "Vietnamese",
            "strInstructions": "Pan-fry crisp golden rice-flour and coconut-milk crepes stuffed with seared tofu, shredded carrots, cucumber, and fresh herbs.",
            "ingredients": [("flour", "220g"), ("coconut milk", "250g"), ("tofu", "350g"), ("carrot", "150g"), ("cucumber", "150g"), ("vegetable oil", "25g")],
        },

        # --- DIVERSE INTERNATIONAL BREAKFASTS & VEGAN ---
        {
            "idMeal": "SA031",
            "strMeal": "Oats Banana Almond Porridge",
            "strCategory": "Breakfast",
            "strArea": "International",
            "strInstructions": "Simmer oats in almond milk until creamy. Top with sliced banana and almonds.",
            "ingredients": [("oats", "200g"), ("almond milk", "600g"), ("banana", "240g"), ("almonds", "40g")],
        },
        {
            "idMeal": "SA032",
            "strMeal": "Quinoa & Berry Breakfast Bowl",
            "strCategory": "Breakfast",
            "strArea": "International",
            "strInstructions": "Cook quinoa in almond milk. Top with blueberries, strawberries, and maple syrup.",
            "ingredients": [("quinoa", "200g"), ("almond milk", "500g"), ("blueberry", "150g"), ("strawberry", "150g"), ("maple syrup", "30g")],
        },
        {
            "idMeal": "SA033",
            "strMeal": "Tofu & Vegetable Stir-Fry",
            "strCategory": "Vegan",
            "strArea": "Asian",
            "strInstructions": "Press and cube tofu. Stir-fry with broccoli, bell pepper, carrots, and sesame oil over rice.",
            "ingredients": [("tofu", "400g"), ("broccoli", "250g"), ("bell pepper", "200g"), ("carrot", "150g"), ("rice", "300g"), ("sesame oil", "25g")],
        },
    ]


def build_clean_dataset(force_refresh: bool = False) -> Tuple[List[Recipe], Dict[str, Any]]:
    """Run the full data pipeline and Section 3.5 reliability audit."""
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    csv_path = PROCESSED_DIR / "recipes_cleaned.csv"
    audit_path = PROCESSED_DIR / "data_audit_report.json"

    raw_meals = fetch_themealdb_recipes()
    sa_meals = _hand_entered_south_asian_and_breakfast_recipes()

    links_cache_path = RAW_DIR / "recipe_links_cache.json"
    links_cache: Dict[str, Dict[str, str]] = {}
    if links_cache_path.exists():
        with open(links_cache_path, "r", encoding="utf-8") as f:
            links_cache = json.load(f)

    audit: Dict[str, Any] = {
        "raw_themealdb_count": len(raw_meals),
        "supplemental_count": len(sa_meals),
        "total_input_recipes": len(raw_meals) + len(sa_meals),
        "total_non_negligible_ingredients": 0,
        "matched_ingredients": 0,
        "dropped_low_match_coverage": 0,
        "dropped_implausible_calories": 0,
        "dropped_energy_inconsistency": 0,
        "kept_recipes": 0,
    }

    recipes: List[Recipe] = []

    def process_entry(entry: Dict[str, Any], is_supplemental: bool = False) -> None:
        rid = str(entry["idMeal"])
        name = str(entry["strMeal"]).strip()
        category = str(entry.get("strCategory") or "Miscellaneous").strip()
        cuisine = str(entry.get("strArea") or "International").strip()
        instructions = str(entry.get("strInstructions") or "").strip()

        pairs: List[Tuple[str, float]] = []
        if is_supplemental:
            for ing, meas in entry["ingredients"]:
                pairs.append((ing, parse_measure_to_grams(meas, ing)))
        else:
            for i in range(1, 21):
                ing = (entry.get(f"strIngredient{i}") or "").strip()
                meas = (entry.get(f"strMeasure{i}") or "").strip()
                if ing:
                    pairs.append((ing, parse_measure_to_grams(meas, ing)))

        non_neg = 0
        matched = 0
        ing_grams: Dict[str, float] = {}
        raw_ing_names: List[str] = []
        total_kcal = total_p = total_c = total_f = total_fib = 0.0

        for raw_ing, grams in pairs:
            raw_clean = raw_ing.lower().strip()
            raw_ing_names.append(raw_clean)
            if raw_clean in NEGLIGIBLE_INGREDIENTS:
                continue
            non_neg += 1
            audit["total_non_negligible_ingredients"] += 1
            canon = match_ingredient(raw_clean)
            if canon is not None:
                matched += 1
                audit["matched_ingredients"] += 1
                ing_grams[canon] = ing_grams.get(canon, 0.0) + grams
                k, p, c, f, fib = NUTRIENT_DB_PER_100G[canon]
                factor = grams / 100.0
                total_kcal += k * factor
                total_p += p * factor
                total_c += c * factor
                total_f += f * factor
                total_fib += fib * factor

        if non_neg == 0 or (matched / non_neg) < 0.65 or not ing_grams:
            audit["dropped_low_match_coverage"] += 1
            return

        # 4 servings per recipe (Section 3.2)
        servings = 4.0
        cal_s = total_kcal / servings
        p_s = total_p / servings
        c_s = total_c / servings
        f_s = total_f / servings
        fib_s = total_fib / servings

        # Plausibility check (Section 3.5)
        if cal_s < 80.0 or cal_s > 1400.0:
            audit["dropped_implausible_calories"] += 1
            return

        # Energy consistency check: compare computed kcal vs Atwater 4P + 4C + 9F (Section 3.5)
        atwater_kcal = 4.0 * p_s + 4.0 * c_s + 9.0 * f_s
        if atwater_kcal > 0 and abs(cal_s - atwater_kcal) / atwater_kcal > 0.15:
            audit["dropped_energy_inconsistency"] += 1
            return

        allergens, diets = tag_allergens_and_diets(raw_ing_names, category)

        # Meal type mapping (Section 3.2)
        meal_type = "breakfast" if category.lower() == "breakfast" else "main"
        breakfast_suitable = (
            meal_type == "breakfast"
            or any(k in name.lower() for k in ("egg", "omelette", "pancake", "toast", "oat", "porridge", "frittata", "shakshuka", "huevos"))
        )

        # Main ingredient = highest-gram matched ingredient
        main_ing = max(ing_grams.items(), key=lambda kv: kv[1])[0]

        # Prep time estimate from instruction steps and ingredient count (Section 3.4)
        num_steps = max(1, len([s for s in re.split(r"[.\n]+", instructions) if len(s.strip()) > 10]))
        prep_time = min(60, max(10, 10 + 3 * num_steps + len(ing_grams)))

        cached_link = links_cache.get(rid, {})
        yt_url = (cached_link.get("youtube_url") or entry.get("strYoutube") or "").strip()
        yt_title = (cached_link.get("youtube_title") or "").strip()
        yt_channel = (cached_link.get("youtube_channel") or "").strip()
        src_url = (cached_link.get("source_url") or entry.get("strSource") or "").strip()

        recipes.append(
            Recipe(
                recipe_id=rid,
                name=name,
                meal_type=meal_type,
                breakfast_suitable=breakfast_suitable,
                cuisine=cuisine,
                category=category,
                ingredients=list(ing_grams.keys()),
                ingredient_grams=ing_grams,
                main_ingredient=main_ing,
                calories=round(cal_s, 1),
                protein_g=round(p_s, 1),
                carbs_g=round(c_s, 1),
                fat_g=round(f_s, 1),
                fiber_g=round(fib_s, 1),
                prep_time_min=int(prep_time),
                allergens=allergens,
                diets=diets,
                instructions=instructions,
                source="Supplemental" if is_supplemental else "TheMealDB",
                youtube_url=yt_url,
                youtube_title=yt_title,
                youtube_channel=yt_channel,
                source_url=src_url,
            )
        )

    for m in raw_meals:
        process_entry(m, is_supplemental=False)
    for m in sa_meals:
        process_entry(m, is_supplemental=True)

    audit["kept_recipes"] = len(recipes)
    audit["retention_rate_pct"] = round(100.0 * len(recipes) / max(1, audit["total_input_recipes"]), 1)
    audit["ingredient_match_rate_pct"] = round(
        100.0 * audit["matched_ingredients"] / max(1, audit["total_non_negligible_ingredients"]), 1
    )
    audit["diet_counts"] = {
        d: sum(1 for r in recipes if d in r.diets)
        for d in ("omnivore", "halal", "vegetarian", "vegan", "gluten_free")
    }
    audit["meal_type_counts"] = {
        "breakfast": sum(1 for r in recipes if r.meal_type == "breakfast"),
        "breakfast_suitable": sum(1 for r in recipes if r.breakfast_suitable),
        "main": sum(1 for r in recipes if r.meal_type == "main"),
    }

    # Save CSV
    rows = []
    for r in recipes:
        rows.append({
            "recipe_id": r.recipe_id,
            "name": r.name,
            "meal_type": r.meal_type,
            "breakfast_suitable": r.breakfast_suitable,
            "cuisine": r.cuisine,
            "category": r.category,
            "ingredients": ";".join(r.ingredients),
            "ingredient_grams": json.dumps(r.ingredient_grams),
            "main_ingredient": r.main_ingredient,
            "calories": r.calories,
            "protein_g": r.protein_g,
            "carbs_g": r.carbs_g,
            "fat_g": r.fat_g,
            "fiber_g": r.fiber_g,
            "prep_time_min": r.prep_time_min,
            "allergens": ";".join(sorted(r.allergens)),
            "diets": ";".join(sorted(r.diets)),
            "instructions": r.instructions,
            "source": r.source,
            "youtube_url": r.youtube_url,
            "youtube_title": r.youtube_title,
            "youtube_channel": r.youtube_channel,
            "source_url": r.source_url,
        })
    pd.DataFrame(rows).to_csv(csv_path, index=False)

    with open(audit_path, "w", encoding="utf-8") as f:
        json.dump(audit, f, indent=2)

    return recipes, audit


def load_recipes() -> List[Recipe]:
    """Load cleaned recipes from CSV, or build the dataset if not yet generated."""
    csv_path = PROCESSED_DIR / "recipes_cleaned.csv"
    if not csv_path.exists():
        recipes, _ = build_clean_dataset()
        return recipes

    df = pd.read_csv(csv_path)
    recipes: List[Recipe] = []
    for _, row in df.iterrows():
        allergens = set(str(row["allergens"]).split(";")) if pd.notna(row["allergens"]) and str(row["allergens"]) else set()
        diets = set(str(row["diets"]).split(";")) if pd.notna(row["diets"]) and str(row["diets"]) else {"omnivore"}
        ingredients = str(row["ingredients"]).split(";") if pd.notna(row["ingredients"]) else []
        def _opt_str(col: str) -> str:
            val = row.get(col)
            return str(val).strip() if pd.notna(val) else ""

        recipes.append(
            Recipe(
                recipe_id=str(row["recipe_id"]),
                name=str(row["name"]),
                meal_type=str(row["meal_type"]),
                breakfast_suitable=bool(row["breakfast_suitable"]),
                cuisine=str(row["cuisine"]),
                category=str(row["category"]),
                ingredients=ingredients,
                ingredient_grams=json.loads(str(row["ingredient_grams"])),
                main_ingredient=str(row["main_ingredient"]),
                calories=float(row["calories"]),
                protein_g=float(row["protein_g"]),
                carbs_g=float(row["carbs_g"]),
                fat_g=float(row["fat_g"]),
                fiber_g=float(row["fiber_g"]),
                prep_time_min=int(row["prep_time_min"]),
                allergens=allergens,
                diets=diets,
                instructions=_opt_str("instructions"),
                source=str(row["source"]),
                youtube_url=_opt_str("youtube_url"),
                youtube_title=_opt_str("youtube_title"),
                youtube_channel=_opt_str("youtube_channel"),
                source_url=_opt_str("source_url"),
            )
        )
    return recipes
