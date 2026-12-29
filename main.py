import os
import re
import time
import datetime
import requests
import xml.etree.ElementTree as ET
from urllib.parse import urlparse, urlunparse
from html import unescape

TOKEN = os.getenv("AIRTABLE_TOKEN")
BASE_ID = os.getenv("AIRTABLE_BASE_ID")
TABLE_ID = "tbls5vr8TzHBJV9SZ"

API_URL = f"https://api.airtable.com/v0/{BASE_ID}/{TABLE_ID}"

HEADERS = {
    "Authorization": f"Bearer {TOKEN}",
    "Content-Type": "application/json"
}

SUCHBEGRIFFE = [
    'site:instagram.com/p/ Gewinnspiel',
    'site:instagram.com/reel/ Gewinnspiel',
    'site:instagram.com/p/ Verlosung',
    'site:instagram.com/reel/ Verlosung',
    'site:instagram.com/p/ Giveaway Deutschland',
    'site:instagram.com/reel/ Giveaway Deutschland',
    'site:instagram.com/p/ "zu gewinnen"',
    'site:instagram.com/reel/ "zu gewinnen"',
    'site:instagram.com/p/ Gewinnspiel Saarland',
    'site:instagram.com/reel/ Gewinnspiel Deutschland'
]

def normalisieren(link):
    try:
        parsed = urlparse(link)
        host = (parsed.hostname or "").lower()

        if host not in ("instagram.com", "www.instagram.com"):
            return None

        if not parsed.path.startswith(("/p/", "/reel/", "/tv/")):
            return None

        return urlunparse((
            "https",
            "www.instagram.com",
            parsed.path.rstrip("/") + "/",
            "",
            "",
            ""
        ))
    except Exception:
        return None


def airtable_lesen():
    records = []
    params = {"pageSize": 100}

    while True:
        response = requests.get(
            API_URL,
            headers=HEADERS,
            params=params,
            timeout=30
        )
        response.raise_for_status()

        data = response.json()
        records.extend(data.get("records", []))

        offset = data.get("offset")
        if not offset:
            break

        params["offset"] = offset

    return records


def bing_suche(begriff):
    response = requests.get(
        "https://www.bing.com/search",
        params={
            "format": "rss",
            "q": begriff
        },
        headers={
            "User-Agent": "Mozilla/5.0"
        },
        timeout=30
    )

    response.raise_for_status()
    root = ET.fromstring(response.content)

    treffer = []

    for item in root.findall(".//item"):
        titel = unescape(
            item.findtext("title", default="")
        )
        link = unescape(
            item.findtext("link", default="")
        )
        beschreibung = unescape(
            item.findtext("description", default="")
        )

        link = normalisieren(link)

        if link:
            treffer.append({
                "titel": titel.strip(),
                "link": link,
                "beschreibung": beschreibung.strip()
            })

    return treffer


def gewinnspiel_speichern(eintrag, vorhandene_links):
    link = eintrag["link"]

    if link in vorhandene_links:
        print("Schon gespeichert:", link)
        return False

    titel = eintrag["titel"] or "Instagram-Gewinnspiel"

    felder = {
        "Gewinnspiel": titel[:250],
        "Instagram-Link": link,
        "Gefunden am": datetime.date.today().isoformat(),
        "KI-Prüfung": "Manuelle Prüfung nötig",
        "Teilnahme-Status": "Neu",
        "Notizen": (
            "Automatisch über die Bing-Suche gefunden. "
            "Gewinn, Frist und Teilnahmebedingungen "
            "müssen manuell geprüft werden. "
            + eintrag["beschreibung"][:1000]
        )
    }

    response = requests.post(
        API_URL,
        headers=HEADERS,
        json={"fields": felder},
        timeout=30
    )

    if response.status_code == 429:
        time.sleep(2)
        response = requests.post(
            API_URL,
            headers=HEADERS,
            json={"fields": felder},
            timeout=30
        )

    response.raise_for_status()

    vorhandene_links.add(link)
    print("NEU GESPEICHERT:", link)
    return True


def hauptprogramm():
    print("================================")
    print("WINNPILOT - GEWINNSPIEL-FINDER")
    print("Start:", datetime.datetime.now().isoformat())
    print("================================")

    if not TOKEN or not BASE_ID:
        raise RuntimeError(
            "AIRTABLE_TOKEN oder AIRTABLE_BASE_ID fehlt."
        )

    records = airtable_lesen()

    vorhandene_links = set()

    for record in records:
        link = record.get("fields", {}).get(
            "Instagram-Link", ""
        )

        link = normalisieren(link)

        if link:
            vorhandene_links.add(link)

    print("Airtable verbunden.")
    print("Vorhandene Gewinnspiele:", len(records))

    anzahl_neu = 0
    anzahl_treffer = 0

    for begriff in SUCHBEGRIFFE:
        print()
        print("Suche:", begriff)

        try:
            treffer = bing_suche(begriff)
            print("Treffer:", len(treffer))

            anzahl_treffer += len(treffer)

            for eintrag in treffer:
                if gewinnspiel_speichern(
                    eintrag,
                    vorhandene_links
                ):
                    anzahl_neu += 1

        except Exception as error:
            print("FEHLER bei der Suche:", error)

        time.sleep(2)

    print()
    print("================================")
    print("SUCHLAUF BEENDET")
    print("Suchtreffer:", anzahl_treffer)
    print("Neue Einträge:", anzahl_neu)
    print("WINNPILOT beendet.")
    print("================================")


if __name__ == "__main__":
    hauptprogramm()
