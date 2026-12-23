"""Live, real prices from Google Shopping (India) through SerpApi.

Every fetch is stored in the `live_prices` table, so tracked products build up a
real price history over time. Results are cached (LIVE_PRICE_TTL_HOURS) to save
API quota. Without SERPAPI_KEY the app falls back to the seeded demo prices and
says so in the UI.

SerpApi is a paid service with a free tier; it returns the same offers a person
sees on Google Shopping. The app never scrapes Amazon or Flipkart directly.
"""
import os, re
from datetime import datetime, timedelta, timezone
import httpx
from .models import LivePrice, Product, Tracked

SERPAPI_URL = "https://serpapi.com/search.json"
OFFER_KEYS = ("platform", "price", "shipping", "title", "link", "delivery")
_TOK = re.compile(r"[a-z0-9]+")
_GENERIC = {"with", "and", "the", "in", "for", "of", "inch", "gb", "ram", "storage", "ssd", "fhd", "laptop", "bluetooth", "wireless",
            "true", "earbuds", "ear", "5g", "gen", "th", "intel", "amd", "core"}


def enabled():
    return bool(os.getenv("SERPAPI_KEY"))


def ttl():
    return timedelta(hours=float(os.getenv("LIVE_PRICE_TTL_HOURS", "6")))


def track_interval():
    return timedelta(hours=float(os.getenv("TRACK_INTERVAL_HOURS", "24")))


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)  # stored as naive UTC


def search_query(p):
    return re.sub(r"\s*\([^)]*\)", "", p.name).split(",")[0].strip()  # drop colour/variant brackets and spec tails


_UNIT = re.compile(r"^\d+(gb|tb|mah|hz|h|w|mp|db|mm|g|kg|wh|st|nd|rd|th)$")
_VARIANTS = {"pro", "plus", "max", "ultra", "lite", "neo", "prime", "mini", "fe", "power"}


def _key_tokens(p):
    """Tokens that identify the model: brand + first words of the name + model codes such as m35, 5500u, i5, t300."""
    words = [t for t in _TOK.findall(search_query(p).lower())]
    head = [t for t in words[:4] if t not in _GENERIC and (len(t) > 1 or t.isdigit() and len(words) <= 4)]
    codes = [t for t in words if re.search(r"\d", t) and re.search(r"[a-z]", t) and not _UNIT.match(t) and t not in _GENERIC]
    return set(head) | set(codes) | {p.brand.lower()}


def _same_model(p, title):
    toks = set(_TOK.findall(title.lower()))
    name = set(_TOK.findall(p.name.lower()))
    return _key_tokens(p) <= toks and not ((toks & _VARIANTS) - name)


def normalize_platform(source):
    s = re.sub(r"\.(in|com|co\.in)$", "", (source or "").strip(), flags=re.I)
    known = {"amazon": "Amazon", "flipkart": "Flipkart", "croma": "Croma", "reliance digital": "Reliance Digital", "vijay sales": "Vijay Sales",
             "tata cliq": "Tata CLiQ", "jiomart": "JioMart"}
    return known.get(s.lower(), s or "Unknown store")


def parse_offers(p, payload):
    """Keep offers that are clearly this product (not cases or chargers), cheapest per store."""
    best = {}
    for r in payload.get("shopping_results", []) + payload.get("inline_shopping_results", []):
        price = r.get("extracted_price")
        if not isinstance(price, (int, float)) or price <= 0:
            continue
        title = r.get("title", "")
        if not _same_model(p, title) or not (0.45 * p.price <= price <= 2.2 * p.price):
            continue
        plat = normalize_platform(r.get("source"))
        if plat not in best or price < best[plat]["price"]:
            best[plat] = {"platform": plat, "price": float(price), "title": title[:300],
                          "link": r.get("product_link") or r.get("link") or "", "delivery": (r.get("delivery") or "")[:120]}
    return sorted(best.values(), key=lambda x: x["price"])


