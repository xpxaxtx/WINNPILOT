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


def gewinnspiel_screenen(eintrag):
    """
    Deterministische Snippet-basierte Screening-Funktion.

    Extrahiert aus Bing-Titel und -Beschreibung:
    - Möglicher Gewinn
    - Teilnahmeschluss
    - Teilnahmebedingungen
    - Erforderliche Aufgaben (Folgen, Like, Kommentar, Freunde markieren, Story teilen)
    - Risiko- und Regelhinweise

    WICHTIG:
    - Keine Bestätigung, dass ein Gewinnspiel aktiv oder Teilnahme berechtigt ist.
    - Es werden nur Textmuster erkannt; manuelle Prüfung bleibt erforderlich.
    - KI-Prüfung bleibt "Manuelle Prüfung nötig".
    - Keine Instagram-Aktionen (Likes, Follows, Kommentare, Submissions).
    """
    titel = eintrag.get("titel", "")
    beschreibung = eintrag.get("beschreibung", "")
    kombi = titel + " " + beschreibung
    kombi_lower = kombi.lower()

    result = {
        "Gewinn": "",
        "Teilnahmeschluss": "",
        "Teilnahmebedingungen": "",
        "Erforderliche Aufgaben": "",
        "Folgen erforderlich": "Unbekannt",
        "Freunde markieren erforderlich": "Unbekannt",
        "Story teilen erforderlich": "Unbekannt",
        "Risiko- und Regelhinweise": "",
    }

    # --- Gewinnextraktion ---
    gewinn_patterns = [
        r'zu gewinnen\s*[:\-]?\s*([^\n.!?]{3,150})',
        r'(?:gewinne|gewinnt|gewinnspiel|verlosung)\s*[:\-]?\s*([^\n.!?]{3,150})',
        r'([^\n.!?]{3,80})\s+gewinnen',
    ]
    for pat in gewinn_patterns:
        m = re.search(pat, kombi, re.IGNORECASE)
        if m:
            result["Gewinn"] = m.group(1).strip()[:250]
            break

    # --- Teilnahmeschluss / Deadline ---
    deadline_patterns = [
        r'(?:teilnahme(?:schluss)?|einsendeschluss|deadline|l[uä]uft?\s+bis|g[uü]ltig\s+bis|bis)[:\s]+(\d{1,2}\.\s*\d{1,2}\.\s*\d{2,4})',
        r'(\d{1,2}\.\s*(?:Januar|Februar|M[aä]rz|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember)\s*\d{4})',
        r'(\d{4}-\d{2}-\d{2})',
    ]
    for pat in deadline_patterns:
        m = re.search(pat, kombi, re.IGNORECASE)
        if m:
            result["Teilnahmeschluss"] = m.group(1).strip()[:100]
            break

    # --- Teilnahmebedingungen ---
    bedingungen = []
    if re.search(r'teilnahmebedingungen|agb', kombi_lower):
        bedingungen.append("Teilnahmebedingungen erw[aa]hnt")
    if re.search(r'(?:nur\s+f[uü]r\s+)?(?:18\+|j[aü]hrige|jugendfreie|ab\s+\d+\s+jahren)', kombi_lower):
        bedingungen.append("Altersbeschr[aa]nkung m[ou]glich")
    if re.search(r'(?:nur\s+f[uü]r\s+)?(?:deutschland|\[ou]sterreich|schweiz)', kombi_lower):
        bedingungen.append("L[aa]nderschr[aa]nkung m[ou]glich")
    if re.search(r'[ou]ffentliches\s+profil|profil\s+[ou]ffentlich|instagram[- ]account', kombi_lower):
        bedingungen.append("[ou]ffentliches Instagram-Profil erforderlich")
    result["Teilnahmebedingungen"] = "; ".join(bedingungen) if bedingungen else "Nicht erkannt - manuell pr[ue]fen"

    # --- Erforderliche Aufgaben ---
    aufgaben = []
    if re.search(r'(?:folgen|follow|account\s+folgen|dir\s+folgen)', kombi_lower):
        aufgaben.append("Folgen")
        result["Folgen erforderlich"] = "Ja"
    if re.search(r'(?:like|gef[aü]llt\s+mir|liken|herz)', kombi_lower):
        aufgaben.append("Like")
    if re.search(r'(?:kommentier|comment|schreib.*kommentar|hinterlass.*kommentar)', kombi_lower):
        aufgaben.append("Kommentar")
    if re.search(r'(?:markier|tag|freunde\s+markier|freund.*markier|benenn.*freund)', kombi_lower):
        aufgaben.append("Freunde markieren")
        result["Freunde markieren erforderlich"] = "Ja"
    if re.search(r'(?:story\s+teilen|in\s+der\s+story|story\s+share|erw[aä]hne\s+uns\s+in\s+der\s+story)', kombi_lower):
        aufgaben.append("Story teilen")
        result["Story teilen erforderlich"] = "Ja"
    if re.search(r'(?:teilen|share|repost|reposten)', kombi_lower):
        aufgaben.append("Teilen")
    result["Erforderliche Aufgaben"] = ", ".join(aufgaben) if aufgaben else "Nicht erkannt - manuell pr[ue]fen"

    # --- Risiko- und Regelhinweise ---
    risiken = []
    risiken.append("Nur Snippet-basierte Extraktion - keine Bestaetigung des Gewinnspielstatus")
    if not result["Teilnahmeschluss"]:
        risiken.append("Kein Teilnahmeschluss im Snippet erkannt")
    if not result["Gewinn"]:
        risiken.append("Kein konkreter Gewinn im Snippet erkannt")
    if not aufgaben:
        risiken.append("Keine Teilnahmeaufgaben im Snippet erkannt")
    if re.search(r'(?:vielleicht|evtl|optional|unbekannt|ungewiss|kann\s+sein|[kuo]nnte)', kombi_lower):
        risiken.append("Unscharfe Formulierungen im Snippet")
    if re.search(r'(?:abgelaufen|beendet|geschlossen|vorbei)', kombi_lower):
        risiken.append("Moeglicherweise abgelaufen/beendet")
    result["Risiko- und Regelhinweise"] = "; ".join(risiken)

    return result


def gewinnspiel_speichern(eintrag, vorhandene_links):
    link = eintrag["link"]

    if link in vorhandene_links:
        print("Schon gespeichert:", link)
        return False

    titel = eintrag["titel"] or "Instagram-Gewinnspiel"

    # Deterministisches Screening
    screening = gewinnspiel_screenen(eintrag)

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
        ),
        "Gewinn": screening["Gewinn"][:250] if screening["Gewinn"] else "Nicht erkannt - manuell prüfen",
        "Teilnahmeschluss": screening["Teilnahmeschluss"][:100] if screening["Teilnahmeschluss"] else "Nicht erkannt - manuell prüfen",
        "Teilnahmebedingungen": screening["Teilnahmebedingungen"][:500],
        "Erforderliche Aufgaben": screening["Erforderliche Aufgaben"][:500],
        "Folgen erforderlich": screening["Folgen erforderlich"],
        "Freunde markieren erforderlich": screening["Freunde markieren erforderlich"],
        "Story teilen erforderlich": screening["Story teilen erforderlich"],
        "Risiko- und Regelhinweise": screening["Risiko- und Regelhinweise"][:500],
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
