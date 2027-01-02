from photo_drive import find_photo_by_url
from inline_buttons import button_config, bot_settings, has_config, has_markup, markup_matches, send_inline_photo, uses_spoiler
from rich_text import entity_specs, read_cell, canonical
from explicit_actions import action_value, row_matches, process_action
from publisher_safety import caption_length, caption_limit, exact_matches, published_matches, diagnostic, flood_seconds, parse_schedule
from rich_details import (details_scope, details_old_id, validate_details_target, details_payload_for,
                          details_bot_id, same_details_content, details_matches,
                          published_details_matches, exclusive_details_run, scoped_details_row)
from telethon.tl.types import (
    MessageEntityBold, MessageEntityItalic, MessageEntityUnderline,
    MessageEntityStrike, MessageEntityTextUrl,
)

ROUTES = {
    0: "germany_ukraina",
    840001: "myBerlin_online",
    840002: "HorizontHilfe",
    840003: "nalogi_de",
    840004: "saldo_de",
    840005: "BerlinTour",
    840006: "De_Ua_live",
    840007: "BerlinFood",
}


def entities_for(sheet, number, text):
    specs = entity_specs(read_cell(sheet, number), text)
    types = {
        "bold": MessageEntityBold,
        "italic": MessageEntityItalic,
        "underline": MessageEntityUnderline,
        "strike": MessageEntityStrike,
    }
    result = []
    for kind, offset, length, url in specs:
        if kind == "link":
            result.append(MessageEntityTextUrl(offset, length, url))
        else:
            result.append(types[kind](offset, length))
    # A trailing colon explicitly requests a spoiler; the legacy no-colon
    # marker keeps its original collapsed-quote behaviour. Sheet offsets are UTF-16.
    marker = "Нажми, чтобы раскрыть ответ"
    if marker in text:
        import re
        from telethon.tl.types import MessageEntityBlockquote, MessageEntitySpoiler
        if text.count(marker) != 1:
            raise ValueError("Ambiguous quiz answer marker")
        start = text.index(marker)
        footer = re.search(r"\n{2,}(?:📊|🧮) @Налоги_de\b", text[start:])
        if footer is None or not text[start:start + footer.start()].strip():
            raise ValueError("Quiz answer has no separate signature")
        end = start + footer.start()
        spoiler_marker = marker + ":\n"
        if text.startswith(spoiler_marker, start):
            answer_start = start + len(spoiler_marker)
            if answer_start >= end or not text[answer_start:end].strip():
                raise ValueError("Quiz spoiler has no answer")
            offset = len(text[:answer_start].encode("utf-16-le")) // 2
            length = len(text[answer_start:end].encode("utf-16-le")) // 2
            result.append(MessageEntitySpoiler(offset=offset, length=length))
        else:
            offset = len(text[:start].encode("utf-16-le")) // 2
            length = len(text[start:end].encode("utf-16-le")) // 2
            result.append(MessageEntityBlockquote(offset=offset, length=length, collapsed=True))
        result.sort(key=lambda entity: (entity.offset, -entity.length))
    return result


def entity_signature(entities):
    kinds = {
        MessageEntityBold: "bold",
        MessageEntityItalic: "italic",
        MessageEntityUnderline: "underline",
        MessageEntityStrike: "strike",
        MessageEntityTextUrl: "link",
    }
    specs = []
    for item in entities or []:
        kind = kinds.get(type(item))
        if type(item).__name__ == "MessageEntityBlockquote":
            kind = "collapsed_quote" if getattr(item, "collapsed", False) else "quote"
        elif type(item).__name__ == "MessageEntitySpoiler":
            kind = "spoiler"
        if kind:
            specs.append((kind, item.offset, item.length, getattr(item, "url", "")))
    return canonical(specs)


def formatting_matches(message, desired):
    return entity_signature(getattr(message, "entities", None)) == entity_signature(desired)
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
from gspread.exceptions import APIError


