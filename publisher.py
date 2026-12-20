from photo_drive import find_photo_by_url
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
).get_worksheet_by_id(0)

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

    # Сверяем уже запланированные сообщения с таблицей.
    for number, row in enumerate(rows, start=2):
        if row["Статус"] != "Запланировано" or not row["Telegram ID"]:
            continue

        try:
            target = datetime.strptime(
                f'{row["Дата"]} {row["Время"]}',
                "%d.%m.%Y %H:%M:%S"
            ).replace(tzinfo=tz)

            if target <= datetime.now(tz):
                # Сначала убеждаемся, что сообщения уже нет в отложке.
                channel = telegram.get_entity(row["Канал"])
                queue = telegram(
                    GetScheduledHistoryRequest(peer=channel, hash=0)
                ).messages

                if any(str(m.id) == str(row["Telegram ID"]) for m in queue):
                    print(f'REVIEW: ID {row["ID"]} - still scheduled')
                    continue

                # Ищем единственное совпадение среди последних сообщений.
                text = str(row["Текст"]).rstrip()
                matches = [
                    m for m in telegram.iter_messages(channel, limit=200)
                    if (m.message or "").rstrip() == text
                    and abs((m.date - target).total_seconds()) <= 120
                ]

                if len(matches) != 1:
                    print(f'REVIEW: ID {row["ID"]} - publication not confirmed')
                    continue

                current = sheet.row_values(number)[:7]
                expected = [
                    str(row[key]) for key in
                    ("ID", "Дата", "Время", "Текст",
                     "Канал", "Статус", "Telegram ID")
                ]

                if current != expected[:len(current)]:
                    print(f'REVIEW: ID {row["ID"]} - row changed')
                    continue

                sheet.update_acell(f"F{number}", "Опубликовано")
                print(f'PUBLISHED: ID {row["ID"]}')
                continue

            if not str(row["Текст"]).strip() or not row["Канал"]:
                print(f'REVIEW: ID {row["ID"]} - missing text or channel')
                continue

            channel = telegram.get_entity(row["Канал"])
            queue = telegram(
                GetScheduledHistoryRequest(peer=channel, hash=0)
            ).messages

            matches = [
                m for m in queue
                if str(m.id) == str(row["Telegram ID"])
            ]

            if len(matches) != 1:
                print(f'REVIEW: ID {row["ID"]} - scheduled message not found')
                continue

            message = matches[0]
            text = str(row["Текст"])

            photo_link = str(row.get("Ссылка на картинку", "")).strip()

            if photo_link and not message.photo:
                if message.media:
                    print(f'REVIEW: ID {row["ID"]} - existing media')
                    continue

                current = sheet.row_values(number)[:7]
                expected = [
                    str(row[key]) for key in
                    ("ID", "Дата", "Время", "Текст",
                     "Канал", "Статус", "Telegram ID")
                ]

                if current != expected[:len(current)]:
                    print(f'REVIEW: ID {row["ID"]} - row changed')
                    continue

                if str(sheet.acell(f"I{number}").value or "").strip() != photo_link:
                    print(f'REVIEW: ID {row["ID"]} - image link changed')
                    continue

                if len(text.encode("utf-16-le")) // 2 > 1024:
                    print(f'REVIEW: ID {row["ID"]} - caption too long')
                    continue

                photo = find_photo_by_url(photo_link)

                telegram.edit_message(
                    channel,
                    message,
                    text=text,
                    file=photo,
                    schedule=target,
                    parse_mode=None,
                )

                updated = telegram(
                    GetScheduledHistoryRequest(peer=channel, hash=0)
                ).messages

                confirmed = [
                    m for m in updated
                    if m.id == message.id
                    and m.photo
                    and (m.message or "").rstrip() == text.rstrip()
                    and m.date == target
                ]

                if len(confirmed) == 1:
                    print(f'PHOTO ATTACHED: ID {row["ID"]}')
                else:
                    print(f'REVIEW: ID {row["ID"]} - photo not confirmed')
                continue

            if photo_link and message.photo:
                print(f'REVIEW: ID {row["ID"]} - existing photo source unverified')

            if (message.message or "").rstrip() == text.rstrip() and message.date == target:
                continue

            current = sheet.row_values(number)[:7]
            expected = [
                str(row[key]) for key in
                ("ID", "Дата", "Время", "Текст",
                 "Канал", "Статус", "Telegram ID")
            ]

            if current != expected[:len(current)]:
                print(f'REVIEW: ID {row["ID"]} - row changed')
                continue

            from telethon.tl.functions.messages import EditMessageRequest

            telegram(EditMessageRequest(
                peer=channel,
                id=message.id,
                message=text,
                schedule_date=target
            ))

            updated = telegram(
                GetScheduledHistoryRequest(peer=channel, hash=0)
            ).messages

            if any(
                m.id == message.id
                and (m.message or "").rstrip() == text.rstrip()
                and m.date == target
                for m in updated
            ):
                print(f'UPDATED: ID {row["ID"]}, Telegram ID {message.id}')
            else:
                print(f'REVIEW: ID {row["ID"]} - update not confirmed')

        except Exception as exc:
            print(f'ERROR: ID {row["ID"]} - {type(exc).__name__}: {exc}')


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

        try:
            photo = find_photo_by_url(row.get("Ссылка на картинку", ""))
        except Exception as exc:
            print(f'REVIEW: ID {row["ID"]} - image lookup failed: {type(exc).__name__}')
            continue

        if photo is not None and len(content.encode("utf-16-le")) // 2 > 1024:
            print(f'REVIEW: ID {row["ID"]} - caption too long')
            continue

        channel = telegram.get_entity(row["Канал"])
        queue = telegram(GetScheduledHistoryRequest(peer=channel, hash=0)).messages


        matches = [
            m for m in queue
            if m.message == content
            and m.date == scheduled
        ]

        if sheet.row_values(number)[:7] != [
            str(row[key]) for key in
            ("ID", "Дата", "Время", "Текст",
             "Канал", "Статус", "Telegram ID")
        ][:len(sheet.row_values(number)[:7])]:
            raise RuntimeError("Row changed during processing")

        if len(matches) > 1:
            raise RuntimeError("Ambiguous Telegram queue match")

        if row["Статус"] == "Отправляется":
            if len(matches) != 1 or bool(matches[0].photo) != (photo is not None):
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
                file=photo,
                schedule=scheduled,
                parse_mode=None
            )

        queue = telegram(GetScheduledHistoryRequest(peer=channel, hash=0)).messages

        for attempt in range(10):
            matches = [
                m for m in queue
                if m.message == content and m.date == scheduled
                and bool(m.photo) == (photo is not None)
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


# Сортировка выполняется после обработки всех публикаций.
values = sheet.get_all_values()
data = values[1:]

if data:
    if any(len(row) > 7 and row[7] for row in data):
        print("REVIEW: sorting skipped - column H is not empty")
    else:
        def sort_key(item):
            index, row = item
            row = row + [""] * (7 - len(row))
            status = row[5]

            if status == "Запланировано":
                group = 0
            elif status in ("Готов", "Отправляется"):
                group = 1
            elif status in ("Опубликовано", "Опубликован"):
                group = 3
            else:
                group = 2

            try:
                when = datetime.strptime(
                    f"{row[1]} {row[2]}", "%d.%m.%Y %H:%M:%S"
                )
            except ValueError:
                when = datetime.max

            timestamp = (
                when.toordinal() * 86400
                + when.hour * 3600
                + when.minute * 60
                + when.second
            )
            return (
                group,
                when == datetime.max,
                -timestamp if group == 3 else timestamp,
                index
            )

        order = sorted(enumerate(data), key=sort_key)
        ranks = [0] * len(data)

        for rank, (original_index, _) in enumerate(order, start=1):
            ranks[original_index] = rank

        helper_range = {
            "sheetId": sheet.id,
            "startRowIndex": 1,
            "endRowIndex": len(data) + 1,
            "startColumnIndex": 7,
            "endColumnIndex": 8
        }

        sheet.spreadsheet.batch_update({
            "requests": [
                {
                    "updateCells": {
                        "range": helper_range,
                        "rows": [
                            {"values": [{"userEnteredValue": {
                                "numberValue": rank
                            }}]}
                            for rank in ranks
                        ],
                        "fields": "userEnteredValue"
                    }
                },
                {
                    "sortRange": {
                        "range": {
                            "sheetId": sheet.id,
                            "startRowIndex": 1,
                            "endRowIndex": len(data) + 1,
                            "startColumnIndex": 0,
                            "endColumnIndex": sheet.col_count
                        },
                        "sortSpecs": [{
                            "dimensionIndex": 7,
                            "sortOrder": "ASCENDING"
                        }]
                    }
                },
                {
                    "updateCells": {
                        "range": helper_range,
                        "rows": [
                            {"values": [{}]} for _ in ranks
                        ],
                        "fields": "userEnteredValue"
                    }
                }
            ]
        })
        print("SUCCESS: rows sorted")
