"""SeededDemoProvider: curated DEMO catalog for smartphones, laptops and earbuds.

Nothing here is fetched from Amazon, Flipkart or any other marketplace. Prices,
ratings, specifications and review sentences are illustrative records used to
demonstrate the screenshot -> evidence -> decision pipeline. Swap this module for
a real data provider later without changing the analysis logic.
"""
from .models import Product, Review, PlatformPrice, PriceHistory

SEED_VERSION = 2

# category -> aspect -> (positive phrases, neutral phrase, negative phrases)
PHRASES = {
    "Earbuds": {
        "performance": (["Smooth connectivity and stable audio for daily use", "Pairs instantly and the connection stays stable"],
                        "Connection is fine indoors but a little patchy outdoors", ["Occasional connection drops during use"]),
        "battery": (["Battery life is amazing, lasts more than 2 days on a single charge", "Case charges quickly and battery easily lasts a week of commutes"],
                    "Battery backup is okay, about what the box promises", ["Battery drains faster than advertised"]),
        "sound": (["Clear sound quality with decent bass for the price", "Vocals are crisp and the bass is punchy"],
                  "Sound is balanced but nothing special", ["Sound is average and bass could be better"]),
        "build": (["Lightweight and comfortable build, feels sturdy", "Comfortable fit even after hours of use"],
                  "Build is okay, the case feels a bit plasticky", ["Build feels plastic and fit is loose"]),
        "mic": (["Mic quality is good for calls", "Callers hear me clearly even on the road"],
                "Mic is usable indoors but struggles with background noise", ["Mic quality could be better, voice is unclear in calls"]),
    },
    "Smartphones": {
        "performance": (["Apps open fast and gaming is smooth with no lag", "Handles multitasking and games without heating much"],
                        "Performance is fine for daily use, heavy games need lower settings", ["Phone lags and heats up while gaming"]),
        "battery": (["Battery easily lasts a full day of heavy use", "Fast charging fills the battery in under an hour"],
                    "Battery lasts a day with moderate use", ["Battery drains quickly, needs charging twice a day"]),
        "camera": (["Main camera takes sharp, detailed photos in daylight", "Portrait and night shots look great for the price"],
                   "Camera is decent in daylight but average in low light", ["Camera photos look soft and noisy indoors"]),
        "display": (["Bright AMOLED display with smooth refresh rate", "Display is vivid and easy to read outdoors"],
                    "Display is good but not very bright under sunlight", ["Display looks dull and colours are washed out"]),
        "build": (["Slim, premium-feeling design that is comfortable to hold", "Feels sturdy and well built"],
                  "Build is fine, back panel attracts fingerprints", ["Phone feels heavy and the back panel feels cheap"]),
    },
    "Laptops": {
        "performance": (["Handles coding, browsing and multitasking smoothly", "Fast boot and quick app launches thanks to the SSD"],
                        "Fine for office work, slows down with many tabs open", ["Struggles with multitasking and gets slow"]),
        "battery": (["Battery comfortably lasts through a full day of classes", "Gets 7 to 8 hours of real-world use"],
                    "Battery gives around 5 hours of normal use", ["Battery barely lasts 3 hours on light use"]),
        "display": (["Sharp Full HD screen with good viewing angles", "Display is bright enough for indoor and outdoor use"],
                    "Display is okay for documents but colours are a bit muted", ["Screen is dim and has poor viewing angles"]),
        "build": (["Lightweight and easy to carry around", "Solid build with a sturdy hinge"],
                  "Build is mostly plastic but feels fine", ["Body flexes and the hinge feels loose"]),
        "keyboard": (["Keyboard is comfortable for long typing sessions", "Backlit keyboard with good key travel"],
                     "Keyboard is okay, trackpad is a little small", ["Keys feel shallow and the trackpad is unresponsive"]),
    },
}

