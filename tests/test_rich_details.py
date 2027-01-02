"""Entry-point regression: scoped, new-first Rich Details replacement with durable recovery."""
import contextlib,copy,io,os,runpy,sys,types,asyncio
from datetime import datetime as RealDateTime
from zoneinfo import ZoneInfo
from unittest.mock import patch
import test_publisher as base
import rich_details,explicit_actions
from rich_text import entity_specs
from inline_buttons import BUTTON_KEYS

S=types.SimpleNamespace
TZ=ZoneInfo("Europe/Berlin")
TARGET=RealDateTime(2027,1,3,5,20,tzinfo=TZ)
NOW=RealDateTime(2027,1,2,12,0,tzinfo=TZ)
BOT=444
COVER=777
OLD=557
NEW=900
TEXT="Вопрос\n\nВарианты\n\nНажми, чтобы раскрыть ответ:\n✅ Antwort\n§ X\n\n🧮 @Налоги_de\nКалендарь"
URL="https://www.gesetze-im-internet.de/estg/__32b.html"
CALENDAR="https://myberlin.online/calendar"
def units(t):return len(t.encode("utf-16-le"))//2
runs=[{"startIndex":0}]
for fragment,fmt in [("Antwort",{"italic":True}),("§ X",{"link":{"uri":URL}}),("Календарь",{"link":{"uri":CALENDAR}})]:
    lo=units(TEXT[:TEXT.index(fragment)])
    runs.extend([{"startIndex":lo,"format":fmt},{"startIndex":lo+units(fragment)}])
# Last run must not be at end; Google omits that zero-length sentinel.
runs=[r for r in runs if r["startIndex"]<units(TEXT)]
CELL={"formattedValue":TEXT,"textFormatRuns":runs,"effectiveFormat":{"textFormat":{}}}

class Node:
    def __init__(self,**kw):self.__dict__.update(kw)
    def to_dict(self):return self.__dict__
for name in ("TextPlain","TextConcat","TextItalic","TextUrl","PageBlockParagraph","PageBlockPhoto","PageBlockDetails","RichMessage"):
    globals()[name]=type(name,(Node,),{})
def plain(v):return TextPlain(text=v)
def par(v):return PageBlockParagraph(text=v)
def actual_rich(cover=COVER,wrong=False):
    return RichMessage(blocks=[
        PageBlockPhoto(photo_id=cover),
        par(plain("Вопрос")),par(plain("Варианты")),
        PageBlockDetails(open=False,title=plain(rich_details.SUMMARY),blocks=[
            par(TextConcat(texts=[plain("✅ "),TextItalic(text=plain("Antwort" if not wrong else "incorrect"))])),
            par(TextUrl(text=plain("§ X"),url=URL))]),
        par(plain("🧮 @Налоги_de")),par(TextUrl(text=plain("Календарь"),url=CALENDAR)),
    ],photos=[S(id=cover)],documents=[])
PAYLOAD=rich_details.build_payload(TEXT,entity_specs(CELL,TEXT))
assert rich_details.verify_rich(actual_rich(),PAYLOAD,COVER)
assert not rich_details.verify_rich(actual_rich(wrong=True),PAYLOAD,COVER)
assert not rich_details.verify_rich(actual_rich(cover=999),PAYLOAD,COVER)

class FixedTime(RealDateTime):
    @classmethod
    def now(cls,tz=None):
        return NOW.astimezone(tz) if tz else NOW.replace(tzinfo=None)

class Req:
    def __init__(self,**kw):self.__dict__.update(kw)
class Delete(Req):pass
class Edit(Req):pass
class Upload(Req):pass
class Ack(Req):pass
class Awaitable(S):
    def __await__(self):
        async def val():return self
        return val().__await__()
module=sys.modules["telethon.tl.functions.messages"]
module.DeleteScheduledMessagesRequest=Delete
module.EditMessageRequest=Edit
module.UploadMediaRequest=Upload
sys.modules["telethon.tl.types"].UpdateDeleteScheduledMessages=Ack
sys.modules["telethon.tl.types"].InputMediaUploadedPhoto=Req
sys.modules["telethon"].utils=S(get_input_media=lambda x:x)
sys.modules["telethon.errors"]=types.ModuleType("telethon.errors")
sys.modules["telethon.errors"].MessageNotModifiedError=type("MessageNotModifiedError",(Exception,),{})

base.HEADERS=base.HEADERS+["Действие"]+list(BUTTON_KEYS)
class Sheet(base.Worksheet):
    id=840003
    title="3. Налоги"
    col_count=14
    def __init__(self,row,note="",other=None):
        super().__init__(row);self.note=note;self.other=other
    def get_all_records(self,**kwargs):
        rows=super().get_all_records(**kwargs)
        return rows+([copy.deepcopy(dict(zip(base.HEADERS,self.other)))] if self.other else [])
    def get_all_values(self):
        return super().get_all_values()+([self.other[:]] if self.other else [])
    def row_values(self,number):
        return self.other[:] if number==3 and self.other else super().row_values(number)
    def update_note(self,cell,note):
        assert cell=="F2";self.note=note
    def fetch_sheet_metadata(self,params):
        if params.get("ranges","").endswith("F2"):
            assert params.get("fields")=="sheets(properties(sheetId),data(rowData(values(note))))"
        values={"note":self.note} if params.get("ranges","").endswith("F2") else copy.deepcopy(CELL)
        return {"sheets":[{"properties":{"sheetId":self.id},"data":[{"rowData":[{"values":[values]}]}]}]}
    def batch_update(self,payload):
        if isinstance(payload,list):
            for change in payload:
                col=ord(change["range"][0])-ord("A");v=change["values"][0]
                self.row[col:col+len(v)]=v
            self.writes.append("action")
        else:self.writes.append("sort")
