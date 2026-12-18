"""Append high-quality authentic recipes for Chinese, Russian, Jamaican, Filipino, Saudi Arabian, Thai, Moroccan."""
from pathlib import Path

MORE_WORLD_RECIPES = '''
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
'''

def main():
    pipeline_path = Path("src/data_pipeline.py")
    content = pipeline_path.read_text(encoding="utf-8")
    
    marker = "        # --- DIVERSE INTERNATIONAL BREAKFASTS & VEGAN ---"
    if marker not in content:
        print("Marker not found in data_pipeline.py!")
        return 1
    
    new_content = content.replace(marker, MORE_WORLD_RECIPES + "\n" + marker)
    pipeline_path.write_text(new_content, encoding="utf-8")
    print("Successfully updated src/data_pipeline.py with hearty world recipes!")
    
    # Rebuild dataset
    print("Rebuilding clean dataset...")
    import sys; sys.path.insert(0, ".")
    from src.data_pipeline import build_clean_dataset
    recipes, audit = build_clean_dataset(force_refresh=True)
    print(f"Rebuild complete! Total recipes: {len(recipes)}")

if __name__ == "__main__":
    main()
