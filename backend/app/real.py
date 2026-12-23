"""Real products: any product, looked up on Google Shopping India through SerpApi.

Pipeline (one product costs 2 SerpApi searches, then it is cached):
  screenshot / pasted text / Amazon or Flipkart link
    -> product_query()            the product name to search for
    -> google_shopping search     best-matching result + its immersive page token
    -> google_immersive_product   stores & prices, specifications, rating breakdown, user reviews, related products
    -> import_product()           stored in the database, reviews split into aspect-tagged evidence sentences

Everything downstream (verdict, product health, price comparison, history, alternatives, chat) then works
on this stored real data exactly as it does on the demo catalog.
"""
import os, re
from urllib.parse import urlparse, unquote, parse_qs
import httpx
from .models import Product, Review, LivePrice, AltSearch
from . import live

_TOK = re.compile(r"[a-z0-9]+")
_NOISE = re.compile(r"(₹|rs\.?\s?\d|inr|%|\boff\b|ratings?\b|reviews?\b|stars?\b|sold by|seller|ships from|delivery|emi\b|bank offer|"
                    r"add to cart|buy now|in stock|visit the|brand:|http|www\.|\.com|\.in\b|free\b|exchange|warranty|coupon|deal)", re.I)

# --------------------------------------------------------------------------------------------
# 1. What should we search for?
# --------------------------------------------------------------------------------------------
def product_query(text):
    """Product name from a marketplace link, a pasted title, or OCR text of a product page."""
    t = text.strip()
    m = re.search(r"https?://\S+", t)
    if m:
        u = urlparse(m.group(0))
        parts = [unquote(p) for p in u.path.split("/") if p]
        if "amazon" in u.netloc and "dp" in parts and parts.index("dp") > 0:
            return parts[parts.index("dp") - 1].replace("-", " ")[:150]
        if "flipkart" in u.netloc and "p" in parts and parts.index("p") > 0:
            return parts[parts.index("p") - 1].replace("-", " ")[:150]
        if parts:
            return max(parts, key=len).replace("-", " ")[:150]
    lines = [l.strip(" •·|-*") for l in t.splitlines() if l.strip()]
    if len(lines) <= 1:
        return t[:150]
    good = [i for i, l in enumerate(lines) if len(re.findall(r"[A-Za-z]{2,}", l)) >= 2 and len(l) >= 12 and not _NOISE.search(l)]
    if not good:
        return max(lines, key=len)[:150]
    i = good[0]
    name = lines[i]
    if i + 1 in good and len(name) < 120:  # long titles wrap onto a second line
        name += " " + lines[i + 1]
    return name[:150]


_PACK = re.compile(r"pack\s*of\s*(\d+)|set\s*of\s*(\d+)|combo\s*of\s*(\d+)|\b(\d+)\s*-?\s*(?:pack|pcs|pieces|units|count|ct)\b|\b(\d+)\s*[x×]\s*\d+\s*(?:ml|g|gm|l|kg)\b|\b(?:pack|set)\s*(\d+)\b", re.I)


def pack_count(text):
    """How many units a listing title is for: "Pack of 6" -> 6, "2 x 150ml" -> 2, "Combo" -> 2, otherwise 1."""
    t = text or ""
    m = _PACK.search(t)
    if m:
        n = next(int(g) for g in m.groups() if g)
        return n if 1 <= n <= 100 else 1
    return 2 if re.search(r"\b(combo|twin pack|duo pack|value pack|multipack|multi-pack)\b", t, re.I) else 1


def _clean(t):
    """Name without pack-size words, and "150 ml" written as "150ml", for fair name comparison."""
    t = _PACK.sub(" ", t or "")
    return re.sub(r"(\d+)\s+(ml|g|gm|kg|l|gb|tb|mah)\b", r"\1\2", t, flags=re.I)


def _rank(query, title, position, hit=None):
    """Name similarity, minus penalties for a different pack size, an import-only reseller, or no ratings at all."""
    want, got = pack_count(query), pack_count(title)
    hit = hit or {}
    penalty = (0.6 if want != got else 0) + (0.25 if is_import_store(live.normalize_platform(hit.get("source"))) else 0) \
        + (0.15 if hit and not hit.get("reviews") else 0)
    return (-(_sim(_clean(query), _clean(title)) - penalty), abs(got - want), position)