loop=asyncio.new_event_loop()
class Client(base.Client):
    @property
    def loop(self):return loop
    def get_entity(self,name):
        if name=="production_bot":return S(id=BOT,bot=True,username=name)
        return name
    def send_message(self,*a,**kw):
        base.state.direct+=1
        raise AssertionError("direct send forbidden")
    def __call__(self,r):
        st=base.state
        if isinstance(r,Delete):
            assert r.peer=="nalogi_de" and r.id==[OLD]
            assert any(m.id==NEW for m in st.queue), "Old deletion before new validation"
            assert rich_details.read_details_state(st.sheet,2)[3]==NEW
            st.actions.append("delete_old")
            if st.fail_delete:raise OSError("network")
            st.queue=[m for m in st.queue if m.id!=OLD]
            return Awaitable(updates=[Ack(messages=[OLD],sent_messages=[])])
        if isinstance(r,(Upload,Edit)):
            raise AssertionError("legacy caption edit forbidden")
        return Awaitable(messages=st.queue[:])
sys.modules["telethon.sync"].TelegramClient=Client

def old_msg(cover=1,body=TEXT,date=TARGET):
    return S(id=OLD,date=date,message=body,via_bot_id=BOT,reply_markup=None,
        photo=S(id=cover),rich_message=None,entities=[base.MessageEntitySpoiler(0,1)] if hasattr(base,"MessageEntitySpoiler") else [sys.modules["telethon.tl.types"].MessageEntitySpoiler(0,1)])
def new_msg(cover=COVER):
    return S(id=NEW,date=TARGET,message="",via_bot_id=BOT,reply_markup=None,photo=None,rich_message=actual_rich(cover),entities=[])
async def fake_inline(user,channel,payload,photo,target,validate,*,bot_settings):
    st=base.state
    assert target==TARGET and payload==PAYLOAD and channel=="nalogi_de"
    assert st.sheet.row[5:7]==["Отправляется",str(OLD)]
    assert await validate(COVER)
    assert rich_details.read_details_state(st.sheet,2)[:3]==(str(OLD),COVER,rich_details.details_state_digest(payload,st.sheet.row[8],target))
    st.actions.append("send_new")
    st.queue.append(new_msg())
    if st.fail_send_after:raise OSError("ambiguous response")
    return st.queue[-1]
explicit_actions.send_inline_details=fake_inline

def entry(status="Запланировано",action="Заменить",tg=str(OLD),queue=None,
          note="",fail_delete=False,fail_send_after=False,time="05:20:00",other=None):
    st=base.State();base.state=st;st.direct=0;st.actions=[];st.fail_delete=fail_delete;st.fail_send_after=fail_send_after
    st.queue=list([old_msg()] if queue is None else queue)
    row=["42","03.01.2027",time,TEXT,"nalogi_de",status,tg,"","https://drive.google.com/file/d/x/view",action]+[""]*4
    sh=Sheet(row,note,other);st.sheet=sh
    sys.modules["gspread"].authorize=lambda credentials,**kw:S(open_by_key=lambda key:sh)
    os.environ["PUBLISHER_SHEET_ID"]="840003"
    os.environ["PUBLISHER_INLINE_BOT_TOKEN"]="fake"
    os.environ["PUBLISHER_INLINE_BOT_USERNAME"]="production_bot"
    with patch("datetime.datetime",FixedTime),contextlib.redirect_stdout(io.StringIO()):
        runpy.run_path("publisher.py",run_name="__main__")
    return sh,st

