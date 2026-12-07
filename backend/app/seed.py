from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import re
from sqlalchemy.orm import Session

from app.models import (
    Admin,
    Chef,
    Customer,
    Ingredient,
    MenuItem,
    MenuItemIngredient,
    Order,
    OrderItem,
    Reservation,
    RestaurantInfo,
    RestaurantTable,
    Waiter,
)
from app.security import hash_password


DISH_MEDIA_DIR = Path(__file__).resolve().parents[2] / "shared_media" / "dishes"


def _dish_slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def resolve_dish_image_url(name: str, category: str) -> str:
    slug_file = DISH_MEDIA_DIR / f"{_dish_slug(name)}.jpg"
    if slug_file.exists():
        return f"/dishes/{_dish_slug(name)}.jpg"
    return "/dishes/hero_virundhu.jpg"


# Exact requested menu items organized across all requested categories:
# (name, price_inr, prep_mins, emoji, is_specialty, health_benefits, ing_name)
FULL_MENU_CATALOG = {
    "Breakfast": [
        ("Idli", 45, 8, "🍚", False, "Steamed fermented rice & lentil cakes rich in gut-friendly probiotics and light energy.", "Idli & Dosa Batter"),
        ("Mini Idli", 65, 9, "🍚", False, "Bite-sized steamed idlis dipped in lentil sambar; easily digestible protein.", "Idli & Dosa Batter"),
        ("Ghee Idli", 75, 9, "🧈", True, "Steamed idli drizzled with pure A2 cow ghee for healthy fat-soluble vitamins.", "Idli & Dosa Batter"),
        ("Sambar Idli", 60, 8, "🍲", False, "Soft idlis soaked in drumstick & toor dal sambar; balanced fiber and protein.", "Idli & Dosa Batter"),
        ("Puttu", 70, 10, "🥥", True, "Steamed rice flour cylinders layered with fresh grated coconut; sustained morning energy.", "Rice & Millet Grains"),
    ],
    "Dosa": [
        ("Plain Dosa", 65, 8, "🥞", False, "Crisp fermented crepe offering natural B-vitamins and easy digestion.", "Idli & Dosa Batter"),
        ("Ghee Roast", 110, 10, "🥞", True, "Golden crispy roast brushed with aromatic ghee; rich in healthy fats and energy.", "Idli & Dosa Batter"),
        ("Masala Dosa", 95, 11, "🥔", True, "Classic crispy dosa stuffed with turmeric-spiced potato masala.", "Idli & Dosa Batter"),
        ("Onion Dosa", 85, 10, "🧅", False, "Topped with caramelized shallots & curry leaves rich in quercetin antioxidants.", "Idli & Dosa Batter"),
        ("Podi Dosa", 90, 10, "🌶️", True, "Coated with roasted lentil & sesame gun-powder podi for iron and protein.", "Idli & Dosa Batter"),
        ("Kal Dosa", 75, 9, "🥞", False, "Soft thick tawa dosa served as a comforting pair with salna or chutney.", "Idli & Dosa Batter"),
        ("Set Dosa", 85, 10, "🥞", False, "Fluffy sponge dosas ideal for light digestion and steady energy.", "Idli & Dosa Batter"),
        ("Paper Roast", 120, 11, "📜", True, "Extra-large crisp paper-thin roast crafted on seasoned iron griddle.", "Idli & Dosa Batter"),
        ("Rava Dosa", 95, 11, "🥞", False, "Lacy semolina crepe tempered with cumin, black pepper, and cashews.", "Idli & Dosa Batter"),
        ("Onion Rava Dosa", 105, 12, "🧅", False, "Crispy rava dosa studded with sweet onions and fresh coriander.", "Idli & Dosa Batter"),
        ("Uthappam", 80, 10, "🥞", False, "Thick soft fermented pancake high in plant-based amino acids.", "Idli & Dosa Batter"),
        ("Onion Uthappam", 95, 11, "🧅", False, "Savory uthappam topped with diced onions, green chilies, and curry leaves.", "Idli & Dosa Batter"),
        ("Podi Uthappam", 95, 11, "🌶️", False, "Fluffy uthappam dusted with house-ground spiced lentil podi.", "Idli & Dosa Batter"),
        ("Egg Appam", 90, 11, "🍳", True, "Lacy fermented hopper baked with a farm-fresh egg center for 12g+ protein.", "Farm Eggs"),
        ("Appam", 65, 9, "🥣", False, "Traditional coconut-milk fermented rice hopper served with stew or kurma.", "Idli & Dosa Batter"),
    ],
    "Tiffin": [
        ("Ven Pongal", 80, 10, "🥣", True, "Warm rice & moong dal comfort dish tempered with black pepper, cumin, and ghee.", "Rice & Millet Grains"),
        ("Sakkarai Pongal", 85, 10, "🍯", True, "Sweet jaggery pongal rich in iron, cardamom, and roasted cashews.", "Rice & Millet Grains"),
        ("Poori Masala", 85, 10, "🫓", False, "Puffed golden wheat pooris paired with turmeric-ginger potato bhaji.", "Wheat & Flour"),
        ("Rava Kichadi", 75, 9, "🍲", False, "Semolina cooked with garden vegetables, ghee, and digestive spices.", "Fresh Vegetables"),
        ("Upma", 60, 8, "🥣", False, "Light roasted semolina breakfast tempered with mustard seeds and curry leaves.", "Wheat & Flour"),
        ("Idiyappam", 75, 10, "🍜", True, "Steamed delicate rice string hoppers; zero-oil light meal for all ages.", "Rice & Millet Grains"),
        ("Vegetable Upma", 70, 9, "🥕", False, "Wholesome rava upma loaded with carrots, peas, and beans for daily vitamins.", "Fresh Vegetables"),
    ],
    "Lunch": [
        ("Full Meals", 180, 14, "🌿", True, "Complete Tamil banana-leaf virundhu with rice, sambar, rasam, kootu, poriyal, curd & payasam.", "Rice & Millet Grains"),
        ("Mini Meals", 130, 12, "🍽️", False, "Balanced lunch platter with variety rice, sambar rice, curd rice, and poriyal.", "Rice & Millet Grains"),
        ("Sambar Rice", 95, 10, "🍲", False, "Protein-rich lentil & vegetable rice cooked with traditional Kongu spice blend.", "Rice & Millet Grains"),
        ("Rasam Rice", 85, 9, "🍅", False, "Pepper-garlic tamarind rasam rice aiding digestion and boosting immunity.", "Rice & Millet Grains"),
        ("Curd Rice", 80, 7, "🥛", False, "Cooling probiotic yogurt rice tempered with ginger, pomegranate, and curry leaves.", "Dairy & Paneer"),
        ("South Indian Meals", 190, 15, "🍃", True, "Authentic festive South Indian meals featuring 12 traditional accompaniments.", "Rice & Millet Grains"),
        ("Paruppu Sadam", 95, 10, "🍛", False, "Ghee-kissed toor dal rice rich in plant protein and essential minerals.", "Rice & Millet Grains"),
    ],
    "Rice": [
        ("Lemon Rice", 85, 8, "🍋", False, "Zesty turmeric-lemon rice rich in Vitamin C and roasted peanuts.", "Rice & Millet Grains"),
        ("Tomato Rice", 95, 10, "🍅", False, "Tangy spiced tomato thakkali sadam packed with lycopene antioxidants.", "Rice & Millet Grains"),
        ("Coconut Rice", 95, 9, "🥥", False, "Fragrant grated coconut rice providing healthy medium-chain triglycerides.", "Rice & Millet Grains"),
        ("Tamarind Rice", 95, 9, "🍛", True, "Kovil-style puliyodharai with sesame, roasted peanuts, and digestive tamarind.", "Rice & Millet Grains"),
        ("Veg Biryani", 160, 16, "🥗", False, "Aromatic basmati biryani layered with fresh vegetables, mint, and saffron.", "Fresh Vegetables"),
        ("Mushroom Biryani", 185, 17, "🍄", False, "Earthy button mushrooms slow-cooked in spiced seeraga samba rice.", "Fresh Vegetables"),
        ("Chicken Biryani", 240, 18, "🍗", True, "Gobichettipalayam signature seeraga samba chicken biryani with raita & salna.", "Country & Broiler Chicken"),
        ("Mutton Biryani", 310, 22, "🍖", True, "Tender slow-cooked goat meat layered in fragrant seeraga samba biryani.", "Tender Goat Mutton"),
        ("Egg Biryani", 180, 16, "🥚", False, "Spiced biryani rice topped with masala-seared boiled eggs.", "Farm Eggs"),
        ("Fish Meals", 230, 16, "🐟", True, "Traditional coastal-style meals served with tangy meen kuzhambu & tawa fish fry.", "Fresh Catch Seafood"),
    ],
    "Non-Veg": [
        ("Chicken Curry", 195, 16, "🍛", False, "Home-style Tamil chicken gravy rich in protein and warming spices.", "Country & Broiler Chicken"),
        ("Mutton Curry", 275, 22, "🍖", False, "Slow-simmered mutton kuzhambu rich in iron, zinc, and B12.", "Tender Goat Mutton"),
        ("Fish Curry", 220, 16, "🐟", False, "Tangy tamarind & shallot fish curry rich in heart-healthy Omega-3.", "Fresh Catch Seafood"),
        ("Chicken Chukka", 215, 16, "🍗", True, "Dry-roasted Kongunadu chicken tossed with shallots, black pepper & curry leaves.", "Country & Broiler Chicken"),
        ("Mutton Chukka", 290, 20, "🥩", True, "Madurai-style pepper-roasted mutton bites packed with high bioavailable protein.", "Tender Goat Mutton"),
        ("Vatha Kuzhambu Rice", 110, 10, "🍚", False, "Tangy sun-dried berry kuzhambu mixed with steamed rice & sesame oil.", "Rice & Millet Grains"),
    ],
    "Egg": [
        ("Omelette", 55, 6, "🍳", False, "Fluffy two-egg omelette with shallots, green chili, and black pepper.", "Farm Eggs"),
        ("Egg Podimas", 75, 8, "🥚", False, "Soft scrambled eggs tossed with cumin, turmeric, and curry leaves.", "Farm Eggs"),
        ("Egg Masala", 110, 12, "🍛", False, "Boiled eggs simmered in rich onion-tomato spice masala.", "Farm Eggs"),
    ],
    "Dinner": [
        ("Parotta", 45, 9, "🫓", False, "Flaky multi-layered Malabar/Tamil parotta served with veg or chicken salna.", "Wheat & Flour"),
        ("Veechu Parotta", 70, 10, "🫓", False, "Hand-tossed paper-thin folded parotta cooked golden on hot griddle.", "Wheat & Flour"),
        ("Chapati", 40, 8, "🫓", False, "Whole-wheat soft chapatis rich in dietary fiber for healthy evening dining.", "Wheat & Flour"),
        ("Kothu Parotta", 140, 12, "🔥", True, "Minced parotta rhythmically chopped on iron tawa with aromatic salna & curry leaves.", "Wheat & Flour"),
        ("Ceylon Parotta", 135, 12, "🫓", False, "Crisp stuffed envelope parotta filled with spiced masala.", "Wheat & Flour"),
        ("Egg Kothu Parotta", 165, 13, "🍳", True, "Tawa-minced parotta scrambled with farm eggs, onions, and spicy salna.", "Farm Eggs"),
        ("Chicken Kothu Parotta", 210, 14, "🍗", True, "Iconic Tamil street-feast kothu parotta loaded with shredded chicken roast.", "Country & Broiler Chicken"),
        ("Coin Parotta", 95, 10, "🪙", False, "Mini bite-sized flaky parottas served with rich salna gravy.", "Wheat & Flour"),
        ("Chilli Parotta", 145, 12, "🌶️", False, "Wok-tossed crispy parotta cubes with bell peppers and garlic sauce.", "Wheat & Flour"),
    ],
    "Veg Side": [
        ("Paneer Butter Masala", 190, 14, "🧀", False, "Soft cottage cheese cubes in creamy tomato-cashew gravy; calcium-rich.", "Dairy & Paneer"),
        ("Paneer Tikka Masala", 205, 15, "🧀", False, "Char-grilled paneer tikka simmered in spiced onion-tomato masala.", "Dairy & Paneer"),
        ("Mushroom Masala", 170, 13, "🍄", False, "Fresh mushrooms cooked in aromatic gravy rich in Vitamin D and antioxidants.", "Fresh Vegetables"),
        ("Mushroom Pepper Fry", 175, 12, "🍄", True, "Dry-tossed mushrooms with freshly cracked black pepper and curry leaves.", "Fresh Vegetables"),
        ("Gobi Manchurian", 155, 13, "🥦", False, "Crispy cauliflower florets glazed in savory Indo-Chinese garlic sauce.", "Fresh Vegetables"),
        ("Gobi 65", 145, 11, "🥦", False, "Spiced crispy cauliflower bites tempered with curry leaves and green chilies.", "Fresh Vegetables"),
        ("Baby Corn Fry", 155, 12, "🌽", False, "Crunchy golden baby corn tossed with pepper and herbs.", "Fresh Vegetables"),
        ("Vegetable Kurma", 150, 13, "🥥", False, "Mixed garden vegetables simmered in silky coconut-fennel gravy.", "Fresh Vegetables"),
        ("Channa Masala", 145, 12, "🫘", False, "Protein-packed chickpeas slow-cooked in tangy North-South spice blend.", "Fresh Vegetables"),
        ("Aloo Gobi", 145, 12, "🥔", False, "Classic sautéed cauliflower & potato florets with turmeric and cumin.", "Fresh Vegetables"),
        ("Veg Chettinad", 165, 14, "🌶️", True, "Mixed vegetables in roasted stone-flower & star-anise Chettinad masala.", "Fresh Vegetables"),
        ("Kadai Paneer", 195, 14, "🧀", False, "Paneer tossed with crunchy capsicum and freshly pounded coriander seeds.", "Dairy & Paneer"),
        ("Mixed Veg Curry", 150, 13, "🥕", False, "Seasonal veggies in light aromatic curry supporting daily micronutrients.", "Fresh Vegetables"),
        ("Dal Fry", 130, 11, "🍲", False, "Yellow lentils tempered with cumin, garlic, and ghee; high plant protein.", "Rice & Millet Grains"),
    ],
    "Non-Veg Side": [
        ("Chicken 65", 190, 12, "🍗", True, "Crispy spiced boneless chicken tempered with curry leaves & garlic.", "Country & Broiler Chicken"),
        ("Chicken Fry", 195, 14, "🍗", False, "Traditional tawa-fried chicken coated in roasted masala.", "Country & Broiler Chicken"),
        ("Pepper Chicken", 210, 15, "🌶️", True, "High-protein chicken stir-fried with Tellicherry black pepper & shallots.", "Country & Broiler Chicken"),
        ("Chicken Chettinad", 220, 16, "🍛", True, "Aromatic Karaikudi chicken gravy crafted with freshly roasted spices.", "Country & Broiler Chicken"),
        ("Chicken Masala", 200, 15, "🍛", False, "Rich onion-tomato chicken curry ideal with parotta or naan.", "Country & Broiler Chicken"),
        ("Chicken Chukka", 215, 15, "🍗", False, "Dry-roasted Kongunadu chicken chukka with caramelized shallots.", "Country & Broiler Chicken"),
        ("Chicken Lollipop", 210, 14, "🍗", False, "Crispy frenched chicken drumettes tossed in tangy garlic glaze.", "Country & Broiler Chicken"),
        ("Chicken Manchurian", 205, 14, "🥡", False, "Tender chicken bites simmered in savory soy-ginger Manchurian sauce.", "Country & Broiler Chicken"),
        ("Mutton Chukka", 290, 20, "🍖", True, "Slow-roasted goat mutton tossed with crushed black pepper & shallots.", "Tender Goat Mutton"),
        ("Mutton Pepper Fry", 295, 20, "🍖", True, "Fiery peppercorn mutton fry rich in iron and stamina-building protein.", "Tender Goat Mutton"),
        ("Mutton Curry", 275, 21, "🍛", False, "Traditional bone-in goat curry slow-simmered for deep flavor.", "Tender Goat Mutton"),
        ("Fish Fry", 210, 13, "🐟", True, "Marinated seer/coastal fish seared crisp on tawa; rich in Omega-3.", "Fresh Catch Seafood"),
        ("Fish Curry", 215, 15, "🐟", False, "Tangy tamarind fish curry infused with fenugreek and curry leaves.", "Fresh Catch Seafood"),
        ("Prawn Fry", 260, 14, "🍤", True, "Succulent prawns pan-seared with garlic, pepper, and turmeric.", "Fresh Catch Seafood"),
        ("Prawn Masala", 270, 15, "🍤", False, "Juicy prawns cooked in caramelized shallot-tomato roast gravy.", "Fresh Catch Seafood"),
        ("Egg Podimas", 75, 8, "🥚", False, "Homestyle spiced scrambled eggs with shallots and green chili.", "Farm Eggs"),
        ("Egg Masala", 110, 11, "🥚", False, "Hard-boiled eggs simmered in rich spiced gravy.", "Farm Eggs"),
        ("Omelette", 55, 6, "🍳", False, "Quick protein-rich omelette with onions and black pepper.", "Farm Eggs"),
        ("Boiled Egg", 35, 5, "🥚", False, "Pair of farm-fresh boiled eggs dusted with salt & pepper; pure lean protein.", "Farm Eggs"),
    ],
    "Snacks": [
        ("Medu Vada", 50, 7, "🍩", True, "Crispy urad dal lentil donuts rich in plant protein and fiber.", "Idli & Dosa Batter"),
        ("Masala Vada", 50, 7, "🥙", False, "Crunchy chana dal fritters spiced with fennel, onion, and mint.", "Idli & Dosa Batter"),
        ("Onion Pakoda", 65, 8, "🧅", False, "Crisp besan-coated onion ribbons fried golden with curry leaves.", "Fresh Vegetables"),
        ("Potato Bajji", 55, 8, "🥔", False, "Warm spiced chickpea-batter potato fritters served with coconut chutney.", "Fresh Vegetables"),
        ("Onion Bajji", 55, 8, "🧅", False, "Crispy onion slice fritters perfect with evening filter coffee.", "Fresh Vegetables"),
        ("Banana Bajji", 55, 8, "🍌", False, "Raw plantain bajji rich in potassium and crisp crunch.", "Fresh Vegetables"),
        ("Mysore Bonda", 60, 8, "🥯", False, "Fluffy golden urad-flour dumplings spiced with ginger and black pepper.", "Idli & Dosa Batter"),
        ("Samosa", 50, 7, "🥟", False, "Flaky pastry triangles stuffed with cumin-spiced potato & green peas.", "Wheat & Flour"),
        ("Vegetable Cutlet", 70, 9, "🥔", False, "Herb-crusted mixed veggie patties packed with garden nutrients.", "Fresh Vegetables"),
        ("French Fries", 95, 8, "🍟", False, "Crispy golden potato batons seasoned with sea salt.", "Fresh Vegetables"),
        ("Paniyaram", 75, 10, "🧆", True, "Savory fermented paniyaram spheres cooked in cast-iron mould with minimal oil.", "Idli & Dosa Batter"),
        ("Kuzhi Paniyaram", 80, 10, "🧆", True, "Tempered mustard-onion kuzhi paniyaram crisp outside, soft inside.", "Idli & Dosa Batter"),
        ("Sundal", 55, 6, "🫘", True, "Steamed chickpeas tossed with raw coconut & mustard; zero-oil protein snack.", "Fresh Vegetables"),
        ("Murukku", 60, 5, "🥨", False, "Crunchy traditional rice-urad spirals seasoned with sesame and cumin.", "Rice & Millet Grains"),
    ],
    "Beverages": [
        ("Filter Coffee", 40, 4, "☕", True, "Authentic Kumbakonam degree filter coffee in brass davara tumbler.", "Beverage & Dairy Base"),
        ("Tea", 30, 4, "🍵", False, "Classic brisk Assam milk tea brewed fresh to order.", "Beverage & Dairy Base"),
        ("Ginger Tea", 35, 5, "🫖", False, "Fresh crushed ginger tea soothing throat and aiding digestion.", "Beverage & Dairy Base"),
        ("Masala Tea", 40, 5, "🫖", False, "Cardamom, cinnamon, and clove spiced chai for natural warmth.", "Beverage & Dairy Base"),
        ("Black Tea", 30, 4, "🍵", False, "Zero-calorie antioxidant-rich black tea with brisk aroma.", "Beverage & Dairy Base"),
        ("Boost", 50, 4, "🥤", False, "Warm malted chocolate energy drink.", "Beverage & Dairy Base"),
        ("Horlicks", 50, 4, "🥛", False, "Classic malted wheat & barley nourishing hot milk.", "Beverage & Dairy Base"),
        ("Badam Milk", 70, 5, "🥛", True, "Saffron & crushed almond milk rich in Vitamin E and healthy minerals.", "Beverage & Dairy Base"),
        ("Rose Milk", 65, 4, "🌹", False, "Chilled fragrant rose-infused milk cooling the body naturally.", "Beverage & Dairy Base"),
        ("Fresh Lime Juice", 45, 4, "🍋", False, "Hydrating freshly squeezed lime juice rich in Vitamin C.", "Fresh Fruit & Citrus"),
        ("Lemon Soda", 50, 4, "🥤", False, "Sparkling sweet-or-salt lime soda for instant refreshment.", "Fresh Fruit & Citrus"),
        ("Watermelon Juice", 65, 5, "🍉", False, "Pure cold-pressed watermelon packed with electrolytes and lycopene.", "Fresh Fruit & Citrus"),
        ("Orange Juice", 80, 5, "🍊", False, "Freshly pressed citrus juice boosting immune defense.", "Fresh Fruit & Citrus"),
        ("Mango Juice", 85, 5, "🥭", False, "Thick Alphonso-style mango nectar rich in Vitamin A.", "Fresh Fruit & Citrus"),
        ("Buttermilk", 40, 4, "🥛", True, "Spiced probiotic neermor churned with ginger, curry leaves, and asafoetida.", "Beverage & Dairy Base"),
        ("Jigarthanda", 95, 5, "🍨", True, "Madurai famous chilled almond-gum, nannari & basundi coolant elixir.", "Beverage & Dairy Base"),
    ],
    "Desserts": [
        ("Gulab Jamun", 75, 6, "🍮", False, "Warm melt-in-mouth khoya dumplings soaked in cardamom-rose syrup.", "Dairy & Paneer"),
        ("Rasmalai", 110, 6, "🍨", True, "Chilled cottage-cheese patties in saffron-pistachio milk.", "Dairy & Paneer"),
        ("Kesari", 65, 7, "🧡", False, "Ghee-roasted rava kesari infused with saffron strands and cashews.", "Wheat & Flour"),
        ("Payasam", 75, 7, "🥣", True, "Traditional vermicelli & milk payasam garnished with golden raisins.", "Dairy & Paneer"),
        ("Carrot Halwa", 95, 8, "🥕", False, "Slow-cooked red carrot halwa rich in beta-carotene and nuts.", "Fresh Vegetables"),
        ("Badam Halwa", 130, 8, "🍮", True, "Rich stone-ground almond halwa cooked in pure ghee and saffron.", "Dairy & Paneer"),
        ("Ice Cream", 85, 4, "🍨", False, "Creamy vanilla, chocolate, or mango artisanal scoops.", "Dairy & Paneer"),
        ("Kulfi", 85, 4, "🍡", False, "Dense slow-reduced traditional malai kulfi on stick.", "Dairy & Paneer"),
        ("Sweet Pongal", 85, 8, "🍯", False, "Sacred temple-style jaggery & moong dal sweet pongal.", "Rice & Millet Grains"),
        ("Jangiri", 75, 6, "🥨", False, "Crisp saffron-soaked urad dal flower sweet.", "Idli & Dosa Batter"),
    ],
    "Traditional Food": [
        ("Ragi Kali", 95, 12, "🌾", True, "Finger-millet power ball high in calcium, iron, and slow-release fiber.", "Rice & Millet Grains"),
        ("Kambu Koozh", 65, 6, "🥣", True, "Fermented pearl-millet probiotic drink cooling the body naturally.", "Rice & Millet Grains"),
        ("Thinai Sadam", 105, 12, "🌾", True, "Foxtail millet rice rich in complex carbs and heart-friendly magnesium.", "Rice & Millet Grains"),
        ("Varagu Sadam", 105, 12, "🌾", True, "Kodo millet steamed rice supporting balanced blood sugar & weight wellness.", "Rice & Millet Grains"),
    ],
    "Traditional Rice": [
        ("Kaara Kuzhambu Rice", 110, 10, "🍛", True, "Spicy shallot-garlic kuzhambu mixed with hot steamed rice & gingelly oil.", "Rice & Millet Grains"),
        ("Puli Kuzhambu Rice", 105, 10, "🍚", False, "Tangy tamarind vegetable kuzhambu rice rich in digestive spices.", "Rice & Millet Grains"),
        ("Keerai Sadam", 105, 11, "🥬", True, "Iron-rich spinach & garlic tempered rice supporting hemoglobin & vitality.", "Fresh Vegetables"),
    ],
    "Traditional Veg": [
        ("Keerai Masiyal", 95, 10, "🥬", True, "Velvety mashed greens cooked with moong dal; rich in folate and iron.", "Fresh Vegetables"),
        ("Kathirikai Puli Kuzhambu", 115, 12, "🍆", True, "Baby brinjals simmered in tangy sesame-tamarind Kongu gravy.", "Fresh Vegetables"),
        ("Murungakkai Sambar", 105, 11, "🍲", False, "Drumstick & lentil sambar rich in Vitamin C and antioxidants.", "Fresh Vegetables"),
        ("Avial", 120, 12, "🥥", True, "Wholesome medley of 7 vegetables simmered in coconut-curd & coconut oil.", "Fresh Vegetables"),
    ],
    "Traditional Non-Veg": [
        ("Nattu Kozhi Kuzhambu", 280, 22, "🐓", True, "Free-range country chicken curry slow-cooked with freshly ground Village masala; boosts immunity.", "Country & Broiler Chicken"),
        ("Nattu Kozhi Varuval", 295, 22, "🍗", True, "Spicy dry-fried country chicken with shallots, black pepper & curry leaves.", "Country & Broiler Chicken"),
        ("Mutton Kuzhambu", 285, 22, "🍖", True, "Authentic Kongunadu goat curry simmered with roasted coriander & coconut.", "Tender Goat Mutton"),
    ],
    "Fish": [
        ("Meen Kuzhambu", 225, 16, "🐟", True, "Earthen-pot tamarind fish curry rich in Omega-3 fatty acids.", "Fresh Catch Seafood"),
        ("Meen Varuval", 230, 14, "🐟", True, "Crisp tawa-seared spiced fish steaks with lemon & shallots.", "Fresh Catch Seafood"),
        ("Nethili Fry", 210, 13, "🐟", True, "Crispy golden anchovies rich in natural calcium and marine protein.", "Fresh Catch Seafood"),
    ],
    "Special": [
        ("Pallipalayam Chicken", 260, 18, "🔥", True, "Gobichettipalayam's iconic Erode-Kongu dish cooked with red chilies, shallots & coconut slivers!", "Country & Broiler Chicken"),
        ("Chicken Chukka", 225, 16, "🍗", True, "Signature dry-roasted pepper chicken chukka packed with lean protein.", "Country & Broiler Chicken"),
        ("Mutton Chukka", 295, 20, "🥩", True, "House-special slow-roasted mutton chukka with aromatic curry leaves.", "Tender Goat Mutton"),
        ("Kudal Kulambu", 265, 22, "🍲", True, "Traditional village-style spiced goat tripe gravy rich in collagen & minerals.", "Tender Goat Mutton"),
    ],
    "Sides": [
        ("Kola Urundai", 220, 15, "🧆", True, "Crispy Madurai-style spiced minced mutton meatballs rich in protein.", "Tender Goat Mutton"),
        ("Karuvadu Fry", 180, 12, "🐟", False, "Crispy dry-fish roast tossed with garlic, shallots, and chili.", "Fresh Catch Seafood"),
        ("Egg Masala", 110, 11, "🥚", False, "Spiced egg curry pairing perfectly with parotta and biryani.", "Farm Eggs"),
        ("Omelette", 55, 6, "🍳", False, "Freshly whisked egg omelette with pepper & onions.", "Farm Eggs"),
    ],
    "Fried Rice": [
        ("Veg Fried Rice", 145, 12, "🍚", False, "Wok-tossed basmati rice with crunchy carrots, beans, and spring onions.", "Fresh Vegetables"),
        ("Egg Fried Rice", 165, 13, "🍳", False, "Savory wok-fried rice scrambled with farm eggs & white pepper.", "Farm Eggs"),
        ("Chicken Fried Rice", 195, 14, "🍗", False, "High-protein fried rice tossed with tender chicken strips & garlic.", "Country & Broiler Chicken"),
        ("Schezwan Fried Rice", 185, 14, "🌶️", False, "Fiery house-made Schezwan chili-garlic fried rice.", "Fresh Vegetables"),
    ],
    "Noodles": [
        ("Veg Noodles", 145, 12, "🍜", False, "Stir-fried Hakka noodles loaded with crisp julienned vegetables.", "Wheat & Flour"),
        ("Egg Noodles", 165, 13, "🍜", False, "Wok-seared noodles with scrambled egg and toasted sesame.", "Farm Eggs"),
        ("Chicken Noodles", 195, 14, "🍜", False, "Savory noodles tossed with shredded chicken and soy-garlic glaze.", "Country & Broiler Chicken"),
        ("Schezwan Noodles", 185, 14, "🌶️", False, "Spicy wok-tossed Schezwan noodles with aromatic red chili oil.", "Wheat & Flour"),
    ],
    "Rolls": [
        ("Veg Roll", 95, 9, "🌯", False, "Flaky wrap stuffed with spiced crunchy vegetables and mint chutney.", "Fresh Vegetables"),
        ("Paneer Roll", 130, 10, "🌯", False, "Charred paneer tikka wrapped with pickled onions and yogurt dressing.", "Dairy & Paneer"),
        ("Egg Roll", 110, 9, "🌯", False, "Egg-coated parotta wrap rolled with onions and tangy chaat masala.", "Farm Eggs"),
        ("Chicken Roll", 150, 11, "🌯", False, "Juicy roasted chicken strips rolled in warm flaky wrap.", "Country & Broiler Chicken"),
    ],
    "Burgers": [
        ("Veg Burger", 115, 10, "🍔", False, "Crispy herb-veggie patty layered with lettuce, tomato, and cheese.", "Fresh Vegetables"),
        ("Paneer Burger", 145, 11, "🍔", False, "Spiced crispy paneer fillet burger with smoky mayo.", "Dairy & Paneer"),
        ("Chicken Burger", 165, 12, "🍔", False, "Juicy crispy chicken fillet burger with fresh greens.", "Country & Broiler Chicken"),
    ],
    "Sandwich": [
        ("Veg Sandwich", 90, 8, "🥪", False, "Fresh cucumber, tomato, lettuce & mint chutney toasted sandwich.", "Fresh Vegetables"),
        ("Cheese Sandwich", 115, 8, "🧀", False, "Melted cheddar & mozzarella grilled golden with oregano.", "Dairy & Paneer"),
        ("Chicken Sandwich", 145, 10, "🥪", False, "Shredded herb chicken & pepper mayo grilled club sandwich.", "Country & Broiler Chicken"),
    ],
    "Pizza": [
        ("Veg Pizza", 195, 16, "🍕", False, "Stone-baked crust topped with bell peppers, sweet corn, olives & mozzarella.", "Fresh Vegetables"),
        ("Paneer Pizza", 235, 17, "🍕", False, "Tandoori paneer cubes, red onions & mozzarella on crisp crust.", "Dairy & Paneer"),
        ("Chicken Pizza", 265, 18, "🍕", False, "Smoky tikka chicken, jalapeños & melted cheese pizza.", "Country & Broiler Chicken"),
    ],
    "Fast Food": [
        ("French Fries", 95, 8, "🍟", False, "Golden crisp potato fries served hot with tomato ketchup.", "Fresh Vegetables"),
        ("Peri Peri Fries", 115, 8, "🌶️", False, "Crispy fries dusted with zesty African bird's-eye peri peri spice.", "Fresh Vegetables"),
        ("Momos", 120, 11, "🥟", False, "Steamed juicy dumplings served with spicy roasted red-garlic chutney.", "Wheat & Flour"),
        ("Shawarma", 145, 11, "🌯", True, "Slow-roasted spiced chicken shaved into warm kuboos with garlic toum.", "Country & Broiler Chicken"),
    ],
    "North Indian": [
        ("Butter Naan", 55, 8, "🫓", False, "Soft tandoor-baked leavened flatbread brushed with melted butter.", "Wheat & Flour"),
        ("Garlic Naan", 65, 9, "🧄", False, "Tandoori naan topped with roasted minced garlic & fresh coriander.", "Wheat & Flour"),
        ("Tandoori Roti", 40, 7, "🫓", False, "Whole-wheat clay-oven roti with zero refined flour.", "Wheat & Flour"),
        ("Kulcha", 65, 9, "🫓", False, "Fluffy stuffed tandoori kulcha baked crisp in clay oven.", "Wheat & Flour"),
    ],
    "Gravies": [
        ("Paneer Butter Masala", 195, 14, "🧀", False, "Velvety tomato-butter gravy enriched with soft paneer cubes.", "Dairy & Paneer"),
        ("Kadai Paneer", 195, 14, "🧀", False, "Spicy wok-tossed paneer with bell peppers & crushed coriander.", "Dairy & Paneer"),
        ("Dal Fry", 135, 11, "🍲", False, "Tempered yellow lentils rich in plant protein and digestive cumin.", "Rice & Millet Grains"),
        ("Butter Chicken", 235, 16, "🍗", True, "Tandoor-charred chicken simmered in creamy tomato-fenugreek makhani sauce.", "Country & Broiler Chicken"),
    ],
    "Biryani": [
        ("Veg Biryani", 160, 16, "🥗", False, "Fragrant saffron vegetable dum biryani served with raita.", "Fresh Vegetables"),
        ("Mushroom Biryani", 185, 17, "🍄", False, "Spiced mushroom dum biryani rich in B-vitamins.", "Fresh Vegetables"),
        ("Chicken Biryani", 240, 18, "🍗", True, "Authentic slow-dum chicken biryani with boiled egg, raita & salna.", "Country & Broiler Chicken"),
        ("Mutton Biryani", 310, 22, "🍖", True, "Royal tender mutton dum biryani slow-cooked with aromatic spices.", "Tender Goat Mutton"),
    ],
    "Chinese": [
        ("Dragon Chicken", 215, 14, "🐉", True, "Crispy chicken strips tossed in fiery cashew-chili-garlic glaze.", "Country & Broiler Chicken"),
        ("Chilli Chicken", 205, 14, "🌶️", False, "Wok-tossed chicken with crisp capsicum, scallions & soy chili sauce.", "Country & Broiler Chicken"),
        ("Gobi Manchurian", 155, 13, "🥦", False, "Crispy cauliflower florets in savory garlic-soy glaze.", "Fresh Vegetables"),
        ("Paneer Manchurian", 185, 14, "🧀", False, "Golden paneer cubes tossed in tangy Indo-Chinese Manchurian sauce.", "Dairy & Paneer"),
    ],
    "Tandoori": [
        ("Tandoori Chicken", 250, 20, "🍗", True, "Yogurt & Kashmiri-chili marinated chicken roasted smoky in clay tandoor; high lean protein.", "Country & Broiler Chicken"),
        ("Chicken Tikka", 230, 17, "🍢", False, "Boneless spiced chicken skewers grilled over charcoal.", "Country & Broiler Chicken"),
        ("Paneer Tikka", 205, 16, "🧀", False, "Char-grilled cottage cheese cubes marinated in probiotic yogurt & ajwain.", "Dairy & Paneer"),
    ],
    "Continental": [
        ("Pasta", 175, 14, "🍝", False, "Al dente penne pasta tossed in herb olive oil & parmesan.", "Wheat & Flour"),
        ("White Sauce Pasta", 190, 15, "🍝", False, "Creamy Alfredo béchamel pasta with sweet corn, broccoli & garlic.", "Dairy & Paneer"),
        ("Red Sauce Pasta", 185, 15, "🍝", False, "Tangy arrabbiata tomato-basil pasta rich in lycopene.", "Fresh Vegetables"),
    ],
    "Seafood": [
        ("Fish Tikka", 245, 16, "🐟", True, "Tandoor-charred boneless fish marinated in ajwain & turmeric; rich in Omega-3.", "Fresh Catch Seafood"),
        ("Prawn Masala", 270, 15, "🍤", False, "Juicy prawns simmered in caramelized onion-tomato masala.", "Fresh Catch Seafood"),
        ("Prawn Fry", 260, 14, "🍤", True, "Crispy garlic-pepper seared coastal prawns.", "Fresh Catch Seafood"),
    ],
}


