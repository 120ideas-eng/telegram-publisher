"""One explicitly authorized HORIZONT scheduled-message correction. No text or links in logs."""
import asyncio, os, sys, json, unicodedata, io
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from telethon import TelegramClient, types, functions
from telethon.sessions import StringSession
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from inline_buttons import send_inline_photo, markup_matches, style_name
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
        old_list=[m for m in matches if m.id==OLD_ID]
        if len(old_list)!=1 or len(matches)!=1:
            print("STOP pre-existing state; old count",len(old_list),"matches",len(matches),flush=True)
            return
        old=old_list[0]
        assert old.date==WHEN and old.photo and old.via_bot_id
        orig=signature(old)
        btns=buttons(old)
        assert [(digest(b.text),digest(url(b))) for b in btns]==BUTTONS and [style_name(b) for b in btns]==[None,None]
        pairs=tuple((b.text,url(b)) for b in btns)
        assert markup_matches(old,pairs)
        data=await user.download_media(old.photo,file=bytes)
        assert data and len(data)>1000
        photo=io.BytesIO(data);photo.name="original-cover.jpg"
        latest=await queue(user,peer)
        guard=[m for m in latest if m.id==OLD_ID]
        assert len(guard)==1 and signature(guard[0])==orig and len([m for m in latest if match(m)])==1
        assert (WHEN-datetime.now(WHEN.tzinfo)).total_seconds()>3600
        print("ORIGINAL VERIFIED id",OLD_ID,flush=True)
        try:
            result=await send_inline_photo(user,peer,old.message,photo,WHEN,list(old.entities or []),pairs,
                lambda:(WHEN-datetime.now(WHEN.tzinfo)).total_seconds()>3600,esig)
        except Exception as exc:
            print("SEND STOP",type(exc).__name__,"original retained; no retry",flush=True)
            return
        new_id=result.id
        assert new_id!=OLD_ID
        latest=await queue(user,peer)
        new=[m for m in latest if m.id==new_id]
        old_now=[m for m in latest if m.id==OLD_ID]
        assert len(new)==1 and len(old_now)==1
        n=new[0]
        assert signature(old_now[0])==orig
        assert n.date==WHEN and n.message==old.message and esig(n.entities)==esig(old.entities)
        assert n.photo and n.via_bot_id==old.via_bot_id and markup_matches(n,pairs,check_style=True)
        assert [style_name(b) for b in buttons(n)]==["success",None]
        assert len([m for m in latest if match(m)])==2
        print("NEW VERIFIED id",new_id,"exact text entities time bot photo green calendar neutral channel",flush=True)
        await user(functions.messages.DeleteScheduledMessagesRequest(peer=peer,id=[OLD_ID]))
        final=await queue(user,peer)
        remaining=[m for m in final if match(m)]
        assert len(remaining)==1 and remaining[0].id==new_id and not any(m.id==OLD_ID for m in final)
        assert remaining[0].date==WHEN and markup_matches(remaining[0],pairs,check_style=True)
        print("REPLACEMENT CONFIRMED old",OLD_ID,"new",new_id,"one scheduled no duplicate",flush=True)
    finally:
        await user.disconnect()
asyncio.run(main())
