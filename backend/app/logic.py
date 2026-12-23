import os, re, io, math
from datetime import date, datetime, timedelta
from functools import lru_cache
import httpx
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from .models import Product, Review, PlatformPrice, PriceHistory

def llm_rewrite(prompt):
    """Optional Gemini polish; returns None without a key or on any failure (caller keeps the grounded text)."""
    key = os.getenv("GEMINI_API_KEY")
    if not key: return None
    try:
        r = httpx.post("https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent", params={"key": key}, timeout=20,
                       json={"contents": [{"parts": [{"text": prompt}]}]})
        return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception: return None

def ocr_image(data: bytes) -> str:
    """Read a product screenshot using an installed OCR engine.

    EasyOCR is preferred when available. Tesseract is a lighter fallback and can
    be installed separately from the Python package. Imports are lazy so text
    analysis works even when no image OCR engine is configured.
    """
    from PIL import Image, ImageEnhance, ImageFilter, ImageOps, UnidentifiedImageError

    try:
        image = Image.open(io.BytesIO(data))
        image.verify()
        image = Image.open(io.BytesIO(data))
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ValueError("The uploaded file is not a readable image.") from exc

    if image.width < 80 or image.height < 80:
        raise ValueError("The image is too small to read. Upload a clearer screenshot.")
    if image.width * image.height > 40_000_000:
        raise ValueError("The image dimensions are too large to process.")

    image = ImageOps.exif_transpose(image).convert("RGB")
    if image.width < 1400:
        scale = min(2, 1400 / image.width)
        image = image.resize((int(image.width * scale), int(image.height * scale)))
    image = ImageOps.grayscale(image)
    image = ImageEnhance.Contrast(image).enhance(1.6).filter(ImageFilter.SHARPEN)

    try:
        import easyocr
        import numpy as np
        results = _easyocr_reader(easyocr).readtext(np.array(image), detail=0, paragraph=True)
        text = "\n".join(str(line).strip() for line in results if str(line).strip())
        if text:
            return text
    except Exception:
        pass

    try:
        import pytesseract
    except ImportError as exc:
        raise RuntimeError(
            "Image OCR is not configured. Install EasyOCR, or install pytesseract "
            "and the Tesseract OCR executable. You can also paste screenshot text."
        ) from exc
    try:
        return pytesseract.image_to_string(image, config="--psm 6")
    except pytesseract.TesseractNotFoundError as exc:
        raise RuntimeError(
            "The Tesseract Python package is installed, but the Tesseract OCR "
            "executable is missing or not on PATH. Install the executable or use EasyOCR."
        ) from exc
    except Exception as exc:
        raise RuntimeError("Tesseract could not read this image. Try a clearer screenshot.") from exc


@lru_cache(maxsize=1)
def _easyocr_reader(module):
    return module.Reader(["en"], gpu=False)


# ----------------------------------------------------------------------------
# Screenshot text -> structured fields + catalog match
# ----------------------------------------------------------------------------
_TOK = re.compile(r"[a-z0-9]+")
_STOP = {"with", "and", "the", "in", "for", "of", "inch", "gb", "ram", "storage", "ssd", "laptop", "fhd", "bluetooth", "wireless", "true", "earbuds", "ear"}


def _tokens(s):
    return {t for t in _TOK.findall(s.lower()) if t not in _STOP and len(t) > 1}


def match_product(text, db, exclude_id=None):
    """IDF-weighted token overlap between OCR text and catalog names (brand/model tokens weigh most)."""
    prods = [p for p in db.query(Product).all() if p.id != exclude_id]
    if not prods:
        return None, 0.0
    names = {p.id: _tokens(p.name + " " + p.brand) for p in prods}
    df = {}
    for toks in names.values():
        for t in toks:
            df[t] = df.get(t, 0) + 1
    w = lambda t: math.log(1 + len(prods) / df[t])
    toks = _tokens(text)
    best, bs = None, 0.0
    for p in prods:
        nt = names[p.id]
        s = sum(w(t) for t in nt & toks) / sum(w(t) for t in nt)
        if s > bs:
            best, bs = p, s
    return best, round(bs, 2)


