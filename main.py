import os
import re
import time
import datetime
import requests
import xml.etree.ElementTree as ET
from urllib.parse import urlparse, urlunparse, parse_qs
from html import unescape

TOKEN = os.getenv("AIRTABLE_TOKEN")
BASE_ID = os.getenv("AIRTABLE_BASE_ID")
TABLE_ID = "tbls5vr8TzHBJV9SZ"
API_URL = f"https://api.airtable.com/v0/{BASE_ID}/{TABLE_ID}"
HEADERS = {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}

SUCHBEGRIFFE = [
    '"Instagram Gewinnspiel" Deutschland',
    '"Instagram Verlosung" Deutschland',
    '"Instagram Giveaway" Deutschland',
    'Gewinnspiel Instagram Teilnahme Kommentar',
    'Verlosung Instagram folge like kommentiere',
    'Instagram Gewinnspiel Saarland',
    'Instagram Gewinnspiel Technik',
    'Instagram Gewinnspiel Gutscheine',
    'Instagram Gewinnspiel Reisen',
    'Instagram Gewinnspiel Beauty',
]

MONATE = {
    "januar": 1, "februar": 2, "märz": 3, "maerz": 3,
    "april": 4, "mai": 5, "juni": 6, "juli": 7,
    "august": 8, "september": 9, "oktober": 10,
    "november": 11, "dezember": 12,
}


def normalisieren(link):
    try:
        parsed = urlparse(link)
        if (parsed.hostname or "").lower() not in ("instagram.com", "www.instagram.com"):
            return None
        if not parsed.path.startswith(("/p/", "/reel/", "/tv/")):
            return None
        return urlunparse(("https", "www.instagram.com", parsed.path.rstrip("/") + "/", "", "", ""))
    except Exception:
        return None


def airtable_lesen():
    records = []
    params = {"pageSize": 100}
    while True:
        response = requests.get(API_URL, headers=HEADERS, params=params, timeout=30)
        response.raise_for_status()
        data = response.json()
        records.extend(data.get("records", []))
        offset = data.get("offset")
        if not offset:
            return records
        params["offset"] = offset


def bing_suche(begriff):
    response = requests.get(
        "https://www.bing.com/search",
        params={"format": "rss", "q": begriff},
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=30,
    )
    response.raise_for_status()
    root = ET.fromstring(response.content)
    treffer = []
    for item in root.findall(".//item"):
        titel = unescape(item.findtext("title", default="")).strip()
        link = normalisieren(unescape(item.findtext("link", default="")))
        beschreibung = unescape(item.findtext("description", default="")).strip()
        if link:
            treffer.append({"titel": titel, "link": link, "beschreibung": beschreibung})
    return treffer

def duckduckgo_suche(begriff):
    """Kostenloser Fallback, falls Bing RSS keine Instagram-Treffer liefert."""
    response = requests.get(
        "https://html.duckduckgo.com/html/",
        params={"q": begriff + " site:instagram.com"},
        headers={"User-Agent": "Mozilla/5.0 (compatible; WINNPILOT/1.0)"},
        timeout=30,
    )
    response.raise_for_status()
    html = response.text
    treffer = []
    # Die Ergebnislinks enthalten entweder direkte URLs oder DDG-Weiterleitungen.
    for match in re.finditer(
        r'<a[^>]+class="[^"]*result__a[^"]*"[^>]+href="([^"]+)"[^>]*>(.*?)</a>',
        html,
        re.IGNORECASE | re.DOTALL,
    ):
        href = unescape(match.group(1)).replace("&amp;", "&")
        parsed = urlparse(href)
        redirected = parse_qs(parsed.query).get("uddg", [])
        ziel = unescape(redirected[0]) if redirected else href
        link = normalisieren(ziel)
        if not link:
            continue
        titel = re.sub(r"<[^>]+>", " ", match.group(2))
        titel = re.sub(r"\s+", " ", unescape(titel)).strip()
        treffer.append({
            "titel": titel or "Instagram-Gewinnspiel",
            "link": link,
            "beschreibung": "",
        })
    # Doppelte URLs innerhalb derselben Suchantwort entfernen.
    eindeutig = {}
    for item in treffer:
        eindeutig[item["link"]] = item
    return list(eindeutig.values())



