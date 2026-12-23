# VisionCart AI

An AI-powered visual shopping decision companion. Upload a product screenshot (or paste a product name / listing text), and VisionCart AI:

1. **Extracts** the name, price, rating, review count, platform and seller with OCR.
2. **Matches** the product to a curated catalog (smartphones, laptops, earbuds) using IDF-weighted token matching.
3. **Retrieves** its specifications, review evidence and price records.
4. **Explains** a verdict (Worth Buying / Consider Alternatives / Not Recommended) with a 0-10 score, best-suited-for tags, pros and cons. Every claim links to the exact review, spec or price records it came from.
5. Shows a **Product Health Report** (aspect scores such as performance, battery, camera, display, sound, mic, keyboard), **Review Insights**, **Price Comparison**, **Price History & Best Time to Buy**, **Better Alternatives** and a grounded **AI Shopping Assistant** chat.

VisionCart AI runs in two modes:

- **Real mode** (set `SERPAPI_KEY`): works for **any product**. The product name is read from the screenshot, pasted text or an Amazon/Flipkart link, then looked up on **Google Shopping India** through SerpApi. The app fetches the product's **real store prices and links** (Amazon, Flipkart, Croma, Reliance Digital…), **specifications**, **star-rating breakdown**, **user reviews** and **related products**. Reviews are split into sentences and tagged by aspect (battery, camera, display, performance, sound, build, mic, keyboard, value, connectivity) to build the Product Health Report, pros and cons. Every live fetch and every screenshot price is saved, so tracked products build a **real price history**.
- **Demo mode** (no key): a seeded catalog of 12 smartphones, laptops and earbuds (`backend/app/seed.py`), clearly labelled as demo.

The app never scrapes Amazon or Flipkart directly, never places orders and never processes payments.

### Real mode: cost and limits
- Store coverage: Google Shopping India's product page (all stores Google lists for that exact listing) **plus direct searches of Amazon.in and Flipkart** through SerpApi's Amazon and Flipkart engines, so those two stores appear even when Google's page only lists one reseller. Direct results are used only when the listing matches the same item and pack size. Offers are ranked by **price including delivery**.
- **Zepto, Blinkit and other quick-commerce apps are not covered**: their prices depend on your delivery location and there is no public price API (and they are not on Google Shopping). The app lists them as "Not covered here" with a link to search them, and never shows a guessed price.
- A new product costs **4 searches** (Google Shopping search + Google product page + Amazon.in + Flipkart; 1 more if it has to switch pack-size variant). Re-opening it within `LIVE_PRICE_TTL_HOURS` (default 6) costs nothing; a price refresh costs 3. Set `DIRECT_STORES=` (empty) to go back to 2 searches per product without the direct Amazon/Flipkart check.
- SerpApi free plan: 250 searches/month, so roughly 60 new products a month, or fewer if you track products daily (each tracked product uses about 90 searches a month). Paid plans start at $25/month for 1,000.
- Review text comes from what Google Shopping shows for the product (usually a handful of recent reviews from Amazon, Flipkart and other stores), not every review on every site.
- Pack sizes: the app looks for the pack size you asked for (a single unit unless your text says "pack of 2", "2 x 150ml", "combo" and so on). If the best listing is a different pack, it checks that product's pack-size variants and the next listing. It compares only store offers for the same pack size and shows the price per unit for multipacks. If Google only has a different pack, the Extracted Details page says so.
- International resellers such as ubuy and desertcart are tagged "Imported" because they usually charge much more.
- Best Time to Buy needs history. Stores only publish today's price, so the app builds its own history from the first search. On days 1 and 2 it says **"Too Early to Tell"** (or "Switch Store" if another store is cheaper), shows today's prices across stores as a bar chart, and gives no expected range. From day 3 of tracking it uses the real price trend.
- **Sample history chart (demo only)**: on the first day, the Price History page has a "Show sample history chart" button. It draws a made-up 30-day curve in the browser, marked **"SAMPLE DATA, NOT REAL PRICES"**. It is never saved and never used in any statistic, verdict or prediction.
- **Past prices**: no free source gives real past prices for Amazon.in and Flipkart. Keepa sells Amazon price history through a paid API (Amazon only, not Flipkart); adding it would need a Keepa key and a small connector.
- **Better Alternatives** uses Google's related products first. If that gives fewer than 3, opening the Alternatives page runs **one** Google Shopping search for the category and price band (e.g. "laptop under 115000"), saved for a week. A product is shown only if it has 20+ ratings, 4.0★ or more, costs 55–125% of this product, and is rated higher or is cheaper at a similar rating.