def seed_database(db: Session) -> None:
    """Idempotently seeds Thamizhan Ooru Virundhu (Gobichettipalayam), 7 tables, ingredients, full menu & accounts."""
    info = db.query(RestaurantInfo).first()
    if not info:
        info = RestaurantInfo(
            name="Thamizhan Ooru Virundhu (தமிழன் ஊரு விருந்து)",
            tagline="Authentic Kongunadu & Traditional Tamil Hospitality — Gobichettipalayam",
            description=(
                "Welcome to Thamizhan Ooru Virundhu in the heart of Gobichettipalayam — where timeless Tamil Nadu banana-leaf hospitality "
                "meets live kitchen precision. From early-morning steaming Idlis, Ghee Roast & Filter Coffee to Kongu Pallipalayam Chicken, "
                "Seeraga Samba Biryanis, Millet Virundhu, Seafood, and Multi-Cuisine favorites, every dish is cooked fresh to order."
            ),
            address="108 Sathy Main Road, Near Bus Stand, Gobichettipalayam, Erode, Tamil Nadu 638452",
            location="Gobichettipalayam",
            phone="+91 98422 77450",
            email="virundhu@thamizhanooru.in",
            rating=4.8,
            rating_count=2480,
            tamil_quote="\"உண்டி கொடுத்தோர் உயிர் கொடுத்தோரே\" — விருந்தோம்பல் தமிழர் பண்பாடு!",
            hotel_specialties=json.dumps([
                "Kongunadu Pallipalayam Chicken & Mutton Chukka",
                "Traditional Banana-Leaf South Indian Full Meals",
                "Gobichettipalayam Seeraga Samba Mutton & Chicken Biryani",
                "Steaming Ghee Roast, Kothu Parotta & Madurai Jigarthanda",
                "Millet & Traditional Ragi Kali / Kambu Koozh Virundhu",
            ]),
            operating_start="06:30",
            operating_end="22:30",
            slot_duration_minutes=60,
        )
        db.add(info)
        db.flush()

    # 7 Tables: 6 small round tables (up to 5 chairs) + 1 large table (up to 10 members)
    if db.query(RestaurantTable).count() == 0:
        tables = [
            RestaurantTable(table_code="T1", label="Kongu Round Table 1", shape="round", capacity=5, qr_token="qr-table-t1-garden", zone="Banana Leaf Hall"),
            RestaurantTable(table_code="T2", label="Kongu Round Table 2", shape="round", capacity=5, qr_token="qr-table-t2-garden", zone="Banana Leaf Hall"),
            RestaurantTable(table_code="T3", label="Cauvery Round Table 3", shape="round", capacity=5, qr_token="qr-table-t3-atrium", zone="Central Courtyard"),
            RestaurantTable(table_code="T4", label="Cauvery Round Table 4", shape="round", capacity=5, qr_token="qr-table-t4-atrium", zone="Central Courtyard"),
            RestaurantTable(table_code="T5", label="Gobi Heritage Table 5", shape="round", capacity=5, qr_token="qr-table-t5-chefview", zone="Live Dosa Counter"),
            RestaurantTable(table_code="T6", label="Gobi Heritage Table 6", shape="round", capacity=5, qr_token="qr-table-t6-chefview", zone="Live Dosa Counter"),
            RestaurantTable(table_code="T7", label="Virundhu Grand Family Table 7", shape="large", capacity=10, qr_token="qr-table-t7-banquet", zone="Family Virundhu Wing"),
        ]
        db.add_all(tables)
        db.flush()

    # Ingredients for Automated Inventory & Menu Sync
    if db.query(Ingredient).count() == 0:
        ingredients_data = [
            ("Idli & Dosa Batter", "portions", 120.0, 15.0),
            ("Rice & Millet Grains", "portions", 150.0, 20.0),
            ("Wheat & Flour", "portions", 100.0, 15.0),
            ("Fresh Vegetables", "portions", 120.0, 15.0),
            ("Dairy & Paneer", "portions", 80.0, 10.0),
            ("Country & Broiler Chicken", "portions", 90.0, 12.0),
            ("Tender Goat Mutton", "portions", 65.0, 10.0),
            ("Fresh Catch Seafood", "portions", 60.0, 8.0),
            ("Farm Eggs", "portions", 100.0, 12.0),
            ("Beverage & Dairy Base", "portions", 120.0, 15.0),
            ("Fresh Fruit & Citrus", "portions", 90.0, 12.0),
        ]
        ing_map = {}
        for name, unit, qty, thresh in ingredients_data:
            ing = Ingredient(name=name, unit=unit, stock_quantity=qty, low_stock_threshold=thresh, is_in_stock=True)
            db.add(ing)
            ing_map[name] = ing
        db.flush()

        for category, dishes in FULL_MENU_CATALOG.items():
            for name, price, prep, emoji, is_spec, health, ing_name in dishes:
                img_url = resolve_dish_image_url(name, category)
                mi = MenuItem(
                    name=name,
                    category=category,
                    description=f"Freshly prepared {name} crafted in authentic Thamizhan Ooru Virundhu kitchen style.",
                    price=float(price),
                    base_prep_minutes=prep,
                    health_benefits=health,
                    calories=320 if category in ("Beverages", "Snacks", "Breakfast") else 460,
                    dietary_tags="Hotel Specialty" if is_spec else category,
                    is_specialty=is_spec,
                    is_available_manual=True,
                    emoji=emoji,
                    image_url=img_url,
                )
                db.add(mi)
                db.flush()
                db.add(
                    MenuItemIngredient(
                        menu_item_id=mi.id,
                        ingredient_id=ing_map[ing_name].id,
                        quantity_required=1.0,
                    )
                )

    # Demo Users in Separate Role Tables (1 Admin seeded so 1 Admin slot remains open to test Max-2 rule)
    if db.query(Admin).count() == 0:
        db.add(
            Admin(
                full_name="Karthik Sundaram (Manager)",
                email="admin@thamizhanooru.in",
                password_hash=hash_password("admin123"),
            )
        )

    if db.query(Waiter).count() == 0:
        w1 = Waiter(
            full_name="Senthil Kumar",
            email="senthil@thamizhanooru.in",
            phone="9842211001",
            password_hash=hash_password("waiter123"),
            orders_booked_count=2,
        )
        w2 = Waiter(
            full_name="Kavitha Murugan",
            email="kavitha@thamizhanooru.in",
            phone="9842211002",
            password_hash=hash_password("waiter123"),
            orders_booked_count=1,
        )
        db.add_all([w1, w2])
        db.flush()

    if db.query(Chef).count() == 0:
        c1 = Chef(
            full_name="Master Chef Arumugam",
            email="arumugam@thamizhanooru.in",
            specialty="Kongunadu Non-Veg & Biryanis",
            password_hash=hash_password("chef123"),
            dishes_accepted_count=2,
            dishes_completed_count=2,
        )
        c2 = Chef(
            full_name="Chef Meenakshi",
            email="meenakshi@thamizhanooru.in",
            specialty="Dosa, Tiffin & Traditional Meals",
            password_hash=hash_password("chef123"),
            dishes_accepted_count=1,
            dishes_completed_count=1,
        )
        db.add_all([c1, c2])
        db.flush()

    if db.query(Customer).count() == 0:
        cust1 = Customer(
            full_name="Aarav Natarajan",
            phone="9876543210",
            email="aarav@example.com",
            password_hash=hash_password("customer123"),
            visit_count=4,
            loyalty_points=140,
            is_registered=True,
            last_visit_at=datetime.now(timezone.utc) - timedelta(days=3),
        )
        cust2 = Customer(
            full_name="Divya Selvam",
            phone="9123456780",
            email="divya@example.com",
            password_hash=hash_password("customer123"),
            visit_count=1,
            loyalty_points=40,
            is_registered=True,
            last_visit_at=datetime.now(timezone.utc) - timedelta(days=7),
        )
        db.add_all([cust1, cust2])
        db.flush()

        today = date.today().isoformat()
        yesterday = (date.today() - timedelta(days=1)).isoformat()
        tables = db.query(RestaurantTable).order_by(RestaurantTable.id).all()
        waiter1 = db.query(Waiter).first()
        chef1 = db.query(Chef).first()
        pallipalayam = db.query(MenuItem).filter(MenuItem.name == "Pallipalayam Chicken").first()
        ghee_roast = db.query(MenuItem).filter(MenuItem.name == "Ghee Roast").first()
        coffee = db.query(MenuItem).filter(MenuItem.name == "Filter Coffee").first()
        biryani = db.query(MenuItem).filter(MenuItem.name == "Chicken Biryani").first()

        past_res = Reservation(
            customer_id=cust1.id,
            table_id=tables[0].id,
            booking_date=yesterday,
            time_slot="19:00",
            party_size=2,
            booking_type="TABLE_PLUS_PREORDER",
            status="COMPLETED",
            booked_via="PORTAL",
            active_slot_key=None,
            notes="Family dinner",
        )
        today_res = Reservation(
            customer_id=cust2.id,
            table_id=tables[1].id,
            booking_date=today,
            time_slot="19:00",
            party_size=4,
            booking_type="TABLE_PLUS_PREORDER",
            status="CONFIRMED",
            booked_via="CHATBOT",
            active_slot_key=f"{tables[1].id}:{today}:19:00",
            notes="Banana leaf dinner pre-order",
        )
        db.add_all([past_res, today_res])
        db.flush()

        if pallipalayam and coffee and waiter1 and chef1:
            hist_order = Order(
                order_code="WDN-1001",
                order_type="WAITER_DINE_IN",
                reservation_id=past_res.id,
                table_id=tables[0].id,
                customer_id=cust1.id,
                waiter_id=waiter1.id,
                chef_id=chef1.id,
                completed_by_chef_id=chef1.id,
                customer_name_snapshot=cust1.full_name,
                customer_phone_snapshot=cust1.phone,
                estimated_prep_minutes=18,
                accepted_prep_minutes=18,
                subtotal_amount=300.0,
                discount_amount=30.0,
                total_amount=270.0,
                loyalty_offer_applied="Returning Guest Reward: 10% Off",
                status="COMPLETED",
                pre_order_verified=True,
                created_at=datetime.now(timezone.utc) - timedelta(days=1),
                accepted_at=datetime.now(timezone.utc) - timedelta(days=1),
                completed_at=datetime.now(timezone.utc) - timedelta(days=1),
            )
            db.add(hist_order)
            db.flush()
            db.add_all([
                OrderItem(order_id=hist_order.id, menu_item_id=pallipalayam.id, quantity=1, unit_price=pallipalayam.price, item_status="DONE"),
                OrderItem(order_id=hist_order.id, menu_item_id=coffee.id, quantity=1, unit_price=coffee.price, item_status="DONE"),
            ])

        if biryani and ghee_roast:
            pre_order = Order(
                order_code="PRE-1002",
                order_type="SCHEDULED_PREORDER",
                reservation_id=today_res.id,
                table_id=tables[1].id,
                customer_id=cust2.id,
                customer_name_snapshot=cust2.full_name,
                customer_phone_snapshot=cust2.phone,
                scheduled_date=today,
                scheduled_time_slot="19:00",
                estimated_prep_minutes=18,
                subtotal_amount=350.0,
                discount_amount=17.5,
                total_amount=332.5,
                loyalty_offer_applied="Repeat Visit Perk: 5% Off",
                status="PENDING",
                pre_order_verified=False,
                notes="Pre-ordered via AI Booking Chatbot",
            )
            db.add(pre_order)
            db.flush()
            db.add_all([
                OrderItem(order_id=pre_order.id, menu_item_id=biryani.id, quantity=1, unit_price=biryani.price),
                OrderItem(order_id=pre_order.id, menu_item_id=ghee_roast.id, quantity=1, unit_price=ghee_roast.price),
            ])

    db.commit()