def google_suche(begriff):
    """Kostenloser zusätzlicher Suchweg über öffentlich indexierte Google-Ergebnisse."""
    query = f'(site:instagram.com/p OR site:instagram.com/reel) {begriff}'
    response = requests.get(
        "https://www.google.com/search",
        params={"q": query, "num": "20"},
        headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36"},
        timeout=30,
    )
    print(f"Google HTTP: {response.status_code}, HTML: {len(response.text)} Zeichen")
    print(
        "Google-Diagnose:",
        "Instagram-Nennungen=", response.text.lower().count("instagram.com"),
        "Anker=", len(re.findall(r"<a\\b", response.text, re.IGNORECASE)),
        "Captcha-Hinweis=", bool(re.search(r"unusual traffic|sorry|captcha|automated queries", response.text, re.IGNORECASE)),
    )
    response.raise_for_status()
    treffer = []
    for match in re.finditer(r'<a\b[^>]*href="([^"]+)"[^>]*>(.*?)</a>', response.text, re.IGNORECASE | re.DOTALL):
        href = unescape(match.group(1)).replace("&amp;", "&")
        parsed = urlparse(href)
        if parsed.path == "/url":
            params = parse_qs(parsed.query)
            href = (params.get("q") or params.get("url") or [href])[0]
        link = normalisieren(href)
        if not link:
            continue
        titel = re.sub(r"<[^>]+>", " ", match.group(2))
        titel = re.sub(r"\\s+", " ", unescape(titel)).strip()
        treffer.append({"titel": titel or "Instagram-Gewinnspiel", "link": link, "beschreibung": ""})
    eindeutig = {item["link"]: item for item in treffer}
    return list(eindeutig.values())


