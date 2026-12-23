"""Live price tracking, with SerpApi responses mocked (no network, no quota used)."""
import os, tempfile
from datetime import timedelta
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/live.db"
os.environ["SERPAPI_KEY"] = ""
import pytest
import httpx
from fastapi.testclient import TestClient
from app.main import app
from app import live, models
from app.db import Session


def payload(amazon=1249, flipkart=1279):
    return {"shopping_results": [
        {"title": "boAt Airdopes 141 TWS Earbuds 42H Playtime", "source": "Amazon.in", "extracted_price": amazon, "product_link": "https://www.google.com/shopping/product/1", "delivery": "Free delivery"},
        {"title": "boAt Airdopes 141 Bluetooth Earbuds (Bold Black)", "source": "Flipkart", "extracted_price": flipkart, "product_link": "https://www.google.com/shopping/product/2"},
        {"title": "boAt Airdopes 141 Bluetooth Earbuds", "source": "Flipkart", "extracted_price": flipkart + 100, "product_link": "x"},  # dearer duplicate
        {"title": "Silicone case cover for boAt Airdopes 141", "source": "Amazon.in", "extracted_price": 199},  # accessory: filtered
        {"title": "JBL Tune Beam earbuds", "source": "Croma", "extracted_price": 1299},  # different product: filtered
    ]}


class Fake:
    calls = 0

    def __init__(self, data, status=200):
        self.data, self.status = data, status

    def __call__(self, url, params=None, timeout=None):
        Fake.calls += 1
        assert params["engine"] == "google_shopping" and params["gl"] == "in" and params["api_key"] == "test-key"
        return httpx.Response(self.status, json=self.data)


@pytest.fixture()
def c(monkeypatch):
    monkeypatch.setenv("SERPAPI_KEY", "test-key")
    with TestClient(app) as client:
        yield client
    with Session() as db:
        db.query(models.LivePrice).delete(); db.query(models.Tracked).delete(); db.commit()


def test_parse_filters_accessories_and_other_products():
    with Session() as db:
        pass
    p = type("P", (), {"name": "boAt Airdopes 141 Bluetooth Truly Wireless in Ear Earbuds with 42H Playtime", "brand": "boAt", "price": 1299})()
    offers = live.parse_offers(p, payload())
    assert [(o["platform"], o["price"]) for o in offers] == [("Amazon", 1249), ("Flipkart", 1279)]


def test_live_prices_replace_demo_and_are_cached(c, monkeypatch):
    Fake.calls = 0
    monkeypatch.setattr(httpx, "get", Fake(payload()))
    a = c.get("/products/1/analysis").json()
    pv = a["prices"]
    assert pv["live"]["active"] and pv["live"]["fetched_at"]
    assert [r["platform"] for r in pv["comparison"]] == ["Amazon", "Flipkart"] and all(r["kind"] == "live" for r in pv["comparison"])
    assert pv["comparison"][0]["link"].startswith("https://www.google.com/shopping")
    assert a["product"]["price"] == 1249  # judged at the cheapest live price
    assert "live:Amazon" in a["evidence"]
    c.get("/products/1/analysis")
    assert Fake.calls == 1  # second call served from cache
    r = c.post("/chat", json={"product_id": 1, "question": "Which platform has the lowest price?"}).json()
    assert "Amazon" in r["answer"] and "live" in r["answer"] and "live:Amazon" in r["sources"]


def test_real_history_builds_up_and_replaces_demo(c, monkeypatch):
    monkeypatch.setattr(httpx, "get", Fake(payload()))
    with Session() as db:  # pretend we tracked for three earlier days
        for i, price in enumerate([1399, 1349, 1299]):
            db.add(models.LivePrice(product_id=1, platform="Amazon", price=price, source="serpapi", fetched_at=live.now() - timedelta(days=3 - i)))
        db.commit()
    pv = c.post("/products/1/prices/refresh").json()
    assert pv["offers"][0]["price"] == 1249 and len(pv["history"]) == 4
    a = c.get("/products/1/analysis").json()["prices"]
    assert a["history_source"] == "live" and a["history"][-1]["price"] == 1249
    assert a["best_time"]["recommendation"] == "Buy Now" and "tracked real prices" in a["best_time"]["disclaimer"]


def test_track_and_background_due(c, monkeypatch):
    monkeypatch.setattr(httpx, "get", Fake(payload(amazon=1149)))
    assert c.put("/products/1/track", json={"target_price": 1200}).json()["tracked"]
    t = c.get("/tracked").json()[0]
    assert t["live_price"] == 1149 and t["target_hit"] and t["points"] == 1
    with Session() as db:
        assert live.due_for_tracking(db) == []  # just fetched
        db.query(models.LivePrice).update({models.LivePrice.fetched_at: live.now() - timedelta(days=2)}); db.commit()
        assert [p.id for p in live.due_for_tracking(db)] == [1]
    assert c.delete("/products/1/track").json() == {"tracked": False} and c.get("/tracked").json() == []


def test_api_failure_falls_back_to_demo(c, monkeypatch):
    monkeypatch.setattr(httpx, "get", Fake({"error": "Invalid API key."}, status=401))
    pv = c.get("/products/2/analysis").json()["prices"]
    assert not pv["live"]["active"] and "Invalid API key" in pv["live"]["error"] and pv["comparison"][0]["kind"] == "demo"
    assert c.post("/products/2/prices/refresh").status_code == 502


def test_screenshot_price_is_recorded_as_real_history(c, monkeypatch):
    monkeypatch.setattr(httpx, "get", Fake({"shopping_results": []}))
    c.post("/products/3/analysis", json={"price": 1899, "platform": "Flipkart", "source": "screenshot"})
    c.post("/products/3/analysis", json={"price": 1899, "platform": "Flipkart", "source": "screenshot"})
    h = c.get("/products/3/prices/history").json()
    assert len(h) == 1 and h[0]["price"] == 1899 and h[0]["source"] == "screenshot"


def test_live_off_without_key(monkeypatch):
    monkeypatch.setenv("SERPAPI_KEY", "")
    with TestClient(app) as client:
        assert client.get("/config").json()["live_prices"] is False
        assert client.post("/products/1/prices/refresh").status_code == 400
