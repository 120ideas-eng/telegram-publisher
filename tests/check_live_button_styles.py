"""Read-only verification of the confirmed scheduled replacement. No publication or deletion."""
import asyncio, os, sys, json, unicodedata
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from telethon import TelegramClient, types, functions
from telethon.sessions import StringSession
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from inline_buttons import markup_matches, style_name
CHANNEL="horizonthilfe"
OLD_ID=400
WHEN=datetime(2027,1,26,5,30,tzinfo=ZoneInfo("Europe/Berlin"))
BODY="96d269847a1e725f"
BUTTONS=[("2f5f685370027f57","da76ba81c39629a8"),("c5ac176fd4b095e4","f7487b86ec6c3fc9")]
def digest(s):
    h=14695981039346656037
    for ch in unicodedata.normalize("NFC",s):
        h=((h^ord(ch))*1099511628211)&((1<<64)-1)
    return f"{h:016x}"
def match(m): return digest(" ".join((m.message or "").split()))==BODY
def esig(entities):
    return tuple(sorted(json.dumps(e.to_dict(),sort_keys=True,default=str) for e in entities or []))
def buttons(m):
    rows=getattr(getattr(m,"reply_markup",None),"rows",[]) or []
    assert len(rows)==2 and all(len(r.buttons)==1 for r in rows),"Unexpected buttons"
    return [r.buttons[0] for r in rows]
def url(b):
    value=getattr(b,'url',None) or getattr(getattr(b,'type',None),'url',None)
    assert isinstance(value,str) and value,'URL button required'
    return value
def signature(m):
    return (m.message,esig(m.entities),m.date,getattr(m.photo,"id",None),m.via_bot_id,
            [(b.text,url(b),style_name(b)) for b in buttons(m)])
async def queue(user,peer):
    return (await user(functions.messages.GetScheduledHistoryRequest(peer=peer,hash=0))).messages
async def main():
    user=TelegramClient(StringSession(os.environ["TELEGRAM_SESSION"]),int(os.environ["TELEGRAM_API_ID"]),os.environ["TELEGRAM_API_HASH"])
    user.flood_sleep_threshold=0
    try:
        await user.connect()
        assert await user.is_user_authorized()
        channel=await user.get_entity(CHANNEL)
        assert isinstance(channel,types.Channel) and channel.broadcast and (channel.username or "").lower()==CHANNEL
        peer=await user.get_input_entity(channel)
        initial=await queue(user,peer)
        matches=[m for m in initial if match(m)]
        assert len(matches)==1 and matches[0].id==431 and not any(m.id==OLD_ID for m in initial)
        m=matches[0]
        assert m.date==WHEN and m.photo and m.via_bot_id
        btns=buttons(m)
        assert [(digest(b.text),digest(url(b))) for b in btns]==BUTTONS and [style_name(b) for b in btns]==["success",None]
        print("READ-ONLY VERIFIED id 431; no duplicate",flush=True)
    finally:
        await user.disconnect()
asyncio.run(main())
