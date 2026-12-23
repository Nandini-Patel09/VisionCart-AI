"""Real-product mode (any product, real data), with SerpApi mocked: no network, no quota used."""
import os, tempfile
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/real.db"
os.environ["SERPAPI_KEY"] = ""
import pytest, httpx
from fastapi.testclient import TestClient
from app.main import app
from app import real
from tests.fixtures.serpapi_mock import SHOPPING, IMMERSIVE

calls = []


AMAZON = {"organic_results": [
    {"title": "Samsung Galaxy M35 5G Back Cover", "extracted_price": 299, "link": "https://www.amazon.in/dp/CASE"},
    {"title": "Samsung Galaxy M35 5G (Moonlight Blue, 8GB RAM, 128GB Storage)", "extracted_price": 15799, "rating": 4.2, "reviews": 21000,
     "link": "https://www.amazon.in/dp/B0D1", "delivery": ["FREE delivery Tue"]}]}
FLIPKART = {"organic_results": [{"title": "SAMSUNG Galaxy M35 5G (Thunder Grey, 128 GB) (8 GB RAM)", "extracted_price": 16299, "rating": 4.3, "reviews": 9000,
                                 "link": "https://www.flipkart.com/samsung-galaxy-m35/p/itm"}]}


ALT = {"shopping_results": [
    {"title": "Samsung Galaxy M35 5G (Daybreak Blue, 8GB, 128GB)", "extracted_price": 15499, "rating": 4.3, "reviews": 30000, "source": "Amazon.in"},
    {"title": "Redmi Note 13 5G (Arctic White, 8GB, 256GB)", "extracted_price": 14999, "rating": 4.5, "reviews": 52000, "source": "Flipkart", "product_link": "https://g.test/redmi"},
    {"title": "Vivo T3 5G (Crystal Flake, 8GB, 256GB)", "extracted_price": 16999, "rating": 4.8, "reviews": 9, "source": "Flipkart"},
    {"title": "Nokia 105 Classic", "extracted_price": 999, "rating": 4.6, "reviews": 8000, "source": "Amazon.in"},
    {"title": "Motorola Edge 50 Fusion 5G", "extracted_price": 17999, "rating": 4.6, "reviews": 900, "source": "ubuy"},
]}


def fake_get(url, params=None, timeout=None):
    calls.append(params["engine"])
    if params["engine"] == "amazon":
        assert params["amazon_domain"] == "amazon.in"
        return httpx.Response(200, json=AMAZON)
    if params["engine"] == "flipkart":
        return httpx.Response(200, json=FLIPKART)
    if params["engine"] == "google_shopping" and " under " in params["q"]:
        return httpx.Response(200, json=ALT)
    if params["engine"] == "google_shopping":
        assert params["gl"] == "in"
        return httpx.Response(200, json=SHOPPING)
    assert params["page_token"] == "TOKEN_M35" and params["more_stores"] == "true"
    return httpx.Response(200, json=IMMERSIVE)


@pytest.fixture()
def c(monkeypatch):
    monkeypatch.setenv("SERPAPI_KEY", "test-key")
    monkeypatch.setattr(httpx, "get", fake_get)
    calls.clear()
    with TestClient(app) as client:
        yield client


@pytest.mark.parametrize("text,expected", [
    ("https://www.amazon.in/Samsung-Galaxy-Moonlight-Storage-Without/dp/B0D812/ref=sr_1_1", "Samsung Galaxy Moonlight Storage Without"),
    ("https://www.flipkart.com/samsung-galaxy-m35-5g-moonlight-blue-128-gb/p/itm4c?pid=MOB", "samsung galaxy m35 5g moonlight blue 128 gb"),
    ("Samsung Galaxy M35 5G", "Samsung Galaxy M35 5G"),
    ("amazon.in\nVisit the Samsung Store\nSamsung Galaxy M35 5G (Moonlight Blue, 8GB RAM,\n128GB Storage) | 6000mAh Battery\n4.2 ★ 21,543 ratings\n₹15,999 -35%\nSold by Appario",
     "Samsung Galaxy M35 5G (Moonlight Blue, 8GB RAM, 128GB Storage) | 6000mAh Battery"),
])
def test_product_query(text, expected):
    assert real.product_query(text) == expected


