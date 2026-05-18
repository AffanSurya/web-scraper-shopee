"""
Shopee Web Scraper — Storage Module
Handles saving scraped data to CSV and JSON files.
"""

import csv
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

import pandas as pd

from src.utils import get_logger
from src.parser import ShopeeParser

# WIB timezone (UTC+7)
WIB = timezone(timedelta(hours=7))


class DataStorage:
    """
    Manages output file creation and data persistence.

    Supports:
    - Per-run CSV and JSON files with timestamped names
    - Master CSV file for historical tracking (append mode)
    - Pandas-based data handling for robustness
    """

    def __init__(self, config: dict):
        self.logger = get_logger()

        output_config = config.get("output", {})
        self.output_format = output_config.get("format", "both")
        self.output_dir = Path(output_config.get("directory", "data"))
        self.enable_master = output_config.get("enable_master_file", True)

        # Ensure output directory exists
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.logger.info(
            f"DataStorage initialized — format={self.output_format}, "
            f"directory={self.output_dir}"
        )

    def _get_timestamp(self) -> str:
        """Get current timestamp string for file naming."""
        return datetime.now(WIB).strftime("%Y-%m-%d_%H%M%S")

    def _get_date(self) -> str:
        """Get current date string for file naming."""
        return datetime.now(WIB).strftime("%Y-%m-%d")

    def save_csv(self, products: list[dict[str, Any]], filename: str | None = None) -> Path:
        """
        Save products to a CSV file.

        Args:
            products: List of parsed product dicts.
            filename: Optional custom filename. Auto-generated if not provided.

        Returns:
            Path to the saved CSV file.
        """
        if not filename:
            filename = f"shopee_data_{self._get_timestamp()}.csv"

        filepath = self.output_dir / filename

        df = pd.DataFrame(products)
        df.to_csv(filepath, index=False, encoding="utf-8-sig")

        self.logger.info(f"CSV saved: {filepath} ({len(products)} rows)")
        return filepath

    def save_json(self, products: list[dict[str, Any]], filename: str | None = None) -> Path:
        """
        Save products to a JSON file.

        Args:
            products: List of parsed product dicts.
            filename: Optional custom filename. Auto-generated if not provided.

        Returns:
            Path to the saved JSON file.
        """
        if not filename:
            filename = f"shopee_data_{self._get_timestamp()}.json"

        filepath = self.output_dir / filename

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "metadata": {
                        "scrape_date": self._get_timestamp(),
                        "total_products": len(products),
                    },
                    "products": products,
                },
                f,
                ensure_ascii=False,
                indent=2,
            )

        self.logger.info(f"JSON saved: {filepath} ({len(products)} products)")
        return filepath

    def append_to_master(self, products: list[dict[str, Any]]) -> Path:
        """
        Append products to the master CSV file for historical tracking.

        Creates the file with headers if it doesn't exist yet.

        Returns:
            Path to the master CSV file.
        """
        master_path = self.output_dir / "shopee_master.csv"

        df_new = pd.DataFrame(products)

        if master_path.exists():
            df_existing = pd.read_csv(master_path, encoding="utf-8-sig")
            df_combined = pd.concat([df_existing, df_new], ignore_index=True)
        else:
            df_combined = df_new

        df_combined.to_csv(master_path, index=False, encoding="utf-8-sig")

        self.logger.info(
            f"Master file updated: {master_path} "
            f"(+{len(products)} rows, total: {len(df_combined)} rows)"
        )
        return master_path

    def save_all(self, products: list[dict[str, Any]]) -> dict[str, Path]:
        """
        Save products in all configured formats.

        Returns:
            Dict of format -> file path.
        """
        if not products:
            self.logger.warning("No products to save.")
            return {}

        saved_files: dict[str, Path] = {}

        # Save per-run files
        if self.output_format in ("csv", "both"):
            saved_files["csv"] = self.save_csv(products)

        if self.output_format in ("json", "both"):
            saved_files["json"] = self.save_json(products)

        # Append to master
        if self.enable_master:
            saved_files["master_csv"] = self.append_to_master(products)

        return saved_files