def parse_text(text, db):
    m = lambda p: re.search(p, text, re.I)
    # OCR often reads the rupee sign as "%" or "=" and the star glyph as "*"; accept those when a number follows.
    price = m(r"(?:₹|Rs\.?|INR|(?<![\w%])[%=](?=\s?\d))\s*([\d,]+(?:\.\d{1,2})?)")
    rating = m(r"\b([1-5](?:\.\d)?)\s*(?:out of\s*5\s*)?(?:stars?|[★*☆]|\bstar\b|rating|ratings)")
    if not rating:
        rating = m(r"\b([1-5]\.\d)\s*(?:/\s*5|out of\s*5)\b")
    cnt = m(r"\(?([\d,]{2,})\s*(?:global\s+)?(?:ratings|reviews)\b")
    low = text.lower()
    platform = "Amazon" if "amazon" in low else "Flipkart" if "flipkart" in low else None
    best, bs = match_product(text, db)
    ok = best is not None and bs >= 0.4
    seller_line = next((line.strip() for line in text.splitlines() if re.search(r"sold by|seller|ships from", line, re.I)), None)
    return {"detected": {"price": float(price.group(1).replace(",", "")) if price else None,
                         "rating": float(rating.group(1)) if rating else None,
                         "review_count": int(cnt.group(1).replace(",", "")) if cnt else None,
                         "platform": platform, "seller_text": seller_line,
                         "product_name": best.name if ok else None},
            "match_confidence": bs, "product_id": best.id if ok else None,
            "suggestions": [] if ok else [{"id": p.id, "name": p.name} for p in _closest(text, db)]}


def _closest(text, db, k=3):
    toks = _tokens(text)
    scored = [(len(_tokens(p.name + " " + p.brand) & toks), p) for p in db.query(Product).all()]
    return [p for n, p in sorted(scored, key=lambda x: -x[0]) if n > 0][:k]


# ----------------------------------------------------------------------------
# Evidence: every claim shown to the user points at one of these records
# ----------------------------------------------------------------------------
def evidence(db, p, live=None):
    ev = {}
    for r in db.query(Review).filter_by(product_id=p.id):
        ev[f"review:{r.id}"] = {"type": "review", "aspect": r.aspect, "rating": r.rating, "text": r.text, "source": r.source, "sentiment": r.sentiment}
    for k, v in p.specs.items():
        ev[f"spec:{k}"] = {"type": "spec", "text": f"{k}: {v}", "source": "Catalog specification"}
    for x in db.query(PlatformPrice).filter_by(product_id=p.id):
        ev[f"price:{x.platform}"] = {"type": "price", "text": f"{x.platform}: ₹{x.price:,.0f} ({x.discount}% off)", "source": "Demo price record"}
    for i, o in enumerate(getattr(p, "related", None) or []):
        ev[f"related:{i}"] = {"type": "related", "text": f"{o.get('title')}: ₹{(o.get('price') or 0):,.0f}, {o.get('rating') or '-'}★ ({o.get('reviews') or 0} reviews)",
                              "source": "Google Shopping related product"}
    from .real import cached_similar
    alt = cached_similar(db, p) if getattr(p, "origin", "demo") == "live" else None
    for i, o in enumerate(alt.results if alt else []):
        ev[f"alt:{i}"] = {"type": "related", "text": f"{o.get('title')}: ₹{(o.get('price') or 0):,.0f}, {o.get('rating') or '-'}★ ({o.get('reviews') or 0} reviews) at {o.get('store') or 'a store'}",
                          "source": f"Google Shopping search \"{alt.query}\" ({alt.fetched_at:%d %b})"}
    for o in (live or {}).get("offers", []):
        ev[f"live:{o['platform']}"] = {"type": "price", "text": f"{o['platform']}: ₹{o['price']:,.0f} — {o.get('title', '')}",
                                       "source": f"Google Shopping (live, fetched {live.get('fetched_at', '')[:16].replace('T', ' ')} UTC)"}
    return ev


def aspect_scores(db, pid):
    out = {}
    for r in db.query(Review).filter_by(product_id=pid).order_by(Review.id):
        o = out.setdefault(r.aspect, {"ids": [], "vals": [], "best": r, "worst": r})
        o["ids"].append(r.id); o["vals"].append(r.rating)
        if (r.rating, len(r.text)) > (o["best"].rating, len(o["best"].text)): o["best"] = r
        if (-r.rating, len(r.text)) > (-o["worst"].rating, len(o["worst"].text)): o["worst"] = r
    res = {}
    for a, o in out.items():
        score = round(sum(o["vals"]) / len(o["vals"]), 1)
        q = o["best"] if score >= 4.0 else o["worst"]
        res[a] = {"score": score, "sources": [f"review:{i}" for i in o["ids"]], "quote": q.text, "quote_source": f"review:{q.id}"}
    return res