def _sim(a, b):
    ta, tb = set(_TOK.findall(a.lower())), set(_TOK.findall(b.lower()))
    return round(len(ta & tb) / max(1, len(ta)), 2)


def category_of(text):
    t = text.lower()
    if re.search(r"\b(earbuds?|earphones?|headphones?|headset|neckband|tws|airpods|buds)\b", t):
        return "Earbuds"
    if re.search(r"\b(laptop|notebook|macbook|chromebook|vivobook|ideapad|thinkpad|pavilion|zenbook|inspiron)\b", t):
        return "Laptops"
    if re.search(r"\b(smartphone|mobile|iphone|galaxy [amsz]\d+|redmi|realme|iqoo|oneplus|pixel \d|5g phone|phone)\b", t):
        return "Smartphones"
    if "rear camera" in t or ("mah" in t and re.search(r"\b(amoled|5g|sim)\b", t)):
        return "Smartphones"
    return "Other"


# --------------------------------------------------------------------------------------------
# 2. SerpApi calls
# --------------------------------------------------------------------------------------------
def _get(params):
    params = {**params, "api_key": os.environ["SERPAPI_KEY"]}
    r = httpx.get(os.getenv("SERPAPI_URL", live.SERPAPI_URL), params=params, timeout=40)
    data = r.json()
    if r.status_code != 200 or data.get("error"):
        raise RuntimeError(data.get("error") or f"SerpApi returned HTTP {r.status_code}")
    return data


def shopping_search(query):
    data = _get({"engine": "google_shopping", "q": query, "gl": "in", "hl": "en", "google_domain": "google.co.in", "location": "India"})
    return data.get("shopping_results", [])


def immersive(page_token):
    return _get({"engine": "google_immersive_product", "page_token": page_token, "more_stores": "true"}).get("product_results", {})


# --------------------------------------------------------------------------------------------
# 3. Reviews -> aspect evidence
# --------------------------------------------------------------------------------------------
ASPECT_WORDS = {
    "battery": ["battery", "charge", "charging", "charger", "backup", "mah", "drain", "drains", "playtime"],
    "camera": ["camera", "photo", "photos", "picture", "pictures", "video", "videos", "selfie", "lens", "zoom", "portrait"],
    "display": ["display", "screen", "brightness", "bright", "amoled", "oled", "refresh", "resolution", "colours", "colors"],
    "performance": ["performance", "speed", "lag", "laggy", "processor", "gaming", "games", "heating", "heats", "hang", "hangs", "multitasking"],
    "sound": ["sound", "audio", "bass", "speaker", "speakers", "music", "anc", "volume", "treble", "vocals"],
    "build": ["build", "design", "weight", "lightweight", "heavy", "sturdy", "plastic", "premium", "comfortable", "comfort", "hinge"],
    "mic": ["mic", "microphone", "call", "calls", "calling", "voice"],
    "keyboard": ["keyboard", "keys", "trackpad", "touchpad", "typing"],
    "value": ["price", "value", "money", "worth", "budget", "cost", "expensive", "cheap", "vfm"],
    "connectivity": ["bluetooth", "wifi", "connection", "connectivity", "pairing", "network", "signal"],
    "effectiveness": ["effective", "effectiveness", "works", "worked", "results", "result", "cleansing", "cleans", "clean", "removes", "dirt", "oil", "acne", "pimples", "tan"],
    "skin feel": ["skin", "gentle", "gentleness", "mild", "soft", "smooth", "dry", "dryness", "oily", "irritation", "itchy", "sensitive", "refreshing", "refreshed", "hydrating", "moisturizing", "breakout", "breakouts", "rash"],
    "fragrance": ["fragrance", "smell", "smells", "scent", "perfume", "odour", "odor", "fragrant"],
    "packaging": ["packaging", "packing", "bottle", "tube", "pump", "seal", "sealed", "leak", "leaked", "box", "damaged"],
    "authenticity": ["original", "genuine", "fake", "duplicate", "authentic", "expiry", "expired"],
    "delivery": ["delivery", "delivered", "shipping", "courier", "arrived"],
    "size & fit": ["size", "sizing", "fits", "fitting", "tight", "loose", "length"],
    "material": ["material", "fabric", "cotton", "stitching", "leather", "steel"],
}
_POS = set("good great excellent amazing awesome best love loved loveee loveeee nice superb perfect smooth fast clear sturdy premium worth happy impressive decent solid bright crisp comfortable gentle refreshing soft effective recommend recommended".split())
_NEG = set("bad poor worst terrible slow lag laggy issue issues problem problems drains heating heats broke broken disappointed disappointing waste weak dull unclear hangs defective noisy fake irritation itchy rash breakout breakouts leaked damaged expired harsh sticky greasy".split())
_NOT = re.compile(r"\b(not|no|never|isn't|wasn't|doesn't|don't|didn't|hardly)\s+(\w+)", re.I)


