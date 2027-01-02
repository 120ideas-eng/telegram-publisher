import unittest
from datetime import datetime, date
from zoneinfo import ZoneInfo
from types import SimpleNamespace
from telethon.tl.functions.messages import GetScheduledHistoryRequest, EditMessageRequest
from reschedule_date_only import reschedule_only
TZ=ZoneInfo("Europe/Berlin")
NOW=lambda tz:datetime(2027,1,2,12,tzinfo=tz)
def dt(day):return datetime(2027,1,day,5,20,tzinfo=TZ)
class Bytes:
    def __init__(self,value): self.value=value
    def __bytes__(self):return self.value
def msg(mid,day):
    return SimpleNamespace(id=mid,date=dt(day),message="Live text – do not rebuild",
        entities=[Bytes(b"bold"),Bytes(b"link")],photo=SimpleNamespace(id=55),
        media=object(),reply_markup=Bytes(b"two rows: label/url exact"),
        via_bot_id=99,post_author=None,grouped_id=None,silent=False,noforwards=False,effect=None)
def row(rid,mid,day):
    return [str(rid),f"{day:02d}.01.2027","05:20:00","Sheet text differs from live",
            "saldo_de","Запланировано",str(mid),"","drive-photo","","Label 1","https://one.example",
            "Label 2","https://two.example"]
class Sheet:
    def __init__(self,rows):self.rows=[["ID"]]+rows;self.writes=[]
    def get_all_values(self):return [r.copy() for r in self.rows]
    def row_values(self,n):return self.rows[n-1].copy()
    def get(self,cell,**kwargs):return [[self.rows[int(cell[1:])-1][1]]]
    def update(self,range_name,values,value_input_option):
        assert range_name.startswith("B") and value_input_option=="RAW"
        self.writes.append((range_name,values[0][0]))
        self.rows[int(range_name[1:])-1][1]=values[0][0]
class Telegram:
    def __init__(self,msgs,corrupt=False):
        self.msgs=msgs;self.edits=[];self.corrupt=corrupt
    def get_entity(self,route):return SimpleNamespace(username=route)
    def download_media(self,m,kind):return b"exact-photo"
    def __call__(self,req):
        if isinstance(req,GetScheduledHistoryRequest):return SimpleNamespace(messages=self.msgs)
        assert isinstance(req,EditMessageRequest)
        assert req.message is None and req.media is None and req.entities is None and req.reply_markup is None
        self.edits.append((req.id,req.schedule_date))
        m=next(x for x in self.msgs if x.id==req.id);m.date=req.schedule_date
        if self.corrupt:m.reply_markup=Bytes(b"changed")
def plan(rid,mid,old,new):
    return dict(route="saldo_de",row_id=str(rid),telegram_id=mid,old_date=f"2027-01-{old:02d}",new_date=f"2027-01-{new:02d}")
class Tests(unittest.TestCase):
    def test_dryrun_no_writes(self):
        s=Sheet([row(1,11,5)]);t=Telegram([msg(11,5)])
        result=reschedule_only(t,{"saldo_de":s},[plan(1,11,5,6)],TZ,now=NOW)
        self.assertEqual(len(result),1);self.assertEqual(t.edits,[]);self.assertEqual(s.writes,[])
    def test_native_date_only_keeps_id_and_buttons_even_if_sheet_text_differs(self):
        s=Sheet([row(1,11,5)]);t=Telegram([msg(11,5)])
        before=s.rows[1].copy()
        result=reschedule_only(t,{"saldo_de":s},[plan(1,11,5,6)],TZ,apply=True,now=NOW)
        self.assertEqual(result,[("saldo_de","1",11,dt(6).isoformat())])
        self.assertEqual(t.edits,[(11,dt(6))]);self.assertEqual(s.writes,[("B2","06.01.2027")])
        self.assertEqual(s.rows[1][:1],before[:1]);self.assertEqual(s.rows[1][2:],before[2:])
        self.assertEqual(t.msgs[0].message,"Live text – do not rebuild");self.assertEqual(bytes(t.msgs[0].reply_markup),b"two rows: label/url exact")
    def test_conflict_requires_dependency_order(self):
        s=Sheet([row(1,11,5),row(2,12,6)]);t=Telegram([msg(11,5),msg(12,6)])
        reschedule_only(t,{"saldo_de":s},[plan(1,11,5,6),plan(2,12,6,8)],TZ,apply=True,now=NOW)
        self.assertEqual(t.edits,[(12,dt(8)),(11,dt(6))])
    def test_cycle_refused_without_writes(self):
        s=Sheet([row(1,11,5),row(2,12,6)]);t=Telegram([msg(11,5),msg(12,6)])
        with self.assertRaises(ValueError):reschedule_only(t,{"saldo_de":s},[plan(1,11,5,6),plan(2,12,6,5)],TZ,apply=True,now=NOW)
        self.assertEqual(t.edits,[]);self.assertEqual(s.writes,[])
    def test_changed_markup_never_writes_sheet(self):
        s=Sheet([row(1,11,5)]);t=Telegram([msg(11,5)],corrupt=True)
        with self.assertRaises(RuntimeError):reschedule_only(t,{"saldo_de":s},[plan(1,11,5,6)],TZ,apply=True,now=NOW)
        self.assertEqual(s.writes,[])
    def test_actual_date_mismatch_refused(self):
        s=Sheet([row(1,11,5)]);t=Telegram([msg(11,7)])
        with self.assertRaises(ValueError):reschedule_only(t,{"saldo_de":s},[plan(1,11,5,6)],TZ,apply=True,now=NOW)
        self.assertEqual(t.edits,[]);self.assertEqual(s.writes,[])
if __name__=="__main__":unittest.main()
