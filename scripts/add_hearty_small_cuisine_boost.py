"""Add 2-3 hearty mains + 1 breakfast for tight cuisines (Croatian, Algerian, Egyptian, Kenyan, Portuguese, Slovakia, Syrian, Ukrainian, Asian vegan)."""
import sys
from pathlib import Path

HEARTY_BOOST = '''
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
'''

def main():
    pipeline_path = Path("src/data_pipeline.py")
    content = pipeline_path.read_text(encoding="utf-8")
    
    marker = "        # --- DIVERSE INTERNATIONAL BREAKFASTS & VEGAN ---"
    if marker not in content:
        print("Marker not found!")
        return 1
    
    if "AS012" in content:
        print("Already inserted!")
    else:
        new_content = content.replace(marker, HEARTY_BOOST + "\n" + marker)
        pipeline_path.write_text(new_content, encoding="utf-8")
        print("Successfully added hearty boost recipes!")
    
    sys.path.insert(0, ".")
    from src.data_pipeline import build_clean_dataset
    recipes, audit = build_clean_dataset(force_refresh=True)
    print(f"Rebuild complete! Total recipes: {len(recipes)}")
    print("Audit:", audit)

if __name__ == "__main__":
    main()