class LimitedHTTPClient(gspread.HTTPClient):
    """Pace Sheets requests and retry only explicit quota responses."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._last_request_at = 0.0

    def request(self, *args, **kwargs):
        for attempt in range(5):
            delay = 1.6 - (time.monotonic() - self._last_request_at)
            if delay > 0:
                time.sleep(delay)
            self._last_request_at = time.monotonic()
            try:
                return super().request(*args, **kwargs)
            except APIError as exc:
                status = getattr(getattr(exc, "response", None), "status_code", None)
                if status != 429 or attempt == 4:
                    raise
                time.sleep(min(2 ** (attempt + 1), 30))


tz = ZoneInfo("Europe/Berlin")

credentials = Credentials.from_service_account_info(
    json.loads(os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"]),
    scopes=["https://www.googleapis.com/auth/spreadsheets"]
)

client = gspread.authorize(credentials, http_client=LimitedHTTPClient)
sheet_id = int(os.environ.get("PUBLISHER_SHEET_ID", "0"))
if sheet_id not in ROUTES:
    raise SystemExit("Unknown worksheet ID")
book = client.open_by_key("1SlkrTAOucz-LhfPZQ0SvUhQqlikWskIt_LAI7hYHmSo")
exclusive = exclusive_details_run(book)
if exclusive and sheet_id != 840003:
    print(f"RICH EXCLUSIVE: skipped worksheet {sheet_id} (no mutations)")
    raise SystemExit(0)
sheet = book.get_worksheet_by_id(sheet_id)
print(f"WORKSHEET: {sheet.title}")
if exclusive:
    print("RICH EXCLUSIVE: only approved tax IDs 42–44; no other row or sorting mutations")

rows = sheet.get_all_records(numericise_ignore=["all"])
expected_channel = ROUTES[sheet_id].lower()
for row in rows:
    channel = str(row.get("Канал", "") or "").strip().lstrip("@").lower()
    if (str(row.get("Текст", "") or "").strip() or action_value(row)) and channel and channel != expected_channel:
        raise RuntimeError("Worksheet has a mismatched channel")
ids_before = [str(row["ID"]) for row in rows if row.get("ID")]
if len(ids_before) != len(set(ids_before)):
    raise RuntimeError("Duplicate row IDs")

# For real channels, check rights before any table writes.
if sheet_id != 0 and any(str(row.get("Текст", "") or "").strip() or action_value(row) for row in rows):
    preflight = TelegramClient(
        StringSession(os.environ["TELEGRAM_SESSION"]),
        int(os.environ["TELEGRAM_API_ID"]),
        os.environ["TELEGRAM_API_HASH"],
    )
    preflight.connect()
    preflight.flood_sleep_threshold = 0
    try:
        if not preflight.is_user_authorized():
            raise RuntimeError("Telegram session is not authorized")
        peer = preflight.get_entity(ROUTES[sheet_id])
        permission = preflight.get_permissions(peer, "me")
        rights = getattr(permission.participant, "admin_rights", None)
        if not (permission.is_creator or (
            permission.is_admin and bool(getattr(rights, "post_messages", False))
        )):
            raise RuntimeError("No channel publishing permission")
    except Exception as exc:
        seconds = flood_seconds(exc)
        if seconds is not None:
            print(f'Telegram FloodWait checking channel rights: {seconds} sec')
            raise SystemExit(75)
        raise
    finally:
        preflight.disconnect()
next_id = max(
    (int(r["ID"]) for r in rows if str(r["ID"]).isdigit()),
    default=0
) + 1

for number, row in enumerate(rows, start=2):
    if not scoped_details_row(exclusive,sheet_id,row):
        continue
    if action_value(row):
        continue
    needs_preparation = str(row.get("Текст", "") or "").strip() and (not row["ID"] or (not row["Статус"] and not row["Telegram ID"]))
    if sheet_id != 0 and needs_preparation:
        if not row_matches(sheet, number, row):
            print(f"REVIEW: row {number} - changed before preparation")
            continue
    if str(row["Текст"]).strip() and not row["Статус"] and not row["Telegram ID"]:
        if not sheet.acell(f"F{number}").value:
            sheet.update_acell(f"F{number}", "Черновик")
            assert sheet.acell(f"F{number}").value == "Черновик"
            print(f"DEFAULT DRAFT: row {number}")

    if (
        sheet_id == 0
        and row["Статус"] in ("", "Черновик")
        and not row["Telegram ID"]
        and all(str(row[k]).strip() for k in
                ("Дата", "Время", "Текст", "Канал"))
    ):
        try:
            dt = parse_schedule(row["Дата"], row["Время"], tz)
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
    telegram.flood_sleep_threshold = 0
    try:
        max_caption = caption_limit(telegram)
    except Exception as exc:
        seconds = flood_seconds(exc)
        if seconds is not None:
            print(f'Telegram FloodWait before processing: {seconds} sec')
            raise SystemExit(75)
        raise

    def fail_row(number, row, reason, *, status=None):
        print(f'REVIEW: sheet {sheet_id}, ID {row.get("ID", "")}: {reason}')
        if row_matches(sheet, number, row):
            if status is not None:
                sheet.update_acell(f"F{number}", status)
            diagnostic(sheet, number, reason)

    scheduled_ids = [str(r["Telegram ID"]) for r in rows if r.get("Telegram ID") and r.get("Статус") == "Запланировано"]
    duplicate_scheduled_ids = {tid for tid in scheduled_ids if scheduled_ids.count(tid) > 1}
    claimed_ids = {str(r["Telegram ID"]): str(r["ID"]) for r in rows
                   if r.get("Telegram ID") and r.get("Статус") == "Запланировано"}

    def finish_row(number, row, status, message_id=None):
        if not row_matches(sheet, number, row):
            print(f'REVIEW: ID {row.get("ID", "")} - changed before confirming')
            return False
        if message_id is not None and (str(message_id) in duplicate_scheduled_ids or (str(message_id) in claimed_ids and claimed_ids[str(message_id)] != str(row["ID"]))):
            fail_row(number, row, "Telegram ID уже закреплён за другой запланированной строкой", status="Ошибка")
            return False
        if message_id is None:
            sheet.update_acell(f"F{number}", status)
        else:
            sheet.update(range_name=f"F{number}:G{number}", values=[[status, str(message_id)]])
        expected = dict(row, **{"Статус": status})
        if message_id is not None:
            expected["Telegram ID"] = str(message_id)
        if not row_matches(sheet, number, expected):
            print(f'REVIEW: ID {row.get("ID", "")} - status/ID write not confirmed')
            return False
        if message_id is not None:
            claimed_ids[str(message_id)] = str(row["ID"])
        diagnostic(sheet, number, "")
        print(f'CONFIRMED: sheet {sheet_id}, ID {row.get("ID", "")}, status={status}')
        return True

    spoiler_bot_id = None
    def spoiler_attribution_matches(message, desired):
        global spoiler_bot_id
        if not uses_spoiler(desired):
            return True
        if spoiler_bot_id is None:
            _, name = bot_settings()
            bot = telegram.get_entity(name)
            if not getattr(bot, "bot", False) or (getattr(bot, "username", "") or "").lower() != name:
                raise RuntimeError("Spoiler inline bot identity mismatch")
            spoiler_bot_id = bot.id
        return (getattr(message, "via_bot_id", None) == spoiler_bot_id
                and not has_markup(message))

    def route_matches(channel, text, when, photo_required, desired, queue, pairs=()):
        matches = exact_matches(queue, text, when, photo_required, formatting_matches if sheet_id != 0 else lambda m, d: True, desired)
        return matches if len(matches) > 1 else [m for m in matches if markup_matches(m,pairs,check_style=True) and spoiler_attribution_matches(m,desired)]

    def published_in_interval(channel, text, when, photo_required, desired, pairs=()):
        matches = published_matches(telegram, channel, when, text, photo_required, formatting_matches if sheet_id != 0 else lambda m, d: True, desired)
        return matches if len(matches) > 1 else [m for m in matches if markup_matches(m,pairs) and spoiler_attribution_matches(m,desired)]

    def validate_details_row(number,row):
        target=parse_schedule(row["Дата"],row["Время"],tz)
        validate_details_target(row,target)
        if button_config(row):
            raise ValueError("Approved Details quiz must have no buttons")
        link=str(row.get("Ссылка на картинку","") or "").strip()
        if not link:
            raise ValueError("Details cover link missing")
        return target,details_payload_for(sheet,number,row),link

    def reconcile_details_scheduled(channel,number,row,queue):
        target,payload,_=validate_details_row(number,row)
        bot_id=details_bot_id(telegram,bot_settings)
        if target<=datetime.now(tz):
            if any(str(m.id)==str(row["Telegram ID"]) for m in queue):
                return fail_row(number,row,"Details всё ещё в отложке")
            matches=published_details_matches(telegram,channel,payload,target,bot_id)
            if len(matches)==1:
                if finish_row(number,row,"Опубликовано"):
                    print(f'RICH PUBLISHED: ID {row["ID"]}, published ID {matches[0].id}, scheduled ID {row["Telegram ID"]}')
            else:
                fail_row(number,row,"Публикация Details не подтверждена; исходный Telegram ID сохранён")
            return
        exact=[m for m in queue if str(m.id)==str(row["Telegram ID"])]
        matches=details_matches(queue,payload,target,bot_id)
        if len(exact)==1 and len(matches)==1 and matches[0].id==exact[0].id:
            print(f'RICH QUEUE VERIFIED: ID {row["ID"]}, Telegram ID {exact[0].id}')
        else:
            fail_row(number,row,"Details-пост отличается или отсутствует; автоматическая правка запрещена")

    # Explicit actions are handled before regular reconciliation. A pending action
    # must never fall through to the ordinary sending/reconciliation path.
    for number, row in enumerate(rows, start=2):
        if not scoped_details_row(exclusive,sheet_id,row):
            continue
        if exclusive and action_value(row) not in ("","Заменить"):
            print(f'RICH EXCLUSIVE: blocked non-replacement action for ID {row["ID"]}')
            continue
        if action_value(row):
            raw_id = str(row.get("Telegram ID", "") or "")
            if raw_id.isdecimal() and sum(
                str(other.get("Telegram ID", "") or "").isdecimal()
                and int(str(other.get("Telegram ID"))) == int(raw_id)
                and other.get("Статус") == "Запланировано"
                for other in rows
            ) > 1:
                print(f'REVIEW ACTION: ID {row["ID"]} - duplicate scheduled Telegram ID; J retained')
                continue
            process_action(telegram, sheet, number, row, ROUTES[sheet_id], tz,
                           entities_for, entity_signature, formatting_matches,
                           find_photo_by_url, sheet_id != 0, max_caption=max_caption)

    # Explicit replacement may have confirmed removal and prepared a new send.
    # Reload only when such an action was requested. Ordinary action regression
    # behavior stays unchanged; every subsequent mutation still checks the row.
    if any(action_value(row) == "Заменить" for row in rows):
        rows = sheet.get_all_records(numericise_ignore=["all"])
        ids = [str(row["ID"]) for row in rows if row["ID"]]
        assert len(ids) == len(set(ids)), "Duplicate row IDs after replacement"
        scheduled_ids = [str(r["Telegram ID"]) for r in rows if r.get("Telegram ID") and r.get("Статус") == "Запланировано"]
        duplicate_scheduled_ids = {tid for tid in scheduled_ids if scheduled_ids.count(tid) > 1}
        claimed_ids = {str(r["Telegram ID"]): str(r["ID"]) for r in rows
                       if r.get("Telegram ID") and r.get("Статус") == "Запланировано"}

    # Reuse a single queue snapshot for already-scheduled read-only rows.
    # Mutations refresh it and fresh sends below always re-read Telegram.
    channel = telegram.get_entity(ROUTES[sheet_id])
    scheduled_queue = None
    # Сверяем уже запланированные сообщения с таблицей.
    for number, row in enumerate(rows, start=2):
        if not scoped_details_row(exclusive,sheet_id,row):
            continue
        if action_value(row) or row["Статус"] != "Запланировано" or not row["Telegram ID"]:
            continue

        try:
            if str(row["Telegram ID"]) in duplicate_scheduled_ids:
                fail_row(number, row, "Telegram ID совпадает у нескольких запланированных строк; автоматическая сверка запрещена")
                continue
            target = parse_schedule(row["Дата"], row["Время"], tz)
            pairs = button_config(row)

            if scheduled_queue is None:
                scheduled_queue = telegram(GetScheduledHistoryRequest(peer=channel, hash=0)).messages
            queue = scheduled_queue
            if details_scope(sheet_id,row):
                reconcile_details_scheduled(channel,number,row,queue)
                continue
            if target <= datetime.now(tz):
                # Сначала убеждаемся, что сообщения уже нет в отложке.

                if any(str(m.id) == str(row["Telegram ID"]) for m in queue):
                    print(f'REVIEW: ID {row["ID"]} - still scheduled')
                    continue

                text = str(row["Текст"])
                desired = entities_for(sheet, number, text) if sheet_id != 0 else None
                matches = published_in_interval(channel, text, target, bool(str(row.get("Ссылка на картинку", "")).strip()), desired, pairs)
                if len(matches) != 1:
                    fail_row(number, row, f"Опубликовано не подтверждено: совпадений={len(matches)}; исходный Telegram ID сохранён")
                    continue
                if finish_row(number, row, "Опубликовано"):
                    print(f'PUBLISHED: ID {row["ID"]}, published ID {matches[0].id}, scheduled ID {row["Telegram ID"]}')
                continue

            if not str(row["Текст"]).strip() or not row["Канал"]:
                print(f'REVIEW: ID {row["ID"]} - missing text or channel')
                continue

            matches = [
                m for m in queue
                if str(m.id) == str(row["Telegram ID"])
            ]

            if len(matches) != 1:
                fail_row(number, row, "Telegram ID не найден в отложке; сверка необходима, повторная отправка запрещена")
                continue

            message = matches[0]
            text = str(row["Текст"])
            desired_entities = entities_for(sheet, number, text) if sheet_id != 0 else None

            photo_link = str(row.get("Ссылка на картинку", "")).strip()
            if uses_spoiler(desired_entities):
                if not ((message.message or "") == text and message.date == target
                        and bool(message.photo) == bool(photo_link)
                        and formatting_matches(message, desired_entities)
                        and spoiler_attribution_matches(message, desired_entities)):
                    fail_row(number,row,"Спойлерный пост отличается; требуется явная замена через inline bot")
                continue
            if has_config(row) or has_markup(message):
                if not ((message.message or "") == text and message.date == target
                        and bool(message.photo) == bool(photo_link)
                        and (sheet_id == 0 or formatting_matches(message, desired_entities))
                        and markup_matches(message,pairs)):
                    fail_row(number,row,"Кнопочный пост отличается от таблицы; автоматическое изменение запрещено")
                continue
            if photo_link and caption_length(text) > max_caption:
                fail_row(number, row, f"Подпись {caption_length(text)} символов превышает лимит {max_caption}; текст сохранён")
                continue

            if photo_link and not message.photo:
                if message.media:
                    print(f'REVIEW: ID {row["ID"]} - existing media')
                    continue

                if not row_matches(sheet, number, row):
                    print(f'REVIEW: ID {row["ID"]} - row changed')
                    continue

                if str(sheet.acell(f"I{number}").value or "").strip() != photo_link:
                    print(f'REVIEW: ID {row["ID"]} - image link changed')
                    continue

                if caption_length(text) > max_caption:
                    fail_row(number, row, f"Подпись {caption_length(text)} символов превышает лимит {max_caption}; текст сохранён")
                    continue

                if min((target - datetime.now(tz)).total_seconds(), (message.date - datetime.now(tz)).total_seconds()) <= 120:
                    fail_row(number, row, "Время публикации слишком близко для автоматического изменения")
                    continue
                photo = find_photo_by_url(photo_link)
                if photo is None:
                    fail_row(number, row, "Изображение недоступно")
                    continue

                telegram.edit_message(
                    channel,
                    message,
                    text=text,
                    file=photo,
                    schedule=target,
                    parse_mode=None,
                    formatting_entities=desired_entities,
                )

                updated = telegram(
                    GetScheduledHistoryRequest(peer=channel, hash=0)
                ).messages

                scheduled_queue = updated
                confirmed = [
                    m for m in updated
                    if m.id == message.id
                    and m.photo
                    and (m.message or "").rstrip() == text.rstrip()
                    and m.date == target
                    and (sheet_id == 0 or formatting_matches(m, desired_entities))
                ]

                if len(confirmed) == 1:
                    print(f'PHOTO ATTACHED: ID {row["ID"]}')
                else:
                    print(f'REVIEW: ID {row["ID"]} - photo not confirmed')
                continue

            if photo_link and message.photo:
                print(f'REVIEW: ID {row["ID"]} - existing photo source unverified')

            if ((message.message or "").rstrip() == text.rstrip()
                and message.date == target
                and (sheet_id == 0 or formatting_matches(message, desired_entities))):
                continue

            if not row_matches(sheet, number, row):
                print(f'REVIEW: ID {row["ID"]} - row changed')
                continue

            if min((target - datetime.now(tz)).total_seconds(), (message.date - datetime.now(tz)).total_seconds()) <= 120:
                fail_row(number, row, "Время публикации слишком близко для автоматического изменения")
                continue
            from telethon.tl.functions.messages import EditMessageRequest

            telegram(EditMessageRequest(
                peer=channel,
                id=message.id,
                message=text,
                schedule_date=target,
                entities=desired_entities,
            ))

            updated = telegram(
                GetScheduledHistoryRequest(peer=channel, hash=0)
            ).messages

            scheduled_queue = updated
            if any(
                m.id == message.id
                and (m.message or "").rstrip() == text.rstrip()
                and m.date == target
                and (sheet_id == 0 or formatting_matches(m, desired_entities))
                for m in updated
            ):
                print(f'UPDATED: ID {row["ID"]}, Telegram ID {message.id}')
            else:
                print(f'REVIEW: ID {row["ID"]} - update not confirmed')

        except Exception as exc:
            seconds = flood_seconds(exc)
            if seconds is not None:
                fail_row(number, row, f"Telegram FloodWait: {seconds} сек; следующий запуск повторит сверку")
                raise SystemExit(75)
            fail_row(number, row, f"Ошибка сверки: {type(exc).__name__}")


    # Reconcile interrupted sends before any fresh sends; never send an ambiguous
    # legacy row again. Normal «Готов» rows may send only after duplicate checks.
    ordered = sorted(enumerate(rows, 2), key=lambda item: item[1].get("Статус") != "Отправляется")
    for number, row in ordered:
        if not scoped_details_row(exclusive,sheet_id,row):
            continue
        if action_value(row) or row["Статус"] not in ("Готов", "Отправляется"):
            continue
        if details_scope(sheet_id,row):
            fail_row(number,row,"Details требует явного действия Заменить; обычная отправка запрещена")
            continue
        interrupted = row["Статус"] == "Отправляется"
        sending_row = None
        try:
            if not row_matches(sheet, number, row):
                print(f'REVIEW: ID {row.get("ID", "")} - row changed')
                continue
            if row["Telegram ID"]:
                fail_row(number, row, "Статус не соответствует существующему Telegram ID; повторная отправка запрещена", status="Ошибка")
                continue
            try:
                pairs = button_config(row)
            except ValueError:
                fail_row(number,row,"Некорректная пара кнопки: K:N",status="Ошибка")
                continue
            content = str(row["Текст"])
            if not content.strip() or not row["ID"] or str(row.get("Канал", "")).strip().lstrip("@").lower() != expected_channel:
                fail_row(number, row, "Не заполнены текст, ID или правильный канал", status="Ошибка")
                continue
            try:
                scheduled = parse_schedule(row["Дата"], row["Время"], tz)
            except ValueError:
                fail_row(number, row, "Некорректная дата или время", status="Ошибка")
                continue
            desired = entities_for(sheet, number, content) if sheet_id != 0 else None
            photo_link = str(row.get("Ссылка на картинку", "") or "").strip()
            photo_required = bool(photo_link)
            if sheet_id != 0 and not photo_required:
                fail_row(number, row, "Нет ссылки на изображение; проверьте строку", status="Ошибка" if interrupted else None)
                continue
            channel = telegram.get_entity(ROUTES[sheet_id])
            queue = telegram(GetScheduledHistoryRequest(peer=channel, hash=0)).messages
            matches = route_matches(channel, content, scheduled, photo_required, desired, queue, pairs)
            if len(matches) == 1:
                if not interrupted:
                    fail_row(number, row, "Совпадающий пост уже в отложке; проверьте принадлежность этой строке", status="Ошибка")
                    continue
                # Exact queue recovery includes text, schedule, photo presence and entities.
                # Photo content for a legacy interrupted send is not proven until J update.
                if finish_row(number, row, "Запланировано", matches[0].id):
                    print(f'RECOVERED QUEUE: ID {row["ID"]}, Telegram ID {matches[0].id}')
                continue
            if len(matches) > 1:
                fail_row(number, row, "Несколько точных совпадений в отложке; проверьте вручную", status="Ошибка")
                continue
            if scheduled <= datetime.now(tz):
                if not interrupted:
                    fail_row(number, row, "Время готовой публикации прошло; повторная отправка запрещена", status="Ошибка")
                    continue
                pubs = published_in_interval(channel, content, scheduled, photo_required, desired, pairs)
                if len(pubs) == 1:
                    # No scheduled ID is known, do not overwrite G with a different namespace.
                    if finish_row(number, row, "Опубликовано"):
                        print(f'RECOVERED PUBLISHED: ID {row["ID"]}, published ID {pubs[0].id}, scheduled ID unknown')
                else:
                    fail_row(number, row, f"Время прошло; публикация не подтверждена ({len(pubs)} совпадений); повторная отправка запрещена", status="Ошибка")
                continue
            if interrupted:
                fail_row(number, row, "Предыдущая отправка не подтверждена в отложке; требуется ручная сверка канала и очереди. Не переводите в Готов без проверки", status="Ошибка")
                continue
            if (scheduled - datetime.now(tz)).total_seconds() <= 120:
                fail_row(number, row, "До публикации менее двух минут; слишком рискованно автоматически отправлять", status="Ошибка")
                continue
            if any((m.message or "").rstrip() == content.rstrip() for m in queue):
                fail_row(number, row, "В отложке уже есть похожий текст; возможный дубль", status="Ошибка")
                continue
            if sheet_id != 0 and any((m.message or "").rstrip() == content.rstrip() for m in telegram.iter_messages(channel, limit=200)):
                fail_row(number, row, "В опубликованном канале уже есть такой текст; возможный дубль", status="Ошибка")
                continue
            if photo_required and caption_length(content) > max_caption:
                fail_row(number, row, f"Подпись {caption_length(content)} символов превышает лимит аккаунта {max_caption}; текст сохранён без сокращений", status="Ошибка")
                continue
            inline_required = bool(pairs) or uses_spoiler(desired)
            if uses_spoiler(desired) and pairs:
                fail_row(number,row,"Викторина со спойлером не должна добавлять кнопки",status="Ошибка")
                continue
            if inline_required:
                if sheet_id == 0:
                    fail_row(number,row,"Production inline bot запрещён в тестовой вкладке",status="Ошибка")
                    continue
                if not photo_required or caption_length(content)>max_caption:
                    fail_row(number,row,"Inline-публикация требует фото и подпись в пределах лимита аккаунта",status="Ошибка")
                    continue
                try:
                    bot_settings()
                except ValueError:
                    fail_row(number,row,"Production inline bot не настроен; отправка запрещена",status="Ошибка")
                    continue
            photo = find_photo_by_url(photo_link)
            if photo_required and photo is None:
                fail_row(number, row, "Файл изображения недоступен", status="Ошибка")
                continue
            if sheet_id != 0 and entity_signature(entities_for(sheet, number, content)) != entity_signature(desired):
                fail_row(number, row, "Форматирование изменено во время обработки")
                continue
            if not row_matches(sheet, number, row):
                print(f'REVIEW: ID {row["ID"]} - row changed before send')
                continue
            if (scheduled - datetime.now(tz)).total_seconds() <= 120:
                fail_row(number, row, "Время публикации стало слишком близким", status="Ошибка")
                continue
            sheet.update_acell(f"F{number}", "Отправляется")
            sending_row = dict(row, **{"Статус":"Отправляется"})
            if not row_matches(sheet, number, sending_row):
                print(f'REVIEW: ID {row["ID"]} - changed after setting sending, no Telegram send')
                continue
            try:
                if inline_required:
                    def validate():
                        return (row_matches(sheet, number, sending_row)
                                and (sheet_id == 0 or entity_signature(entities_for(sheet, number, content)) == entity_signature(desired))
                                and (scheduled-datetime.now(tz)).total_seconds()>120)
                    message=telegram.loop.run_until_complete(send_inline_photo(telegram,channel,content,photo,scheduled,desired,pairs,validate,entity_signature))
                else:
                    message = telegram.send_message(channel, content, file=photo, schedule=scheduled, parse_mode=None, formatting_entities=desired)
            except Exception as exc:
                seconds = flood_seconds(exc)
                if seconds is not None:
                    # Definitive flood rejection can be retried only after the next run's
                    # queue/published duplicate checks. No immediate re-send.
                    rejected_request = type(getattr(exc, "request", None)).__name__
                    safe_rejection = rejected_request in ("SendMediaRequest", "SendMessageRequest", "UploadMediaRequest", "SaveFilePartRequest", "SaveBigFilePartRequest")
                    fail_row(number, sending_row, f"Telegram FloodWait: {seconds} сек; следующая сверка", status="Готов" if safe_rejection and not inline_required else None)
                    raise SystemExit(75)
                if type(exc).__name__ in ("MediaCaptionTooLongError", "MessageTooLongError", "EntityBoundsInvalidError"):
                    fail_row(number, sending_row, f"Telegram отклонил публикацию: {type(exc).__name__}; текст сохранён", status="Ошибка")
                    continue
                # Transport crash may have submitted the request; leave sending for reconciliation.
                fail_row(number, sending_row, f"Отправка неоднозначна: {type(exc).__name__}; следующая сверка, без повторной отправки")
                continue
            # Returned scheduled ID, not text alone, is authoritative for fresh sends.
            confirmed = None
            for attempt in range(5):
                queue = telegram(GetScheduledHistoryRequest(peer=channel, hash=0)).messages
                matches = route_matches(channel, content, scheduled, photo_required, desired, queue, pairs)
                if len(matches) == 1 and matches[0].id == message.id:
                    expected_photo_id = getattr(getattr(message, "photo", None), "id", None)
                    actual_photo_id = getattr(getattr(matches[0], "photo", None), "id", None)
                    if photo_required and expected_photo_id != actual_photo_id:
                        break
                    confirmed = matches[0]
                    break
                time.sleep(1)
            if confirmed is None:
                fail_row(number, sending_row, "Отправка не подтверждена в очереди; следующая сверка без повтора")
                continue
            finish_row(number, sending_row, "Запланировано", confirmed.id)
        except Exception as exc:
            seconds = flood_seconds(exc)
            current_row = sending_row or row
            if seconds is not None:
                fail_row(number, current_row, f"Telegram FloodWait: {seconds} сек; следующая сверка")
                raise SystemExit(75)
            fail_row(number, current_row, f"Ошибка обработки: {type(exc).__name__}; следующая сверка")

finally:
    telegram.disconnect()


# Сортировка выполняется после обработки всех публикаций.
values = sheet.get_all_values()
data = values[1:]

if data and not exclusive:
    if any(len(row) > 7 and row[7] for row in data):
        print("REVIEW: sorting skipped - column H is not empty")
    else:
        def sort_key(item):
            index, row = item
            row = row + [""] * (7 - len(row))
            status = row[5]

            try:
                when = parse_schedule(row[1], row[2])
            except ValueError:
                when = datetime.max
            if status in ("Опубликовано", "Опубликован"):
                group = 4
            elif status == "Снято":
                group = 3
            elif when == datetime.max:
                group = 2
            elif when < datetime.now(tz).replace(tzinfo=None):
                group = 1
            else:
                group = 0

            timestamp = (
                when.toordinal() * 86400
                + when.hour * 3600
                + when.minute * 60
                + when.second
            )
            return (
                group,
                when == datetime.max,
                -timestamp if group == 4 else timestamp,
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
                            "endColumnIndex": sheet.col_count  # includes J where present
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