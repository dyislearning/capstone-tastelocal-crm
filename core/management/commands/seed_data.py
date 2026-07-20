import uuid
from datetime import date, time, timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction

from core.models import Booking, DietaryTag, Guest, Review, Vendor, VendorDietaryTag
from core.utils import ensure_guest_request_translation, ensure_vendor_note_translation


VENDOR_LANGUAGES = {
    'janggut-laksa': 'Chinese',
    'yong-huat-hokkien-mee': 'Chinese',
    'katong-mei-wei-chicken-rice': 'Chinese',
    '328-katong-laksa': 'Chinese',
    'seng-house': 'English',
    'wabi-sabi': 'English',
    'awfully-chocolate': 'English',
    'old-bibiks-peranakan-kitchen': 'English',
    'engs-char-siew-wantan-mee': 'English',
    'harvest-east-coast': 'English',
    'cheeky-bee-hoon': 'Malay',
    'creamier-east-coast': 'Tamil',
    'guan-hoe-soon': 'Chinese',
    'prince-of-hokkien-mee': 'Chinese',
    'five-star-kampung-chicken-rice': 'English',
    'joo-chiat-banh-mi-caphe': 'English',
    'chilli-padi-nonya': 'Malay',
    'ah-yees-soon-kueh': 'Chinese',
    'doongji-korean': 'English',
    'long-phung-vietnamese': 'English',
    'soft-spot-acai': 'Chinese',
    'chin-mee-chin': 'Chinese',
    'birds-of-paradise': 'Tamil',
    'east-treasure-prawn-noodle': 'Chinese',
}


