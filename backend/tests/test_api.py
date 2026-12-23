import os, tempfile
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/t.db"
os.environ["SERPAPI_KEY"] = ""  # API tests run on demo prices; live prices are tested in test_live.py
import pytest
from fastapi.testclient import TestClient
from app.main import app


@pytest.fixture(scope="module")
def c():
    with TestClient(app) as client:
        yield client


def _pid(c, text):
    r = c.post("/analyze/text", json={"text": text}).json()
    assert r["product_id"], r
    return r


def test_catalog_has_three_categories(c):
    assert c.get("/health").json()["status"] == "ok"
    cats = {p["category"] for p in c.get("/products").json()}
    assert cats == {"Earbuds", "Smartphones", "Laptops"}
    assert all(p["category"] == "Laptops" for p in c.get("/products?category=Laptops").json())


def test_screenshot_text_extraction(c):
    r = _pid(c, "amazon.in boAt Airdopes 141 Bluetooth Truly Wireless Earbuds 4.2 out of 5 stars (65,432 ratings) ₹1,299 Sold by boAt Official Store")
    d = r["detected"]
    assert d["price"] == 1299 and d["platform"] == "Amazon" and d["rating"] == 4.2 and d["review_count"] == 65432
    assert "boAt Official Store" in d["seller_text"]
    assert r["product"]["category"] == "Earbuds"


@pytest.mark.parametrize("text,cat", [
    ("Samsung Galaxy M35 5G Thunder Grey ₹16,999 Flipkart", "Smartphones"),
    ("Lenovo IdeaPad Slim 3 12th Gen i5 laptop Rs. 52,990", "Laptops"),
    ("iQOO Z9 5G 8GB 256GB", "Smartphones"),
])
def test_matching_across_categories(c, text, cat):
    assert _pid(c, text)["product"]["category"] == cat


def test_common_ocr_misreads(c):
    r = _pid(c, "flipkart.com\nSamsung Galaxy M35 5G (Thunder Grey, 8GB RAM,\n4.2 * 21,540 Ratings & 1,980 Reviews\n%16,499 21.400\nSeller: SuperComNet")
    d = r["detected"]
    assert d["price"] == 16499 and d["rating"] == 4.2 and d["review_count"] == 21540 and d["platform"] == "Flipkart"
    assert _pid(c, "Get 48% off boAt Airdopes 141 Rs. 1,299")["detected"]["price"] == 1299


def test_unknown_product_gives_suggestions(c):
    r = c.post("/analyze/text", json={"text": "random kitchen blender 500W"}).json()
    assert r["product_id"] is None and r["suggestions"] == []
    r = c.post("/analyze/text", json={"text": "some Samsung phone"}).json()
    assert r["product_id"] is None and "Samsung" in r["suggestions"][0]["name"]


def test_analysis_is_evidence_linked(c):
    for p in c.get("/products").json():
        a = c.get(f"/products/{p['id']}/analysis").json()
        rec = a["recommendation"]
        assert rec["verdict"] in ("Worth Buying", "Consider Alternatives", "Not Recommended")
        for claim in rec["pros"] + rec["cons"]:
            assert claim["sources"] and all(s in a["evidence"] for s in claim["sources"])  # grounding rule
        for asp in a["health_report"]["aspects"].values():
            assert all(s in a["evidence"] for s in asp["sources"])
        assert a["prices"]["comparison"][0]["best_price"] and a["prices"]["best_time"]["disclaimer"]
        assert len(a["prices"]["history"]) == 6


def test_screenshot_values_drive_decision(c):
    pid = _pid(c, "boAt Airdopes 141")["product_id"]
    a = c.post(f"/products/{pid}/analysis", json={"price": 1299, "platform": "Flipkart", "source": "screenshot"}).json()
    assert a["recommendation"]["verdict"] == "Worth Buying"
    assert a["prices"]["screenshot_price"] == 1299 and a["prices"]["cheapest_platform"] == "Flipkart"
    cheap = c.post(f"/products/{pid}/analysis", json={"price": 1199, "platform": "Amazon", "source": "screenshot"}).json()
    top = cheap["prices"]["comparison"][0]
    assert top["platform"] == "Amazon" and top["observed"] and top["price"] == 1199 and "price:screenshot" in cheap["evidence"]
    assert [r["platform"] for r in cheap["prices"]["comparison"]].count("Amazon") == 1
    r = c.post("/chat", json={"product_id": pid, "question": "Which platform has the lowest price?", "price": 1199, "platform": "Amazon"}).json()
    assert "Amazon" in r["answer"] and "price:screenshot" in r["evidence"]
    assert a["alternatives"]
    expensive = c.post(f"/products/{pid}/analysis", json={"price": 2499}).json()
    assert expensive["recommendation"]["score"] < a["recommendation"]["score"]


def test_history(c):
    h = c.get("/analyses").json()
    assert h and {"name", "verdict", "score", "created_at"} <= set(h[0])


def test_chat_is_grounded(c):
    pid = _pid(c, "boAt Airdopes 141")["product_id"]
    ask = lambda q: c.post("/chat", json={"product_id": pid, "question": q}).json()
    for q in ("How is the battery life?", "Is this product worth buying?", "Which platform has the lowest price?",
              "Should I buy now or wait?", "Is it good for students?", "Compare with Realme Buds T300"):
        r = ask(q)
        assert r["sources"] and all(s in r["evidence"] for s in r["sources"]), q
    assert "Flipkart" in ask("Which platform has the lowest price?")["answer"]
    assert "Realme" in ask("Compare with Realme Buds T300")["answer"]
    assert "Insufficient" in ask("zzz qqq")["answer"]


def test_errors(c):
    assert c.get("/products/9999/analysis").status_code == 404
    assert c.post("/analyze/upload", files={"file": ("a.txt", b"hello", "text/plain")}).status_code == 400
