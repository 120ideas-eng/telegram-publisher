import os
import json
from datetime import datetime
from zoneinfo import ZoneInfo
import gspread
from google.oauth2.service_account import Credentials

tz = ZoneInfo("Europe/Berlin")
now = datetime.now(tz)

credentials = Credentials.from_service_account_info(
    json.loads(os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"]),
    scopes=["https://www.googleapis.com/auth/spreadsheets"]
)

client = gspread.authorize(credentials)
sheet = client.open_by_key(
    "1SlkrTAOucz-LhfPZQ0SvUhQqlikWskIt_LAI7hYHmSo"
).sheet1

for row in sheet.get_all_records():
    if row["Статус"] != "Готов" or row["Telegram ID"]:
        continue

    try:
        scheduled = datetime.strptime(
            f'{row["Дата"]} {row["Время"]}',
            "%d.%m.%Y %H:%M:%S"
        ).replace(tzinfo=tz)

        if scheduled <= now:
            print(f'SKIP: ID {row["ID"]} - expired')
            continue

        print(f'READY: ID {row["ID"]} - {scheduled}')

    except ValueError:
        print(f'ERROR: ID {row["ID"]} - invalid date/time')

header = sheet.acell("G1").value
assert header == "Telegram ID"
sheet.update_acell("G1", header)
assert sheet.acell("G1").value == header
print("SUCCESS: Google Sheets write access")