VENDORS = [
    # === From eatbook.sg (1-6) ===
    {
        "name": "Janggut Laksa",
        "slug": "janggut-laksa",
        "tagline": "OG Katong laksa with strong flavours",
        "description": "A Katong institution serving authentic laksa with prawns and cockles. Known for its rich, spicy coconut broth and generous toppings.",
        "cuisine": "Malay",
        "price_range": "$",
        "address": "50 East Coast Rd, Roxy Square, #01-64, Singapore 428769",
        "area": "Katong",
        "latitude": "1.3065",
        "longitude": "103.9028",
        "opening_hours": "Daily: 8am–9pm",
        "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcTshGh_z1INT--w3eI_83Me43UK2ADEFYDdTMwVPjvPWQ&s=10",
        "google_reviews_url": "https://maps.app.goo.gl/oyUiDRpN9WzMgWCu8",
        "is_hidden_gem": False,
        "is_popular": True,
        "dietary": ["halal", "seafood"],
    },
    {
        "name": "Yong Huat Hokkien Mee",
        "slug": "yong-huat-hokkien-mee",
        "tagline": "Hip hawker bar serving wok-fried mee sua",
        "description": "Modern take on Hokkien mee served with silky mee sua, prawns, pork belly, and crispy lard. Popular among younger crowds.",
        "cuisine": "Chinese",
        "price_range": "$$",
        "address": "125 East Coast Road, Singapore 428810",
        "area": "Katong",
        "latitude": "1.3068",
        "longitude": "103.9035",
        "opening_hours": "Tue–Sun: 11am–9pm",
        "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcTdlZgjdQ9ojL7vhDRnbmH3d1KxwuEovllQssl3ZeAJAw&s=10",
        "google_reviews_url": "https://maps.app.goo.gl/nTwRtKffnAWSirJp9",
        "is_hidden_gem": True,
        "is_popular": False,
        "dietary": ["seafood","lactose free"],
    },
    {
        "name": "Katong Mei Wei Boneless Chicken Rice",
        "slug": "katong-mei-wei-chicken-rice",
        "tagline": "Flavourful boneless chicken rice",
        "description": "Popular spot for boneless chicken rice with fragrant yellow ginger rice, free-flow soup, and crispy garlic bits.",
        "cuisine": "Chinese",
        "price_range": "$",
        "address": "865 Mountbatten Road, #B1-85/87, Katong Shopping Centre",
        "area": "Katong",
        "latitude": "1.3052",
        "longitude": "103.9001",
        "opening_hours": "Daily: 10am–8pm",
        "image_url": "https://www.katongmeiwei.com//image/cache/catalog/steamed-chicken-1920x720.jpg",
        "google_reviews_url": "https://maps.app.goo.gl/rQtQx7JEMbUqhYjK6",
        "is_hidden_gem": False,
        "is_popular": True,
        "dietary": [],
    },
    {
        "name": "Seng House",
        "slug": "seng-house",
        "tagline": "Modern Hainanese and Singaporean comfort food",
        "description": "Family-run cafe serving elevated versions of local classics like claypot chicken rice and Hainanese pork chop.",
        "cuisine": "Singaporean",
        "price_range": "$$",
        "address": "214 Tanjong Katong Road, Singapore 437007",
        "area": "Katong",
        "latitude": "1.3098",
        "longitude": "103.8987",
        "opening_hours": "Daily: 11am–9pm",
        "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcSJjZzhnRYqouGfBDc7SIPghPL8m6MSPAA397A3b4cVtQ&s=10",
        "google_reviews_url": "https://maps.app.goo.gl/dvJDswi6adFjf6dF6",
        "is_hidden_gem": True,
        "is_popular": False,
        "dietary": [],
    },
    {
        "name": "Wabi Sabi",
        "slug": "wabi-sabi",
        "tagline": "Japanese brunch in heritage shophouse",
        "description": "Chic Japanese cafe serving creative brunch items like katsu sando and salmon mentai don in a beautiful Peranakan setting.",
        "cuisine": "Japanese",
        "price_range": "$$",
        "address": "283 Joo Chiat Road, #01-00, Singapore 427537",
        "area": "Joo Chiat",
        "latitude": "1.3145",
        "longitude": "103.8982",
        "opening_hours": "Wed–Mon: 9am–5pm",
        "image_url": "https://wabisabi-dining.com/images/spagetty.jpg",
        "google_reviews_url": "https://maps.app.goo.gl/veVwRVna8hycvhEE6",
        "is_hidden_gem": True,
        "is_popular": False,
        "dietary": ["seafood","vegetarian"],
    },
    {
        "name": "Awfully Chocolate Bakery & Cafe",
        "slug": "awfully-chocolate",
        "tagline": "Chocolate-focused cafe with dinner sets",
        "description": "Popular chocolate cafe offering Western dishes and signature chocolate desserts. Great for brunch and dinner.",
        "cuisine": "Western",
        "price_range": "$$",
        "address": "131 East Coast Road, Singapore 428816",
        "area": "Katong",
        "latitude": "1.3062",
        "longitude": "103.9021",
        "opening_hours": "Daily: 10am–10pm",
        "image_url": "https://www.awfullychocolate.com/cdn/shop/files/Sticky_image_text_Wknd_Brunch_plates_-1470_x_1115px.jpg?v=1722254906&width=2000",
        "google_reviews_url": "https://maps.app.goo.gl/zt4HxMRmShqHbk4G8",
        "is_hidden_gem": False,
        "is_popular": True,
        "dietary": ["vegetarian"],
    },
    {
        "name": "328 Katong Laksa",
        "slug": "328-katong-laksa",
        "tagline": "Creamy and spicy Katong laksa",
        "description": "Well-loved laksa stall serving thick vermicelli in a rich coconut gravy. A strong contender in the Katong laksa scene.",
        "cuisine": "Malay",
        "price_range": "$",
        "address": "216 East Coast Road, Singapore 428914",
        "area": "Katong",
        "latitude": "1.3078",
        "longitude": "103.9052",
        "opening_hours": "Daily: 8am–8pm",
        "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcQpCkynN_SaiD7SBnojhbdW2YjtCrEkiHu4U0mETqXdBg&s=10",
        "google_reviews_url": "https://maps.app.goo.gl/MCihqwpBAJhrr5u99",
        "is_hidden_gem": False,
        "is_popular": True,
        "dietary": ["halal", "seafood"],
    },
    {
        "name": "Old Bibik’s Peranakan Kitchen",
        "slug": "old-bibiks-peranakan-kitchen",
        "tagline": "Authentic home-style Peranakan food",
        "description": "Traditional Nyonya dishes including beef rendang, curry chicken, and ikan assam pedas in a cosy heritage setting.",
        "cuisine": "Peranakan",
        "price_range": "$$",
        "address": "328 Joo Chiat Rd, #01-02, Singapore 427585",
        "area": "Joo Chiat",
        "latitude": "1.3148",
        "longitude": "103.8995",
        "opening_hours": "Tue–Sun: 11am–9pm",
        "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcSjQe9Cg2KX3jSpl_LxMe8KE0cteruFPGiXjJc463NP0g&s=10",
        "google_reviews_url": "https://maps.app.goo.gl/qxYbngQhqxR4xsJ26",
        "is_hidden_gem": True,
        "is_popular": False,
        "dietary": ["seafood"],
    },
    {
        "name": "ENG’s Char Siew Wantan Mee",
        "slug": "engs-char-siew-wantan-mee",
        "tagline": "Classic char siew wantan mee",
        "description": "Popular wantan mee stall known for its flavourful char siew and springy noodles. A neighbourhood favourite.",
        "cuisine": "Chinese",
        "price_range": "$",
        "address": "248/250 Tanjong Katong Rd, Singapore 437036",
        "area": "Katong",
        "latitude": "1.3092",
        "longitude": "103.8978",
        "opening_hours": "Daily: 7am–3pm",
        "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcR2Ud8Z7DORD15iH3M18KKPKxRnGKwncZd3EdYw97p6Bg&s=10",
        "google_reviews_url": "https://maps.app.goo.gl/4JqHajskCgVoKvwm7",
        "is_hidden_gem": False,
        "is_popular": True,
        "dietary": [],
    },
    {
        "name": "Harvest",
        "slug": "harvest-east-coast",
        "tagline": "Healthy protein bowls and cold-pressed juices",
        "description": "Clean eating spot offering customisable protein bowls with fresh ingredients and house-made cold press juices.",
        "cuisine": "Healthy",
        "price_range": "$$",
        "address": "81 E Coast Rd, #01-01, Singapore 428785",
        "area": "Katong",
        "latitude": "1.3058",
        "longitude": "103.9015",
        "opening_hours": "Daily: 8am–8pm",
        "image_url": "https://images.unsplash.com/photo-1512621776951-a57141f2eefd?w=800",
        "google_reviews_url": "https://maps.app.goo.gl/WgJZMerHPJQnQ5yCA",
        "is_hidden_gem": True,
        "is_popular": False,
        "dietary": ["vegetarian", "vegan", "gluten-free","healthier choice"],
    },
    {
        "name": "Cheeky Bee Hoon",
        "slug": "cheeky-bee-hoon",
        "tagline": "Malaysian-style handmade bee hoon",
        "description": "Specialises in springy handmade bee hoon with rich broth and generous toppings. Also known for their fried crab dumplings.",
        "cuisine": "Malaysian",
        "price_range": "$$",
        "address": "37 East Coast Road, Singapore 428755",
        "area": "Katong",
        "latitude": "1.3061",
        "longitude": "103.9019",
        "opening_hours": "Wed–Mon: 11am–9pm",
        "image_url": "https://sethlui.com/wp-content/uploads/2023/06/Cheeky-Bee-Hoon-02.jpg",
        "google_reviews_url": "https://maps.app.goo.gl/K4LZbwzcYRK6RPck9",
        "is_hidden_gem": True,
        "is_popular": False,
        "dietary": ["halal", "seafood"],
    },
    {
        "name": "Creamier Handcrafted Ice Cream (East Coast)",
        "slug": "creamier-east-coast",
        "tagline": "Unique handcrafted ice cream flavours",
        "description": "Popular ice cream parlour known for creative flavours like Burnt Toast, White Sesame Nori, and Sea Salt Gula Melaka.",
        "cuisine": "Dessert",
        "price_range": "$$",
        "address": "226 E Coast Rd, Singapore 428923",
        "area": "Katong",
        "latitude": "1.3075",
        "longitude": "103.9048",
        "opening_hours": "Daily: 12pm–10pm",
        "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcTX_uAnSa0viivWaMPNAoA_ywD8WCxaJFxZGN2X_uduhA&s=10",
        "google_reviews_url": "https://maps.app.goo.gl/aZTSK7aRj18dCbpX7",
        "is_hidden_gem": False,
        "is_popular": True,
        "dietary": ["vegetarian"],
    },


    {
        "name": "Guan Hoe Soon",
        "slug": "guan-hoe-soon",
        "tagline": "Family-run Peranakan classics since the 1950s",
        "description": "Long-standing Peranakan restaurant serving Ngoh Hiang, Nonya Chap Chye, Ayam Buah Keluak and other traditional dishes in a simple, homely setting.",
        "cuisine": "Peranakan",
        "price_range": "$$",
        "address": "200 Joo Chiat Road, #01-01, Singapore 427471",
        "area": "Joo Chiat",
        "latitude": "1.3138",
        "longitude": "103.8998",
        "opening_hours": "Tue–Sun: 11am–2.30pm, 5.30pm–9pm",
        "image_url": "https://guanhoesoon.com/wp-content/uploads/2020/12/food-2.jpg",
        "google_reviews_url": "https://maps.app.goo.gl/f2iq3U6yndbBjsw19",
        "is_hidden_gem": False,
        "is_popular": True,
        "dietary": ["seafood"],
    },
    {
        "name": "Prince Of Hokkien Mee",
        "slug": "prince-of-hokkien-mee",
        "tagline": "Charcoal-fried Hokkien mee with deep prawn flavour",
        "description": "Popular hawker stall known for charcoal-fried Hokkien mee loaded with prawns, squid and crispy pork lard. Strong wok hei and generous portions.",
        "cuisine": "Chinese",
        "price_range": "$",
        "address": "936 East Coast Road, Singapore 459129",
        "area": "East Coast",
        "latitude": "1.3095",
        "longitude": "103.9120",
        "opening_hours": "Daily: 11am–9pm",
        "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcQVvLVCbaAaEF06JVJAzBQFyOvs7_lRdYRPD3LM4IlQX0momSAfLm89Ucx6&s=10",
        "google_reviews_url": "https://maps.app.goo.gl/j8mjCVuTvQFPBAFT6",
        "is_hidden_gem": False,
        "is_popular": True,
        "dietary": ["seafood", "lactose free"],
    },
    {
        "name": "Five Star Kampung Chicken Rice",
        "slug": "five-star-kampung-chicken-rice",
        "tagline": "Flavourful kampung chicken rice with garlicky chilli",
        "description": "Simple stall serving tender kampung chicken rice with fragrant rice and punchy garlic chilli. Consistent favourite among East Coast regulars.",
        "cuisine": "Chinese",
        "price_range": "$",
        "address": "191 East Coast Road, Singapore 428897",
        "area": "Katong",
        "latitude": "1.3070",
        "longitude": "103.9040",
        "opening_hours": "Daily: 10am–8pm",
        "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcSh7NrSlvL3SSGzzRoQXl1Ek5C5gWYqWh9IqgtfB_8G7Q&s=10",
        "google_reviews_url": "https://maps.app.goo.gl/RreiPogbyt6fPpgz6",
        "is_hidden_gem": False,
        "is_popular": True,
        "dietary": ["lactose free"],
    },
    {
        "name": "Joo Chiat Banh Mi Caphe",
        "slug": "joo-chiat-banh-mi-caphe",
        "tagline": "Singapore-inspired banh mi with mackerel otah",
        "description": "Creative banh mi shop offering local twists such as mackerel otah and honey-glazed grilled chicken. Fresh baguettes and bold fillings.",
        "cuisine": "Vietnamese",
        "price_range": "$",
        "address": "263 Joo Chiat Road, Singapore 427517",
        "area": "Joo Chiat",
        "latitude": "1.3140",
        "longitude": "103.8990",
        "opening_hours": "Tue–Sun: 11am–8pm",
        "image_url": "https://joochiatcaphe.com/gallery_gen/99b05acc62c450f16def75100a97de36_fit.jpg?ts=1777867875",
        "google_reviews_url": "https://maps.app.goo.gl/mGV6Nxurhzky7rtQ7",
        "is_hidden_gem": True,
        "is_popular": False,
        "dietary": ["seafood","healthier choice","vegetarian"],
    },
    {
        "name": "Chilli Padi Nonya Restaurant",
        "slug": "chilli-padi-nonya",
        "tagline": "Spicy authentic Peranakan flavours",
        "description": "Well-known Peranakan restaurant famous for Ayam Buah Keluak, Curry Assam Ikan and other robust Nonya dishes with proper heat.",
        "cuisine": "Peranakan",
        "price_range": "$$",
        "address": "11 Joo Chiat Place, #01-03, Singapore 427744",
        "area": "Joo Chiat",
        "latitude": "1.3142",
        "longitude": "103.9005",
        "opening_hours": "Daily: 11.30am–2.30pm, 5.30pm–9.30pm",
        "image_url": "https://s3-ap-southeast-1.amazonaws.com/v3-live.image.oddle.me/product/ItekSiob4b593.jpg",
        "google_reviews_url": "https://maps.app.goo.gl/9fyX6bHFxPi9XTUb8",
        "is_hidden_gem": False,
        "is_popular": True,
        "dietary": ["seafood"],
    },
    {
        "name": "Ah Yee’s Soon Kueh",
        "slug": "ah-yees-soon-kueh",
        "tagline": "Traditional Teochew soon kueh and kueh",
        "description": "Old-school Teochew snack stall specialising in soon kueh, png kueh and yam cake. Soft wrappers and savoury fillings.",
        "cuisine": "Chinese",
        "price_range": "$",
        "address": "124 Tembeling Road, Singapore 423623",
        "area": "Joo Chiat",
        "latitude": "1.3135",
        "longitude": "103.9010",
        "opening_hours": "Daily: 7am–2pm",
        "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcS3BLtwA4C9ArvccPBs82CJtYtDm4_6bx5_D7hTmD9LZg&s=10",
        "google_reviews_url": "https://maps.app.goo.gl/W7mqiFStuEThysZ96",
        "is_hidden_gem": True,
        "is_popular": False,
        "dietary": ["vegetarian","lactose free","vegan"],
    },
    {
        "name": "Doongji Korean Restaurant",
        "slug": "doongji-korean",
        "tagline": "Authentic Korean hot stone rice and jokbal",
        "description": "Homestyle Korean eatery serving hot stone rice bowls, jokbal and other classic dishes. Good for groups wanting a hearty Korean meal.",
        "cuisine": "Korean",
        "price_range": "$$",
        "address": "222 East Coast Road, Singapore 428919",
        "area": "Katong",
        "latitude": "1.3072",
        "longitude": "103.9055",
        "opening_hours": "Daily: 11.30am–3pm, 5.30pm–10pm",
        "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcSqtEfwNmj8QeDyIMJydwM2Z_mqAcowsrxLZzOSvdQJ2A&s=10",
        "google_reviews_url": "https://maps.app.goo.gl/SU2XG4RQFhcwNCQd7",
        "is_hidden_gem": False,
        "is_popular": False,
        "dietary": ["seafood"],
    },
    {
        "name": "Long Phung Vietnamese Cuisine",
        "slug": "long-phung-vietnamese",
        "tagline": "Homely Vietnamese noodles and banh mi",
        "description": "Casual Vietnamese spot known for Hu Tieu Bo Kho, Mi Xao Hai San and Vietnamese ham banh mi. Generous portions and comforting flavours.",
        "cuisine": "Vietnamese",
        "price_range": "$",
        "address": "159 Joo Chiat Road, Singapore 427436",
        "area": "Joo Chiat",
        "latitude": "1.3130",
        "longitude": "103.8985",
        "opening_hours": "Daily: 11am–9pm",
        "image_url": "https://danielfooddiary.com/wp-content/uploads/2023/01/longphung1-scaled.jpg",
        "google_reviews_url": "https://maps.app.goo.gl/FKLN4pcR117xFB9a6",
        "is_hidden_gem": False,
        "is_popular": True,
        "dietary": ["seafood"],
    },
    {
        "name": "Soft Spot Acai",
        "slug": "soft-spot-acai",
        "tagline": "Pure Brazilian acai soft serve and bowls",
        "description": "Dairy-free and vegan-friendly acai soft serve and customisable bowls with granola, fresh fruit and toppings. Light and refreshing option.",
        "cuisine": "Healthy",
        "price_range": "$$",
        "address": "2 Fowlie Rd, #01-16, Singapore 428505",
        "area": "Katong",
        "latitude": "1.3055",
        "longitude": "103.9010",
        "opening_hours": "Daily: 11am–9pm",
        "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcSoxHjnIYVJWWEYYKPaINYTS8RiXAI9WAzzOqdUSQctFQ&s=10",
        "google_reviews_url": "https://maps.app.goo.gl/UvSSzKWt5uYWtZyM8",
        "is_hidden_gem": True,
        "is_popular": False,
        "dietary": ["vegan", "vegetarian", "gluten-free","halal","lactose free","healthier choice"],
    },
    {
        "name": "Chin Mee Chin Confectionery",
        "slug": "chin-mee-chin",
        "tagline": "Nostalgic kaya buns and Nanyang kopi",
        "description": "Old-school confectionery famous for fluffy buns with house-made kaya, cream rolls and traditional Nanyang coffee. Simple and comforting.",
        "cuisine": "Bakery",
        "price_range": "$",
        "address": "204 East Coast Road, Singapore 428903",
        "area": "Katong",
        "latitude": "1.3075",
        "longitude": "103.9045",
        "opening_hours": "Tue–Sun: 8am–4pm",
        "image_url": "https://static.wixstatic.com/media/89e586_3a471547ad6944df9621cec6ad197144~mv2.jpg/v1/fill/w_2234,h_645,al_c,q_85,usm_0.66_1.00_0.01,enc_avif,quality_auto/2107-6_CMC_uncropped_KayaToastEggs_3.jpg",
        "google_reviews_url": "https://maps.app.goo.gl/VyHmDmBmhPmbV2Vs5",
        "is_hidden_gem": True,
        "is_popular": True,
        "dietary": ["vegetarian"],
    },
    {
        "name": "Birds of Paradise Gelato",
        "slug": "birds-of-paradise",
        "tagline": "Artisanal gelato with local-inspired flavours",
        "description": "Artisanal gelato parlour using natural ingredients. Flavours include White Chrysanthemum, Pandan, Lemongrass Ginger and Strawberry Basil.",
        "cuisine": "Dessert",
        "price_range": "$$",
        "address": "63 East Coast Road, #01-05, Singapore 428776",
        "area": "Katong",
        "latitude": "1.3050",
        "longitude": "103.9018",
        "opening_hours": "Daily: 12pm–10pm",
        "image_url": "https://birdsofparadise.sg/cdn/shop/files/GingerYuzu-Sq.jpg?height=676&v=1733168250&width=676",
        "google_reviews_url": "https://maps.app.goo.gl/6GJifC6izK34Twkv6",
        "is_hidden_gem": False,
        "is_popular": True,
        "dietary": ["vegetarian","halal","vegan"],
    },
    {
        "name": "East Treasure Speciality Prawn Noodle",
        "slug": "east-treasure-prawn-noodle",
        "tagline": "Rich prawn noodle in local and Penang styles",
        "description": "Speciality prawn noodle shop offering both local and Penang-style broths. Signature Supreme Prawn Noodles with large prawns and pork belly.",
        "cuisine": "Chinese",
        "price_range": "$$",
        "address": "328 Joo Chiat Road, #01-01, Singapore 427585",
        "area": "Joo Chiat",
        "latitude": "1.3148",
        "longitude": "103.8995",
        "opening_hours": "Daily: 11am–9pm",
        "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcQB_eNwERZLfsq2NKehHMrvwZ8NTKS9xS7PnSM8lC44ig&s=10",
        "google_reviews_url": "https://maps.app.goo.gl/cUbfqHuuVjPYtXBt5",
        "is_hidden_gem": False,
        "is_popular": True,
        "dietary": ["seafood"],
    },
]