def review_insights(db, pid):
    revs = list(db.query(Review).filter_by(product_id=pid))
    n = len(revs) or 1
    cnt = {s: sum(r.sentiment == s for r in revs) for s in ("positive", "neutral", "negative")}
    pos = sorted((r for r in revs if r.sentiment == "positive"), key=lambda r: -r.rating)[:2]
    neg = sorted((r for r in revs if r.sentiment != "positive"), key=lambda r: r.rating)[:2]
    fmt = lambda r: {"id": f"review:{r.id}", "text": r.text, "rating": r.rating, "source": r.source, "aspect": r.aspect, "sentiment": r.sentiment}
    return {"total": len(revs), "percent": {k: round(100 * v / n) for k, v in cnt.items()}, "counts": cnt,
            "highlights": [fmt(r) for r in pos + neg]}


# ----------------------------------------------------------------------------
# Prices
# ----------------------------------------------------------------------------
def _month_label(months_ago, today=None):
    d = (today or date.today()).replace(day=1)
    for _ in range(months_ago):
        d = (d - timedelta(days=1)).replace(day=1)
    return d.strftime("%b")


def price_view(db, p, observed=None, live=None):
    """Platform comparison, price history and best-time-to-buy.

    observed: (platform, price) read from the user's screenshot.
    live: context from live.refresh(); when it has offers, real Google Shopping prices replace the demo rows,
          and once 3+ days of real prices are recorded they replace the demo history too.
    """
    today = date.today()
    live = live or {}
    is_live = bool(live.get("offers"))
    if is_live:
        rows_ = [dict(platform=o["platform"], price=o["price"], shipping=o.get("shipping") or 0, title=o.get("title") or "",
                      delivery=o.get("delivery") or "See store", link=o.get("link", ""), kind="live") for o in live["offers"]]
    else:
        rows_ = [dict(platform=x.platform, price=x.price, shipping=0, title="", delivery="FREE delivery by " + (today + timedelta(days=x.delivery_days)).strftime("%b %d").replace(" 0", " "),
                      link="", kind="demo") for x in db.query(PlatformPrice).filter_by(product_id=p.id)]
    if observed and observed[0] and observed[1]:
        plat, price = observed
        base = next((r for r in rows_ if r["platform"].lower() == plat.lower()), None)
        rows_ = [r for r in rows_ if r is not base]
        rows_.append(dict(platform=plat, price=price, shipping=0, title="Price read from your screenshot", delivery=base["delivery"] if base else "See store",
                          link=base["link"] if base else "", kind="screenshot"))
    tot = lambda x: x["price"] + (x.get("shipping") or 0)
    plats = sorted(rows_, key=lambda x: (tot(x), x["kind"] != "screenshot"))
    cur = p.price

    real = live.get("history") or []
    has_demo = db.query(PriceHistory).filter_by(product_id=p.id).first() is not None
    if len(real) >= 3 or (real and not has_demo):
        hist_points = [{"month": datetime.fromisoformat(h["date"]).strftime("%d %b"), "price": h["price"]} for h in real[-60:]]
        history_source, span = "live", f"{len(real)} day{'s' if len(real) != 1 else ''} of tracked real prices"
    else:
        demo = list(db.query(PriceHistory).filter_by(product_id=p.id).order_by(PriceHistory.months_ago.desc()))
        hist_points = [{"month": _month_label(h.months_ago, today), "price": h.price} for h in demo]
        history_source, span = "demo", "6 months of demo history"
    if not hist_points:
        hist_points = [{"month": today.strftime("%d %b"), "price": cur}]
    hist = [h["price"] for h in hist_points]
    lo, hi, avg = min(hist + [cur]), max(hist + [cur]), sum(hist) / len(hist)
    spread = (max(hist) - min(hist)) / avg
    falling = len(hist) > 1 and hist[-1] < hist[-2]
    enough = len(hist) >= 3
    cheapest = min(rows_, key=tot) if rows_ else None
    if not enough:
        n = len(rows_)
        rec = "Too Early to Tell" if not cheapest or cur <= tot(cheapest) * 1.02 else "Switch Store"
        why = (f"Prices have been recorded on {len(hist)} day{'s' if len(hist) != 1 else ''} only, so there is no trend to judge a buy-or-wait call on. "
               + ((f"Today ₹{cur:,.0f} is the lowest of the {n} store prices found." if n > 1 else f"₹{cur:,.0f} is the only store price found today.")
                  if rec != "Switch Store" else f"Today {cheapest['platform']} sells it for ₹{tot(cheapest):,.0f}, delivery included."))
    elif cur <= lo * 1.02:
        rec, why = "Buy Now", "The current price is at or near the lowest recorded price."
    elif falling and cur > lo * 1.05:
        rec, why = "Wait", "Prices have been falling; a further drop is likely."
    elif cur <= avg * 0.95:
        rec, why = "Buy Now", "The current price is below the recorded average."
    else:
        rec, why = "Wait", "The current price is above the lowest recorded price."
    ev_id = lambda x: "price:screenshot" if x["kind"] == "screenshot" else ("live:" if x["kind"] == "live" else "price:") + x["platform"]
    from .real import pack_count, is_import_store
    units = pack_count(getattr(p, "name", ""))
    return {"units": units,
            "comparison": [{"platform": x["platform"], "price": x["price"], "shipping": x.get("shipping") or 0, "total": tot(x), "title": x.get("title", ""),
                            "delivery": x["delivery"], "link": x["link"], "kind": x["kind"],
                            "per_unit": round(x["price"] / units) if units > 1 else None, "imported": is_import_store(x["platform"]),
                            "discount_pct": max(0, round(100 * (1 - x["price"] / p.mrp))) if p.mrp else 0,
                            "best_price": i == 0, "observed": x["kind"] == "screenshot", "evidence": ev_id(x)} for i, x in enumerate(plats)],
            "history": hist_points, "history_source": history_source, "real_points": len(real), "history_enough": enough,
            "stats": {"current": cur, "lowest": lo, "highest": hi, "average": round(avg), "mrp": p.mrp},
            "best_time": {"recommendation": rec, "reason": why,
                          "expected_range": [round(lo * 0.97), round(min(cur, avg))] if enough else None,
                          "days_needed": max(0, 3 - len(hist)),
                          "potential_saving": max(0, round(cur - lo * 0.97)) if rec == "Wait" else max(0, round(cur - tot(cheapest))) if rec == "Switch Store" else 0,
                          "confidence": "Not enough data" if not enough else ("High" if len(real) >= 30 else "Medium") if history_source == "live" else ("Medium" if spread > 0.1 else "Low"),
                          "disclaimer": f"Estimate from {span}. Not a guaranteed price." if enough else
                          "A buy-or-wait call needs at least 3 days of real prices. No past prices are invented."},
            "live": {"enabled": live.get("enabled", False), "active": is_live, "fetched_at": live.get("fetched_at"),
                     "error": live.get("error"), "tracked": live.get("tracked", False)},
            "cheapest_platform": plats[0]["platform"] if plats else None,
            "max_saving": round(tot(plats[-1]) - tot(plats[0])) if plats else 0,
            "not_covered": not_covered(p, plats) if live.get("enabled") else []}


