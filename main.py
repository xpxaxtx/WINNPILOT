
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
    response = requests.get(
        API_URL,
        headers=HEADERS,
        params={"pageSize": 100},
        timeout=30
    )
    response.raise_for_status()
    return response.json().get("records", [])


def hauptprogramm():
    print("================================")
    print("WINNPILOT gestartet")
    print("Zeit:", datetime.datetime.now().isoformat())
    print("================================")

    if not TOKEN or not BASE_ID:
        raise RuntimeError("Airtable-Zugangsdaten fehlen.")

    try:
        records = airtable_lesen()
        print("Airtable verbunden.")
        print("Datensätze geladen:", len(records))

        for record in records:
            felder = record.get("fields", {})
            name = felder.get("Gewinnspiel", "Ohne Titel")
            link = felder.get("Instagram-Link", "")

            print("--------------------------------")
            print("Gewinnspiel:", name)
            print("Instagram-Link:", link)

        print("--------------------------------")
        print("WINNPILOT-Datenprüfung abgeschlossen.")

    except requests.RequestException as error:
        print("Airtable-Fehler:", error)
        raise


if __name__ == "__main__":
    hauptprogramm()
