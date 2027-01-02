"""Explicit, ID-based scheduled-message mutations. Never sends a new message."""
from datetime import datetime
from inline_buttons import BUTTON_KEYS, has_config, has_markup, button_config, bot_settings, uses_spoiler
from publisher_safety import caption_length, flood_seconds, diagnostic, parse_schedule

KEYS = ("ID", "Дата", "Время", "Текст", "Канал", "Статус", "Telegram ID",
        "Служебное", "Ссылка на картинку", "Действие") + BUTTON_KEYS


def action_value(row):
    return str(row.get("Действие", "") or "").strip()


def row_matches(sheet, number, row):
    current = list(sheet.row_values(number))[:14]
    current += [""] * (14 - len(current))
    expected = [str(row.get(key, "") or "") for key in KEYS]
    # H is reserved for sorting, but all business data (including J) must match.
    return current[:7] == expected[:7] and current[8:14] == expected[8:14]


def process_action(telegram, sheet, number, row, route, tz, entities_for,
                   entity_signature, formatting_matches, find_photo_by_url,
                   with_formatting=True, max_caption=1024):
    # Lazy imports preserve the existing mocked legacy entry point.
    from telethon.tl.functions.messages import (
        GetScheduledHistoryRequest, EditMessageRequest, UploadMediaRequest,
        DeleteScheduledMessagesRequest,
    )
    from telethon.tl.types import InputMediaUploadedPhoto, UpdateDeleteScheduledMessages
    from telethon import utils
    from telethon.errors import MessageNotModifiedError

    action = action_value(row)
    row_id = str(row.get("ID", "") or "")
    stage = "validation"

    def review(reason):
        print(f"REVIEW ACTION: ID {row_id} - {action}: {reason}; J retained")
        if row_matches(sheet, number, row):
            diagnostic(sheet, number, f"{action}: {reason}; J retained")

    def queue():
        result = telegram(GetScheduledHistoryRequest(peer=channel, hash=0))
        if not hasattr(result, "messages"):
            raise RuntimeError("Scheduled history not returned")
        return result.messages

    def get_existing():
        return [m for m in queue() if m.id == telegram_id]

    def finish(status):
        if not row_matches(sheet, number, row):
            review("row changed after Telegram verification; no table write")
            return
        # One values.batchUpdate call clears J and updates F atomically; G stays.
        sheet.batch_update([
            {"range": f"F{number}", "values": [[status]]},
            {"range": f"J{number}", "values": [[""]]},
        ])
        expected = dict(row, **{"Статус": status, "Действие": ""})
        if not row_matches(sheet, number, expected):
            raise RuntimeError("Sheet action result not confirmed")
        diagnostic(sheet, number, "")
        print(f"ACTION SUCCESS: ID {row_id}, Telegram ID {telegram_id}, {action}, {status}")

    try:
        if action not in ("Обновить", "Снять", "Заменить"):
            return review("unknown action")
        if not with_formatting:
            return review("actions not supported in the test worksheet")
        if row.get("Статус") != "Запланировано" or not row_id.isdecimal():
            return review("requires an existing scheduled row and stable row ID")
        raw_id = str(row.get("Telegram ID", "") or "")
        if not raw_id.isdecimal() or int(raw_id) <= 0:
            return review("invalid Telegram ID")
        telegram_id = int(raw_id)
        if str(row.get("Канал", "") or "").strip().lstrip("@").lower() != route.lower():
            return review("channel mismatch")
        if not row_matches(sheet, number, row):
            return review("row changed")
        channel = telegram.get_entity(route)
        stage = "scheduled lookup"
        existing = get_existing()
        if len(existing) != 1:
            # Absence alone does not distinguish an already-published item from
            # a cancelled item. Fail closed, never create a replacement.
            return review("scheduled ID absent or ambiguous; manual queue/channel review required")
        message = existing[0]
        if action != "Заменить" and (has_config(row) or has_markup(message)):
            return review("button post: replacement/removal requires separate confirmation")
        if (message.date - datetime.now(tz)).total_seconds() <= 120:
            return review("existing scheduled time too close or passed")
        if action == "Заменить":
            stage = "replacement preflight"
            target = parse_schedule(row["Дата"], row["Время"], tz)
            text = str(row.get("Текст", "") or "")
            link = str(row.get("Ссылка на картинку", "") or "").strip()
            pairs = button_config(row)
            if not text.strip() or not link or caption_length(text) > max_caption:
                return review("replacement requires complete text and valid caption/photo")
            if (target - datetime.now(tz)).total_seconds() <= 120:
                return review("replacement publication time too close or passed")
            desired = entities_for(sheet, number, text)
            if uses_spoiler(desired) and pairs:
                return review("spoiler quiz must have no buttons")
            if pairs or uses_spoiler(desired):
                _, bot_name = bot_settings()
                if uses_spoiler(desired):
                    inline_bot = telegram.get_entity(bot_name)
                    if not getattr(inline_bot, "bot", False) or (getattr(inline_bot, "username", "") or "").lower() != bot_name:
                        return review("spoiler inline bot identity mismatch")
            photo = find_photo_by_url(link)
            if photo is None:
                return review("replacement photo is unavailable")
            if any(m.id != telegram_id and (m.message or "").rstrip() == text.rstrip() for m in queue()):
                return review("duplicate replacement text already scheduled")
            if any((m.message or "").rstrip() == text.rstrip() for m in telegram.iter_messages(channel, limit=200)):
                # Conservative, no scheduled removal if normal send would reject.
                return review("replacement duplicates a published post")
            if not row_matches(sheet, number, row) or entity_signature(entities_for(sheet, number, text)) != entity_signature(desired):
                return review("replacement row or formatting changed")
        if action in ("Снять", "Заменить"):
            stage = "delete confirmation"
            if not row_matches(sheet, number, row):
                return review("row changed before removal")
            # Request targets ONLY the scheduled ID in the fixed channel;
            # normal delete_messages would target published messages instead.
            response = telegram(DeleteScheduledMessagesRequest(peer=channel, id=[telegram_id]))
            updates = list(getattr(response, "updates", None) or [])
            if getattr(response, "update", None) is not None:
                updates.append(response.update)
            acknowledgments = [u for u in updates if isinstance(u, UpdateDeleteScheduledMessages)
                               and telegram_id in u.messages]
            if not acknowledgments or any(getattr(u, "sent_messages", None) for u in acknowledgments):
                return review("no unsent-deletion acknowledgment from Telegram; manual review required")
            if get_existing():
                return review("scheduled ID still exists after deletion")
            if datetime.now(tz) >= message.date:
                return review("original publication time passed during deletion; verify channel manually")
            stage = "saving removal"
            if action == "Заменить":
                # Only a verified unsent deletion makes this stable content-plan
                # row eligible for the existing fresh-send/recovery machinery.
                if not row_matches(sheet, number, row):
                    return review("row changed after confirmed deletion; manual review required")
                sheet.batch_update([
                    {"range": f"F{number}:G{number}", "values": [["Готов", ""]]},
                    {"range": f"J{number}", "values": [[""]]},
                ])
                expected = dict(row, **{"Статус": "Готов", "Telegram ID": "", "Действие": ""})
                if not row_matches(sheet, number, expected):
                    raise RuntimeError("replacement readiness not confirmed")
                diagnostic(sheet, number, "")
                print(f"REPLACEMENT READY: ID {row_id}, removed Telegram ID {telegram_id}")
                return
            return finish("Снято")

        stage = "prepare update"
        target = parse_schedule(row["Дата"], row["Время"], tz)
        if (target - datetime.now(tz)).total_seconds() <= 120:
            return review("new publication time too close or passed")
        text = str(row.get("Текст", "") or "")
        photo_link = str(row.get("Ссылка на картинку", "") or "").strip()
        if not text.strip() or not photo_link:
            return review("text and Drive photograph are required")
        if caption_length(text) > max_caption:
            return review(f"caption {caption_length(text)} exceeds account limit {max_caption}")
        if message.media and not message.photo:
            return review("unsupported existing media type")
        desired = entities_for(sheet, number, text)
        photo = find_photo_by_url(photo_link)
        if photo is None:
            return review("Drive photo not found")
        stage = "upload exact Drive photo"
        uploaded_file = telegram.upload_file(photo)
        uploaded = telegram(UploadMediaRequest(peer=channel,
                           media=InputMediaUploadedPhoto(file=uploaded_file)))
        expected_photo = getattr(uploaded, "photo", None)
        expected_photo_id = getattr(expected_photo, "id", None)
        if not expected_photo_id:
            return review("Telegram did not return uploaded photo ID")
        media = utils.get_input_media(uploaded)
        if not row_matches(sheet, number, row) or entity_signature(entities_for(sheet, number, text)) != entity_signature(desired):
            return review("row or formatting changed before update")
        latest = get_existing()
        if len(latest) != 1 or (latest[0].date - datetime.now(tz)).total_seconds() <= 120 or (target - datetime.now(tz)).total_seconds() <= 120:
            return review("scheduled message or target time no longer safe")
        stage = "edit existing scheduled message"
        try:
            telegram(EditMessageRequest(peer=channel, id=telegram_id,
                     message=text, schedule_date=target, entities=desired,
                     media=media))
        except MessageNotModifiedError:
            pass  # Only accept when independent queue verification matches.
        stage = "verify updated queue"
        result = get_existing()
        if len(result) != 1:
            return review("updated scheduled ID not found")
        updated = result[0]
        if not (updated.message == text and updated.date == target
                and formatting_matches(updated, desired)
                and getattr(updated.photo, "id", None) == expected_photo_id):
            return review("text, time, formatting or exact photo ID differs")
        stage = "save confirmed update"
        if entity_signature(entities_for(sheet, number, text)) != entity_signature(desired):
            return review("formatting changed after Telegram verification")
        return finish("Запланировано")
    except Exception as exc:
        # Do not log raw exception arguments: requests can include secrets/data.
        seconds = flood_seconds(exc)
        if seconds is not None:
            review(f"{stage}: FloodWait {seconds} sec; resume next run")
            raise SystemExit(75)
        review(f"{stage}: {type(exc).__name__}")