## Switching on real mode
1. Create a free account at https://serpapi.com (free plan: 250 searches per month, 50 per hour).
2. Create a file named `.env` in the project root containing one line: `SERPAPI_KEY=your_key` (from the SerpApi dashboard). `.env.example` lists the other optional settings; its PostgreSQL line is commented out, so the app uses the local SQLite file unless you enable it.
3. Restart the backend. The Upload page now says **"Real mode: works for any product"**. Upload a product-page screenshot, paste a product name, or paste an Amazon/Flipkart link.
4. The Price Comparison page shows a green **"Live prices from Google Shopping"** bar, real store prices, and **View** links to the offers.
5. Click **Track Price** (optionally with a target price). While the backend is running it re-checks tracked products every `TRACK_INTERVAL_HOURS` (default 24) and saves each result. The **Price Tracker** page lists tracked products, the latest live price, the lowest tracked price and whether the target is reached.
6. After 3 or more days of real data, the Price History chart and Best Time to Buy switch from demo history to your real tracked prices.

Quota: each fetch uses one search. Results are cached for `LIVE_PRICE_TTL_HOURS` (default 6), so opening the same product again does not spend quota. "Refresh now" forces a new search. Tracking 5 products once a day uses about 150 searches a month, which fits the free plan.

How offers are matched: results must contain the product's brand and model words (for example `samsung galaxy m35`), must not be a different variant (Pro, Plus, Ultra and so on), and must be priced between 0.45× and 2.2× the catalog price, which removes cases and chargers. The cheapest matching offer per store is kept.

## Tech stack
| Layer | Technology |
|---|---|
| Frontend | React 18, Vite, Tailwind CSS, Recharts, lucide-react |
| Backend | FastAPI, SQLAlchemy (SQLite by default, PostgreSQL optional) |
| Live prices | SerpApi Google Shopping API (India), stored as real price history |
| AI layer | Tesseract / EasyOCR (OCR), scikit-learn TF-IDF retrieval, rule-based explainable decision engine, optional Gemini rewrite of summaries |

## Run it (Windows PowerShell)

