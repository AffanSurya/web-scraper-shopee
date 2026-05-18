# 🛒 Shopee Web Scraper

Automated Shopee product data collector using internal API endpoints. Designed for scheduled execution on [Choreo by WSO2](https://wso2.com/choreo/).

## ✨ Features

- **API-based scraping** — No heavy headless browser, uses Shopee internal API with TLS fingerprint mimicry
- **Multi-keyword search** — Configure multiple keywords in `config.yaml`
- **Structured output** — CSV and JSON with proper encoding
- **Historical tracking** — Master file append mode for price/data history
- **Retry & error handling** — Exponential backoff with jitter
- **Scheduled execution** — Cron-based, deployable to Choreo

## 📁 Project Structure

```
web-scraper-test/
├── Dockerfile              # Container config for Choreo
├── requirements.txt        # Python dependencies
├── config.yaml             # Scraper configuration
├── main.py                 # Entry point & orchestrator
├── src/
│   ├── __init__.py
│   ├── scraper.py          # Shopee API scraping logic
│   ├── parser.py           # Data extraction & cleaning
│   ├── storage.py          # CSV/JSON output handler
│   └── utils.py            # Logging, retry, helpers
├── data/                   # Output directory
└── tests/
    └── test_parser.py      # Unit tests
```

## 🚀 Quick Start

### 1. Setup Environment

```bash
# Create virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Linux/Mac

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure

Edit `config.yaml` to set your keywords:

```yaml
scraper:
  marketplace: "id"
  keywords:
    - "laptop gaming"
    - "mouse wireless"
  max_pages: 2
```

### 3. Run Locally

```bash
# Standard run
python main.py

# With custom keywords (overrides config)
python main.py --keywords "keyboard mechanical" "headset gaming"

# Dry run (scrape but don't save files)
python main.py --dry-run
```

### 4. Check Output

Output files are saved in the `data/` directory:
- `shopee_data_YYYY-MM-DD_HHMMSS.csv` — Per-run CSV
- `shopee_data_YYYY-MM-DD_HHMMSS.json` — Per-run JSON
- `shopee_master.csv` — Historical master file (appended each run)

## 🌐 Deploy to Choreo

### Prerequisites
- GitHub repository with this code pushed
- [Choreo](https://console.choreo.dev/) account (free tier)

### Steps
1. Log into Choreo Console
2. Create a new **Project**
3. Create a new **Scheduled Task** component
4. Connect your GitHub repository
5. Select **Dockerfile** as build preset
6. Set cron schedule: `0 2 * * 1,4` (Every Mon & Thu at 09:00 WIB)
7. Set environment variables if using proxy:
   - `SCRAPER_PROXY_URL` — Proxy connection string
8. Deploy to **Development** environment
9. Monitor executions in the **Execute** tab

## ⚙️ Environment Variables

| Variable | Description | Required |
|---|---|---|
| `SCRAPER_MARKETPLACE` | Override marketplace (id/sg/my/th) | No |
| `SCRAPER_MAX_PAGES` | Override max pages per keyword | No |
| `SCRAPER_PROXY_URL` | Proxy URL for requests | No |
| `SCRAPER_OUTPUT_FORMAT` | Output format (csv/json/both) | No |
| `SCRAPER_LOG_LEVEL` | Log level (DEBUG/INFO/WARNING) | No |

## 📊 Output Data Fields

| Field | Description | Example |
|---|---|---|
| `scrape_date` | Timestamp of scrape | 2026-05-18 09:00:00 |
| `keyword` | Search keyword used | laptop gaming |
| `product_name` | Product title | ASUS ROG Laptop Gaming |
| `price` | Current price (IDR) | 15999000 |
| `price_min` / `price_max` | Price range for variants | 14999000 / 17999000 |
| `original_price` | Price before discount | 18999000 |
| `discount_percentage` | Discount % | 15 |
| `sold` | Recent sales count | 234 |
| `historical_sold` | All-time sales | 5678 |
| `rating_star` | Average rating (0-5) | 4.85 |
| `rating_count` | Total ratings | 1234 |
| `shop_name` | Seller name | OfficialStore |
| `shop_location` | Seller city | Jakarta |
| `product_url` | Full product URL | https://shopee.co.id/... |

## 📝 License

Personal use only.