# New-first success, only old scheduled ID removed, genuine new ID retained.
sh,st=entry()
assert st.actions==["send_new","delete_old"] and not st.direct
assert sh.row[5:7]==["Запланировано",str(NEW)] and not sh.row[9] and sh.note==""
assert [m.id for m in st.queue]==[NEW]
# Already-removed old must be absent; no deletion occurs.
sh,st=entry(status="Снято",queue=[])
assert st.actions==["send_new"] and sh.row[5:7]==["Запланировано",str(NEW)]
sh,st=entry(status="Снято",queue=[old_msg()])
assert not st.actions and sh.row[5]=="Снято" and sh.row[9]=="Заменить"
# Ambiguous fresh send: recover exact expected cover from note, no second send.
sh,st=entry(fail_send_after=True)
assert st.actions==["send_new"] and sh.row[5]=="Отправляется" and sh.row[9]=="Заменить"
note=sh.note;queued=st.queue[:]
sh,st=entry(status="Отправляется",note=note,queue=queued)
assert st.actions==["delete_old"] and sh.row[5:7]==["Запланировано",str(NEW)]
# Failed old deletion keeps both and durable new proof; next run deletes only old.
sh,st=entry(fail_delete=True)
assert st.actions==["send_new","delete_old"] and sh.row[5]=="Отправляется"
assert rich_details.read_details_state(sh,2)[3]==NEW
note=sh.note;queued=st.queue[:]
sh,st=entry(status="Отправляется",note=note,queue=queued)
assert st.actions==["delete_old"] and sh.row[5:7]==["Запланировано",str(NEW)]
# Recovery cannot delete old if the candidate exact cover is wrong.
sh,st=entry(status="Отправляется",note=note,queue=[old_msg(),new_msg(cover=999)])
assert not st.actions and sh.row[5]=="Отправляется" and len(st.queue)==2
# If old disappeared after verified deletion and before sheet write, recover the exact new.
sh,st=entry(status="Отправляется",note=note,queue=[new_msg()])
assert not st.actions and sh.row[5:7]==["Запланировано",str(NEW)] and not sh.row[9]
# Refuse ambiguous/no proof actions, wrong old body, changed schedule, unrelated old G.
for kwargs in ({"queue":[]},{"queue":[old_msg(body="other")]},{"time":"05:21:00"},
               {"tg":"558"},{"queue":[old_msg(),new_msg()]},{"action":"Обновить"},
               {"status":"Отправляется","note":"","queue":[old_msg(),new_msg()]},
               {"status":"Готов","action":"","tg":"","queue":[]}):
    sh,st=entry(**kwargs)
    assert not st.actions and not st.direct and not any(m.id==NEW for m in st.queue if "queue" not in kwargs)
# Ordinary read-only reconciliation of new Details does not alter it.
sh,st=entry(action="",tg=str(NEW),queue=[new_msg()])
assert not st.actions and not st.direct and sh.row[5:7]==["Запланировано",str(NEW)]
# Explicit exclusive run: unrelated pending action does not enter process_action,
# no sort across unrelated rows, other channels exit before reading their sheet.
other=["99","04.01.2027","05:20:00","Другой текст","nalogi_de","Запланировано","123","","https://drive.google.com/file/d/y/view","Обновить","Прочитать","https://myberlin.online","",""]
before=other[:]
seen=[]
orig_action=explicit_actions.process_action
def observed(telegram,sheet,number,row,*args,**kwargs):
    seen.append(row["ID"])
    return orig_action(telegram,sheet,number,row,*args,**kwargs)
with patch.object(rich_details,"exclusive_details_run",lambda book:True),patch.object(explicit_actions,"process_action",observed):
    sh,st=entry(other=other)
assert seen==["42"] and sh.other==before and "sort" not in sh.writes
with patch.object(rich_details,"exclusive_details_run",lambda book:True):
    os.environ["PUBLISHER_SHEET_ID"]="840001"
    sys.modules["gspread"].authorize=lambda credentials,**kw:S(open_by_key=lambda key:S(get_worksheet_by_id=lambda _id:(_ for _ in ()).throw(AssertionError("other worksheet should not be read"))))
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            runpy.run_path("publisher.py",run_name="__main__")
    except SystemExit as exc:assert exc.code==0
    else:raise AssertionError("non-target worksheet not skipped")
assert rich_details.scoped_details_row(True,840003,{"ID":"42"})
assert not rich_details.scoped_details_row(True,840003,{"ID":"99"})
assert not rich_details.scoped_details_row(True,840004,{"ID":"42"})

# GitHub runner flag persists after J clears for downstream worksheet processes.
class MemoryFlag:
    files=set()
    def __init__(self,path):self.path=str(path)
    def __truediv__(self,name):return MemoryFlag(self.path+"/"+name)
    def exists(self):return self.path in self.files
    def touch(self,**kw):self.files.add(self.path)
activation_rows=[{"ID":"42","Действие":"Заменить"},{"ID":"99","Действие":"Обновить"}]
reads=[]
def read_tax(**kw):
    reads.append(1)
    return activation_rows
book=S(get_worksheet_by_id=lambda i:S(get_all_records=read_tax))
with patch("pathlib.Path",MemoryFlag),patch.dict(os.environ,{"GITHUB_ACTIONS":"true","GITHUB_RUN_ID":"555","GITHUB_RUN_ATTEMPT":"1","RUNNER_TEMP":"/runner/temp"}):
    assert rich_details.exclusive_details_run(book)
    activation_rows[0]["Действие"]=""
    assert rich_details.exclusive_details_run(book) and len(reads)==1
    os.environ["GITHUB_RUN_ID"]="556"
    assert not rich_details.exclusive_details_run(book) and len(reads)==2
loop.close()
print("✓ One GitHub run: only approved tax IDs, all unrelated actions and sheet sorting skipped")
print("✓ Scoped Details: new first, exact native body + photo + bot, old-ID removal, durable recovery, no direct or duplicate send")