def not_covered(p, plats):
    """Stores people expect that have no price here, with the honest reason and a search link (never a made-up price)."""
    from urllib.parse import quote_plus
    have = {x["platform"] for x in plats}
    q = quote_plus(re.sub(r"\s*\([^)]*\)", "", p.name)[:80])
    rows = [("Amazon", f"https://www.amazon.in/s?k={q}", "No Amazon.in listing matched this exact item and pack size."),
            ("Flipkart", f"https://www.flipkart.com/search?q={q}", "No Flipkart listing matched this exact item and pack size."),
            ("Blinkit", f"https://blinkit.com/s/?q={q}", "Quick-commerce prices depend on your delivery location and there is no public price API, so they can't be fetched."),
            ("Zepto", f"https://www.zeptonow.com/search?query={q}", "Quick-commerce prices depend on your delivery location and there is no public price API, so they can't be fetched.")]
    return [{"platform": n, "search_url": u, "reason": r} for n, u, r in rows if n not in have]


# ----------------------------------------------------------------------------
# Decision engine
# ----------------------------------------------------------------------------
SUITED = {  # category -> [(aspect, threshold, label)], budget limit
    "Earbuds": ([("battery", 4.3, "Long-battery users"), ("sound", 4.3, "Music lovers"), ("mic", 4.0, "Calls & meetings")], 1500),
    "Smartphones": ([("performance", 4.3, "Gamers & heavy users"), ("camera", 4.2, "Photography lovers"), ("battery", 4.3, "Long-battery users"), ("display", 4.3, "Binge watchers")], 15000),
    "Laptops": ([("performance", 4.2, "Coding & multitasking"), ("keyboard", 4.1, "Work from home & typing"), ("battery", 4.2, "On-the-go users"), ("build", 4.2, "Frequent travellers")], 45000),
    "Other": ([("value", 4.0, "Value seekers"), ("build", 4.2, "Long-term use"), ("performance", 4.2, "Heavy use")], 0),
}