P = [
    # ---------------- Earbuds ----------------
    dict(category="Earbuds", name="boAt Airdopes 141 Bluetooth Truly Wireless in Ear Earbuds with 42H Playtime", brand="boAt", price=1299, mrp=4490, rating=4.2,
         review_count=65432, seller="boAt Official Store",
         specs={"Battery Life": "42 hours", "Charging Type": "USB Type-C", "Connectivity": "Bluetooth 5.1", "Driver Size": "8mm", "Water Resistance": "IPX4", "Weight": "40g"},
         scores=dict(performance=4.1, battery=4.5, sound=4.0, build=4.2, mic=3.0),
         prices=[("Amazon", 1399, 69, 3), ("Flipkart", 1299, 71, 2), ("boAt Official Store", 1499, 67, 3), ("Croma", 1499, 67, 4), ("Reliance Digital", 1599, 64, 5)],
         history=[1999, 1799, 1499, 1149, 1349, 1299]),
    dict(category="Earbuds", name="Realme Buds T300 with Active Noise Cancellation", brand="Realme", price=1799, mrp=3999, rating=4.3, review_count=4400, seller="Realme Store",
         specs={"Battery Life": "40 hours", "Charging Type": "USB Type-C", "Connectivity": "Bluetooth 5.3", "Noise Cancellation": "Active, 30dB", "Water Resistance": "IP55"},
         scores=dict(performance=4.3, battery=4.1, sound=4.3, build=4.0, mic=4.0),
         prices=[("Amazon", 1799, 55, 3), ("Flipkart", 1749, 56, 2)], history=[2499, 2399, 2199, 1999, 1899, 1799]),
    dict(category="Earbuds", name="OnePlus Nord Buds 2r True Wireless Earbuds", brand="OnePlus", price=1999, mrp=2799, rating=4.2, review_count=4300, seller="OnePlus Store",
         specs={"Battery Life": "38 hours", "Charging Type": "USB Type-C", "Connectivity": "Bluetooth 5.3", "Noise Cancellation": "Active, 25dB", "Water Resistance": "IP55"},
         scores=dict(performance=4.2, battery=4.2, sound=4.5, build=4.1, mic=4.2),
         prices=[("Amazon", 1999, 29, 3), ("Flipkart", 1999, 29, 2)], history=[2199, 2199, 2099, 2099, 1999, 1999]),
    dict(category="Earbuds", name="Sony WI-C100 Wireless In-ear Neckband", brand="Sony", price=1899, mrp=2990, rating=4.1, review_count=28000, seller="Sony Center",
         specs={"Battery Life": "25 hours", "Charging Type": "USB Type-C", "Connectivity": "Bluetooth 5.0", "Water Resistance": "IPX4", "Weight": "20g"},
         scores=dict(performance=4.0, battery=4.0, sound=4.4, build=4.4, mic=3.4),
         prices=[("Amazon", 1899, 36, 3), ("Flipkart", 2099, 30, 4)], history=[2999, 2699, 2499, 2299, 2099, 1899]),
    # ---------------- Smartphones ----------------
    dict(category="Smartphones", name="Redmi Note 13 5G (Arctic White, 8GB RAM, 256GB Storage)", brand="Redmi", price=17999, mrp=24999, rating=4.1, review_count=48210, seller="Appario Retail",
         specs={"Display": "6.67-inch AMOLED, 120Hz", "Processor": "Dimensity 6080", "RAM": "8 GB", "Storage": "256 GB", "Rear Camera": "108MP + 8MP + 2MP", "Battery": "5000 mAh, 33W"},
         scores=dict(performance=4.0, battery=4.3, camera=4.2, display=4.5, build=4.1),
         prices=[("Amazon", 17999, 28, 2), ("Flipkart", 18499, 26, 3), ("Mi Store", 18999, 24, 4)], history=[20999, 19999, 16999, 17999, 18499, 17999]),
    dict(category="Smartphones", name="Samsung Galaxy M35 5G (Thunder Grey, 8GB RAM, 128GB Storage)", brand="Samsung", price=16999, mrp=24499, rating=4.2, review_count=21540, seller="Samsung India",
         specs={"Display": "6.6-inch Super AMOLED, 120Hz", "Processor": "Exynos 1380", "RAM": "8 GB", "Storage": "128 GB", "Rear Camera": "50MP + 8MP + 2MP", "Battery": "6000 mAh, 25W"},
         scores=dict(performance=4.1, battery=4.6, camera=4.1, display=4.4, build=4.0),
         prices=[("Amazon", 16999, 31, 2), ("Flipkart", 17499, 29, 3), ("Samsung Shop", 17999, 27, 5)], history=[19999, 19499, 18999, 18499, 17499, 16999]),
    dict(category="Smartphones", name="iQOO Z9 5G (Brushed Green, 8GB RAM, 256GB Storage)", brand="iQOO", price=21999, mrp=26999, rating=4.3, review_count=12870, seller="iQOO Store",
         specs={"Display": "6.67-inch AMOLED, 120Hz", "Processor": "Dimensity 7200", "RAM": "8 GB", "Storage": "256 GB", "Rear Camera": "50MP Sony IMX882 + 2MP", "Battery": "5000 mAh, 44W"},
         scores=dict(performance=4.6, battery=4.3, camera=4.3, display=4.4, build=4.2),
         prices=[("Amazon", 21999, 19, 2), ("Flipkart", 22499, 17, 3)], history=[24999, 24999, 23999, 22999, 22499, 21999]),
    dict(category="Smartphones", name="realme Narzo 70 5G (Ice Blue, 6GB RAM, 128GB Storage)", brand="realme", price=13999, mrp=17999, rating=3.9, review_count=9320, seller="realme Official",
         specs={"Display": "6.67-inch AMOLED, 120Hz", "Processor": "Dimensity 7050", "RAM": "6 GB", "Storage": "128 GB", "Rear Camera": "50MP + 2MP", "Battery": "5000 mAh, 45W"},
         scores=dict(performance=3.9, battery=4.2, camera=3.4, display=4.1, build=3.8),
         prices=[("Amazon", 13999, 22, 3), ("Flipkart", 13499, 25, 2)], history=[15999, 14499, 12999, 13999, 14499, 13999]),
    # ---------------- Laptops ----------------
    dict(category="Laptops", name="HP 15s Laptop AMD Ryzen 5 5500U, 16GB RAM, 512GB SSD, 15.6-inch FHD", brand="HP", price=42990, mrp=55000, rating=4.1, review_count=8760, seller="HP World",
         specs={"Processor": "AMD Ryzen 5 5500U", "RAM": "16 GB DDR4", "Storage": "512 GB SSD", "Display": "15.6-inch FHD IPS", "Weight": "1.69 kg", "Battery": "41 Wh"},
         scores=dict(performance=4.3, battery=3.6, display=4.0, build=4.0, keyboard=4.2),
         prices=[("Amazon", 42990, 22, 3), ("Flipkart", 43490, 21, 4), ("HP Store", 44999, 18, 6), ("Croma", 44490, 19, 5)], history=[44990, 41990, 43990, 44990, 43990, 42990]),
    dict(category="Laptops", name="Lenovo IdeaPad Slim 3 Intel Core i5 12th Gen, 16GB RAM, 512GB SSD, 15.6-inch FHD", brand="Lenovo", price=52990, mrp=74890, rating=4.2, review_count=5410, seller="Lenovo Exclusive",
         specs={"Processor": "Intel Core i5-12450H", "RAM": "16 GB DDR5", "Storage": "512 GB SSD", "Display": "15.6-inch FHD IPS, 300 nits", "Weight": "1.62 kg", "Battery": "47 Wh"},
         scores=dict(performance=4.5, battery=4.0, display=4.2, build=4.3, keyboard=4.4),
         prices=[("Amazon", 52990, 29, 3), ("Flipkart", 53990, 28, 4)], history=[58990, 57990, 55990, 54990, 53990, 52990]),
    dict(category="Laptops", name="ASUS Vivobook 15 Intel Core i3 13th Gen, 8GB RAM, 512GB SSD, 15.6-inch FHD", brand="ASUS", price=34990, mrp=50990, rating=4.0, review_count=11230, seller="ASUS Store",
         specs={"Processor": "Intel Core i3-1315U", "RAM": "8 GB DDR4", "Storage": "512 GB SSD", "Display": "15.6-inch FHD", "Weight": "1.7 kg", "Battery": "42 Wh"},
         scores=dict(performance=3.7, battery=4.0, display=3.6, build=4.0, keyboard=4.1),
         prices=[("Amazon", 35490, 30, 3), ("Flipkart", 34990, 31, 3), ("Vijay Sales", 36490, 28, 5)], history=[38990, 37990, 36990, 35990, 35490, 34990]),
    dict(category="Laptops", name="Acer Aspire Lite AMD Ryzen 5 5625U, 16GB RAM, 512GB SSD, 15.6-inch FHD", brand="Acer", price=36990, mrp=59990, rating=4.0, review_count=6650, seller="Acer Official",
         specs={"Processor": "AMD Ryzen 5 5625U", "RAM": "16 GB DDR4", "Storage": "512 GB SSD", "Display": "15.6-inch FHD IPS", "Weight": "1.59 kg", "Battery": "50 Wh"},
         scores=dict(performance=4.3, battery=4.4, display=3.9, build=3.7, keyboard=3.9),
         prices=[("Amazon", 36990, 38, 3), ("Flipkart", 37490, 37, 3)], history=[41990, 40990, 39990, 38990, 37990, 36990]),
]

