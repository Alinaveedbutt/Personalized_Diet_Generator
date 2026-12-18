"""Add 2 more hearty vegan Asian/Vietnamese mains and rebuild dataset."""
import sys
from pathlib import Path

sys.path.insert(0, ".")

EXTRA_VEGAN = '''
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
'''

p = Path("src/data_pipeline.py")
txt = p.read_text(encoding="utf-8")
marker = "        # --- DIVERSE INTERNATIONAL BREAKFASTS & VEGAN ---"
if "VN004" not in txt:
    p.write_text(txt.replace(marker, EXTRA_VEGAN + "\n" + marker), encoding="utf-8")

from src.data_pipeline import build_clean_dataset
recipes, audit = build_clean_dataset(force_refresh=True)
print("Total recipes:", len(recipes))
print("Vietnamese vegan:", sum(1 for r in recipes if r.cuisine == "Vietnamese" and "vegan" in r.diets))
print("Asian vegan:", sum(1 for r in recipes if r.cuisine == "Asian" and "vegan" in r.diets))
