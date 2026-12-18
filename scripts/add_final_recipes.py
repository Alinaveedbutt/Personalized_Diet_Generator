"""Add final set of hearty mains for Russian, Saudi Arabian, Filipino, Moroccan."""
from pathlib import Path

FINAL_RECIPES = '''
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
'''

def main():
    pipeline_path = Path("src/data_pipeline.py")
    content = pipeline_path.read_text(encoding="utf-8")
    
    marker = "        # --- DIVERSE INTERNATIONAL BREAKFASTS & VEGAN ---"
    if marker not in content:
        print("Marker not found in data_pipeline.py!")
        return 1
    
    new_content = content.replace(marker, FINAL_RECIPES + "\n" + marker)
    pipeline_path.write_text(new_content, encoding="utf-8")
    print("Successfully updated src/data_pipeline.py with final set of hearty mains!")
    
    import sys; sys.path.insert(0, ".")
    from src.data_pipeline import build_clean_dataset
    recipes, audit = build_clean_dataset(force_refresh=True)
    print(f"Rebuild complete! Total recipes: {len(recipes)}")

if __name__ == "__main__":
    main()