def fetch(p, client=None):
    params = {"engine": "google_shopping", "q": search_query(p), "gl": "in", "hl": "en", "google_domain": "google.co.in",
              "location": "India", "api_key": os.environ["SERPAPI_KEY"]}
    get = (client or httpx).get
    r = get(os.getenv("SERPAPI_URL", SERPAPI_URL), params=params, timeout=30)
    data = r.json()
    if r.status_code != 200 or data.get("error"):
        raise RuntimeError(data.get("error") or f"SerpApi returned HTTP {r.status_code}")
    return parse_offers(p, data)


def latest(db, pid):
    """Most recent live fetch for a product: (offers, fetched_at) or ([], None)."""
    last = db.query(LivePrice).filter_by(product_id=pid, source="serpapi").order_by(LivePrice.fetched_at.desc()).first()
    if not last:
        return [], None
    rows = db.query(LivePrice).filter_by(product_id=pid, source="serpapi", fetched_at=last.fetched_at).order_by(LivePrice.price).all()
    offers = [{"platform": r.platform, "price": r.price, "shipping": r.shipping or 0, "title": r.title, "link": r.link, "delivery": r.delivery} for r in rows]
    return sorted(offers, key=lambda o: o["price"] + o["shipping"]), last.fetched_at


def last_attempt(db, pid):
    r = db.query(LivePrice).filter(LivePrice.product_id == pid, LivePrice.source.in_(["serpapi", "serpapi-empty"])) \
        .order_by(LivePrice.fetched_at.desc()).first()
    return r.fetched_at if r else None


def refresh(db, p, force=False):
    """Return live context for the product, fetching from SerpApi if the cache is stale. Never raises."""
    offers, at = latest(db, p.id)
    err = None
    tried = last_attempt(db, p.id)
    if enabled() and (force or tried is None or now() - tried > ttl()):
        try:
            if getattr(p, "origin", "demo") == "live":
                from . import real
                fresh = [{k: o.get(k) for k in OFFER_KEYS} for o in real.refresh_offers(p)]
            else:
                fresh = fetch(p)
            stamp = now()
            for o in fresh:
                db.add(LivePrice(product_id=p.id, source="serpapi", fetched_at=stamp, **o))
            if not fresh:  # remember that we looked, so we do not spend quota again before the TTL
                db.add(LivePrice(product_id=p.id, source="serpapi-empty", platform="-", price=0, fetched_at=stamp))
            db.commit()
            offers, at = (fresh, stamp) if fresh else (offers, at)
            if not fresh:
                err = "Google Shopping returned no offers matching this exact product right now."
        except Exception as e:  # network, quota, bad key ...
            db.rollback()
            err = f"Live price fetch failed: {e}"
    return {"enabled": enabled(), "offers": offers, "fetched_at": at.isoformat() + "Z" if at else None, "error": err,
            "history": history(db, p.id), "tracked": db.get(Tracked, p.id) is not None}


def record_screenshot(db, pid, platform, price):
    """A price the user's own screenshot shows is a real observation too; keep one per platform per day."""
    day = now().replace(hour=0, minute=0, second=0, microsecond=0)
    exists = db.query(LivePrice).filter(LivePrice.product_id == pid, LivePrice.source == "screenshot", LivePrice.platform == platform,
                                        LivePrice.price == price, LivePrice.fetched_at >= day).first()
    if not exists:
        db.add(LivePrice(product_id=pid, platform=platform, price=price, source="screenshot", fetched_at=now()))
        db.commit()


def history(db, pid):
    """Real price history: lowest observed price per day (live fetches and screenshots)."""
    per_day = {}
    for r in db.query(LivePrice).filter(LivePrice.product_id == pid, LivePrice.source.in_(["serpapi", "screenshot"])):
        d = r.fetched_at.date().isoformat()
        if d not in per_day or r.price < per_day[d]["price"]:
            per_day[d] = {"date": d, "price": r.price, "platform": r.platform, "source": r.source}
    return [per_day[d] for d in sorted(per_day)]


def due_for_tracking(db):
    out = []
    for t in db.query(Tracked).all():
        last = last_attempt(db, t.product_id)
        if last is None or now() - last >= track_interval():
            out.append(db.get(Product, t.product_id))
    return out