GUESTS = [
    {
        "email": "sarah.chen@example.com",
        "display_name": "Sarah Chen",
        "country": "Australia",
        "preferred_language": "English",
    },
    {
        "email": "tanaka.yuki@example.jp",
        "display_name": "Yuki Tanaka",
        "country": "Japan",
        "preferred_language": "Japanese",
    },
    {
        "email": "ahmad.rahman@example.my",
        "display_name": "Ahmad Rahman",
        "country": "Malaysia",
        "preferred_language": "Malay",
    },
    {
        "email": "emma.wilson@example.co.uk",
        "display_name": "Emma Wilson",
        "country": "United Kingdom",
        "preferred_language": "English",
    },
]

VENDOR_PASSWORD = 'vendor123'


class Command(BaseCommand):
    help = 'Seed TasteLocal with vendors, test accounts, guests, bookings, and reviews'

    def add_arguments(self, parser):
        parser.add_argument(
            '--reset-test-data',
            action='store_true',
            help='Clear seeded guests, bookings, and reviews before re-seeding',
        )
        parser.add_argument(
            '--skip-translations',
            action='store_true',
            help='Skip Groq API calls when seeding booking translations (faster for automated tests)',
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if options['reset_test_data']:
            self.stdout.write('Clearing test bookings, reviews, and guests...')
            Review.objects.all().delete()
            Booking.objects.all().delete()
            Guest.objects.all().delete()

        self.stdout.write('Seeding dietary tags and vendors...')
        tag_cache = {}
        for tag_name in [
            'halal', 'vegetarian', 'vegan', 'gluten-free', 'seafood',
            'healthier choice', 'lactose free',
        ]:
            tag_cache[tag_name], _ = DietaryTag.objects.get_or_create(name=tag_name)

        vendor_map = {}
        for entry in VENDORS:
            vendor, created = Vendor.objects.update_or_create(
                slug=entry['slug'],
                defaults={
                    'name': entry['name'],
                    'tagline': entry.get('tagline', ''),
                    'description': entry['description'],
                    'cuisine': entry['cuisine'],
                    'price_range': entry['price_range'],
                    'address': entry['address'],
                    'area': entry['area'],
                    'latitude': Decimal(entry['latitude']),
                    'longitude': Decimal(entry['longitude']),
                    'opening_hours': entry['opening_hours'],
                    'image_url': entry.get('image_url', ''),
                    'google_reviews_url': entry.get('google_reviews_url', ''),
                    'is_hidden_gem': entry.get('is_hidden_gem', False),
                    'is_popular': entry.get('is_popular', False),
                    'preferred_language': VENDOR_LANGUAGES.get(entry['slug'], 'English'),
                    'rating': Decimal('4.5'),
                    'review_count': 0,
                },
            )
            vendor_map[vendor.slug] = vendor

            VendorDietaryTag.objects.filter(vendor=vendor).delete()
            for tag_name in entry.get('dietary', []):
                VendorDietaryTag.objects.get_or_create(
                    vendor=vendor,
                    dietary_tag=tag_cache[tag_name],
                )

            action = 'Created' if created else 'Updated'
            self.stdout.write(f'  {action}: {vendor.name}')

        self.stdout.write('Creating vendor portal accounts (password: vendor123)...')
        for entry in VENDORS:
            vendor = vendor_map[entry['slug']]
            username = entry['slug']
            user, created = User.objects.get_or_create(
                username=username,
                defaults={'email': f'{username}@tastelocal.sg'},
            )
            user.set_password(VENDOR_PASSWORD)
            user.save()
            vendor.vendor_user = user
            vendor.save(update_fields=['vendor_user', 'updated_at'])
            self.stdout.write(f'  Login: {username} / {VENDOR_PASSWORD}')

        self.stdout.write('Seeding guest records...')
        guest_map = {}
        for g in GUESTS:
            guest, _ = Guest.objects.update_or_create(
                email=g['email'],
                defaults={
                    'display_name': g['display_name'],
                    'country': g['country'],
                    'preferred_language': g['preferred_language'],
                },
            )
            guest_map[g['email']] = guest
            self.stdout.write(f'  Guest: {guest.display_name} ({guest.email})')

        self.stdout.write('Seeding bookings...')
        today = date.today()
        bookings_spec = [
            {
                'vendor_slug': 'janggut-laksa',
                'guest_email': 'sarah.chen@example.com',
                'pax': 2,
                'booking_date': today + timedelta(days=3),
                'booking_time': time(12, 30),
                'special_request': 'No cockles please, allergic.',
                'status': Booking.STATUS_PENDING,
            },
            {
                'vendor_slug': '328-katong-laksa',
                'guest_email': 'tanaka.yuki@example.jp',
                'pax': 4,
                'booking_date': today + timedelta(days=5),
                'booking_time': time(18, 30),
                'special_request': 'テーブル席をお願いします。',
                'status': Booking.STATUS_PENDING,
            },
            {
                'vendor_slug': 'janggut-laksa',
                'guest_email': 'emma.wilson@example.co.uk',
                'pax': 3,
                'booking_date': today - timedelta(days=2),
                'booking_time': time(19, 0),
                'special_request': 'Window seat if possible.',
                'status': Booking.STATUS_ACCEPTED,
                'review_token': uuid.uuid4(),
                'vendor_note': '好的，我们为您预留靠窗座位。',
            },
            {
                'vendor_slug': 'awfully-chocolate',
                'guest_email': 'ahmad.rahman@example.my',
                'pax': 2,
                'booking_date': today - timedelta(days=1),
                'booking_time': time(14, 0),
                'special_request': 'Birthday celebration, any dessert recommendation?',
                'status': Booking.STATUS_DECLINED,
                'vendor_note': 'Fully booked for afternoon tea slots.',
            },
            {
                'vendor_slug': 'creamier-east-coast',
                'guest_email': 'sarah.chen@example.com',
                'pax': 2,
                'booking_date': today - timedelta(days=7),
                'booking_time': time(15, 0),
                'special_request': '',
                'translated_request': '',
                'status': Booking.STATUS_ACCEPTED,
                'review_token': uuid.uuid4(),
            },
        ]

        for spec in bookings_spec:
            vendor = vendor_map[spec['vendor_slug']]
            guest = guest_map[spec['guest_email']]
            special = spec.get('special_request', '')
            vendor_note = spec.get('vendor_note', '')
            booking, created = Booking.objects.update_or_create(
                vendor=vendor,
                guest=guest,
                booking_date=spec['booking_date'],
                booking_time=spec['booking_time'],
                defaults={
                    'pax': spec['pax'],
                    'special_request': special,
                    'translated_request': '',
                    'status': spec['status'],
                    'vendor_note': vendor_note,
                    'translated_vendor_note': '',
                    'review_token': spec.get('review_token'),
                },
            )
            if not options.get('skip_translations'):
                if special:
                    ensure_guest_request_translation(booking, vendor, force=True)
                if vendor_note:
                    ensure_vendor_note_translation(booking, force=True)
            action = 'Created' if created else 'Updated'
            self.stdout.write(f'  {action} booking: {booking.guest.display_name} → {booking.vendor.name} ({booking.status})')

        self.stdout.write('Seeding sample reviews...')
        reviews_spec = [
            {
                'vendor_slug': 'creamier-east-coast',
                'guest_email': 'sarah.chen@example.com',
                'rating': 5,
                'comment': 'Sea Salt Gula Melaka is incredible! Staff were so friendly.',
            },
            {
                'vendor_slug': 'janggut-laksa',
                'guest_email': 'emma.wilson@example.co.uk',
                'rating': 5,
                'comment': 'Best laksa in Katong — rich, spicy, and authentic.',
            },
            {
                'vendor_slug': 'janggut-laksa',
                'guest_email': None,
                'author_name': 'Local Foodie',
                'country': 'Singapore',
                'rating': 4,
                'comment': 'Rich broth, worth the queue.',
            },
        ]

        for spec in reviews_spec:
            vendor = vendor_map[spec['vendor_slug']]
            guest = guest_map.get(spec['guest_email']) if spec.get('guest_email') else None
            author_name = guest.display_name if guest else spec['author_name']
            country = guest.country if guest else spec.get('country', '')

            review, created = Review.objects.update_or_create(
                vendor=vendor,
                author_name=author_name,
                defaults={
                    'guest': guest,
                    'country': country,
                    'rating': spec['rating'],
                    'comment': spec['comment'],
                },
            )
            action = 'Created' if created else 'Updated'
            self.stdout.write(f'  {action} review: {author_name} → {vendor.name} ({spec["rating"]}★)')

        for vendor in vendor_map.values():
            vendor.recalculate_rating()

        self.stdout.write(self.style.SUCCESS('\nSeed complete!'))
        self.stdout.write(self.style.WARNING(
            '\nTest vendor login (any slug): username=<vendor-slug> password=vendor123'
        ))
        self.stdout.write('  e.g. janggut-laksa / vendor123')
        self.stdout.write('  e.g. 328-katong-laksa / vendor123')
        self.stdout.write('\nPending bookings on janggut-laksa and 328-katong-laksa for vendor response testing.')
        accepted = Booking.objects.filter(status=Booking.STATUS_ACCEPTED, review_token__isnull=False)
        for b in accepted:
            self.stdout.write(f'  Review link token for {b.guest.display_name} @ {b.vendor.name}: {b.review_token}')