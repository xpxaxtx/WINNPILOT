import os
from playwright.sync_api import sync_playwright

TOKEN = os.getenv("BROWSERLESS_TOKEN")
if not TOKEN:
    raise RuntimeError("BROWSERLESS_TOKEN fehlt in GitHub Actions Secrets.")

ENDPOINT = f"wss://production-ams.browserless.io?token={TOKEN}"

def main():
    with sync_playwright() as playwright:
        browser = playwright.chromium.connect_over_cdp(ENDPOINT, timeout=30000)
        try:
            context = browser.contexts[0] if browser.contexts else browser.new_context()
            page = context.new_page()
            response = page.goto(
                "https://www.instagram.com/",
                wait_until="domcontentloaded",
                timeout=45000,
            )
            print("Browserless-Verbindung: OK")
            print("Instagram-Seite erreichbar:", response.status if response else "keine HTTP-Antwort")
            print("Seitentitel:", page.title())
            print("Ziel-URL:", page.url)
        finally:
            browser.close()

if __name__ == "__main__":
    main()
