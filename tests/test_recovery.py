"""Exercise the normal publisher entry point on recovery, premium and flood paths."""
import contextlib
import io
import runpy
import sys
import types
from datetime import datetime
from zoneinfo import ZoneInfo

import test_publisher as base
from publisher_safety import caption_length, parse_schedule, published_matches
from rich_text import entity_specs

class JsonNumber:
    def __init__(self, value): self.value = value
class JsonObject:
    def __init__(self, value): self.value = value
class AppConfig:
    def __init__(self, hash): assert hash == 0
class SendMediaRequest: pass
class FloodWaitError(Exception):
    def __init__(self): self.seconds=31; self.request=SendMediaRequest()
class MediaCaptionTooLongError(Exception): pass
base.mod('telethon.errors').FloodWaitError = FloodWaitError
base.mod('telethon.tl.functions.help').GetAppConfigRequest = AppConfig
sys.modules['telethon.tl.types'].JsonObject = JsonObject
sys.modules['telethon.tl.types'].JsonNumber = JsonNumber

class Sheet(base.Worksheet):
    def __init__(self, row): super().__init__(row); self.notes={}
    def update_note(self, cell, reason): self.notes[cell]=reason

class Client(base.Client):
    def get_me(self): return types.SimpleNamespace(premium=base.state.premium)
    def __call__(self, req):
        if isinstance(req, AppConfig):
            if base.state.config_failure: raise OSError('config unavailable')
            return types.SimpleNamespace(config=JsonObject([
                types.SimpleNamespace(key='caption_length_limit_default', value=JsonNumber(1024)),
                types.SimpleNamespace(key='caption_length_limit_premium', value=JsonNumber(base.state.limit)),
            ]))
        return super().__call__(req)
    def iter_messages(self, channel, limit=200, **kwargs):
        if 'offset_date' in kwargs: base.state.interval_query=True
        return iter(base.state.published)
    def send_message(self, *args, **kwargs):
        if base.state.error_type: raise base.state.error_type()
        return super().send_message(*args, **kwargs)

sys.modules['telethon.sync'].TelegramClient=Client
TZ=ZoneInfo('Europe/Berlin')


def run(*, status='Отправляется', tg_id='', queue_count=0, published_count=0,
        from_scheduled=True, past=False, long=False, premium=False, limit=4096,
        config_failure=False, error_type=None, bad_format=False, short_time=False):
    st=base.State();base.state=st
    st.premium=premium;st.limit=limit;st.config_failure=config_failure;st.error_type=error_type;st.interval_query=False
    text=('Привет 👋 '+ 'я'*2281) if long else base.TEXT
    original_cell=base.CELL
    if long: base.CELL={'formattedValue':text}
    day='01.01.2020' if past else '01.01.2099'
    when=datetime(2020 if past else 2099,1,1,5,30,tzinfo=TZ)
    row=['7',day,'05:30' if short_time else '05:30:00',text,'HorizontHilfe',status,tg_id,'','https://drive.google.com/file/d/x/view']
    sheet=Sheet(row)
    classes={'bold':'MessageEntityBold','italic':'MessageEntityItalic','underline':'MessageEntityUnderline','strike':'MessageEntityStrike','link':'MessageEntityTextUrl'}
    entities=[getattr(sys.modules['telethon.tl.types'], classes[k])(o,l,u) if k=='link' else getattr(sys.modules['telethon.tl.types'],classes[k])(o,l) for k,o,l,u in entity_specs(base.CELL,text)]
    if bad_format: entities=[]
    st.queue=[types.SimpleNamespace(id=42+i,message=text,date=when,photo=object(),media=object(),entities=entities) for i in range(queue_count)]
    st.published=[types.SimpleNamespace(id=90+i,message=text,date=when,photo=object(),media=object(),entities=entities,from_scheduled=from_scheduled) for i in range(published_count)]
    sys.modules['gspread'].authorize=lambda credentials,**kwargs:types.SimpleNamespace(open_by_key=lambda key:sheet)
    log=io.StringIO();exit_code=None
    try:
        with contextlib.redirect_stdout(log): runpy.run_path('publisher.py',run_name='__main__')
    except SystemExit as exc: exit_code=exc.code
    finally: base.CELL=original_cell
    return sheet,st,log.getvalue(),exit_code

assert caption_length('А😀')==2 and len('А😀'.encode('utf-16-le'))//2==3
assert parse_schedule('1.1.2099','05:30',TZ).minute==30
s,st,log,code=run(queue_count=1)
assert s.row[5:7]==['Запланировано','42'] and not st.sent
s,st,log,code=run(queue_count=2)
assert s.row[5]=='Ошибка' and not st.sent and 'Несколько' in s.notes['F2']
s,st,log,code=run(queue_count=0)
assert s.row[5]=='Ошибка' and not st.sent and 'ручная' in s.notes['F2']
s,st,log,code=run(queue_count=1,bad_format=True)
assert s.row[5]=='Ошибка' and not st.sent
s,st,log,code=run(status='Готов',queue_count=1)
assert s.row[5]=='Ошибка' and not st.sent
s,st,log,code=run(past=True,published_count=1)
assert s.row[5:7]==['Опубликовано',''] and st.interval_query and not st.sent
s,st,log,code=run(status='Запланировано',tg_id='42',past=True,published_count=1)
assert s.row[5:7]==['Опубликовано','42'] and st.interval_query and not st.sent
for args in ({'published_count':2},{'published_count':1,'from_scheduled':False}):
    s,st,log,code=run(status='Запланировано',tg_id='42',past=True,**args)
    assert s.row[5:7]==['Запланировано','42'] and 'не подтверждено' in s.notes['F2'] and not st.sent
s,st,log,code=run(status='Готов',long=True,premium=True,short_time=True)
assert s.row[5:7]==['Запланировано','42'] and len(st.sent)==1 and len(st.sent[0].message)>2200
for kwargs in ({'premium':False},{'premium':True,'limit':2048},{'premium':True,'config_failure':True}):
    s,st,log,code=run(status='Готов',long=True,**kwargs)
    assert s.row[5]=='Ошибка' and not st.sent and 'лимит' in s.notes['F2'] and len(s.row[3])>2200
s,st,log,code=run(status='Готов',error_type=MediaCaptionTooLongError,premium=True)
assert s.row[5]=='Ошибка' and not st.sent and 'отклонил' in s.notes['F2']
s,st,log,code=run(status='Готов',error_type=FloodWaitError)
assert s.row[5]=='Готов' and code==75 and 'FloodWait: 31' in s.notes['F2'] and not st.sent
s,st,log,code=run(status='Готов',error_type=OSError)
assert s.row[5]=='Отправляется' and 'неоднозначна' in s.notes['F2'] and not st.sent
s,st,log,code=run(status='Ошибка')
assert s.row[5]=='Ошибка' and not st.sent
print('✓ Recovery, ambiguity, scheduled-ID preservation, real time interval, HH:MM, Premium 2290, fallback, server rejection, FloodWait and no duplicate retry')