**1. Backend** (Python 3.10+)
```powershell
cd backend
python -m venv .venv; .venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload        # API docs: http://127.0.0.1:8000/docs
pytest                               # 28 tests (real mode is tested with mocked SerpApi responses)
```
Screenshot upload needs an OCR engine. Install Tesseract (Windows installer: https://github.com/UB-Mannheim/tesseract/wiki) and make sure `tesseract` is on PATH, or `pip install easyocr`. Pasting text and sample products work without OCR.

**2. Frontend** (Node 18+), in a second terminal
```powershell
cd frontend
npm install
npm run dev                          # http://localhost:5173 (proxies /api to :8000)
```

macOS / Linux: same steps, with `source .venv/bin/activate`.

**Optional:** copy `.env.example` to `.env` to use PostgreSQL (`docker compose up -d`) or set `GEMINI_API_KEY` to have summaries rewritten in natural language (facts stay grounded; without a key the built-in grounded text is used).

Try it: on the Upload page, drop `samples/sample-listing-galaxy-m35.png`, or click any sample product.

## Screens
Landing → Upload → Analysis Progress → Extracted Details (editable) → AI Recommendation → Price Comparison → Price History & Best Time to Buy → Product Health & Review Insights → Better Alternatives → Chat Assistant, plus **My Analyses** (history of past analyses) and **Price Tracker** (tracked products with live prices and targets).

## API
| Method | Path | Purpose |
|---|---|---|
| GET | `/products?category=` | Quick-pick products (the demo catalog; in real mode clicking one fetches its real data) |
| POST | `/analyze/upload` | Screenshot image → OCR → extracted fields + product (real mode: looked up on Google Shopping) |
| POST | `/analyze/text` | Pasted text, product name or Amazon/Flipkart link → extracted fields + product (or suggestions) |
| GET / POST | `/products/{id}/analysis` | Full analysis. POST takes screenshot-observed `price`, `rating`, `review_count`, `platform` |
| GET | `/analyses` | My Analyses history |
| GET | `/config` | Whether live prices are on, cache and tracking intervals |
| POST | `/products/{id}/prices/refresh` | Force a live price fetch now |
| GET | `/products/{id}/prices/history` | Real price history (lowest per day) |
| POST | `/products/{id}/alternatives/search` | Search similar products in the same category and price band (1 search, cached a week) |
| PUT / DELETE | `/products/{id}/track` | Start (with optional `target_price`) or stop tracking |
| GET | `/tracked` | Price Tracker list |
| POST | `/chat` | Grounded Q&A: verdict, lowest price, buy now or wait, suitability, comparison with another product, or TF-IDF retrieval over specs and reviews. Returns sources. |

## How the decision is made
- **Aspect scores** = mean rating of the reviews tagged with that aspect.
- **Score (0-10)** = (0.5 × listing rating + 0.5 × mean aspect score) / 5 × 10, minus 0.3 if the price is above its 6-month average.
- **Verdict**: ≥ 7.8 Worth Buying, ≥ 6.0 Consider Alternatives, otherwise Not Recommended.
- **Pros / cons**: top aspects ≥ 4.0 / bottom aspects < 4.0, plus a price claim, each with its source records.
- **Best time to buy**: compares the current price with the lowest, average and trend of the price history (real tracked prices once 3+ days exist, otherwise demo history).
- **Alternatives**: real mode uses Google's related products with a higher rating, or a lower price at a similar rating. Demo mode: same category, price within 1.6×, at least one aspect better by ≥ 0.2 (or adds active noise cancellation).
- **Aspect tagging (real reviews)**: each sentence is tagged by keywords; its score is the reviewer's star rating, pulled down to 2.5 if the sentence itself is a complaint (or up to 3.5 if it is praise), using a small sentiment lexicon with negation and "but" handling.

## Project structure
```
backend/app/main.py     FastAPI routes
backend/app/logic.py    OCR, parsing & matching, evidence, decision engine, prices, alternatives, chat
backend/app/real.py     Real mode: product-name extraction, Google Shopping lookup, import of specs/reviews/stores, review aspect tagging
backend/app/live.py     Live prices (SerpApi Google Shopping India), caching, real price history, tracking
backend/app/seed.py     Seeded demo catalog (12 products, 180 reviews)
backend/app/models.py   SQLAlchemy models
backend/tests/          API tests
frontend/src/App.jsx    App shell, landing, upload, progress, extracted details, My Analyses
frontend/src/pages.jsx  Recommendation, prices, history, health, alternatives, chat
frontend/src/lib.jsx    API helpers and shared UI (evidence "sources" chips, rating ring, stars)
```

## Updating to a new version without losing your settings
Your API key lives in `.env` and your tracked prices and analyses live in `backend/visioncart.db`. Neither file is in the zip, so:
1. Unzip the new version to a new folder.
2. Copy `.env` (project root) and `backend\visioncart.db` from the old folder into the same places in the new folder.
3. In the new folder run `pip install -r requirements.txt` (backend) and `npm install` (frontend) once, then start both as usual.
