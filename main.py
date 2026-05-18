"""
Shopee Web Scraper — Main Orchestrator
Entry point for the scraping pipeline.

Usage:
    # Run locally (single execution)
    python main.py

    # Run with custom config
    python main.py --config path/to/config.yaml

    # Dry run (scrape but don't save)
    python main.py --dry-run
"""

import argparse
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

from src.utils import load_config, setup_logging, get_logger
from src.scraper import ShopeeScraper
from src.parser import ShopeeParser
from src.storage import DataStorage

# WIB timezone (UTC+7)
WIB = timezone(timedelta(hours=7))


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Shopee Web Scraper — Automated Product Data Collector",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--config",
        type=str,
        default="config.yaml",
        help="Path to configuration file (default: config.yaml)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Scrape and parse data but do not save to files",
    )
    parser.add_argument(
        "--keywords",
        nargs="+",
        type=str,
        help="Override keywords from config (space-separated)",
    )
    return parser.parse_args()


def run_pipeline(config: dict, dry_run: bool = False) -> dict:
    """
    Execute the full scraping pipeline.

    Pipeline steps:
    1. Initialize scraper, parser, and storage
    2. Scrape all configured keywords
    3. Parse raw data into structured products
    4. Deduplicate results
    5. Save to configured output formats

    Args:
        config: Loaded configuration dict.
        dry_run: If True, skip saving files.

    Returns:
        Summary dict with execution stats.
    """
    logger = get_logger()
    start_time = time.time()

    logger.info("=" * 60)
    logger.info("  SHOPEE WEB SCRAPER — Starting Pipeline")
    logger.info(f"  Time: {datetime.now(WIB).strftime('%Y-%m-%d %H:%M:%S WIB')}")
    logger.info("=" * 60)

    summary = {
        "status": "failed",
        "start_time": datetime.now(WIB).isoformat(),
        "keywords": [],
        "total_raw_items": 0,
        "total_parsed_items": 0,
        "total_deduplicated_items": 0,
        "saved_files": {},
        "errors": [],
        "duration_seconds": 0,
    }

    try:
        # Step 1: Initialize components
        logger.info("Step 1/5: Initializing components...")
        marketplace = config.get("scraper", {}).get("marketplace", "id")
        scraper = ShopeeScraper(config)
        parser = ShopeeParser(marketplace=marketplace)
        storage = DataStorage(config)

        # Step 2: Scrape
        logger.info("Step 2/5: Scraping Shopee...")
        keywords = config.get("scraper", {}).get("keywords", [])
        summary["keywords"] = keywords
        raw_results = scraper.scrape_all_keywords()

        total_raw = sum(len(items) for items in raw_results.values())
        summary["total_raw_items"] = total_raw

        if total_raw == 0:
            logger.warning("No items scraped. Check your keywords or network.")
            summary["status"] = "no_data"
            return summary

        # Step 3: Parse
        logger.info("Step 3/5: Parsing raw data...")
        products = parser.parse_search_results(raw_results)
        summary["total_parsed_items"] = len(products)

        # Step 4: Deduplicate
        logger.info("Step 4/5: Deduplicating...")
        products = parser.deduplicate(products)
        summary["total_deduplicated_items"] = len(products)

        # Step 5: Save
        if dry_run:
            logger.info("Step 5/5: DRY RUN — Skipping file save.")
            logger.info(f"  Would have saved {len(products)} products")
        else:
            logger.info("Step 5/5: Saving data...")
            saved_files = storage.save_all(products)
            summary["saved_files"] = {k: str(v) for k, v in saved_files.items()}

        summary["status"] = "success"

    except Exception as e:
        logger.error(f"Pipeline failed: {e}", exc_info=True)
        summary["errors"].append(str(e))
        summary["status"] = "failed"

    finally:
        duration = time.time() - start_time
        summary["duration_seconds"] = round(duration, 2)

        logger.info("")
        logger.info("=" * 60)
        logger.info("  PIPELINE SUMMARY")
        logger.info("=" * 60)
        logger.info(f"  Status        : {summary['status'].upper()}")
        logger.info(f"  Keywords      : {summary['keywords']}")
        logger.info(f"  Raw items     : {summary['total_raw_items']}")
        logger.info(f"  Parsed items  : {summary['total_parsed_items']}")
        logger.info(f"  Final items   : {summary['total_deduplicated_items']}")
        logger.info(f"  Duration      : {summary['duration_seconds']}s")

        if summary["saved_files"]:
            logger.info(f"  Saved files   :")
            for fmt, path in summary["saved_files"].items():
                logger.info(f"    - {fmt}: {path}")

        if summary["errors"]:
            logger.error(f"  Errors        : {summary['errors']}")

        logger.info("=" * 60)

    return summary


def main():
    """Main entry point."""
    args = parse_args()

    # Load config
    try:
        config = load_config(args.config)
    except FileNotFoundError as e:
        print(f"ERROR: {e}")
        sys.exit(1)

    # Override keywords from CLI if provided
    if args.keywords:
        config.setdefault("scraper", {})["keywords"] = args.keywords

    # Setup logging
    setup_logging(config)
    logger = get_logger()

    # Run pipeline
    summary = run_pipeline(config, dry_run=args.dry_run)

    # Exit with appropriate code
    if summary["status"] == "success":
        sys.exit(0)
    elif summary["status"] == "no_data":
        sys.exit(0)  # Not a failure, just no data
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()