def test_review_aspects():
    rows = real.review_rows(1, IMMERSIVE["product_results"]["user_reviews"])
    by = {}
    for r in rows:
        by.setdefault(r.aspect, []).append(r)
    assert {"battery", "display", "camera", "performance", "value"} <= set(by)
    assert any(r.rating <= 2.5 for r in by["camera"])          # "low light photos are poor" inside a 4-star review
    assert all(r.sentiment == "positive" for r in by["display"])
    assert by["delivery"][0].text == "Delivered on time."


def test_any_product_end_to_end_with_real_data(c):
    r = c.post("/analyze/text", json={"text": "Samsung Galaxy M35 5G Moonlight Blue 8GB 128GB ₹15,999 amazon.in"}).json()
    assert r["mode"] == "live" and r["product"]["origin"] == "live" and r["product"]["category"] == "Smartphones"
    assert r["product"]["specs"]["Battery"] == "6000 mAh" and r["detected"]["price"] == 15999
    assert calls == ["google_shopping", "google_immersive_product", "amazon", "flipkart"]
    pid = r["product_id"]
    a = c.post(f"/products/{pid}/analysis", json={"source": "text"}).json()
    assert len(calls) == 4  # cached: no extra searches
    pv = a["prices"]
    assert [x["platform"] for x in pv["comparison"]] == ["Amazon", "Flipkart", "Croma"]
    assert pv["comparison"][0]["price"] == 15799 and pv["comparison"][0]["link"] == "https://www.amazon.in/dp/B0D1"  # direct Amazon listing beats Google's
    assert pv["comparison"][1]["price"] == 16299
    assert [x["platform"] for x in pv["not_covered"]] == ["Blinkit", "Zepto"] and all(x["search_url"] for x in pv["not_covered"])
    assert pv["history_source"] == "live" and pv["real_points"] == 1
    rec = a["recommendation"]
    assert rec["verdict"] in ("Worth Buying", "Consider Alternatives", "Not Recommended")
    for claim in rec["pros"] + rec["cons"]:
        assert all(s in a["evidence"] for s in claim["sources"])
    assert "Real data" in a["disclaimer"]
    assert 3.0 < a["health_report"]["aspects"]["battery"]["score"] < 4.5 and a["health_report"]["rating_breakdown"][0]["stars"] == 5
    alts = a["alternatives"]
    assert alts[0]["name"].startswith(("Redmi", "iQOO")) and alts[0]["product_id"] is None
    assert all("M55" not in x["name"] for x in alts)  # pricier and lower rated
    chat = c.post("/chat", json={"product_id": pid, "question": "How is the camera in low light?"}).json()
    assert "low light" in chat["answer"] and chat["sources"]


def test_same_query_reuses_import(c):
    a = c.post("/analyze/text", json={"text": "Galaxy M35 test"}).json()
    b = c.post("/analyze/text", json={"text": "Galaxy M35 test"}).json()
    assert a["product_id"] == b["product_id"] and calls.count("google_shopping") == 1