SOURCES = ["Amazon Review", "Flipkart Review", "Amazon Review"]


def _sentiment(r):
    return "positive" if r >= 4.0 else "negative" if r < 3.0 else "neutral"


def _review_text(category, aspect, rating, i):
    pos, neu, neg = PHRASES[category][aspect]
    if rating >= 4.0:
        return pos[i % len(pos)]
    if rating >= 3.0:
        return neu
    return neg[i % len(neg)]


def seed(db):
    if db.query(Product).filter_by(origin="demo").count():
        return
    for d in P:
        p = Product(name=d["name"], brand=d["brand"], category=d["category"], platform="Amazon", seller=d["seller"], price=d["price"], mrp=d["mrp"],
                    rating=d["rating"], review_count=d["review_count"], specs=d["specs"], origin="demo")
        db.add(p)
        db.flush()
        for a, s in d["scores"].items():  # three reviews per aspect spread around the aspect score
            for i, delta in enumerate((0.3, 0.0, -0.5 if s >= 4.0 else -0.9)):
                r = round(max(1, min(5, s + delta)), 1)
                db.add(Review(product_id=p.id, aspect=a, rating=r, text=_review_text(d["category"], a, r, i), source=SOURCES[i], sentiment=_sentiment(r)))
        for pl, pr, dc, days in d["prices"]:
            db.add(PlatformPrice(product_id=p.id, platform=pl, price=pr, discount=dc, delivery_days=days))
        for i, pr in enumerate(d["history"]):
            db.add(PriceHistory(product_id=p.id, months_ago=len(d["history"]) - 1 - i, price=pr))
    db.commit()
