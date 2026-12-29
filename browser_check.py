import os
from urllib.parse import quote
from playwright.sync_api import sync_playwright

API_KEY = os.getenv("REMOTE_BROWSER_API_KEY")
if not API_KEY:
    raise RuntimeError("REMOTE_BROWSER_API_KEY fehlt in GitHub Actions Secrets.")

# Remote Browser stellt einen Chromium-CDP-Endpunkt bereit.
ENDPOINT = (
    "wss://brapi.remote-browser.dev/connect"
    f"?apiKey={quote(API_KEY, safe='')}&region=auto"
)

def main():
    with sync_playwright() as playwright:
        browser = playwright.chromium.connect_over_cdp(ENDPOINT, timeout=60000)
        try:
            contexts = browser.contexts
            context = contexts[0] if contexts else browser.new_context()
            page = context.new_page()
            response = page.goto(
                "https://www.instagram.com/",
                wait_until="domcontentloaded",
                timeout=60000,
            )
            print("Remote-Browser-Verbindung: OK")
            print("Instagram-Seite erreichbar:", response.status if response else "keine HTTP-Antwort")
            print("Seitentitel:", page.title())
            print("Ziel-URL:", page.url)
        finally:
            browser.close()

if __name__ == "__main__":
    main()