def _sentiment_words(s):
    words = _TOK.findall(s.lower())
    pos = sum(w in _POS for w in words)
    neg = sum(w in _NEG for w in words)
    m = re.search(r"\b(but|however|though)\b(.*)", s, re.I)  # the clause after "but" carries the verdict
    if m:
        tail = _TOK.findall(m.group(2).lower())
        pos += sum(w in _POS for w in tail)
        neg += sum(w in _NEG for w in tail)
    for _, w in _NOT.findall(s):  # "not good" flips polarity
        if w.lower() in _POS:
            pos -= 1; neg += 1
    return pos, neg


def review_rows(product_id, user_reviews):
    """Split each real review into sentences and tag them with product aspects (battery, camera, ...)."""
    rows = []
    for r in user_reviews:
        text = ". ".join(x.strip().rstrip(".") for x in (r.get("title"), r.get("text")) if x and x.strip()).strip() + "."
        if text == ".":
            continue
        rating = r.get("rating")
        src = " · ".join(filter(None, [(r.get("source") or "Google").strip() + " review", r.get("date")]))[:80]
        tagged = False
        text_split = re.sub(r"\s+(?=[A-Z][a-z]+(?: [a-z]+)?:)", ". ", text)  # "Gentleness:refreshing Cleansing effectiveness:..." -> sentences
        for sent in re.split(r"(?<=[.!?])\s+|\n+", text_split):
            sent = sent.strip()
            if len(sent) < 8:
                continue
            words = set(_TOK.findall(sent.lower()))
            aspects = [a for a, kw in ASPECT_WORDS.items() if words & set(kw)]
            if not aspects:
                continue
            pos, neg = _sentiment_words(sent)
            if isinstance(rating, (int, float)):
                score = float(rating)
                if neg > pos and score > 2.5:
                    score = 2.5      # a complaint inside a high-star review
                elif pos > neg and score < 3.5:
                    score = 3.5      # praise inside a low-star review
            else:
                score = 4.5 if pos > neg else 2.0 if neg > pos else 3.0
            for a in aspects:
                rows.append(Review(product_id=product_id, aspect=a, rating=score, text=sent[:400], source=src,
                                   sentiment="positive" if score >= 4 else "negative" if score < 3 else "neutral"))
                tagged = True
        if not tagged and isinstance(rating, (int, float)):  # still counts as an overall opinion
            rows.append(Review(product_id=product_id, aspect="overall", rating=float(rating), text=text[:400], source=src,
                               sentiment="positive" if rating >= 4 else "negative" if rating < 3 else "neutral"))
    return rows


# --------------------------------------------------------------------------------------------
# 4. Import / refresh
# --------------------------------------------------------------------------------------------
def offers_from_stores(stores, units=1):
    """Cheapest offer per store, keeping only offers for the same pack size (a 6-pack is not a cheaper single)."""
    best = {}
    for s in stores or []:
        price = s.get("extracted_price")
        if not isinstance(price, (int, float)) or price <= 0:
            continue
        if s.get("title") and pack_count(s["title"]) != units:
            continue
        plat = live.normalize_platform(s.get("name"))
        delivery = s.get("shipping") or ", ".join(t for t in (s.get("details_and_offers") or s.get("tags") or []) if isinstance(t, str))[:120]
        o = {"platform": plat, "price": float(price), "shipping": shipping_cost(s), "title": (s.get("title") or "")[:300], "link": s.get("link") or "",
             "delivery": (delivery or "See store")[:120], "mrp": s.get("extracted_original_price")}
        if plat not in best or total(o) < total(best[plat]):
            best[plat] = o
    return sorted(best.values(), key=total)