def verdict(db, p, observed=None, live=None):
    asp = aspect_scores(db, p.id)
    avg = sum(a["score"] for a in asp.values()) / len(asp) if asp else (p.rating or 3.0)
    pv = price_view(db, p, observed, live)
    rating = p.rating or avg
    mentions = sum(len(a["sources"]) for a in asp.values())
    w = 0.5 if mentions >= 15 or not asp else 0.25  # a handful of reviews should not outweigh thousands of ratings
    score = round(((1 - w) * rating + w * avg) / 5 * 10 - (0.3 if p.price > pv["stats"]["average"] else 0), 1)
    label = "Worth Buying" if score >= 7.8 else "Consider Alternatives" if score >= 6.0 else "Not Recommended"
    ranked = sorted(asp.items(), key=lambda kv: kv[1]["score"])
    pros = [{"claim": f"{a.title()}: {v['quote']}", "aspect": a, "score": v["score"], "sources": v["sources"]} for a, v in ranked[::-1][:3] if v["score"] >= 4.0]
    cons = [{"claim": f"{a.title()}: {v['quote']}", "aspect": a, "score": v["score"], "sources": v["sources"]} for a, v in ranked[:2] if v["score"] < 4.0]
    best_store = pv["comparison"][0] if pv["comparison"] else None
    if not pv["history_enough"]:
        if best_store and p.price > best_store["total"] * 1.02:
            cons.append({"claim": f"Price: {best_store['platform']} sells it for ₹{best_store['total']:,.0f}, ₹{p.price - best_store['total']:,.0f} less than ₹{p.price:,.0f}",
                         "aspect": "price", "score": None, "sources": [c["evidence"] for c in pv["comparison"]]})
        elif best_store and len(pv["comparison"]) > 1:
            pros.append({"claim": f"Price: ₹{p.price:,.0f} is the lowest of {len(pv['comparison'])} stores today", "aspect": "price", "score": None,
                         "sources": [c["evidence"] for c in pv["comparison"]]})
    elif p.price <= pv["stats"]["lowest"] * 1.02:
        pros.append({"claim": f"Price: ₹{p.price:,.0f} is at the lowest recorded price", "aspect": "price", "score": None, "sources": [c["evidence"] for c in pv["comparison"]]})
    elif p.price > pv["stats"]["average"]:
        cons.append({"claim": f"Price: ₹{p.price:,.0f} is above the recorded average of ₹{pv['stats']['average']:,}", "aspect": "price", "score": None, "sources": [c["evidence"] for c in pv["comparison"]]})
    rules, budget = SUITED.get(p.category, ([], 0))
    suited = (["Budget buyers", "Students"] if p.price <= budget else []) + [lbl for a, t, lbl in rules if asp.get(a, {}).get("score", 0) >= t]
    if not suited:
        suited = ["Everyday use"]
    summary = f"{label} at {score}/10: rated {p.rating}/5 from {p.review_count:,} ratings."
    if len(ranked) >= 2:
        summary += f" Reviews are strongest on {ranked[-1][0]} ({ranked[-1][1]['score']}/5) and weakest on {ranked[0][0]} ({ranked[0][1]['score']}/5)."
    elif not ranked:
        summary += " No written reviews were available, so this verdict rests on the rating and price only."
    return {"verdict": label, "score": score, "best_suited_for": suited, "pros": pros, "cons": cons,
            "summary": llm_rewrite("Rewrite in 2 sentences for a shopper, add no new facts: " + summary) or summary}


