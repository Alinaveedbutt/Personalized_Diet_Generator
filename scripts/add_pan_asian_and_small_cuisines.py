"""Add authentic Pan-Asian and small-cuisine recipes so all 40 cuisines have >= 11 dishes and breakfasts."""
import sys
from pathlib import Path

PAN_ASIAN_AND_SMALL_RECIPES = '''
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
'''

def main():
    pipeline_path = Path("src/data_pipeline.py")
    content = pipeline_path.read_text(encoding="utf-8")
    
    marker = "        # --- DIVERSE INTERNATIONAL BREAKFASTS & VEGAN ---"
    if marker not in content:
        print("Marker not found!")
        return 1
    
    if "AS001" in content:
        print("Already inserted!")
    else:
        new_content = content.replace(marker, PAN_ASIAN_AND_SMALL_RECIPES + "\n" + marker)
        pipeline_path.write_text(new_content, encoding="utf-8")
        print("Successfully updated src/data_pipeline.py with Pan-Asian and small-cuisine recipes!")
    
    sys.path.insert(0, ".")
    from src.data_pipeline import build_clean_dataset
    recipes, audit = build_clean_dataset(force_refresh=True)
    print(f"Rebuild complete! Total recipes: {len(recipes)}")
    print("Audit:", audit)

if __name__ == "__main__":
    main()