def shipping_cost(s):
    """Delivery charge shown by Google for a store offer: shipping_extracted, or parsed from "+ ₹2,400" / "Free delivery"."""
    v = s.get("shipping_extracted")
    if isinstance(v, (int, float)):
        return float(v)
    m = re.search(r"₹\s*([\d,]+(?:\.\d+)?)", s.get("shipping") or "")
    return float(m.group(1).replace(",", "")) if m else 0.0


def total(o):
    return o["price"] + (o.get("shipping") or 0)


# --------------------------------------------------------------------------------------------
# Direct Amazon.in and Flipkart searches (SerpApi "amazon" and "flipkart" engines)
# --------------------------------------------------------------------------------------------
_STOPW = {"for", "with", "and", "the", "of", "in", "to", "a", "an", "new", "latest", "pack", "combo"}


def _words(t):
    return {w for w in _TOK.findall(_clean(t).lower()) if w not in _STOPW and len(w) > 1}


def overlap(a, b):
    wa, wb = _words(a), _words(b)
    return len(wa & wb) / max(1, min(len(wa), len(wb)))


def direct_stores():
    return [x.strip().lower() for x in os.getenv("DIRECT_STORES", "amazon,flipkart").split(",") if x.strip()]


def _store_query(name):
    return " ".join(_clean(re.sub(r"\([^)]*\)", " ", name)).split()[:10])


def direct_offers(name, units=1, ref_price=None):
    """Search Amazon.in and Flipkart themselves for the same item and pack size. Returns (offers, notes)."""
    offers, notes = [], []
    q = _store_query(name)
    for store in direct_stores():
        if store == "amazon":
            plat, params = "Amazon", {"engine": "amazon", "amazon_domain": "amazon.in", "k": q}
        elif store == "flipkart":
            plat, params = "Flipkart", {"engine": "flipkart", "q": q}
        else:
            continue
        try:
            results = _get(params).get("organic_results", [])
        except Exception as e:
            notes.append(f"{plat} search failed: {e}")
            continue
        best = None
        for r in results[:20]:
            t, price = r.get("title") or "", r.get("extracted_price")
            if not isinstance(price, (int, float)) or price <= 0 or pack_count(t) != units:
                continue
            sim = overlap(name, t)
            if sim < 0.6 or (ref_price and not 0.25 * ref_price <= price <= 3 * ref_price):
                continue
            key = (round(sim, 1), r.get("reviews") or r.get("ratings_count") or 0)
            if best is None or key > best[0]:
                best = (key, r)
        if not best:
            notes.append(f"{plat}: no listing matching this item and pack size")
            continue
        r = best[1]
        d = r.get("delivery")
        offers.append({"platform": plat, "price": float(r["extracted_price"]), "shipping": 0.0, "title": (r.get("title") or "")[:300],
                       "link": r.get("link") or "", "delivery": (", ".join(d) if isinstance(d, list) else (d or "See store"))[:120],
                       "mrp": r.get("extracted_old_price"), "rating": r.get("rating"), "reviews": r.get("reviews") or r.get("ratings_count")})
    return offers, notes


def merge_offers(*lists):
    best = {}
    for o in (x for l in lists for x in l):
        if o["platform"] not in best or total(o) < total(best[o["platform"]]):
            best[o["platform"]] = o
    return sorted(best.values(), key=total)


def top_rated(offers):
    """The store listing with the most reviews (used when Google has no rating for the product)."""
    rated = [o for o in offers if o.get("rating") and o.get("reviews")]
    return max(rated, key=lambda o: o["reviews"]) if rated else {}


