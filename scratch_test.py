from playwright.sync_api import sync_playwright
from playwright_stealth import Stealth

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True, args=['--disable-blink-features=AutomationControlled'])
    ctx = browser.new_context(
        viewport={'width': 1366, 'height': 768},
        user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
        locale='id-ID', timezone_id='Asia/Jakarta'
    )
    page = ctx.new_page()
    Stealth().apply_stealth_sync(page)
    
    api_urls = []
    def on_response(resp):
        url = resp.url
        if 'api' in url and resp.status == 200:
            api_urls.append(url[:120])
            if 'search_items' in url:
                try:
                    data = resp.json()
                    items = data.get('items', [])
                    print(f'  [JSON] search_items returned {len(items)} items')
                    if len(items) == 0:
                        print(f'  [JSON] full data: {data}')
                except Exception as e:
                    print(f'  [JSON] Error: {e}')
    
    page.on('response', on_response)
    page.goto('https://shopee.co.id/search?keyword=laptop+gaming', wait_until='networkidle', timeout=30000)
    
    # Scroll
    for pos in range(300, 3000, 500):
        page.evaluate(f'window.scrollTo(0, {pos})')
        page.wait_for_timeout(500)
    page.wait_for_timeout(3000)
    
    print(f'Total API URLs captured: {len(api_urls)}')
    for url in api_urls:
        if 'search' in url.lower() or 'item' in url.lower():
            print(f'  >> {url}')
    
    ctx.close()
    browser.close()
