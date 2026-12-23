from datetime import datetime, timezone
from sqlalchemy import String, Integer, Float, JSON, ForeignKey, Text, DateTime
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base


class Product(Base):
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(300))
    brand: Mapped[str] = mapped_column(String(80))
    category: Mapped[str] = mapped_column(String(50))
    platform: Mapped[str] = mapped_column(String(50))
    seller: Mapped[str] = mapped_column(String(100))
    price: Mapped[float] = mapped_column(Float)
    mrp: Mapped[float] = mapped_column(Float)
    rating: Mapped[float] = mapped_column(Float)
    review_count: Mapped[int] = mapped_column(Integer)
    specs: Mapped[dict] = mapped_column(JSON)
    # Real products fetched from Google Shopping (origin="live"); the seeded catalog has origin="demo".
    origin: Mapped[str] = mapped_column(String(10), default="demo")
    page_token: Mapped[str | None] = mapped_column(Text, nullable=True)   # Google immersive product token (SerpApi)
    image: Mapped[str | None] = mapped_column(Text, nullable=True)
    related: Mapped[list | None] = mapped_column(JSON, nullable=True)       # Google's "more options" for alternatives
    rating_breakdown: Mapped[list | None] = mapped_column(JSON, nullable=True)
    query: Mapped[str | None] = mapped_column(String(300), nullable=True)
    fetched_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Review(Base):
    __tablename__ = "reviews"
    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    aspect: Mapped[str] = mapped_column(String(30))
    rating: Mapped[float] = mapped_column(Float)
    text: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(80))  # e.g. "Amazon Review" (demo) or "Flipkart review · 2 months ago" (real)
    sentiment: Mapped[str] = mapped_column(String(10))  # positive | neutral | negative


class PlatformPrice(Base):
    __tablename__ = "platform_prices"
    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    platform: Mapped[str] = mapped_column(String(50))
    price: Mapped[float] = mapped_column(Float)
    discount: Mapped[int] = mapped_column(Integer)
    delivery_days: Mapped[int] = mapped_column(Integer)


class PriceHistory(Base):
    __tablename__ = "price_history"
    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    months_ago: Mapped[int] = mapped_column(Integer)
    price: Mapped[float] = mapped_column(Float)


class Analysis(Base):
    __tablename__ = "analyses"
    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    verdict: Mapped[str] = mapped_column(String(40))
    score: Mapped[float] = mapped_column(Float)
    price: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(20))  # screenshot | text | sample
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))


class LivePrice(Base):
    """A real price observation: fetched live from Google Shopping (SerpApi) or read from a user's screenshot."""
    __tablename__ = "live_prices"
    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    platform: Mapped[str] = mapped_column(String(60))
    price: Mapped[float] = mapped_column(Float)
    title: Mapped[str] = mapped_column(String(300), default="")
    link: Mapped[str] = mapped_column(Text, default="")
    delivery: Mapped[str] = mapped_column(String(120), default="")
    shipping: Mapped[float | None] = mapped_column(Float, nullable=True, default=0)  # delivery charge, when the store shows one
    source: Mapped[str] = mapped_column(String(20))  # serpapi | screenshot
    fetched_at: Mapped[datetime] = mapped_column(DateTime, index=True)


class Tracked(Base):
    __tablename__ = "tracked"
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), primary_key=True)
    target_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))


class AltSearch(Base):
    """Cached Google Shopping search for similar products (one SerpApi search per product per week)."""
    __tablename__ = "alt_searches"
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), primary_key=True)
    query: Mapped[str] = mapped_column(String(200))
    results: Mapped[list] = mapped_column(JSON)
    fetched_at: Mapped[datetime] = mapped_column(DateTime)
