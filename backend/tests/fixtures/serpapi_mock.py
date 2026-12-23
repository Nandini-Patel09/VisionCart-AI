"""Realistic SerpApi responses (shapes follow serpapi.com docs for google_shopping and google_immersive_product)."""
SHOPPING = {"shopping_results": [
    {"position": 1, "title": "Samsung Galaxy M35 5G (Moonlight Blue, 8GB RAM, 128GB Storage)", "source": "Amazon.in", "extracted_price": 15999,
     "rating": 4.2, "reviews": 21543, "immersive_product_page_token": "TOKEN_M35", "thumbnail": "https://example.test/m35.jpg"},
    {"position": 2, "title": "Samsung Galaxy M35 5G Back Cover Case", "source": "Flipkart", "extracted_price": 249, "immersive_product_page_token": "TOKEN_CASE"},
    {"position": 3, "title": "Samsung Galaxy M55 5G (Denim Black, 8GB, 256GB)", "source": "Flipkart", "extracted_price": 26999, "immersive_product_page_token": "TOKEN_M55"},
]}
IMMERSIVE = {"product_results": {
    "title": "Samsung Galaxy M35 5G (8GB RAM, 128GB)", "brand": "Samsung", "rating": 4.2, "reviews": 21543,
    "thumbnails": ["https://example.test/m35-1.jpg"],
    "stores": [
        {"name": "Amazon.in", "link": "https://www.amazon.in/dp/B0D1", "title": "Samsung Galaxy M35 5G", "price": "₹15,999", "extracted_price": 15999,
         "original_price": "₹24,499", "extracted_original_price": 24499, "shipping": "Free delivery"},
        {"name": "Flipkart", "link": "https://www.flipkart.com/samsung-galaxy-m35/p/itm1", "price": "₹16,499", "extracted_price": 16499, "details_and_offers": ["Free delivery by Mon"]},
        {"name": "Croma", "link": "https://www.croma.com/p/1", "price": "₹17,999", "extracted_price": 17999},
    ],
    "about_the_product": {"description": "Samsung Galaxy M35 5G smartphone", "features": [
        {"title": "Display", "value": "6.6 inch Super AMOLED, 120Hz"}, {"title": "Battery", "value": "6000 mAh"},
        {"title": "Processor", "value": "Exynos 1380"}, {"title": "Rear camera", "value": "50MP + 8MP + 2MP"}]},
    "ratings": [{"stars": 5, "amount": 12000}, {"stars": 4, "amount": 5000}, {"stars": 3, "amount": 2000}, {"stars": 2, "amount": 900}, {"stars": 1, "amount": 1643}],
    "user_reviews": [
        {"title": "Battery monster", "text": "Battery easily lasts two days. The AMOLED display is bright and smooth.", "source": "Amazon.in", "rating": 5, "date": "2 weeks ago"},
        {"title": "Good phone", "text": "Camera is decent in daylight but low light photos are poor. Performance is smooth for daily use.", "source": "Flipkart", "rating": 4, "date": "1 month ago"},
        {"title": "Heating", "text": "Phone heats while gaming and charging is slow.", "source": "Flipkart", "rating": 3, "date": "3 weeks ago"},
        {"title": "Worth the price", "text": "Great value for money.", "source": "Amazon.in", "rating": 5},
        {"title": "Okay", "text": "Delivered on time", "source": "Amazon.in", "rating": 4},
    ],
    "more_options": [
        {"title": "Redmi Note 14 5G (8GB, 128GB)", "extracted_price": 15499, "rating": 4.3, "reviews": 8200, "thumbnail": "https://example.test/r.jpg"},
        {"title": "Samsung Galaxy M55 5G", "extracted_price": 26999, "rating": 4.1, "reviews": 3000},
        {"title": "iQOO Z9 5G", "extracted_price": 18999, "rating": 4.4, "reviews": 9000},
    ],
}}
