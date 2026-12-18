"""Fill remaining vegan, gluten-free, and breakfast recipe gaps across all 40 countries."""
import sys
from pathlib import Path

sys.path.insert(0, ".")

GAP_RECIPES = '''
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
'''

p = Path("src/data_pipeline.py")
txt = p.read_text(encoding="utf-8")
marker = "        # --- DIVERSE INTERNATIONAL BREAKFASTS & VEGAN ---"
if "JP011" not in txt:
    p.write_text(txt.replace(marker, GAP_RECIPES + "\n" + marker), encoding="utf-8")
    print("Inserted 30 diet/breakfast gap recipes into src/data_pipeline.py!")
else:
    print("Gap recipes already present.")
