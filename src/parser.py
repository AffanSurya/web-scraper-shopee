"""
Shopee Web Scraper — Parser Module
Extracts and cleans structured product data from raw Shopee API responses.
"""

from datetime import datetime, timezone, timedelta
from typing import Any

from src.utils import get_logger, get_shopee_base_url


# WIB timezone (UTC+7)
WIB = timezone(timedelta(hours=7))


class ShopeeParser:
    """
    Parses raw Shopee API response data into clean, structured product records.

    Handles:
    - Price normalization (Shopee stores prices as price * 100000)
    - Rating extraction from nested structures
    - URL construction from shop_id and item_id
    - Graceful handling of missing fields
    """

    # Fields to extract and their display names
    PRODUCT_FIELDS = [
        "scrape_date",
        "keyword",
        "product_name",
        "price",
        "price_min",
        "price_max",
        "original_price",
        "discount_percentage",
        "currency",
        "sold",
        "historical_sold",
        "stock",
        "rating_star",
        "rating_count",
        "comment_count",
        "shop_name",
        "shop_location",
        "shop_id",
        "item_id",
        "category_id",
        "brand",
        "product_url",
        "image_url",
        "is_official_shop",
        "is_preferred_plus",
    ]

    def __init__(self, marketplace: str = "id"):
        self.logger = get_logger()
        self.marketplace = marketplace
        self.base_url = get_shopee_base_url(marketplace)

    def _safe_get(self, data: dict, *keys: str, default: Any = None) -> Any:
        """Safely navigate nested dict keys without raising KeyError."""
        obj = data
        for key in keys:
            if isinstance(obj, dict):
                obj = obj.get(key, default)
            else:
                return default
        return obj

    def _normalize_price(self, price_raw: Any) -> float | None:
        """
        Normalize Shopee price values.
        Shopee API returns prices multiplied by 100,000.
        """
        if price_raw is None or price_raw == 0:
            return None
        try:
            return int(price_raw) / 100_000
        except (ValueError, TypeError):
            return None

    def _build_product_url(self, shop_id: int, item_id: int, product_name: str = "") -> str:
        """Build the product URL from shop_id and item_id."""
        # Shopee URL format: {base_url}/{slug}-i.{shop_id}.{item_id}
        slug = product_name.lower().replace(" ", "-")[:80] if product_name else "product"
        return f"{self.base_url}/{slug}-i.{shop_id}.{item_id}"

    def _build_image_url(self, image_hash: str | None) -> str | None:
        """Build the full image URL from Shopee image hash."""
        if not image_hash:
            return None
        return f"https://down-id.img.susercontent.com/file/{image_hash}"

    def parse_search_item(self, raw_item: dict, keyword: str) -> dict[str, Any]:
        """
        Parse a single product item from search results.

        Args:
            raw_item: Raw item dict from Shopee API response.
            keyword: The search keyword that produced this result.

        Returns:
            Clean, structured product dict.
        """
        # The actual item data may be nested under 'item_basic' key
        item = raw_item.get("item_basic") or raw_item

        shop_id = self._safe_get(item, "shopid", default=0)
        item_id = self._safe_get(item, "itemid", default=0)
        product_name = self._safe_get(item, "name", default="")

        # Extract rating info
        rating_star = self._safe_get(
            item, "item_rating", "rating_star", default=0.0
        )
        rating_count_list = self._safe_get(
            item, "item_rating", "rating_count", default=[]
        )
        # rating_count[0] is total ratings
        total_ratings = rating_count_list[0] if rating_count_list else 0

        # Extract discount
        raw_discount = self._safe_get(item, "raw_discount", default=0)

        product = {
            "scrape_date": datetime.now(WIB).strftime("%Y-%m-%d %H:%M:%S"),
            "keyword": keyword,
            "product_name": product_name,
            "price": self._normalize_price(self._safe_get(item, "price", default=0)),
            "price_min": self._normalize_price(
                self._safe_get(item, "price_min", default=0)
            ),
            "price_max": self._normalize_price(
                self._safe_get(item, "price_max", default=0)
            ),
            "original_price": self._normalize_price(
                self._safe_get(item, "price_before_discount", default=0)
            ),
            "discount_percentage": raw_discount,
            "currency": self._safe_get(item, "currency", default="IDR"),
            "sold": self._safe_get(item, "sold", default=0),
            "historical_sold": self._safe_get(item, "historical_sold", default=0),
            "stock": self._safe_get(item, "stock", default=0),
            "rating_star": round(rating_star, 2) if rating_star else 0.0,
            "rating_count": total_ratings,
            "comment_count": self._safe_get(item, "cmt_count", default=0),
            "shop_name": self._safe_get(item, "shop_name", default=""),
            "shop_location": self._safe_get(item, "shop_location", default=""),
            "shop_id": shop_id,
            "item_id": item_id,
            "category_id": self._safe_get(item, "catid", default=0),
            "brand": self._safe_get(item, "brand", default=""),
            "product_url": self._build_product_url(shop_id, item_id, product_name),
            "image_url": self._build_image_url(self._safe_get(item, "image", default="")),
            "is_official_shop": bool(
                self._safe_get(item, "shopee_verified", default=False)
            ),
            "is_preferred_plus": bool(
                self._safe_get(item, "is_preferred_plus_seller", default=False)
            ),
        }

        return product

    def parse_search_results(
        self, raw_results: dict[str, list[dict]], 
    ) -> list[dict[str, Any]]:
        """
        Parse all search results across all keywords.

        Args:
            raw_results: Dict mapping keyword -> list of raw items.

        Returns:
            List of parsed, clean product dicts.
        """
        all_products = []
        parse_errors = 0

        for keyword, items in raw_results.items():
            self.logger.info(f"Parsing {len(items)} items for keyword '{keyword}'...")

            for raw_item in items:
                try:
                    product = self.parse_search_item(raw_item, keyword)
                    all_products.append(product)
                except Exception as e:
                    parse_errors += 1
                    item_id = self._safe_get(
                        raw_item, "item_basic", "itemid", default="unknown"
                    )
                    self.logger.warning(
                        f"Failed to parse item {item_id}: {e}"
                    )
                    continue

        self.logger.info(
            f"Parsing complete: {len(all_products)} products parsed, "
            f"{parse_errors} errors"
        )

        if parse_errors > len(all_products) * 0.5 and len(all_products) > 0:
            self.logger.warning(
                "⚠️  >50% parse failure rate! Shopee may have changed their API structure."
            )

        return all_products

    def deduplicate(self, products: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """
        Remove duplicate products (same item_id within same scrape session).

        Keeps the first occurrence.
        """
        seen = set()
        unique = []

        for product in products:
            item_id = product.get("item_id")
            if item_id not in seen:
                seen.add(item_id)
                unique.append(product)

        removed = len(products) - len(unique)
        if removed > 0:
            self.logger.info(f"Deduplicated: removed {removed} duplicate items")

        return unique