def _alt_reasons(p, o):
    """Why a real product o is a better pick than p, or [] if it is not. Only well-reviewed products qualify."""
    from .real import overlap, is_import_store
    price, rating, n = o.get("price"), o.get("rating") or 0, o.get("reviews") or 0
    if not price or not o.get("title") or not (0.55 * p.price <= price <= 1.25 * p.price):
        return []
    if overlap(p.name, o["title"]) >= 0.75 or is_import_store(o.get("store") or "") or n < 20 or rating < 4.0:
        return []  # same product, import reseller, or too few ratings to trust
    mine = f"{p.rating}★ from {p.review_count:,}" if p.rating else "no rating"
    better = []
    if rating >= (p.rating or 0) + 0.1:
        better.append(f"higher rating: {rating}★ from {n:,} ratings vs {mine}")
    elif (p.review_count or 0) < 20 and n >= 100 and rating >= (p.rating or 0):
        better.append(f"well proven: {n:,} ratings vs {p.review_count or 0} for this one")
    if price <= p.price * 0.95 and rating >= (p.rating or 0) - 0.1:
        better.append(f"lower price (saves ₹{p.price - price:,.0f})")
    return better


def alternatives(db, p):
    if getattr(p, "origin", "demo") == "live":
        from .real import cached_similar
        alt = cached_similar(db, p)
        cands = [(f"related:{i}", o) for i, o in enumerate(p.related or [])] + [(f"alt:{i}", o) for i, o in enumerate(alt.results if alt else [])]
        out, seen = [], set()
        for sid, o in cands:
            key = " ".join(o.get("title", "").lower().split()[:5])
            better = _alt_reasons(p, o)
            if better and key not in seen:
                seen.add(key)
                out.append({"product_id": None, "name": o["title"], "brand": o["title"].split()[0], "category": p.category, "price": o["price"], "mrp": o["price"],
                            "rating": o.get("rating") or 0, "review_count": o.get("reviews") or 0, "better_in": better, "image": o.get("thumbnail"),
                            "store": o.get("store"), "link": o.get("link"), "sources": [sid], "price_diff": o["price"] - p.price})
        return sorted(out, key=lambda x: (-len(x["better_in"]), -x["rating"], -x["review_count"]))[:3]
    base = aspect_scores(db, p.id)
    out = []
    for q in db.query(Product).filter(Product.id != p.id, Product.category == p.category):
        if q.price > p.price * 1.6:
            continue
        qa = aspect_scores(db, q.id)
        better = [a for a, v in qa.items() if v["score"] >= base.get(a, {}).get("score", 0) + 0.2]
        nc = "Noise Cancellation" in q.specs and "Noise Cancellation" not in p.specs
        if better or nc:
            out.append({"product_id": q.id, "name": q.name, "brand": q.brand, "category": q.category, "price": q.price, "mrp": q.mrp, "rating": q.rating,
                        "review_count": q.review_count, "better_in": (["active noise cancellation"] if nc else []) + better,
                        "sources": [s for a in better for s in qa[a]["sources"][:1]], "price_diff": q.price - p.price})
    return sorted(out, key=lambda x: (-len(x["better_in"]), x["price"]))[:3]


