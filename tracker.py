import os
import json
import requests
from bs4 import BeautifulSoup
import gspread
from google.oauth2.service_account import Credentials
from datetime import datetime

# 1. Google Sheets API Verbindung herstellen
SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive"
]

# Liest die Google-Zugangsdaten aus den GitHub Secrets
creds_json = os.environ.get("GOOGLE_CREDENTIALS")
sheet_id = os.environ.get("SPREADSHEET_ID")

if not creds_json or not sheet_id:
    raise ValueError("Fehlende Umgebungsvariablen (GOOGLE_CREDENTIALS oder SPREADSHEET_ID).")

creds_dict = json.loads(creds_json)
creds = Credentials.from_service_account_info(creds_dict, scopes=SCOPES)
client = gspread.authorize(creds)

# Sheet und Tabellenblatt öffnen
spreadsheet = client.open_by_key(sheet_id)
worksheet = spreadsheet.worksheet("Rangliste")

# 2. Daten von Insel Monarchie abrufen
URL = "https://www.insel-monarchie.de/v2_outgame/index.php?content=statistik&cat=userrangliste"
headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

response = requests.get(URL, headers=headers)
response.encoding = response.apparent_encoding
soup = BeautifulSoup(response.text, "html.parser")

table = soup.find("table")
if not table:
    print("Keine Tabelle auf der Website gefunden.")
    exit()

# 3. Vorherige Daten aus dem Google Sheet auslesen (für den Punktevergleich)
existing_records = worksheet.get_all_records()
old_points = {}
for record in existing_records:
    # Speichert den letzten Punktestand pro Spieler aus Spalte 'Punkte (Aktuell)'
    if "Spielername" in record and "Punkte (Aktuell)" in record:
        try:
            old_points[str(record["Spielername"])] = int(str(record["Punkte (Aktuell)"]).replace(".", ""))
        except ValueError:
            pass

# 4. Neue Daten verarbeiten
rows = table.find_all("tr")
new_rows_data = []
now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

for row in rows[1:]:  # Header überspringen
    cols = [c.text.strip() for c in row.find_all(["td", "th"])]
    if len(cols) >= 3:
        rang = cols[0]
        name = cols[1]
        
        try:
            punkte_aktuell = int(cols[2].replace(".", "").replace(",", ""))
        except ValueError:
            continue

        # Vorwert und Differenz ermitteln
        punkte_alt = old_points.get(name, punkte_aktuell)
        differenz = punkte_aktuell - punkte_alt

        # Trend-Symbol
        if differenz > 0:
            trend = "▲"
        elif differenz < 0:
            trend = "▼"
        else:
            trend = "▬"

        new_rows_data.append([
            rang,
            name,
            punkte_aktuell,
            punkte_alt,
            differenz,
            trend,
            now_str
        ])

# 5. Google Sheet aktualisieren (Überschreiben)
header_row = ["Rang", "Spielername", "Punkte (Aktuell)", "Punkte (Vorwert)", "Differenz (2h)", "Trend", "Letztes Update"]

worksheet.clear()
worksheet.append_row(header_row)
if new_rows_data:
    worksheet.append_rows(new_rows_data)

print(f"[{now_str}] Google Sheet erfolgreich aktualisiert!")