def test_shipping_counts_and_unrated_import_listing_not_picked(monkeypatch):
    shop = {"shopping_results": [
        {"title": "Wired Lightning Ear Buds for iPhone 14 13 Earphones", "source": "ubuy", "extracted_price": 1427, "immersive_product_page_token": "UBUY"},
        {"title": "Wired Lightning Earphones for iPhone 14 13", "source": "Amazon.in", "extracted_price": 499, "rating": 4.0, "reviews": 1200, "immersive_product_page_token": "AMZ"}]}
    pages = {"UBUY": {"title": "Wired Lightning Ear Buds for iPhone 14 13", "stores": [{"name": "ubuy", "extracted_price": 1427, "shipping": "+ ₹2,400"}]},
             "AMZ": {"title": "Wired Lightning Earphones for iPhone 14 13", "rating": 4.0, "reviews": 1200,
                     "stores": [{"name": "ubuy", "title": "Wired Lightning Earphones iPhone", "extracted_price": 900, "shipping": "+ ₹2,400"},
                                {"name": "Amazon.in", "title": "Wired Lightning Earphones iPhone", "extracted_price": 499, "link": "https://www.amazon.in/dp/E"}]}}

    def fake(url, params=None, timeout=None):
        e = params["engine"]
        if e == "google_shopping":
            return httpx.Response(200, json=shop)
        if e == "amazon":
            return httpx.Response(200, json={"organic_results": []})
        if e == "flipkart":
            return httpx.Response(200, json={"organic_results": [{"title": "Wired Lightning Earphones for iPhone 14 13 with Mic", "extracted_price": 449,
                                                                  "rating": 3.9, "reviews": 300, "link": "https://www.flipkart.com/x/p/y"}]})
        return httpx.Response(200, json={"product_results": pages[params["page_token"]]})

    monkeypatch.setenv("SERPAPI_KEY", "test-key")
    monkeypatch.setattr(httpx, "get", fake)
    with TestClient(app) as c:
        r = c.post("/analyze/text", json={"text": "Wired Lightning Ear Buds for iPhone 14 13"}).json()
        assert r["product"]["name"] == "Wired Lightning Earphones for iPhone 14 13"  # the rated Amazon listing, not the unrated import
        pv = c.post(f"/products/{r['product_id']}/analysis", json={"source": "text"}).json()["prices"]
        rows = {x["platform"]: x for x in pv["comparison"]}
        assert pv["comparison"][0]["platform"] == "Flipkart" and rows["ubuy"]["total"] == 3300 and pv["comparison"][-1]["platform"] == "ubuy"
        assert {x["platform"] for x in pv["not_covered"]} == {"Blinkit", "Zepto"}
        # a platform read from the pasted text without a price must not relabel the header: header = a row of the table
        a = c.post(f"/products/{r['product_id']}/analysis", json={"platform": "Amazon", "source": "text"}).json()
        top = a["prices"]["comparison"][0]
        assert a["product"]["platform"] == top["platform"] == "Flipkart" and a["product"]["link"] == top["link"]
        a = c.post(f"/products/{r['product_id']}/analysis", json={"platform": "Amazon", "price": 520, "source": "screenshot"}).json()
        assert a["product"]["platform"] == "Amazon" and any(x["platform"] == "Amazon" and x["kind"] == "screenshot" for x in a["prices"]["comparison"])


def test_nothing_found(c, monkeypatch):
    monkeypatch.setattr(httpx, "get", lambda *a, **k: httpx.Response(200, json={"shopping_results": []}))
    r = c.post("/analyze/text", json={"text": "qwertyuiop gadget"}).json()
    assert r["product_id"] is None


def test_api_error_is_reported(c, monkeypatch):
    monkeypatch.setattr(httpx, "get", lambda *a, **k: httpx.Response(401, json={"error": "Invalid API key."}))
    r = c.post("/analyze/text", json={"text": "anything"})
    assert r.status_code == 502 and "Invalid API key" in r.json()["detail"]


@pytest.mark.parametrize("title,n", [("Simple Kind to Skin Refreshing Facial Wash Gel (150ml) - Pack of 6", 6), ("Simple refreshing facial gel wash 150 ml 5.1 oz (pack of 2) (2)", 2),
                                     ("Facial Wash 2 x 150ml", 2), ("Facial wash combo", 2), ("Simple Facial Wash Gel 150ml", 1), ("Galaxy M35 8GB 128GB", 1), ("Pack of 1", 1)])
def test_pack_count(title, n):
    assert real.pack_count(title) == n


