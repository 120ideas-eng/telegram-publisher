import os
import json
from datetime import datetime
from zoneinfo import ZoneInfo
import gspread
from telethon.sync import TelegramClient
from telethon.sessions import StringSession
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


telegram = TelegramClient(
    StringSession(os.environ["TELEGRAM_SESSION"]),
    int(os.environ["TELEGRAM_API_ID"]),
    os.environ["TELEGRAM_API_HASH"]
)

telegram.connect()
try:
    assert telegram.is_user_authorized()
    print("SUCCESS: Telegram authorized")
    channel = telegram.get_entity("germany_ukraina")
    queue = telegram.get_messages(channel, limit=None, scheduled=True)
    print(f"SUCCESS: Telegram queue accessible, messages: {len(queue)}")
finally:
    telegram.disconnect()
