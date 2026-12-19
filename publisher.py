from telethon.tl.functions.messages import GetScheduledHistoryRequest
import time
import os
import json
from datetime import datetime
from zoneinfo import ZoneInfo
import gspread
from telethon.sync import TelegramClient
from telethon.sessions import StringSession
from google.oauth2.service_account import Credentials

tz = ZoneInfo("Europe/Berlin")

credentials = Credentials.from_service_account_info(
    json.loads(os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"]),
    scopes=["https://www.googleapis.com/auth/spreadsheets"]
)

client = gspread.authorize(credentials)
sheet = client.open_by_key(
    "1SlkrTAOucz-LhfPZQ0SvUhQqlikWskIt_LAI7hYHmSo"
).sheet1

rows = sheet.get_all_records(numericise_ignore=["all"])
next_id = max(
    (int(r["ID"]) for r in rows if str(r["ID"]).isdigit()),
    default=0
) + 1

for number, row in enumerate(rows, start=2):
    if str(row["Текст"]).strip() and not row["Статус"] and not row["Telegram ID"]:
        if not sheet.acell(f"F{number}").value:
            sheet.update_acell(f"F{number}", "Черновик")
            assert sheet.acell(f"F{number}").value == "Черновик"
            print(f"DEFAULT DRAFT: row {number}")

    if (
        row["Статус"] in ("", "Черновик")
        and not row["Telegram ID"]
        and all(str(row[k]).strip() for k in
                ("Дата", "Время", "Текст", "Канал"))
    ):
        try:
            dt = datetime.strptime(
                f'{row["Дата"]} {row["Время"]}',
                "%d.%m.%Y %H:%M:%S"
            ).replace(tzinfo=tz)
        except ValueError:
            dt = None

        if dt and dt > datetime.now(tz):
            sheet.update_acell(f"F{number}", "Готов")
            assert sheet.acell(f"F{number}").value == "Готов"
            print(f"AUTO READY: row {number}")

    if not row["ID"] and str(row["Текст"]).strip():
        if sheet.acell(f"A{number}").value:
            raise RuntimeError("Row ID changed")
        sheet.update_acell(f"A{number}", str(next_id))
        assert sheet.acell(f"A{number}").value == str(next_id)
        print(f"ASSIGNED ID: {next_id}")
        next_id += 1

rows = sheet.get_all_records(numericise_ignore=["all"])
ids = [str(row["ID"]) for row in rows if row["ID"]]
assert len(ids) == len(set(ids)), "Duplicate row IDs"

telegram = TelegramClient(
    StringSession(os.environ["TELEGRAM_SESSION"]),
    int(os.environ["TELEGRAM_API_ID"]),
    os.environ["TELEGRAM_API_HASH"]
)

telegram.connect()
try:
    assert telegram.is_user_authorized()

    for number, row in enumerate(rows, start=2):
        if row["Статус"] not in ("Готов", "Отправляется"):
            continue

        if row["Telegram ID"]:
            continue

        try:
            scheduled = datetime.strptime(
                f'{row["Дата"]} {row["Время"]}',
                "%d.%m.%Y %H:%M:%S"
            ).replace(tzinfo=tz)
        except ValueError:
            print(f'ERROR: ID {row["ID"]} - invalid date/time')
            continue

        if scheduled <= datetime.now(tz):
            print(f'SKIP: ID {row["ID"]} - expired')
            continue

        content = str(row["Текст"])
        if not content.strip() or not row["Канал"] or not row["ID"]:
            print(f'ERROR: row {number} - missing data')
            continue

        channel = telegram.get_entity(row["Канал"])
        queue = telegram(GetScheduledHistoryRequest(peer=channel, hash=0)).messages

        print(f'CHECK: ID {row["ID"]}, target={scheduled.isoformat()}')
        for m in queue:
            print(f'QUEUE: ID={m.id}, date={m.date}, text={m.message!r}')

        matches = [
            m for m in queue
            if m.message == content
            and m.date == scheduled
        ]

        if sheet.row_values(number) != [
            str(row[key]) for key in
            ("ID", "Дата", "Время", "Текст",
             "Канал", "Статус", "Telegram ID")
        ][:len(sheet.row_values(number))]:
            raise RuntimeError("Row changed during processing")

        if len(matches) > 1:
            raise RuntimeError("Ambiguous Telegram queue match")

        if row["Статус"] == "Отправляется":
            if len(matches) != 1:
                print(f'REVIEW: ID {row["ID"]} - previous send unconfirmed')
                continue
            message = matches[0]
        else:
            if matches:
                raise RuntimeError("Existing matching message requires review")

            sheet.update_acell(f"F{number}", "Отправляется")

            message = telegram.send_message(
                channel,
                content,
                schedule=scheduled,
                parse_mode=None
            )

        queue = telegram(GetScheduledHistoryRequest(peer=channel, hash=0)).messages

        for attempt in range(10):
            matches = [
                m for m in queue
                if m.message == content and m.date == scheduled
            ]
            if len(matches) == 1:
                message = matches[0]
                break
            time.sleep(1)
            queue = telegram(GetScheduledHistoryRequest(peer=channel, hash=0)).messages
        else:
            print(f'REVIEW: ID {row["ID"]} - queue not confirmed')
            continue
        assert str(sheet.acell(f"A{number}").value) == str(row["ID"])

        sheet.update(
            range_name=f"F{number}:G{number}",
            values=[["Запланировано", str(message.id)]]
        )

        assert sheet.acell(f"G{number}").value == str(message.id)
        print(f'SUCCESS: ID {row["ID"]}, Telegram ID {message.id}')

finally:
    telegram.disconnect()
