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

            search_page = context.new_page()
            google = search_page.goto(
                "https://www.google.com/search?q=site%3Ainstagram.com%2Fp%2F+Instagram+Gewinnspiel",
                wait_until="domcontentloaded",
                timeout=45000,
            )
            search_page.wait_for_timeout(3000)
            links = search_page.locator('a[href*="instagram.com/p/"], a[href*="instagram.com/reel/"]').evaluate_all(
                "(els) => els.map(a => ({href: a.href, text: (a.innerText || '').slice(0, 120)})).slice(0, 10)"
            )
            print("Google-Suche HTTP:", google.status if google else "keine HTTP-Antwort")
            print("Google-Titel:", search_page.title())
            print("Google-Instagram-Links:", len(links))
            for link in links:
                print("GOOGLE_TREFFER:", link["href"], link["text"])
        finally:
            browser.close()

if __name__ == "__main__":
    main()
