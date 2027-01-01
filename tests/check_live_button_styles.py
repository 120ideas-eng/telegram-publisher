"""Read-only verification of the already scheduled rich message in the isolated test channel."""
import asyncio, os
from telethon import TelegramClient, types, functions
from telethon.sessions import StringSession

CHANNEL = "germany_ukraina"
MARKER = "MYBERLIN NATIVE QUEUE TEST 01.01.2027"

async def main():
    user = TelegramClient(StringSession(os.environ["TELEGRAM_SESSION"]), int(os.environ["TELEGRAM_API_ID"]), os.environ["TELEGRAM_API_HASH"])
    try:
        await user.connect()
        assert await user.is_user_authorized(), "Not authorized"
        entity = await user.get_entity(CHANNEL)
        assert isinstance(entity, types.Channel) and entity.broadcast and (entity.username or "").lower() == CHANNEL
        peer = await user.get_input_entity(entity)
        history = await user.get_messages(peer, limit=60)
        queue = (await user(functions.messages.GetScheduledHistoryRequest(peer=peer, hash=0))).messages
        published = [m for m in history if MARKER in str(m)]
        scheduled = [m for m in queue if MARKER in str(m)]
        print("RICH MATCHES", len(published), "published;", len(scheduled), "scheduled", flush=True)
        for m in published + scheduled:
            rich = getattr(m, "rich_message", None)
            body = str(rich)
            print("RICH VERIFY", "published" if m in published else "scheduled", "id", m.id,
                  "date", m.date.isoformat(), "rich", bool(rich), "marker", MARKER in body,
                  "summary", "Пример" in body, "detail", "Раскрывающийся текст." in body,
                  "via_bot", bool(getattr(m, "via_bot_id", None)), flush=True)
        assert len(published) + len(scheduled) == 1, "Expected exactly one test message"
        if published:
            m = published[0]
            print("PUBLISHED LINK https://t.me/" + CHANNEL + "/" + str(m.id), flush=True)
            assert getattr(m, "rich_message", None), "Rich content missing from published Telegram message"
        else:
            print("STILL SCHEDULED; no publish or edit attempted.", flush=True)
    finally:
        await user.disconnect()

asyncio.run(main())
