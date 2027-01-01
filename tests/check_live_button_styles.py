"""Read-only, two-record queue audit; no message text, URLs, credentials or media logged."""
import asyncio, os, json, unicodedata, sys
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from telethon import TelegramClient, types, functions
from telethon.sessions import StringSession
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from inline_buttons import style_name

PLANS = json.loads("[{\"channel\":\"horizonthilfe\",\"row_id\":11,\"tg_id\":400,\"day\":\"26.01.2027\",\"time\":\"05:30:00\",\"body_hash\":\"96d269847a1e725f\",\"header_hash\":\"3a350dc94778e5e0\",\"buttons\":[[\"2f5f685370027f57\",\"da76ba81c39629a8\",\"success\"],[\"c5ac176fd4b095e4\",\"f7487b86ec6c3fc9\",null]]},{\"channel\":\"de_ua_live\",\"row_id\":3,\"tg_id\":582,\"day\":\"24.12.2026\",\"time\":\"06:10:00\",\"body_hash\":\"6acf18a23137c558\",\"header_hash\":\"a44c34ae3835d3fa\",\"buttons\":[]}]")
BERLIN = ZoneInfo("Europe/Berlin")
def digest(s):
    h = 14695981039346656037
    for ch in unicodedata.normalize("NFC",s):
        h = ((h ^ ord(ch)) * 1099511628211) & ((1<<64)-1)
    return f"{h:016x}"
def norm(s): return " ".join((s or "").split())
def body(m): return digest(norm(getattr(m,"message","")))
def header(m): return digest(norm((getattr(m,"message","") or "").split("\n")[0]))
def inspect(m,p,kind):
    rows = getattr(getattr(m,"reply_markup",None),"rows",[]) or []
    buttons=[]
    for row in rows:
        for b in row.buttons:
            u = getattr(b,"url",None) or getattr(getattr(b,"type",None),"url",None) or ""
            buttons.append([digest(getattr(b,"text","") or ""),digest(u),style_name(b)])
    expected=p["buttons"]
    when=m.date.astimezone(BERLIN)
    print("AUDIT",p["channel"],"row",p["row_id"],kind,"telegram_id",m.id,
          "local_time",when.isoformat(),"body_match",body(m)==p["body_hash"],
          "header_match",header(m)==p["header_hash"],"photo",bool(getattr(m,"photo",None)),
          "via_bot",bool(getattr(m,"via_bot_id",None)),
          "button_count",len(buttons),"expected_count",len(expected),
          "labels_urls_match", [b[:2] for b in buttons]==[b[:2] for b in expected],
          "styles", [b[2] for b in buttons],"expected_styles",[b[2] for b in expected],
          "row_sizes",[len(r.buttons) for r in rows],flush=True)

async def main():
    user=TelegramClient(StringSession(os.environ["TELEGRAM_SESSION"]),int(os.environ["TELEGRAM_API_ID"]),os.environ["TELEGRAM_API_HASH"])
    user.flood_sleep_threshold=0
    try:
        await user.connect()
        assert await user.is_user_authorized()
        for p in PLANS:
            entity=await user.get_entity(p["channel"])
            assert isinstance(entity,types.Channel) and entity.broadcast and (entity.username or "").lower()==p["channel"]
            peer=await user.get_input_entity(entity)
            queue=(await user(functions.messages.GetScheduledHistoryRequest(peer=peer,hash=0))).messages
            hits=[m for m in queue if m.id==p["tg_id"] or body(m)==p["body_hash"] or header(m)==p["header_hash"]]
            print("QUEUE MATCHES",p["channel"],p["row_id"],len(hits),flush=True)
            for m in hits: inspect(m,p,"scheduled")
            if not hits or p["channel"]=="de_ua_live":
                history=await user.get_messages(peer,limit=200)
                hits=[m for m in history if body(m)==p["body_hash"] or header(m)==p["header_hash"]]
                print("HISTORY MATCHES",p["channel"],p["row_id"],len(hits),flush=True)
                for m in hits: inspect(m,p,"published")
    finally:
        await user.disconnect()
asyncio.run(main())
