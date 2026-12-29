
import os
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
    '"Instagram Gewinnspiel"',
    '"Gewinnspiel Instagram Deutschland"',
    '"Instagram Verlosung"',
    '"Instagram Giveaway"',
    '"Gewinne auf Instagram"',
    '"Gewinnspiel Teilnahme Instagram"',
    '"Jahresticket Gewinnspiel Instagram"',
    '"Saarland Gewinnspiel Instagram"',
    '"Deutschland Gewinnspiel Instagram"'
]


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

        if not data.get("offset"):
            break

        params["offset"] = data["offset"]

    return records


def instagram_link(link):
    try:
        parsed = urlparse(link)
        host = (parsed.hostname or "").lower()

        if not (host == "instagram.com" or
                host.endswith(".instagram.com")):
            return None

        if not parsed.path.startswith(("/p/", "/reel/", "/tv/")):
            return None

        return urlunparse((
            "https", "www.instagram.com",
            parsed.path.rstrip("/") + "/",
            "", "", ""
        ))
    except Exception:
        return None


def bing_suche(begriff):
    url = "https://www.bing.com/search"

    response = requests.get(
        url,
        params={"format": "rss", "q": begriff},
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=30
    )
    response.raise_for_status()

    root = ET.fromstring(response.content)
    treffer = []

    for item in root.findall(".//item"):
        titel = item.findtext("title", default="")
        link = item.findtext("link", default="")
        beschreibung = item.findtext("description", default="")

        link = instagram_link(unescape(link))

        if link:
            treffer.append({
                "titel": unescape(titel),
                "link": link,
                "beschreibung": unescape(beschreibung)
            })

    return treffer


def neues_gewinnspiel_speichern(treffer, vorhandene_links):
    link = treffer["link"]

    if link in vorhandene_links:
        print("Bereits vorhanden:", link)
        return False

    titel = treffer["titel"].strip() or "Instagram-Gewinnspiel"

    felder = {
        "Gewinnspiel": titel[:250],
        "Instagram-Link": link,
        "Gefunden am": datetime.date.today().isoformat(),
        "KI-Prüfung": "Manuelle Prüfung nötig",
        "Teilnahme-Status": "Neu",
        "Notizen": (
            "Automatisch über Bing gefunden. "
            "Teilnahmebedingungen bitte manuell prüfen. "
            + treffer["beschreibung"][:1000]
        )
    }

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
    print("WINNPILOT GEWINNSPIEL-FINDER")
    print("Zeit:", datetime.datetime.now().isoformat())
    print("================================")

    if not TOKEN or not BASE_ID:
        raise RuntimeError("Airtable-Zugangsdaten fehlen.")

    records = airtable_lesen()

    vorhandene_links = {
        record.get("fields", {}).get("Instagram-Link", "").rstrip("/")
        for record in records
    }

    print("Airtable verbunden.")
    print("Vorhandene Datensätze:", len(records))

    anzahl_neu = 0

    for begriff in SUCHBEGRIFFE:
        print("Suche:", begriff)

        try:
            treffer = bing_suche(begriff)
            print("Instagram-Treffer:", len(treffer))

            for eintrag in treffer:
                if neues_gewinnspiel_speichern(
                    eintrag, vorhandene_links
                ):
                    anzahl_neu += 1

        except Exception as error:
            print("Suchfehler:", error)

    print("================================")
    print("Neue Gewinnspiele:", anzahl_neu)
    print("WINNPILOT-Suche abgeschlossen.")


if __name__ == "__main__":
    hauptprogramm()
