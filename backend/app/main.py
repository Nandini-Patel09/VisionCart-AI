from contextlib import asynccontextmanager
from types import SimpleNamespace
from typing import Literal
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import inspect
from sqlalchemy.orm import Session as S
from .db import Base, engine, Session, get_db
import asyncio, logging
from . import models, logic, live as livep, real
from .seed import seed, P


def _schema_ok():
    """Rebuild the demo database if it was created by an older version of the app."""
    insp = inspect(engine)
    if not insp.has_table("products"):
        return True
    cols = {c["name"] for c in insp.get_columns("reviews")} if insp.has_table("reviews") else set()
    pcols = {c["name"] for c in insp.get_columns("products")}
    if not insp.has_table("live_prices") or "origin" not in pcols or "sentiment" not in cols or "mrp" not in pcols or not insp.has_table("analyses") or \
            "created_at" not in {c["name"] for c in insp.get_columns("analyses")}:
        return False
    with Session() as db:
        return db.query(models.Product).filter_by(origin="demo").count() == len(P)


def _migrate():
    """Add columns introduced by newer versions without wiping saved prices and analyses."""
    insp = inspect(engine)
    if insp.has_table("live_prices") and "shipping" not in {c["name"] for c in insp.get_columns("live_prices")}:
        with engine.begin() as con:
            con.exec_driver_sql("ALTER TABLE live_prices ADD COLUMN shipping FLOAT DEFAULT 0")


@asynccontextmanager
async def lifespan(app):
    if not _schema_ok():
        Base.metadata.drop_all(engine)
    _migrate()
    Base.metadata.create_all(engine)
    with Session() as db:
        seed(db)
    task = asyncio.create_task(_tracker())
    yield
    task.cancel()


async def _tracker():
    """Background price tracking: refresh tracked products every TRACK_INTERVAL_HOURS (checked every 30 minutes)."""
    while True:
        try:
            if livep.enabled():
                def work():
                    with Session() as db:
                        for p in livep.due_for_tracking(db):
                            livep.refresh(db, p, force=True)
                await asyncio.to_thread(work)
        except Exception:
            logging.exception("price tracker failed")
        await asyncio.sleep(1800)


