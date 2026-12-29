
import os
import datetime
import requests

TOKEN = os.getenv("AIRTABLE_TOKEN")
BASE_ID = os.getenv("AIRTABLE_BASE_ID")
TABLE_ID = "tbls5vr8TzHBJV9SZ"

API_URL = f"https://api.airtable.com/v0/{BASE_ID}/{TABLE_ID}"

HEADERS = {
    "Authorization": f"Bearer {TOKEN}",
    "Content-Type": "application/json"
}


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


def speichere_gewinnspiel(daten):
    link = daten.get("Instagram-Link", "").strip()

    if not link:
        raise ValueError("Instagram-Link fehlt.")

    vorhandene = airtable_lesen()

    for record in vorhandene:
        vorhandener_link = record.get("fields", {}).get(
            "Instagram-Link", ""
        )

        if vorhandener_link.strip() == link:
            print("Gewinnspiel bereits vorhanden:", link)
            return False

    response = requests.post(
        API_URL,
        headers=HEADERS,
        json={"fields": daten},
        timeout=30
    )
    response.raise_for_status()

    print("Neues Gewinnspiel gespeichert:", link)
    return True


def hauptprogramm():
    print("================================")
    print("WINNPILOT gestartet")
    print("Zeit:", datetime.datetime.now().isoformat())
    print("================================")

    if not TOKEN or not BASE_ID:
        raise RuntimeError("Airtable-Zugangsdaten fehlen.")

    records = airtable_lesen()

    print("Airtable verbunden.")
    print("Datensätze geladen:", len(records))
    print("Doppelerkennung aktiviert.")
    print("Speicherfunktion bereit.")
    print("WINNPILOT-Datenprüfung abgeschlossen.")


if __name__ == "__main__":
    hauptprogramm()
