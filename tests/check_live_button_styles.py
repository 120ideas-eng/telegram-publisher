"""One owner-authorized synthetic schedule replacement in the test channel only."""
import asyncio, io, os, struct, sys, uuid, zlib
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
sys.path.insert(0, ".")
from telethon.sync import TelegramClient
from telethon import functions, types
from telethon.sessions import StringSession
from explicit_actions import KEYS, process_action
from inline_buttons import send_inline_photo, markup_matches

def photo():
    def chunk(t, b):
        return struct.pack("!I", len(b)) + t + b + struct.pack("!I", zlib.crc32(t+b)&0xffffffff)
    size=64
    pixels=b"".join(b"\0"+b"\x11\x55\x99"*size for _ in range(size))
    f=io.BytesIO(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack("!2I5B",size,size,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(pixels))+chunk(b"IEND",b""))
    f.name="synthetic.png"
    return f

def signature(ents):
    return sorted((type(e).__name__,e.offset,e.length,getattr(e,"url",""),bool(getattr(e,"collapsed",False))) for e in ents or [] if isinstance(e,(types.MessageEntityBlockquote,types.MessageEntityBold,types.MessageEntityItalic,types.MessageEntityTextUrl)))

class Sheet:
    def __init__(self,row): self.row=dict(row)
    def row_values(self,number): return [self.row.get(k,"") for k in KEYS]
    def batch_update(self,changes):
        assert changes == [{"range":"F2:G2","values":[["Готов",""]]},{"range":"J2","values":[[""]]}]
        self.row.update({"Статус":"Готов","Telegram ID":"","Действие":""})
    def update_note(self,*args): pass

user=TelegramClient(StringSession(os.environ["TELEGRAM_SESSION"]),int(os.environ["TELEGRAM_API_ID"]),os.environ["TELEGRAM_API_HASH"])
user.flood_sleep_threshold=0
tz=ZoneInfo("Europe/Berlin")
when=(datetime.now(tz)+timedelta(days=14)).replace(microsecond=0)
nonce="SYNTHETIC PUBLISHER QA "+uuid.uuid4().hex
old_text=nonce+" OLD"
new_text=nonce+" NEW\n\nНажми, чтобы раскрыть ответ\n✅ Тестовый ответ\n\n📊 @Налоги_de"
start=new_text.index("Нажми,")
end=new_text.index("\n\n📊")
entities=[types.MessageEntityBlockquote(offset=len(new_text[:start].encode("utf-16-le"))//2,length=len(new_text[start:end].encode("utf-16-le"))//2,collapsed=True)]
pairs=(("Сайт","https://myberlin.online"),)
channel=None
def queue(): return user(functions.messages.GetScheduledHistoryRequest(peer=channel,hash=0)).messages
try:
    user.connect()
    assert user.is_user_authorized()
    entity=user.get_entity("germany_ukraina")
    assert isinstance(entity,types.Channel) and (entity.username or "").lower()=="germany_ukraina"
    channel=user.get_input_entity(entity)
    assert not any(m.message in (old_text,new_text) for m in queue())
    old=user.send_message(channel,old_text,file=photo(),schedule=when,parse_mode=None)
    assert any(m.id==old.id and m.message==old_text for m in queue())
    row=dict(zip(KEYS,["1",when.strftime("%d.%m.%Y"),when.strftime("%H:%M:%S"),new_text,"germany_ukraina","Запланировано",str(old.id),"","synthetic","Заменить",pairs[0][0],pairs[0][1],"",""]))
    sheet=Sheet(row)
    process_action(user,sheet,2,row,"germany_ukraina",tz,lambda *_:entities,signature,lambda m,d:signature(m.entities)==signature(d),lambda _:photo(),True,max_caption=1024)
    assert sheet.row["Статус"]=="Готов" and not sheet.row["Telegram ID"] and not any(m.id==old.id for m in queue())
    replacement=user.loop.run_until_complete(send_inline_photo(user,channel,new_text,photo(),when,entities,pairs,lambda:True,signature))
    found=[m for m in queue() if m.id==replacement.id]
    assert len(found)==1 and found[0].message==new_text and found[0].date==when and found[0].photo.id==replacement.photo.id
    assert signature(found[0].entities)==signature(entities) and markup_matches(found[0],pairs,check_style=True)
    assert not any(m.id==old.id for m in queue())
    print("LIVE PASS: scheduled old ID removed, new scheduled ID, native collapsed quote, photo and blue button verified")
finally:
    try:
        if channel is not None and user.is_connected():
            own=[m.id for m in queue() if m.message in (old_text,new_text)]
            if own:
                user(functions.messages.DeleteScheduledMessagesRequest(peer=channel,id=own))
            assert not any(m.message in (old_text,new_text) for m in queue())
            print("LIVE CLEANUP: synthetic schedule records removed")
    finally:
        user.disconnect()