def datum_iso(text):
    if not text:
        return None
    patterns = [
        (r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", "iso"),
        (r"\b(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{2,4})\b", "de"),
        (r"\b(\d{1,2})\.\s*(Januar|Februar|März|Maerz|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember)\s+(\d{4})\b", "month"),
    ]
    for pattern, kind in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if not match:
            continue
        try:
            if kind == "iso":
                year, month, day = map(int, match.groups())
            elif kind == "de":
                day, month, year = map(int, match.groups())
                if year < 100:
                    year += 2000
            else:
                day = int(match.group(1))
                month = MONATE[match.group(2).lower()]
                year = int(match.group(3))
            return datetime.date(year, month, day).isoformat()
        except (ValueError, KeyError):
            continue
    return None


def gewinnspiel_screenen(eintrag):
    titel = eintrag.get("titel", "")
    beschreibung = eintrag.get("beschreibung", "")
    kombi = f"{titel} {beschreibung}"
    lower = kombi.lower()
    result = {
        "Gewinn": "",
        "Teilnahmeschluss": datum_iso(kombi),
        "Teilnahmebedingungen": [],
        "Erforderliche Aufgaben": [],
        "Folgen erforderlich": False,
        "Freunde markieren erforderlich": False,
        "Story teilen erforderlich": False,
        "Risiko- und Regelhinweise": [],
    }

    gewinn_patterns = [
        r"zu gewinnen\s*[:\-]?\s*([^\n.!?]{3,150})",
        r"(?:gewinne|gewinnt|gewinnspiel|verlosung)\s*[:\-]?\s*([^\n.!?]{3,150})",
        r"([^\n.!?]{3,80})\s+gewinnen",
    ]
    for pattern in gewinn_patterns:
        match = re.search(pattern, kombi, re.IGNORECASE)
        if match:
            result["Gewinn"] = match.group(1).strip()[:250]
            break

    if re.search(r"teilnahmebedingungen|agb", lower):
        result["Teilnahmebedingungen"].append("Teilnahmebedingungen/AGB erwähnt")
    if re.search(r"18\+|ab\s+\d+\s+jahren|volljährig", lower):
        result["Teilnahmebedingungen"].append("Mögliche Altersbeschränkung")
    if re.search(r"deutschland|österreich|schweiz", lower):
        result["Teilnahmebedingungen"].append("Mögliche Länderbeschränkung")
    if re.search(r"öffentliches\s+profil|profil\s+öffentlich|instagram-account", lower):
        result["Teilnahmebedingungen"].append("Öffentliches Instagram-Profil möglicherweise erforderlich")

    checks = [
        (r"\b(folgen|follow|account folgen|dir folgen)\b", "Folgen", "Folgen erforderlich"),
        (r"\b(like|gefällt mir|liken|herz)\b", "Like", None),
        (r"kommentier|\bcomment\b|schreib.*kommentar|hinterlass.*kommentar", "Kommentar", None),
        (r"markier|\btag\b|freunde markieren|freund.*markier|benenn.*freund", "Freunde markieren", "Freunde markieren erforderlich"),
        (r"story teilen|in der story|story share|erwähne uns.*story", "Story teilen", "Story teilen erforderlich"),
        (r"\b(teilen|share|repost|reposten)\b", "Teilen", None),
    ]
    for pattern, label, flag in checks:
        if re.search(pattern, lower):
            if label not in result["Erforderliche Aufgaben"]:
                result["Erforderliche Aufgaben"].append(label)
            if flag:
                result[flag] = True

    risks = [
        "Nur Snippet-basierte Extraktion; Gewinnspielstatus nicht bestätigt",
        "Teilnahmebedingungen und Pflichtaufgaben manuell am Originalbeitrag prüfen",
    ]
    if not result["Teilnahmeschluss"]:
        risks.append("Kein gültiges Datum im Snippet erkannt")
    if not result["Gewinn"]:
        risks.append("Kein konkreter Gewinn im Snippet erkannt")
    if not result["Erforderliche Aufgaben"]:
        risks.append("Keine Teilnahmeaufgaben im Snippet erkannt")
    if re.search(r"abgelaufen|beendet|geschlossen|vorbei", lower):
        risks.append("Möglicherweise abgelaufen/beendet")
    result["Risiko- und Regelhinweise"] = risks
    return result


def gewinnspiel_speichern(eintrag, vorhandene_links):
    link = eintrag["link"]
    if link in vorhandene_links:
        print("Schon gespeichert:", link)
        return False

    titel = eintrag.get("titel") or "Instagram-Gewinnspiel"
    screening = gewinnspiel_screenen(eintrag)
    felder = {
        "Gewinnspiel": titel[:250],
        "Instagram-Link": link,
        "Gefunden am": datetime.date.today().isoformat(),
        "KI-Prüfung": "Manuelle Prüfung nötig",
        "Teilnahme-Status": "Neu",
        "Notizen": (
            "Automatisch über Bing gefunden. Angaben müssen am Originalbeitrag "
            "manuell geprüft werden. " + eintrag.get("beschreibung", "")[:1000]
        ),
        "Gewinn": screening["Gewinn"] or "Nicht erkannt - manuell prüfen",
        "Teilnahmebedingungen": "; ".join(screening["Teilnahmebedingungen"]) or "Nicht erkannt - manuell prüfen",
        "Erforderliche Aufgaben": ", ".join(screening["Erforderliche Aufgaben"]) or "Nicht erkannt - manuell prüfen",
        "Folgen erforderlich": screening["Folgen erforderlich"],
        "Freunde markieren erforderlich": screening["Freunde markieren erforderlich"],
        "Story teilen erforderlich": screening["Story teilen erforderlich"],
        "Risiko- und Regelhinweise": "; ".join(screening["Risiko- und Regelhinweise"])[:500],
    }
    if screening["Teilnahmeschluss"]:
        felder["Teilnahmeschluss"] = screening["Teilnahmeschluss"]

    response = requests.post(API_URL, headers=HEADERS, json={"fields": felder}, timeout=30)
    if response.status_code == 429:
        time.sleep(2)
        response = requests.post(API_URL, headers=HEADERS, json={"fields": felder}, timeout=30)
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
        raise RuntimeError("AIRTABLE_TOKEN oder AIRTABLE_BASE_ID fehlt.")

    records = airtable_lesen()
    vorhandene_links = set()
    for record in records:
        link = record.get("fields", {}).get("Instagram-Link", "")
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
            quelle = "Bing RSS"
            if not treffer:
                print("Bing RSS: 0 Treffer - DuckDuckGo wird versucht.")
                treffer = duckduckgo_suche(begriff)
                quelle = "DuckDuckGo HTML"
            if not treffer:
                print("DuckDuckGo: 0 Treffer - Google wird versucht.")
                treffer = google_suche(begriff)
                quelle = "Google HTML"
            print(f"Treffer ({quelle}):", len(treffer))
            anzahl_treffer += len(treffer)
            for eintrag in treffer:
                if gewinnspiel_speichern(eintrag, vorhandene_links):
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