# ----------------------------------------------------------------------------
# Grounded shopping assistant (retrieval over this product's evidence)
# ----------------------------------------------------------------------------
def chat(db, pid, question, observed=None, live=None):
    """observed: optional (platform, price) from the user's screenshot, so answers match the analysis pages."""
    from types import SimpleNamespace
    cat = db.get(Product, pid)
    p = SimpleNamespace(id=cat.id, name=cat.name, category=cat.category, specs=cat.specs, mrp=cat.mrp, rating=cat.rating,
                        review_count=cat.review_count, price=observed[1] if observed else cat.price)
    q = question.lower()
    ev = evidence(db, cat, live)
    if observed:
        ev["price:screenshot"] = {"type": "price", "text": f"{observed[0]}: ₹{observed[1]:,.0f} (read from your screenshot)", "source": "Your screenshot"}
    say = lambda ans, srcs, extra=None: {"answer": ans, "sources": srcs, "evidence": {**{s: ev[s] for s in srcs if s in ev}, **(extra or {})}}

    other, conf = match_product(question, db, exclude_id=pid)
    if conf >= 0.3 and (any(w in q for w in ("compare", " vs", "versus", "better than", "or the")) or other.category == p.category):
        a, b = aspect_scores(db, pid), aspect_scores(db, other.id)
        lines, srcs, extra = [], [], {}
        for asp in a:
            if asp in b:
                d = round(a[asp]["score"] - b[asp]["score"], 1)
                lines.append(f"{asp}: {a[asp]['score']} vs {b[asp]['score']}" + (" (tie)" if abs(d) < 0.15 else ""))
                srcs.append(a[asp]["sources"][0]); extra[b[asp]["sources"][0]] = {"type": "review", "text": b[asp]["quote"], "source": other.name, "aspect": asp}
                srcs.append(b[asp]["sources"][0])
        wins = sum(a[x]["score"] > b[x]["score"] + 0.1 for x in a if x in b)
        losses = sum(b[x]["score"] > a[x]["score"] + 0.1 for x in a if x in b)
        ans = (f"Compared with {other.name} (₹{other.price:,.0f}, {other.rating}★): " + "; ".join(lines) + ". "
               + f"This product leads in {wins} aspect(s) and trails in {losses}, at a price difference of ₹{abs(p.price - other.price):,.0f}.")
        return say(ans, srcs, extra)

    if any(w in q for w in ("worth", "should i buy", "recommend", "good buy", "verdict")):
        v = verdict(db, p, observed, live)
        srcs = [s for c in v["pros"][:2] + v["cons"][:1] for s in c["sources"][:1]]
        ans = f"{v['verdict']} ({v['score']}/10). " + (f"Strengths: {', '.join(c['aspect'] for c in v['pros'])}. " if v["pros"] else "") + \
              (f"Weak spots: {', '.join(c['aspect'] for c in v['cons'])}." if v["cons"] else "No significant weak spots in the evidence.")
        return say(ans, srcs)

    if any(w in q for w in ("lowest", "cheapest", "which platform", "where", "best price", "price")) and not any(w in q for w in ("wait", "when")):
        pv = price_view(db, p, observed, live); c = pv["comparison"]
        ans = f"{c[0]['platform']} has the lowest price at ₹{c[0]['total']:,.0f}" + (" including delivery" if c[0]["shipping"] else "") + (f", ₹{pv['max_saving']:,} less than {c[-1]['platform']}" if len(c) > 1 and pv["max_saving"] else "") + (". These are live Google Shopping prices." if pv["live"]["active"] else ". Except for a price read from your screenshot, these are demo prices; add a SerpApi key for live prices.")
        return say(ans, [x["evidence"] for x in c])

    if any(w in q for w in ("wait", "when", "buy now", "drop", "sale")):
        pv = price_view(db, p, observed, live); b = pv["best_time"]
        ans = f"{b['recommendation']}. {b['reason']} Lowest recorded ₹{pv['stats']['lowest']:,.0f}, average ₹{pv['stats']['average']:,}. {b['disclaimer']}"
        return say(ans, [x["evidence"] for x in pv["comparison"]])

    if any(w in q for w in ("student", "suited", "suitable", "who should", "good for", "gaming", "gamer", "office", "travel")):
        v = verdict(db, p, observed, live)
        asp = aspect_scores(db, pid)
        ans = f"Best suited for: {', '.join(v['best_suited_for'])}. " + "Aspect scores: " + ", ".join(f"{a} {s['score']}/5" for a, s in asp.items()) + "."
        return say(ans, [s["sources"][0] for s in asp.values()])

    chunks = [(k, x["text"]) for k, x in ev.items() if x["type"] not in ("price", "related")]
    if not chunks:
        return {"answer": "Insufficient evidence to answer this: no specifications or reviews are available for this product.", "sources": [], "evidence": {}}
    v = TfidfVectorizer(stop_words="english").fit([c[1] for c in chunks] + [question])
    sims = cosine_similarity(v.transform([question]), v.transform([c[1] for c in chunks]))[0]
    seen, top = set(), []
    for i in sims.argsort()[::-1]:
        if sims[i] <= 0.05 or len(top) == 3:
            break
        if chunks[i][1] not in seen:
            seen.add(chunks[i][1]); top.append(chunks[i])
    if not top:
        return {"answer": "Insufficient evidence to answer this from the available specs and reviews.", "sources": [], "evidence": {}}
    ans = " ".join(f"{c[1].rstrip('.')}." for c in top)
    return say(llm_rewrite(f"Answer '{question}' using ONLY this evidence, no new facts: {ans}") or ans, [c[0] for c in top])