def test_single_unit_preferred_and_variant_followed(monkeypatch):
    shop = {"shopping_results": [
        {"title": "Simple Kind to Skin Refreshing Facial Wash Gel (150ml) - Pack of 6", "source": "desertcart", "extracted_price": 4812, "immersive_product_page_token": "SIX"},
        {"title": "Simple refreshing facial gel wash 150 ml (pack of 2)", "source": "ubuy", "extracted_price": 3228, "immersive_product_page_token": "TWO"},
    ]}
    pages = {
        "SIX": {"title": "Simple Kind to Skin Refreshing Facial Wash Gel (150ml) - Pack of 6", "rating": 4.8, "reviews": 51400,
                "stores": [{"name": "desertcart", "title": "Simple Facial Wash Pack of 6", "extracted_price": 4812}]},
        "TWO": {"title": "Simple refreshing facial gel wash 150 ml (pack of 2)", "rating": 4.8, "reviews": 51400,
                "variants": [{"title": "Pack size", "items": [{"name": "Pack of 2", "selected": True}, {"name": "Pack of 1", "serpapi_link": "https://serpapi.com/search.json?engine=google_immersive_product&page_token=ONE"}]}],
                "stores": [{"name": "ubuy", "title": "Simple refreshing facial gel wash (pack of 2)", "extracted_price": 3228}]},
        "ONE": {"title": "Simple Kind to Skin Refreshing Facial Wash Gel 150 ml", "rating": 4.8, "reviews": 51400,
                "stores": [{"name": "Amazon.in", "title": "Simple Refreshing Facial Wash 150 ml", "extracted_price": 349, "link": "https://www.amazon.in/dp/X"},
                           {"name": "Nykaa", "title": "Simple Refreshing Facial Wash", "extracted_price": 365},
                           {"name": "ubuy", "title": "Simple Facial Wash 150ml Pack of 3", "extracted_price": 2100}],
                "user_reviews": [{"text": "Gentleness:refreshing Cleansing effectiveness:washes dirt without stripping skin. Smells nice.", "rating": 5, "source": "Amazon.in"}]},
    }

    def fake(url, params=None, timeout=None):
        if params["engine"] == "google_shopping":
            return httpx.Response(200, json=shop)
        return httpx.Response(200, json={"product_results": pages[params["page_token"]]})

    monkeypatch.setenv("SERPAPI_KEY", "test-key")
    monkeypatch.setattr(httpx, "get", fake)
    with TestClient(app) as c:
        r = c.post("/analyze/text", json={"text": "Simple Refreshing Facial Wash Gel 150ml pack of 1"}).json()
        assert r["product"]["name"] == "Simple Kind to Skin Refreshing Facial Wash Gel 150 ml" and r["pack"]["note"] is None
        a = c.post(f"/products/{r['product_id']}/analysis", json={"source": "text"}).json()
        assert [x["platform"] for x in a["prices"]["comparison"]] == ["Amazon", "Nykaa"]  # pack of 3 offer dropped
        assert a["product"]["price"] == 349 and a["health_report"]["overall_rating"] == 4.8
        aspects = a["health_report"]["aspects"]
        assert {"skin feel", "effectiveness", "fragrance"} <= set(aspects)
        # plain name (no pack size) also prefers single unit when no single listing exists: falls back with a note
        shop["shopping_results"] = shop["shopping_results"][:1]
        r = c.post("/analyze/text", json={"text": "Simple Kind to Skin Facial Wash"}).json()
        assert r["pack"]["found"] == 6 and "pack of 6" in r["pack"]["note"]
        pv = c.post(f"/products/{r['product_id']}/analysis", json={"source": "text"}).json()["prices"]
        assert pv["units"] == 6 and pv["comparison"][0]["per_unit"] == 802 and pv["comparison"][0]["imported"]


def test_first_day_is_honest_and_alternatives_search_runs_once(c):
    r = c.post("/analyze/text", json={"text": "Samsung Galaxy M35 5G Moonlight Blue 8GB 128GB"}).json()
    pid = r["product_id"]
    a = c.post(f"/products/{pid}/analysis", json={"source": "text"}).json()
    bt = a["prices"]["best_time"]
    assert bt["recommendation"] == "Too Early to Tell" and bt["expected_range"] is None and bt["confidence"] == "Not enough data"
    assert bt["days_needed"] == 2 and "No past prices are invented" in bt["disclaimer"]
    assert a["alt_search"] == {**a["alt_search"], "done": False, "query": "smartphone under 20000"}
    n = len(calls)
    s = c.post(f"/products/{pid}/alternatives/search").json()
    assert calls[n:] == ["google_shopping"] and s["alt_search"]["done"] and s["alt_search"]["found"] == 5
    names = [x["name"] for x in s["alternatives"]]
    assert any(x.startswith("Redmi Note 13") for x in names)
    assert not any(x.startswith(("Samsung Galaxy M35", "Vivo T3", "Nokia", "Motorola")) for x in names)  # same model, 9 ratings, out of range, import store
    redmi = next(x for x in s["alternatives"] if x["name"].startswith("Redmi Note 13"))
    assert all(src in s["evidence"] for src in redmi["sources"]) and redmi["link"] == "https://g.test/redmi"
    c.post(f"/products/{pid}/alternatives/search")
    assert calls.count("google_shopping") == 2  # cached for a week: no second search
    a = c.get(f"/products/{pid}/analysis").json()
    assert any(x["name"].startswith("Redmi Note 13") for x in a["alternatives"]) and all(s in a["evidence"] for x in a["alternatives"] for s in x["sources"])
