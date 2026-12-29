import os
import datetime
import requests

TOKEN = os.getenv("AIRTABLE_TOKEN")
BASE_ID = os.getenv("AIRTABLE_BASE_ID")
TABLE = "Gewinnspiele"

def main():
    print("WINNPILOT gestartet")
    print("Zeit:", datetime.datetime.now())

    if not TOKEN or not BASE_ID:
        print("Airtable-Zugangsdaten fehlen.")
        return

    url = f"https://api.airtable.com/v0/{BASE_ID}/{TABLE}"
    headers = {"Authorization": f"Bearer {TOKEN}"}

    try:
        response = requests.get(
            url,
            headers=headers,
            params={"maxRecords": 5},
            timeout=30
        )
        response.raise_for_status()
        records = response.json().get("records", [])
        print("Airtable verbunden.")
        print("Gefundene Datensätze:", len(records))
    except requests.RequestException as error:
        print("Verbindungsfehler:", error)

if __name__ == "__main__":
    main()