def import_product(db, pr, hit, query):
    """Create a Product from a google_immersive_product result (pr) and its shopping search hit."""
    title = pr.get("title") or hit.get("title") or query
    google = offers_from_stores(pr.get("stores"), pack_count(title))
    ref = next((o["price"] for o in google if not is_import_store(o["platform"])), None)
    direct, _ = direct_offers(title, pack_count(title), ref)
    offers = merge_offers(google, direct)
    price = total(offers[0]) if offers else hit.get("extracted_price")
    if not price:
        raise RuntimeError("Google Shopping did not return a price for this product.")
    mrps = [o["mrp"] for o in offers if isinstance(o.get("mrp"), (int, float))] + [hit.get("extracted_old_price") or 0]
    about = pr.get("about_the_product") or {}
    feats = about.get("features") or []
    feats = feats if isinstance(feats, list) else [feats]
    specs = {f["title"][:60]: str(f.get("value", ""))[:120] for f in feats if isinstance(f, dict) and f.get("title")}
    title = pr.get("title") or hit.get("title") or query
    p = Product(name=title[:300], brand=(pr.get("brand") or title.split()[0])[:80], category=category_of(title + " " + " ".join(specs.values())),
                platform=offers[0]["platform"] if offers else live.normalize_platform(hit.get("source")),
                seller=offers[0]["platform"] if offers else (hit.get("source") or ""), price=float(price), mrp=float(max(mrps + [price])),
                rating=float(pr.get("rating") or hit.get("rating") or top_rated(direct).get("rating") or 0),
                review_count=int(pr.get("reviews") or hit.get("reviews") or top_rated(direct).get("reviews") or 0),
                specs=specs or ({"About": about.get("description", "")[:300]} if about.get("description") else {}),
                origin="live", page_token=hit.get("immersive_product_page_token"),
                image=(pr.get("thumbnails") or [hit.get("thumbnail")])[0], query=query[:300], fetched_at=live.now(),
                rating_breakdown=pr.get("ratings"),
                related=[{"title": o.get("title"), "price": o.get("extracted_price"), "rating": o.get("rating"), "reviews": o.get("reviews"),
                          "thumbnail": o.get("thumbnail")} for o in (pr.get("more_options") or []) if o.get("title")][:8])
    db.add(p)
    db.flush()
    db.add_all(review_rows(p.id, pr.get("user_reviews") or []))
    stamp = live.now()
    for o in offers:
        db.add(LivePrice(product_id=p.id, source="serpapi", fetched_at=stamp, **{k: o.get(k) for k in live.OFFER_KEYS}))
    db.commit()
    return p


_IMPORT_STORES = {"ubuy", "desertcart", "ubuy india", "desertcart india", "fado", "fado168"}


def is_import_store(platform):
    return platform.lower() in _IMPORT_STORES


def _variant_token(pr, want):
    """Google lists pack sizes as variants of one product: find the page token of the variant with `want` units."""
    for v in pr.get("variants") or []:
        if not re.search(r"pack|count|quantity|qty|set|units?", v.get("title") or "", re.I):
            continue
        for it in v.get("items") or []:
            name = (it.get("name") or "").strip()
            n = int(name) if name.isdigit() else pack_count(name) if _PACK.search(name) or re.search(r"combo|single", name, re.I) else None
            if n == want and not it.get("selected") and it.get("serpapi_link"):
                tok = parse_qs(urlparse(it["serpapi_link"]).query).get("page_token", [None])[0]
                if tok:
                    return tok
    return None


def lookup(db, text):
    """Find the real product for a screenshot / text / link. Returns dict(product, confidence, suggestions, query)."""
    query = product_query(text)
    # Reuse a recent import of the same product to save quota.
    for p in db.query(Product).filter_by(origin="live").order_by(Product.fetched_at.desc()).limit(200):
        if p.fetched_at and live.now() - p.fetched_at < live.ttl() and (p.query or "").lower() == query.lower() \
                and pack_count(p.name) == pack_count(query):
            return {"product": p, "confidence": _sim(query, p.name), "suggestions": [], "query": query,
                    "pack": {"wanted": pack_count(query), "found": pack_count(p.name), "note": None}}
    hits = [h for h in shopping_search(query) if h.get("immersive_product_page_token")]
    if not hits:
        return {"product": None, "confidence": 0, "suggestions": [], "query": query, "pack": None}
    ranked = sorted(enumerate(hits), key=lambda ih: _rank(query, ih[1].get("title", ""), ih[0], ih[1]))
    want = pack_count(query)
    first = None
    for _, h in ranked[:2]:  # if the best listing is the wrong pack size, look at its pack-size variants, then the next listing
        h = dict(h)
        pr = immersive(h["immersive_product_page_token"])
        first = first or (h, pr)
        if pack_count(pr.get("title") or h.get("title", "")) == want:
            break
        tok = _variant_token(pr, want)  # e.g. the listing found is "Pack of 2", but a "Pack of 1" variant exists
        if tok:
            alt = immersive(tok)
            if pack_count(alt.get("title") or "") == want:
                pr, h["immersive_product_page_token"], h["title"] = alt, tok, alt.get("title")
                break
        if pack_count(h.get("title", "")) == want:
            break
    else:
        h, pr = first
    hit = h
    p = import_product(db, pr, hit, query)
    got = pack_count(p.name)
    return {"product": p, "confidence": _sim(_clean(query), _clean(p.name)), "query": query,
            "pack": {"wanted": want, "found": got,
                     "note": None if got == want else f"Google Shopping India only returned this as a pack of {got} for your search, "
                             f"not a {'single unit' if want == 1 else f'pack of {want}'}. Prices below are for the pack of {got}."},
            "suggestions": [{"id": None, "name": h["title"]} for _, h in ranked[1:4]]}


