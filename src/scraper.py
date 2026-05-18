"""
Shopee Web Scraper — Scraper Module
Uses Playwright to render Shopee search pages and intercept API responses.

Strategy:
  1. Launch a stealth-configured Chromium browser
  2. Navigate to Shopee search page for each keyword
  3. Intercept the XHR API responses that contain product data
  4. Extract the JSON data directly from intercepted responses

This approach works because:
  - The browser generates the required anti-fraud headers automatically
  - TLS fingerprint matches a real Chrome browser
  - Shopee's anti-bot sees a legitimate browser session
"""

import json
import time
import random
from typing import Any

from playwright.sync_api import sync_playwright, Page, BrowserContext, Response

from src.utils import get_logger, get_shopee_base_url, random_delay


class ShopeeScraper:
    """
    Scrapes product data from Shopee using Playwright browser automation.

    Intercepts API responses from the browser's network traffic to extract
    structured JSON data — combining the reliability of browser rendering
    with the clean data of API responses.
    """

    def __init__(self, config: dict):
        self.config = config
        self.logger = get_logger()

        scraper_config = config.get("scraper", {})
        self.marketplace = scraper_config.get("marketplace", "id")
        self.max_pages = scraper_config.get("max_pages", 2)
        self.request_delay = scraper_config.get("request_delay", 3)
        self.max_retries = scraper_config.get("max_retries", 3)

        self.base_url = get_shopee_base_url(self.marketplace)

        # Proxy config
        proxy_config = config.get("proxy", {})
        self.proxy = None
        if proxy_config.get("enabled") and proxy_config.get("url"):
            self.proxy = proxy_config["url"]
            self.logger.info(f"Proxy enabled: {self.proxy[:30]}...")

        self.logger.info(
            f"ShopeeScraper initialized — marketplace={self.marketplace}, "
            f"max_pages={self.max_pages}, approach=playwright"
        )

    def _create_browser_context(self, playwright) -> tuple:
        """
        Create a stealth-configured browser context.

        Returns:
            Tuple of (browser, context).
        """
        launch_args = {
            "headless": True,
            "args": [
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage",
                "--no-sandbox",
            ],
        }

        if self.proxy:
            launch_args["proxy"] = {"server": self.proxy}

        browser = playwright.chromium.launch(**launch_args)

        context = browser.new_context(
            viewport={"width": 1366, "height": 768},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            locale="id-ID",
            timezone_id="Asia/Jakarta",
            extra_http_headers={
                "Accept-Language": "id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7",
            },
        )

        auth_cookie = self.config.get("auth", {}).get("cookie", "")
        if auth_cookie:
            cookies = []
            for cookie_str in auth_cookie.split(";"):
                cookie_str = cookie_str.strip()
                if not cookie_str:
                    continue
                if "=" in cookie_str:
                    name, value = cookie_str.split("=", 1)
                    cookies.append({
                        "name": name,
                        "value": value,
                        "domain": ".shopee.co.id",
                        "path": "/",
                    })
            if cookies:
                context.add_cookies(cookies)
                self.logger.info(f"Loaded {len(cookies)} auth cookies")

        # Stealth: remove webdriver flag
        context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });
            window.chrome = { runtime: {} };
        """)

        return browser, context

    def _intercept_search_api(self, page: Page, keyword: str, page_num: int) -> list[dict]:
        """
        Navigate to search page and intercept the API response containing products.

        Args:
            page: Playwright page instance.
            keyword: Search keyword.
            page_num: Page number (0-indexed).

        Returns:
            List of raw product item dicts from intercepted API response.
        """
        captured_items = []

        def handle_response(response: Response):
            """Capture search API responses from browser network traffic."""
            try:
                url = response.url
                if "search_items" in url and response.status == 200:
                    data = response.json()
                    
                    if data.get("error") == 90309999:
                        self.logger.error("Shopee Anti-Bot triggered (Error 90309999). Please provide a valid cookie in config.yaml or SCRAPER_COOKIE env var.")
                        return

                    items = data.get("items") or []
                    if items:
                        captured_items.extend(items)
                        self.logger.debug(
                            f"Intercepted {len(items)} items from API response"
                        )
            except Exception:
                pass  # Non-JSON responses, ignore silently

        page.on("response", handle_response)

        # Build search URL
        offset = page_num * 60
        search_url = (
            f"{self.base_url}/search?keyword={keyword}"
            f"&page={page_num}&sortBy=relevancy"
        )

        self.logger.info(
            f"Navigating: keyword='{keyword}', page={page_num + 1}/{self.max_pages}"
        )

        try:
            page.goto(search_url, wait_until="networkidle", timeout=30000)

            # Simulate human-like scrolling to trigger lazy-loaded content
            self._simulate_scrolling(page)

            # Wait a bit for any remaining API calls
            page.wait_for_timeout(2000)

        except Exception as e:
            self.logger.warning(f"Page navigation issue: {e}")

        finally:
            page.remove_listener("response", handle_response)

        return captured_items

    def _simulate_scrolling(self, page: Page):
        """Simulate human-like scrolling behavior to trigger lazy loading."""
        try:
            # Scroll down in steps
            for scroll_pos in range(300, 3000, random.randint(400, 700)):
                page.evaluate(f"window.scrollTo(0, {scroll_pos})")
                page.wait_for_timeout(random.randint(300, 800))

            # Scroll back up slightly (human behavior)
            page.evaluate("window.scrollTo(0, 1000)")
            page.wait_for_timeout(500)

        except Exception:
            pass  # Scrolling failures are non-critical

    def scrape_keyword(self, keyword: str, context: BrowserContext) -> list[dict[str, Any]]:
        """
        Scrape all pages of results for a given keyword.

        Args:
            keyword: Search query string.
            context: Playwright browser context.

        Returns:
            List of raw product item dicts.
        """
        all_items = []
        page = context.new_page()

        try:
            for page_num in range(self.max_pages):
                for attempt in range(self.max_retries):
                    try:
                        items = self._intercept_search_api(page, keyword, page_num)

                        if not items:
                            if attempt < self.max_retries - 1:
                                self.logger.warning(
                                    f"No items captured on attempt {attempt + 1}/"
                                    f"{self.max_retries}. Retrying..."
                                )
                                random_delay(self.request_delay)
                                continue
                            else:
                                self.logger.info(
                                    f"No results for '{keyword}' page {page_num + 1}"
                                )
                        else:
                            all_items.extend(items)
                            self.logger.info(
                                f"Page {page_num + 1}: captured {len(items)} items "
                                f"(total: {len(all_items)})"
                            )
                        break  # Success or final attempt, move to next page

                    except Exception as e:
                        self.logger.error(
                            f"Attempt {attempt + 1}/{self.max_retries} failed "
                            f"for page {page_num + 1}: {e}"
                        )
                        if attempt < self.max_retries - 1:
                            random_delay(self.request_delay)

                # Delay between pages
                if page_num < self.max_pages - 1:
                    random_delay(self.request_delay)

        finally:
            page.close()

        return all_items

    def scrape_all_keywords(self) -> dict[str, list[dict[str, Any]]]:
        """
        Scrape products for all configured keywords.

        Launches a single browser instance and reuses it across keywords
        to minimize resource usage.

        Returns:
            Dict mapping keyword -> list of raw product items.
        """
        keywords = self.config.get("scraper", {}).get("keywords", [])
        if not keywords:
            self.logger.warning("No keywords configured. Nothing to scrape.")
            return {}

        results = {}
        total_items = 0

        with sync_playwright() as playwright:
            browser, context = self._create_browser_context(playwright)

            try:
                for i, keyword in enumerate(keywords):
                    self.logger.info(
                        f"━━━ Keyword {i + 1}/{len(keywords)}: '{keyword}' ━━━"
                    )

                    items = self.scrape_keyword(keyword, context)
                    results[keyword] = items
                    total_items += len(items)

                    # Delay between keywords
                    if i < len(keywords) - 1:
                        random_delay(self.request_delay * 1.5)

            finally:
                context.close()
                browser.close()

        self.logger.info(
            f"Scraping complete: {len(keywords)} keywords, "
            f"{total_items} total items collected"
        )
        return results