app = FastAPI(title="VisionCart AI", description="Screenshot-to-decision shopping companion (seeded demo catalog).", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"], allow_methods=["*"], allow_headers=["*"])


class TextIn(BaseModel):
    text: str = Field(min_length=1, max_length=5000)


class ChatIn(BaseModel):
    product_id: int
    question: str = Field(min_length=1, max_length=500)
    price: float | None = Field(default=None, gt=0, le=100_000_000)  # screenshot-observed price, if any
    platform: str | None = Field(default=None, max_length=50)


class TrackIn(BaseModel):
    target_price: float | None = Field(default=None, gt=0, le=100_000_000)


class AnalysisIn(BaseModel):
    price: float | None = Field(default=None, gt=0, le=100_000_000)
    rating: float | None = Field(default=None, ge=1, le=5)
    review_count: int | None = Field(default=None, ge=0)
    platform: str | None = Field(default=None, max_length=50)
    source: Literal["screenshot", "text", "sample"] = "sample"


def _prod(db, pid):
    p = db.get(models.Product, pid)
    if not p:
        raise HTTPException(404, "Product not found")
    return p


def _card(p):
    return {"id": p.id, "name": p.name, "brand": p.brand, "category": p.category, "price": p.price, "mrp": p.mrp, "rating": p.rating,
            "review_count": p.review_count, "origin": p.origin, "image": p.image}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/products")
def products(category: str | None = None, db: S = Depends(get_db)):
    q = db.query(models.Product).filter_by(origin="demo")  # quick-pick list; real products are looked up on demand
    if category:
        q = q.filter(models.Product.category == category)
    return [_card(p) for p in q.order_by(models.Product.category, models.Product.id)]


def _extract(text, db):
    r = logic.parse_text(text, db)
    r["ocr_text"] = text
    r["mode"] = "live" if livep.enabled() else "demo"
    if livep.enabled():  # real mode: look the product up on Google Shopping instead of the demo catalog
        try:
            found = real.lookup(db, text)
        except Exception as e:
            raise HTTPException(502, f"Live product lookup failed: {e}")
        p = found["product"]
        r.update(product_id=p.id if p else None, match_confidence=found["confidence"], suggestions=found["suggestions"], query=found["query"], pack=found.get("pack"))
        r["detected"]["product_name"] = p.name if p else None
    if r["product_id"]:
        p = _prod(db, r["product_id"])
        r["product"] = {**_card(p), "seller": p.seller, "specs": p.specs, "fetched_at": p.fetched_at.isoformat() + "Z" if p.fetched_at else None}
    return r


@app.post("/analyze/text")  # OCR text / pasted name or link -> structured fields + catalog match
def analyze_text(body: TextIn, db: S = Depends(get_db)):
    return _extract(body.text, db)


@app.post("/analyze/upload")
async def analyze_upload(file: UploadFile = File(...), db: S = Depends(get_db)):
    if file.content_type not in ("image/png", "image/jpeg", "image/webp"):
        raise HTTPException(400, "Use a JPG, PNG or WEBP image")
    data = await file.read()
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(400, "The image is larger than 10 MB")
    try:
        text = logic.ocr_image(data)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except RuntimeError as e:
        raise HTTPException(501, str(e))
    return _extract(text, db)


def _header_store(p, live, observed):
    """Store name and link for the product header, always taken from one and the same offer in the price table."""
    offers = live["offers"]
    if observed:  # the price on the user's screenshot is what is being judged
        same = next((o for o in offers if o["platform"].lower() == observed[0].lower()), None)
        return {"platform": observed[0], "link": same["link"] if same else None}
    if offers:
        best = min(offers, key=lambda o: o["price"] + (o.get("shipping") or 0))
        return {"platform": best["platform"], "link": best["link"] or None}
    return {"platform": p.platform, "link": None}


def _analysis(pid: int, snapshot: AnalysisIn | None, db: S, log: bool = True):
    p = _prod(db, pid)
    # Screenshot-observed values drive the decision; catalog reviews and specs stay the evidence.
    analyzed = SimpleNamespace(
        id=p.id, name=p.name, category=p.category, mrp=p.mrp, specs=p.specs,
        price=snapshot.price if snapshot and snapshot.price is not None else p.price,
        rating=snapshot.rating if snapshot and snapshot.rating is not None else p.rating,
        review_count=snapshot.review_count if snapshot and snapshot.review_count is not None else p.review_count,
    )
    observed = (snapshot.platform, snapshot.price) if snapshot and snapshot.platform and snapshot.price else None
    live = livep.refresh(db, p)
    if observed:
        livep.record_screenshot(db, p.id, *observed)
        live["history"] = livep.history(db, p.id)
    elif live["offers"] and not (snapshot and snapshot.price):
        best = min(live["offers"], key=lambda o: o["price"] + (o.get("shipping") or 0))
        analyzed.price = best["price"] + (best.get("shipping") or 0)  # judge the cheapest real price, delivery included
    v = logic.verdict(db, analyzed, observed, live)
    pv = logic.price_view(db, analyzed, observed, live)
    asp = logic.aspect_scores(db, pid)
    if snapshot and snapshot.price is not None:
        pv["screenshot_platform"] = snapshot.platform
        pv["screenshot_price"] = snapshot.price
    if log:
        db.add(models.Analysis(product_id=pid, verdict=v["verdict"], score=v["score"], price=analyzed.price, source=snapshot.source if snapshot else "sample"))
        db.commit()
    return {"product": {**_card(p), "price": analyzed.price, "rating": analyzed.rating, "review_count": analyzed.review_count,
                        "seller": p.seller, "specs": p.specs, "units": real.pack_count(p.name),
                        **_header_store(p, live, observed)},
            "recommendation": v, "prices": pv,
            # Real products: the overall rating is the store rating from all ratings, not the few reviews Google shows.
            "health_report": {"overall_rating": p.rating if p.origin == "live" and p.rating else round(sum(a["score"] for a in asp.values()) / len(asp), 1) if asp else p.rating,
                              "overall_from": "ratings" if p.origin == "live" and p.rating else "reviews", "aspects": asp,
                              "rating_breakdown": p.rating_breakdown,
                              "review_insights": logic.review_insights(db, pid)},
            "alternatives": logic.alternatives(db, p), "alt_search": _alt_info(db, p),
            "evidence": {**logic.evidence(db, p, live), **({"price:screenshot": {"type": "price", "text": f"{observed[0]}: ₹{observed[1]:,.0f} (read from your screenshot)", "source": "Your screenshot"}} if observed else {})},
            "disclaimer": (f"Real data: prices, specifications, ratings and user reviews come from Google Shopping India (via SerpApi), fetched {p.fetched_at:%d %b %Y %H:%M} UTC. Aspect scores are computed from those reviews." if p.origin == "live" else
                           "Prices are live from Google Shopping (via SerpApi); specifications and reviews of this sample product are seeded demo data." if live["offers"] else
                           "Demo mode: specifications, reviews, platform prices and price history are seeded demo data. Add a SerpApi key for real products.") +
                          " VisionCart AI does not place orders."}


@app.get("/products/{pid}/analysis")
def analysis(pid: int, log: bool = True, db: S = Depends(get_db)):
    return _analysis(pid, None, db, log)


@app.post("/products/{pid}/analysis")
def analysis_from_screenshot(pid: int, body: AnalysisIn, log: bool = True, db: S = Depends(get_db)):
    return _analysis(pid, body, db, log)


@app.get("/config")
def config():
    return {"live_prices": livep.enabled(), "mode": "live" if livep.enabled() else "demo", "cache_hours": livep.ttl().total_seconds() / 3600, "track_interval_hours": livep.track_interval().total_seconds() / 3600}


@app.post("/products/{pid}/prices/refresh")
def refresh_prices(pid: int, db: S = Depends(get_db)):
    """Force a live fetch now (uses one SerpApi search)."""
    p = _prod(db, pid)
    if not livep.enabled():
        raise HTTPException(400, "Live prices are off. Set SERPAPI_KEY in the .env file and restart the backend.")
    r = livep.refresh(db, p, force=True)
    if r["error"] and not r["offers"]:
        raise HTTPException(502, r["error"])
    return r


def _alt_info(db, p):
    """Whether a similar-products search is cached for this real product (the page runs it on first visit)."""
    if p.origin != "live":
        return None
    row = real.cached_similar(db, p)
    return {"done": bool(row), "query": row.query if row else real.similar_query(p), "found": len(row.results) if row else 0,
            "fetched_at": row.fetched_at.isoformat() if row else None, "enabled": livep.enabled()}


@app.post("/products/{pid}/alternatives/search")
def search_alternatives(pid: int, db: S = Depends(get_db)):
    """Find better alternatives with one Google Shopping search (category + price band), cached for a week."""
    p = _prod(db, pid)
    if p.origin != "live" or not livep.enabled():
        raise HTTPException(400, "Similar-product search needs real mode (SERPAPI_KEY).")
    _, err = real.similar_products(db, p)
    return {"alternatives": logic.alternatives(db, p), "evidence": logic.evidence(db, p), "alt_search": _alt_info(db, p), "error": err}


@app.get("/products/{pid}/prices/history")
def price_history(pid: int, db: S = Depends(get_db)):
    _prod(db, pid)
    return livep.history(db, pid)


@app.get("/tracked")
def tracked(db: S = Depends(get_db)):
    out = []
    for t in db.query(models.Tracked).all():
        p = db.get(models.Product, t.product_id)
        offers, at = livep.latest(db, p.id)
        h = livep.history(db, p.id)
        out.append({**_card(p), "target_price": t.target_price, "live_price": offers[0]["price"] + offers[0]["shipping"] if offers else None,
                    "live_platform": offers[0]["platform"] if offers else None, "fetched_at": at.isoformat() + "Z" if at else None,
                    "lowest_tracked": min((x["price"] for x in h), default=None), "points": len(h),
                    "target_hit": bool(t.target_price and offers and offers[0]["price"] + offers[0]["shipping"] <= t.target_price)})
    return out


@app.put("/products/{pid}/track")
def track(pid: int, body: TrackIn, db: S = Depends(get_db)):
    p = _prod(db, pid)
    t = db.get(models.Tracked, pid) or models.Tracked(product_id=pid)
    t.target_price = body.target_price
    db.add(t); db.commit()
    if livep.enabled():
        livep.refresh(db, p)
    return {"tracked": True, "target_price": t.target_price}


@app.delete("/products/{pid}/track")
def untrack(pid: int, db: S = Depends(get_db)):
    t = db.get(models.Tracked, pid)
    if t:
        db.delete(t); db.commit()
    return {"tracked": False}


@app.get("/analyses")
def history(limit: int = 20, db: S = Depends(get_db)):
    rows = db.query(models.Analysis).order_by(models.Analysis.id.desc()).limit(min(max(limit, 1), 100)).all()
    out = []
    for a in rows:
        p = db.get(models.Product, a.product_id)
        out.append({"id": a.id, "product_id": a.product_id, "name": p.name, "category": p.category, "image": p.image, "verdict": a.verdict, "score": a.score,
                    "price": a.price, "source": a.source, "created_at": a.created_at.isoformat() + ("" if a.created_at.tzinfo else "Z")})
    return out


@app.post("/chat")
def chat(body: ChatIn, db: S = Depends(get_db)):
    _prod(db, body.product_id)
    observed = (body.platform, body.price) if body.platform and body.price else None
    p = _prod(db, body.product_id)
    return logic.chat(db, body.product_id, body.question, observed, livep.refresh(db, p))