def refresh_offers(p):
    """Live store prices for a real product: Google product page (1 search) + Amazon.in and Flipkart (1 search each)."""
    units = pack_count(p.name)
    google = []
    if p.page_token:
        try:
            google = offers_from_stores(immersive(p.page_token).get("stores"), units)
        except RuntimeError:
            p.page_token = None  # tokens can expire: search again
    if not p.page_token:
        hits = [h for h in shopping_search(p.query or p.name) if h.get("immersive_product_page_token")]
        if hits:
            hit = min(hits, key=lambda h: _rank(p.name, h.get("title", ""), 0, h))
            p.page_token = hit["immersive_product_page_token"]
            google = offers_from_stores(immersive(p.page_token).get("stores"), units)
    ref = next((o["price"] for o in google if not is_import_store(o["platform"])), None)
    direct, _ = direct_offers(p.name, units, ref)
    return merge_offers(google, direct)


# --------------------------------------------------------------------------------------------
# Similar products (for "Better Alternatives") when Google's related list is thin
# --------------------------------------------------------------------------------------------
_NOUN = {"Laptops": "laptop", "Smartphones": "smartphone", "Earbuds": "wireless earbuds"}
ALT_TTL_DAYS = 7


def similar_query(p):
    """A category + budget search, e.g. "laptop under ₹1,00,000" (one search, no model numbers)."""
    noun = _NOUN.get(p.category)
    if not noun:  # e.g. "Minimalist 10% Niacinamide Face Serum 30ml" -> "niacinamide face serum"
        brand = (p.brand or "").lower()
        words = [w for w in re.findall(r"[A-Za-z]+", _clean(p.name).split("|")[0].split("(")[0]) if w.lower() != brand and len(w) > 2]
        noun = " ".join(words[:3]).lower() or p.name.split()[0]
    cap = int(-(-p.price * 1.25 // (5000 if p.price > 20000 else 500)) * (5000 if p.price > 20000 else 500))
    return f"{noun} under {cap}"


def cached_similar(db, p):
    row = db.get(AltSearch, p.id)
    return row if row and live.now() - row.fetched_at < __import__("datetime").timedelta(days=ALT_TTL_DAYS) else None


def similar_products(db, p):
    """Search Google Shopping once for similar products in the same price band. Cached for a week. Never raises."""
    row = cached_similar(db, p)
    if row:
        return row, None
    q = similar_query(p)
    try:
        hits = shopping_search(q)
    except Exception as e:  # quota, network: show the reason instead of failing the page
        return None, str(e)
    results = [{"title": h.get("title"), "price": h.get("extracted_price"), "rating": h.get("rating"), "reviews": h.get("reviews"),
                "thumbnail": h.get("thumbnail"), "store": h.get("source"), "link": h.get("product_link") or h.get("link")}
               for h in hits if h.get("title") and h.get("extracted_price")][:40]
    old = db.get(AltSearch, p.id)
    if old:
        db.delete(old); db.flush()
    row = AltSearch(product_id=p.id, query=q, results=results, fetched_at=live.now())
    db.add(row); db.commit()
    return row, None
